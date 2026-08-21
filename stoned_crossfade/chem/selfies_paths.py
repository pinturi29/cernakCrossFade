"""SMILES <-> SELFIES conversion and tokenization helpers."""
from __future__ import annotations

from typing import List

import selfies as sf


def smiles_to_selfies(smiles: str) -> str:
    return sf.encoder(smiles)


def selfies_to_smiles(selfies_str: str) -> str:
    return sf.decoder(selfies_str)


def selfies_tokens(selfies_str: str) -> List[str]:
    return list(sf.split_selfies(selfies_str))
