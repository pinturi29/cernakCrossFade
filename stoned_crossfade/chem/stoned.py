"""Core STONED chemical-path algorithm.

Nigam, Pollice, Krenn, dos Passos Gomes, Aspuru-Guzik, "Beyond generative
models: superfast traversal, optimization, novelty, exploration and
discovery (STONED) algorithm for molecules using SELFIES", Chem. Sci. 2021,
12, 7079. Reference implementation:
github.com/aspuru-guzik-group/stoned-selfies (realize_path.py).

The idea: the same molecular graph has many valid SMILES strings depending
on atom traversal order. Encoding two *different* random SMILES orderings of
molecules A and B into SELFIES and walking token-by-token from A's tokens to
B's tokens (in a random mutation order) produces a chemically valid path
between them, because every SELFIES token string decodes to a sanitizable
molecule by construction. Repeating this over many random SMILES orderings
and many random mutation orders yields a large, diverse pool of intermediate
molecules. Where each candidate actually *sits* between A and B is then a
question for RDKit fingerprint similarity (chem.scoring), never SELFIES
string/token position.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

from rdkit import Chem, RDLogger, rdBase

from chem.fingerprints import ecfp4, tanimoto
from chem.parsing import canonicalize
from chem.scoring import joint_similarity, raw_progress
from chem.selfies_paths import selfies_to_smiles, selfies_tokens, smiles_to_selfies
from models.candidate import Candidate

RDLogger.DisableLog("rdApp.*")

_PAD = None  # sentinel: "no token at this position" -- dropped when rejoining


def set_seed(seed: int) -> None:
    """Seed both RDKit's internal RNG (drives randomized-SMILES generation)
    and Python's `random` module (drives mutation-order shuffling), so a run
    can be reproduced exactly from the same seed.
    """
    rdBase.SeedRandomNumberGenerator(seed)
    random.seed(seed)


def randomize_smiles(mol: Chem.Mol) -> str:
    """A random, non-canonical SMILES string for the same molecular graph
    (Bjerrum-style augmentation). Different orderings tokenize to different
    SELFIES sequences, which is what gives the mutation walk below many
    distinct trajectories to choose from instead of one brittle one.
    """
    kek = Chem.Mol(mol)
    Chem.Kekulize(kek)
    return Chem.MolToSmiles(
        kek, canonical=False, doRandom=True, isomericSmiles=False, kekuleSmiles=True,
    )


def get_random_smiles(smiles: str, num_samples: int) -> List[str]:
    """Up to `num_samples` unique random SMILES orderings of `smiles`."""
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError(f"Invalid structure: {smiles!r}")
    return list({randomize_smiles(mol) for _ in range(num_samples)})


def obtain_path(starting_smile: str, target_smile: str) -> List[str]:
    """One randomized STONED mutation path from `starting_smile` to
    `target_smile`.

    Pads both SELFIES token lists to equal length and flips the positions
    that differ, in a random order, one at a time, from A's token to B's
    token. Every partial state decodes to a full SMILES string; path[0]
    re-encodes starting_smile and path[-1] re-encodes target_smile, by
    construction. Whether a mutated position happens to be a ring-closure/
    branch token (which can reshape scaffold connectivity in ways that look
    chemically strange) or a plain atom token, every resulting candidate is
    still filtered for both RDKit validity and chemical plausibility before
    it can enter the pool -- see chem.stoned._is_plausible.
    """
    start_tokens = selfies_tokens(smiles_to_selfies(starting_smile))
    target_tokens = selfies_tokens(smiles_to_selfies(target_smile))

    length = max(len(start_tokens), len(target_tokens))
    start_tokens = start_tokens + [_PAD] * (length - len(start_tokens))
    target_tokens = target_tokens + [_PAD] * (length - len(target_tokens))

    diff_positions = [i for i in range(length) if start_tokens[i] != target_tokens[i]]
    random.shuffle(diff_positions)

    current = list(start_tokens)
    path_tokens = [list(current)]
    for idx in diff_positions:
        current[idx] = target_tokens[idx]
        path_tokens.append(list(current))

    path_selfies = ["".join(tok for tok in toks if tok is not None) for toks in path_tokens]
    return [selfies_to_smiles(s) for s in path_selfies]


@dataclass
class GenerationStats:
    raw_paths: int = 0
    raw_candidates: int = 0
    invalid: int = 0
    implausible: int = 0
    duplicates: int = 0
    unique: int = 0
    rounds: int = 0
    log: List[str] = field(default_factory=list)


def _max_ring_size(mol: Chem.Mol) -> int:
    sizes = [len(ring) for ring in mol.GetRingInfo().AtomRings()]
    return max(sizes) if sizes else 0


RING_SIZE_TOLERANCE = 2


def _plausibility_limits(mol_a: Chem.Mol, mol_b: Chem.Mol) -> Tuple[int, bool]:
    """Chemistry-sanity bounds derived from the two endpoints themselves:
    the largest ring an intermediate is allowed to have, and whether any
    formal charge is permitted at all. STONED's blind token swap can freely
    create bridged/caged macrocycles or stray charges that RDKit will still
    sanitize -- these bounds reject that class of "technically valid but
    not sensible" structure without hardcoding anything about A or B.
    """
    max_ring = max(_max_ring_size(mol_a), _max_ring_size(mol_b)) + RING_SIZE_TOLERANCE
    allow_charges = any(atom.GetFormalCharge() != 0 for atom in mol_a.GetAtoms()) or any(
        atom.GetFormalCharge() != 0 for atom in mol_b.GetAtoms()
    )
    return max_ring, allow_charges


def _is_plausible(mol: Chem.Mol, max_ring_size: int, allow_charges: bool) -> bool:
    if len(Chem.GetMolFrags(mol)) > 1:
        return False  # disconnected fragments -- not a single molecule
    if not allow_charges and any(atom.GetFormalCharge() != 0 for atom in mol.GetAtoms()):
        return False
    if any(len(ring) > max_ring_size for ring in mol.GetRingInfo().AtomRings()):
        return False
    return True


def _process_raw_path(
    smiles_list: List[str],
    canon_a: str,
    canon_b: str,
    fp_a,
    fp_b,
    max_ring_size: int,
    allow_charges: bool,
    pool: Dict[str, Candidate],
    stats: GenerationStats,
    path_id: int,
) -> None:
    stats.raw_paths += 1
    for step, smi in enumerate(smiles_list):
        stats.raw_candidates += 1
        mol = Chem.MolFromSmiles(smi)
        if mol is None:
            stats.invalid += 1
            continue
        try:
            Chem.SanitizeMol(mol)
            canon = Chem.MolToSmiles(mol, canonical=True)
        except Exception:
            stats.invalid += 1
            continue
        if canon in (canon_a, canon_b):
            continue  # endpoints are handled exactly, separately
        if canon in pool:
            stats.duplicates += 1
            continue
        if not _is_plausible(mol, max_ring_size, allow_charges):
            stats.implausible += 1
            continue

        fp = ecfp4(mol)
        sim_a = tanimoto(fp, fp_a)
        sim_b = tanimoto(fp, fp_b)
        pool[canon] = Candidate(
            canonical_smiles=canon,
            selfies=smiles_to_selfies(canon),
            similarity_A=sim_a,
            similarity_B=sim_b,
            joint_similarity=joint_similarity(sim_a, sim_b),
            progress=raw_progress(sim_a, sim_b),
            fingerprint=fp,
            source_path=path_id,
            mutation_step=step,
        )


def _bin_coverage(pool: Dict[str, Candidate], num_bins: int, min_per_bin: int) -> bool:
    if not pool:
        return False
    counts = [0] * num_bins
    for c in pool.values():
        b = min(num_bins - 1, max(0, int(c.progress * num_bins)))
        counts[b] += 1
    underfilled = sum(1 for n in counts if n < min_per_bin)
    return underfilled <= max(1, num_bins // 10)


def build_candidate_pool_adaptive(
    smiles_a: str,
    smiles_b: str,
    *,
    seed: int = 42,
    min_unique: int = 98,
    num_bins: int = 20,
    min_per_bin: int = 2,
    start_samples: int = 3,
    start_tries: int = 4,
    max_rounds: int = 6,
    growth: float = 1.6,
    abundant_multiplier: float = 3.0,
    progress_cb: Optional[Callable[[int, int, int, GenerationStats], None]] = None,
) -> Tuple[Dict[str, Candidate], GenerationStats, str, str]:
    """Repeatedly widen STONED path generation (more random SMILES
    orderings, more mutation-order tries per pair) until the candidate pool
    has at least `min_unique` unique non-endpoint molecules with reasonable
    coverage across the A<->B progress spectrum, or `max_rounds` is reached.

    Returns (pool, stats, canonical_smiles_a, canonical_smiles_b).
    """
    set_seed(seed)
    canon_a = canonicalize(smiles_a)
    canon_b = canonicalize(smiles_b)
    mol_a = Chem.MolFromSmiles(canon_a)
    mol_b = Chem.MolFromSmiles(canon_b)
    fp_a = ecfp4(mol_a)
    fp_b = ecfp4(mol_b)
    max_ring_size, allow_charges = _plausibility_limits(mol_a, mol_b)

    pool: Dict[str, Candidate] = {}
    stats = GenerationStats()
    num_samples, num_tries = start_samples, start_tries
    path_id = 0

    for round_idx in range(1, max_rounds + 1):
        stats.rounds = round_idx
        starts = get_random_smiles(canon_a, num_samples) or [canon_a]
        targets = get_random_smiles(canon_b, num_samples) or [canon_b]

        for src_list, dst_list in ((starts, targets), (targets, starts)):
            for src in src_list:
                for dst in dst_list:
                    for _ in range(num_tries):
                        try:
                            raw_path = obtain_path(src, dst)
                        except Exception:
                            continue
                        path_id += 1
                        _process_raw_path(
                            raw_path, canon_a, canon_b, fp_a, fp_b, max_ring_size, allow_charges,
                            pool, stats, path_id,
                        )

        stats.unique = len(pool)
        stats.log.append(
            f"Round {round_idx}: random_samples={num_samples} tries_per_pair={num_tries} "
            f"-> {stats.raw_paths} paths, {stats.raw_candidates} raw candidates, "
            f"{stats.invalid} invalid, {stats.implausible} implausible, "
            f"{stats.duplicates} duplicate, {stats.unique} unique so far"
        )
        if progress_cb:
            progress_cb(round_idx, max_rounds, len(pool), stats)

        # Full bin coverage is a nicety, not a requirement: path_selection now
        # grounds its per-segment targets in each anchor's *actual* progress
        # value rather than an idealized 0..1 scale, so a couple of sparse
        # bins near the extremes (common for two structurally dissimilar
        # molecules -- nothing may exist above progress 0.85, say) no longer
        # need to be chased. Stop once coverage looks reasonable, or once the
        # pool is comfortably larger than what's needed regardless of
        # coverage, so a hard pair can't blow up generation time indefinitely.
        if len(pool) >= min_unique and (
            _bin_coverage(pool, num_bins, min_per_bin) or len(pool) >= min_unique * abundant_multiplier
        ):
            break

        num_samples = max(num_samples + 1, int(num_samples * growth))
        num_tries = max(num_tries + 1, int(num_tries * growth))

    stats.unique = len(pool)
    return pool, stats, canon_a, canon_b
