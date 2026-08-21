"""Similarity-based scoring: STONED's two-endpoint joint similarity and the
raw progress coordinate used to place a candidate along the A<->B slider.
"""
from __future__ import annotations

# Coefficients of the cubic the official STONED implementation fits to
# reshape "average similarity minus imbalance" for the two-endpoint case
# (see path_logP_QED.py in github.com/aspuru-guzik-group/stoned-selfies,
# `better_score = (1/9)x^3 - (7/9)x^2 + (19/12)x`). This is the n=2
# specialization of the paper's Equation 1 joint-similarity score.
_C3, _C2, _C1 = 1.0 / 9.0, -7.0 / 9.0, 19.0 / 12.0


def joint_similarity(sim_a: float, sim_b: float) -> float:
    """Two-endpoint 'Joint Similarity'. Rewards candidates simultaneously
    close to BOTH endpoints and penalizes imbalance between them -- this is
    what makes the slider-50 median a genuine balance point rather than
    whichever candidate happens to be most similar to one side.
    """
    avg = (sim_a + sim_b) / 2.0
    imbalance = abs(sim_a - sim_b)
    raw = avg - imbalance
    return _C3 * raw**3 + _C2 * raw**2 + _C1 * raw


def raw_progress(sim_a: float, sim_b: float) -> float:
    """0 = strongly A-like, 1 = strongly B-like, via simB / (simA + simB).
    Falls back to 0.5 when both similarities underflow to ~0.
    """
    denom = sim_a + sim_b
    if denom <= 1e-9:
        return 0.5
    return sim_b / denom
