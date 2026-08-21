"""Data model for a single STONED-generated molecular candidate."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Candidate:
    canonical_smiles: str
    selfies: str
    similarity_A: float
    similarity_B: float
    joint_similarity: float
    progress: float
    fingerprint: Any = field(repr=False, compare=False)
    source_path: int = -1
    mutation_step: int = -1
