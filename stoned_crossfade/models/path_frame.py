"""Data model for one finalized, cached frame of the 100-structure slider path."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class PathFrame:
    path_index: int        # 0..99 position in the stored path
    slider_position: int   # 0..100 canonical slider label for this frame
    smiles: str
    selfies: str
    similarity_A: float
    similarity_B: float
    joint_similarity: float
    progress: float
