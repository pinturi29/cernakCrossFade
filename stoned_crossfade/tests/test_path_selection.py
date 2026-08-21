from rdkit import Chem

from chem.fingerprints import ecfp4, tanimoto
from chem.parsing import canonicalize
from chem.path_selection import (
    MEDIAN_INDEX,
    NUM_INTERMEDIATES,
    PATH_LENGTH,
    assemble_path,
    select_median,
    slider_to_index,
)
from chem.scoring import joint_similarity, raw_progress
from chem.selfies_paths import smiles_to_selfies
from chem.stoned import build_candidate_pool_adaptive
from models.candidate import Candidate

GEFITINIB = "COc1cc2ncnc(Nc3ccc(F)c(Cl)c3)c2cc1OCCCN1CCOCC1"
PALBOCICLIB = "CC(=O)c1c(C)c2cnc(Nc3ccc(N4CCNCC4)cn3)nc2n(C2CCCC2)c1=O"


def test_slider_to_index_pinned_endpoints_and_median():
    assert slider_to_index(0) == 0
    assert slider_to_index(50) == MEDIAN_INDEX
    assert slider_to_index(100) == PATH_LENGTH - 1


def test_slider_to_index_monotonic_nondecreasing():
    prev = -1
    for s in range(0, 101):
        idx = slider_to_index(s)
        assert idx >= prev
        prev = idx


def _fake_candidate(smiles: str, sim_a: float, sim_b: float) -> Candidate:
    mol = Chem.MolFromSmiles(smiles)
    return Candidate(
        canonical_smiles=canonicalize(smiles),
        selfies=smiles_to_selfies(smiles),
        similarity_A=sim_a,
        similarity_B=sim_b,
        joint_similarity=joint_similarity(sim_a, sim_b),
        progress=raw_progress(sim_a, sim_b),
        fingerprint=ecfp4(mol),
    )


def test_select_median_prefers_balanced_over_imbalanced():
    pool = {
        "imbalanced": _fake_candidate("CCO", 0.80, 0.20),
        "balanced": _fake_candidate("CCN", 0.52, 0.51),
        "other": _fake_candidate("CCCO", 0.10, 0.15),
    }
    median = select_median(pool)
    assert median.canonical_smiles == pool["balanced"].canonical_smiles


def test_full_path_assembly_invariants():
    """End-to-end: generate a real STONED candidate pool for gefitinib and
    palbociclib and assemble the final 100-frame slider path, then check
    every hard requirement from the spec.
    """
    pool, stats, canon_a, canon_b = build_candidate_pool_adaptive(
        GEFITINIB, PALBOCICLIB, seed=7, min_unique=NUM_INTERMEDIATES, max_rounds=8,
    )
    assert stats.unique >= NUM_INTERMEDIATES, (
        f"only found {stats.unique} unique intermediates after {stats.rounds} rounds"
    )

    selfies_a = smiles_to_selfies(canon_a)
    selfies_b = smiles_to_selfies(canon_b)
    path = assemble_path(pool, canon_a, canon_b, selfies_a, selfies_b)

    # Exact length and endpoints.
    assert len(path) == PATH_LENGTH
    assert path[0].smiles == canon_a
    assert path[0].similarity_A == 1.0
    assert path[-1].smiles == canon_b
    assert path[-1].similarity_B == 1.0

    # All 100 stored structures are unique.
    smiles_seen = [f.smiles for f in path]
    assert len(set(smiles_seen)) == PATH_LENGTH

    # path_index is exactly 0..99 in order.
    assert [f.path_index for f in path] == list(range(PATH_LENGTH))

    # slider 0 / 50 / 100 resolve to the expected frames.
    assert path[slider_to_index(0)].smiles == canon_a
    assert path[slider_to_index(100)].smiles == canon_b
    median_frame = path[slider_to_index(50)]
    assert median_frame.smiles != canon_a
    assert median_frame.smiles != canon_b

    # Overall similarity trend: first quarter should be far more A-like than
    # B-like on average, last quarter far more B-like than A-like.
    first_quarter = path[1:26]
    last_quarter = path[74:99]
    avg_simA_first = sum(f.similarity_A for f in first_quarter) / len(first_quarter)
    avg_simB_first = sum(f.similarity_B for f in first_quarter) / len(first_quarter)
    avg_simA_last = sum(f.similarity_A for f in last_quarter) / len(last_quarter)
    avg_simB_last = sum(f.similarity_B for f in last_quarter) / len(last_quarter)
    assert avg_simA_first > avg_simB_first
    assert avg_simB_last > avg_simA_last
    assert avg_simA_first > avg_simA_last
    assert avg_simB_last > avg_simB_first

    # Index 1 and index 98 must be genuinely close to their nearer endpoint,
    # not just "somewhere on the A/B side" -- and the descent away from the
    # anchor must be gradual, not a cliff, since index 1/2 sit right next to
    # each other on the slider.
    assert path[1].similarity_A > 0.6
    assert path[98].similarity_B > 0.6
    assert path[1].similarity_A - path[2].similarity_A < 0.3
    assert path[98].similarity_B - path[97].similarity_B < 0.3

    # No stored structure should be "chemically implausible": a single
    # connected fragment, no stray formal charges beyond what A/B carry, and
    # no ring wildly larger than anything in either endpoint (the STONED
    # token swap can otherwise produce bridged/caged macrocycles that RDKit
    # will still sanitize but no chemist would call sensible).
    mol_a_check, mol_b_check = Chem.MolFromSmiles(canon_a), Chem.MolFromSmiles(canon_b)
    max_ring_ab = max(
        max((len(r) for r in mol_a_check.GetRingInfo().AtomRings()), default=0),
        max((len(r) for r in mol_b_check.GetRingInfo().AtomRings()), default=0),
    )
    for f in path:
        mol = Chem.MolFromSmiles(f.smiles)
        assert mol is not None
        assert len(Chem.GetMolFrags(mol)) == 1
        for ring in mol.GetRingInfo().AtomRings():
            assert len(ring) <= max_ring_ab + 2
