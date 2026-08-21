"""ECFP4 (Morgan, radius=2) fingerprints and Tanimoto similarity.

Uses the current rdFingerprintGenerator API rather than the legacy
AllChem.GetMorganFingerprint(mol, 2) call the original STONED code used --
same fingerprint (sparse count vector, radius 2 = ECFP4), current API.
"""
from __future__ import annotations

from typing import Any

from rdkit import Chem, DataStructs
from rdkit.Chem import rdFingerprintGenerator

MORGAN_RADIUS = 2

_GENERATOR = rdFingerprintGenerator.GetMorganGenerator(radius=MORGAN_RADIUS)


def ecfp4(mol: Chem.Mol) -> Any:
    """Sparse count-based ECFP4 fingerprint (radius=2) for an RDKit Mol."""
    return _GENERATOR.GetSparseCountFingerprint(mol)


def ecfp4_from_smiles(smiles: str) -> Any:
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError(f"Cannot fingerprint invalid SMILES: {smiles!r}")
    return ecfp4(mol)


def tanimoto(fp_a: Any, fp_b: Any) -> float:
    return DataStructs.TanimotoSimilarity(fp_a, fp_b)


def tanimoto_smiles(smiles_a: str, smiles_b: str) -> float:
    return tanimoto(ecfp4_from_smiles(smiles_a), ecfp4_from_smiles(smiles_b))
