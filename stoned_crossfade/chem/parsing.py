"""SMILES parsing, validation, and canonicalization via RDKit."""
from __future__ import annotations

from rdkit import Chem, RDLogger

RDLogger.DisableLog("rdApp.*")


class InvalidSmilesError(ValueError):
    pass


def parse_smiles(smiles: str) -> Chem.Mol:
    """Parse and sanitize a SMILES string. Raises InvalidSmilesError if invalid."""
    smiles = (smiles or "").strip()
    if not smiles:
        raise InvalidSmilesError("Empty SMILES string")
    mol = Chem.MolFromSmiles(smiles, sanitize=True)
    if mol is None:
        raise InvalidSmilesError(f"RDKit could not parse/sanitize SMILES: {smiles!r}")
    return mol


def is_valid_smiles(smiles: str) -> bool:
    try:
        parse_smiles(smiles)
        return True
    except InvalidSmilesError:
        return False


def canonicalize(smiles: str) -> str:
    """Return RDKit's canonical SMILES for a valid input SMILES."""
    mol = parse_smiles(smiles)
    return Chem.MolToSmiles(mol, canonical=True)
