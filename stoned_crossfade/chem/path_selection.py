"""Selects the final 100-frame slider path from a STONED candidate pool.

Strategy (per the "special handling around 50" approach): pick the best
two-endpoint median (STONED joint similarity), then beam-search two smooth
sub-paths -- A -> median and median -> B -- that respect the requested
slider progress at each slot, penalize backward similarity jumps, and stay
visually continuous frame-to-frame (Tanimoto similarity to the previous
frame). The two sub-paths are concatenated around the fixed median to give
98 intermediates + the exact A/B endpoints = 100 stored structures.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from rdkit import Chem

from chem.fingerprints import ecfp4, tanimoto
from chem.scoring import joint_similarity, raw_progress
from models.candidate import Candidate
from models.path_frame import PathFrame

PATH_LENGTH = 100          # total stored structures: A + 98 intermediates + B
NUM_INTERMEDIATES = 98
MEDIAN_INDEX = 50          # slider 50 <-> path index 50, pinned exactly

# Loss weights for beam-search frame selection.
W_POSITION = 1.0
W_CONTINUITY = 1.4
W_MONOTONIC = 0.6
W_MAGNITUDE = 1.2
BEAM_WIDTH = 8
EXPANSION_CANDIDATES = 30


def slider_to_index(slider: float) -> int:
    """Map a continuous 0-100 slider value onto one of the 100 stored path
    indices (0-99). 0, 50, and 100 are pinned exactly so no rounding can ever
    move them off the true endpoints/median.
    """
    slider = max(0.0, min(100.0, slider))
    if slider == 0:
        return 0
    if slider == 100:
        return PATH_LENGTH - 1
    if slider == 50:
        return MEDIAN_INDEX
    return int(round(slider / 100.0 * (PATH_LENGTH - 1)))


def index_to_slider(index: int) -> int:
    """Canonical slider label for a stored frame (inverse of
    slider_to_index; used for display and CSV export)."""
    return int(round(index * 100.0 / (PATH_LENGTH - 1)))


def select_median(pool: Dict[str, Candidate]) -> Candidate:
    """The candidate maximizing STONED's two-endpoint joint similarity --
    simultaneously close to A and B, not just close to whichever endpoint
    happens to dominate.
    """
    return max(pool.values(), key=lambda c: c.joint_similarity)


def _closest_to_a(pool: Dict[str, Candidate]) -> Candidate:
    return max(pool.values(), key=lambda c: c.similarity_A)


def _closest_to_b(pool: Dict[str, Candidate]) -> Candidate:
    return max(pool.values(), key=lambda c: c.similarity_B)


def _interior_targets(start: float, end: float, n: int) -> List[float]:
    """`n` evenly spaced progress targets strictly between `start` and
    `end` (exclusive of both). Grounding a segment's targets in the real
    progress values of its two anchors -- rather than an idealized 0..1
    scale -- matters because the *actual* closest-available-to-A candidate
    may sit at, say, progress 0.17, not near 0 (two very different real
    molecules simply may not have anything more similar than that). Asking
    beam search to hit an unreachable target just past that anchor produces
    a jarring, discontinuous jump instead of a smooth approach.
    """
    if n <= 0:
        return []
    step = (end - start) / (n + 1)
    return [start + step * (i + 1) for i in range(n)]


def _frame_loss(cand: Candidate, target_progress: float, fp_prev, prev_progress: Optional[float]) -> float:
    position_loss = abs(cand.progress - target_progress)
    continuity_loss = 1.0 - (tanimoto(cand.fingerprint, fp_prev) if fp_prev is not None else 1.0)
    monotonic_penalty = 0.0
    if prev_progress is not None and cand.progress < prev_progress:
        monotonic_penalty = prev_progress - cand.progress
    # `progress` is a ratio (simB / (simA + simB)); a candidate barely
    # similar to *either* endpoint can still match a mid-path target ratio
    # while being structurally unrelated to the whole A<->B path. Penalizing
    # low similarity to both endpoints keeps selection grounded in molecules
    # actually related to A or B, not just ratio-matched orphans.
    magnitude_loss = 1.0 - max(cand.similarity_A, cand.similarity_B)
    return (
        W_POSITION * position_loss
        + W_CONTINUITY * continuity_loss
        + W_MONOTONIC * monotonic_penalty
        + W_MAGNITUDE * magnitude_loss
    )


def _beam_search_segment(
    candidates: Sequence[Candidate],
    n_slots: int,
    target_progresses: Sequence[float],
    start_fp,
    start_progress: float,
    end_fp,
    end_progress: float,
) -> List[Candidate]:
    """Sequentially pick `n_slots` unique candidates that best match each
    target progress while staying visually continuous with the previous
    frame, via beam search rather than independent per-slot greedy choices --
    a frame that fits its own target well but breaks continuity can lose to
    a slightly-worse-fit frame that keeps the whole segment smooth.
    """
    if len(candidates) < n_slots:
        raise ValueError(
            f"Only {len(candidates)} candidates available for a {n_slots}-slot segment."
        )

    # (used_smiles frozenset, chosen list, cumulative cost, last_fp, last_progress)
    beams = [(frozenset(), [], 0.0, start_fp, start_progress)]

    for step in range(n_slots):
        t = target_progresses[step]
        is_last = step == n_slots - 1
        ranked = sorted(candidates, key=lambda c: abs(c.progress - t))

        next_beams = []
        for used, chosen, cost, last_fp, last_progress in beams:
            taken = 0
            for cand in ranked:
                if cand.canonical_smiles in used:
                    continue
                step_loss = _frame_loss(cand, t, last_fp, last_progress)
                if is_last:
                    # Pull the segment's final frame toward the fixed anchor
                    # it must hand off to (the median, or B).
                    step_loss += W_CONTINUITY * (1.0 - tanimoto(cand.fingerprint, end_fp))
                next_beams.append((
                    used | {cand.canonical_smiles},
                    chosen + [cand],
                    cost + step_loss,
                    cand.fingerprint,
                    cand.progress,
                ))
                taken += 1
                if taken >= EXPANSION_CANDIDATES:
                    break

        next_beams.sort(key=lambda b: b[2])
        beams = next_beams[:BEAM_WIDTH]
        if not beams:
            raise RuntimeError("Beam search ran out of unique candidates; candidate pool too small.")

    best = min(beams, key=lambda b: b[2])
    return best[1]


def _endpoint_frame(index: int, smiles: str, selfies_str: str, sim_a: float, sim_b: float) -> PathFrame:
    return PathFrame(
        path_index=index,
        slider_position=index_to_slider(index),
        smiles=smiles,
        selfies=selfies_str,
        similarity_A=sim_a,
        similarity_B=sim_b,
        joint_similarity=joint_similarity(sim_a, sim_b),
        progress=raw_progress(sim_a, sim_b),
    )


def _candidate_frame(index: int, cand: Candidate) -> PathFrame:
    return PathFrame(
        path_index=index,
        slider_position=index_to_slider(index),
        smiles=cand.canonical_smiles,
        selfies=cand.selfies,
        similarity_A=cand.similarity_A,
        similarity_B=cand.similarity_B,
        joint_similarity=cand.joint_similarity,
        progress=cand.progress,
    )


def assemble_path(
    pool: Dict[str, Candidate],
    canon_a: str,
    canon_b: str,
    selfies_a: str,
    selfies_b: str,
) -> List[PathFrame]:
    """Build the final, ordered 100-frame path: exact A, 98 unique
    intermediates (converging on the median from both sides), exact B.
    """
    if len(pool) < NUM_INTERMEDIATES:
        raise ValueError(
            f"Only {len(pool)} unique intermediate candidates available, need "
            f"{NUM_INTERMEDIATES}. Widen generation (more random SMILES samples / "
            "mutation tries) before assembling the path."
        )

    mol_a = Chem.MolFromSmiles(canon_a)
    mol_b = Chem.MolFromSmiles(canon_b)
    fp_a = ecfp4(mol_a)
    fp_b = ecfp4(mol_b)

    median = select_median(pool)
    remaining = dict(pool)
    remaining.pop(median.canonical_smiles, None)

    # Index 1 and index 98 are pinned to the single closest-available
    # candidate to A and to B respectively, not chosen by beam search --
    # that's what guarantees slider~1 reads as "strongly A-like" and
    # slider~99 as "strongly B-like" rather than trading closeness away for
    # smoothness against the rest of the path.
    left_anchor = _closest_to_a(remaining)
    remaining.pop(left_anchor.canonical_smiles, None)
    right_anchor = _closest_to_b(remaining)
    remaining.pop(right_anchor.canonical_smiles, None)

    n_left = MEDIAN_INDEX - 2                       # indices 2..49
    n_right = (PATH_LENGTH - 2) - (MEDIAN_INDEX + 1)  # indices 51..97
    left_targets = _interior_targets(left_anchor.progress, median.progress, n_left)
    right_targets = _interior_targets(median.progress, right_anchor.progress, n_right)

    left_frames = _beam_search_segment(
        list(remaining.values()), len(left_targets), left_targets,
        start_fp=left_anchor.fingerprint, start_progress=left_anchor.progress,
        end_fp=median.fingerprint, end_progress=median.progress,
    )
    for f in left_frames:
        remaining.pop(f.canonical_smiles, None)

    right_frames = _beam_search_segment(
        list(remaining.values()), len(right_targets), right_targets,
        start_fp=median.fingerprint, start_progress=median.progress,
        end_fp=right_anchor.fingerprint, end_progress=right_anchor.progress,
    )

    frames: List[PathFrame] = [_endpoint_frame(0, canon_a, selfies_a, sim_a=1.0, sim_b=tanimoto(fp_a, fp_b))]
    ordered = [left_anchor] + left_frames + [median] + right_frames + [right_anchor]  # 98 items -> indices 1..98
    for offset, cand in enumerate(ordered, start=1):
        frames.append(_candidate_frame(offset, cand))
    frames.append(_endpoint_frame(PATH_LENGTH - 1, canon_b, selfies_b, sim_a=tanimoto(fp_a, fp_b), sim_b=1.0))
    return frames
