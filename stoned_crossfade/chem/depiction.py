"""RDKit 2D depiction with sequential alignment.

Each frame's coordinates are generated to match the *previous* frame's
maximum common substructure, so consecutive slider frames don't spin/rotate
arbitrarily for no chemical reason -- approximating a visual "morph" even
though the underlying atoms and bonds are genuinely changing from frame to
frame. This never distorts the depicted chemistry; if no usable common
substructure is found, a frame simply falls back to a fresh, independent
layout.
"""
from __future__ import annotations

from typing import List, Optional

from rdkit import Chem, RDLogger
from rdkit.Chem import AllChem, rdCoordGen, rdFMCS
from rdkit.Chem.Draw import rdMolDraw2D

RDLogger.DisableLog("rdApp.*")

MIN_MCS_ATOMS = 3
MIN_MCS_FRACTION = 0.4  # of the smaller molecule's atom count


def _align_to(mol: Chem.Mol, reference: Optional[Chem.Mol]) -> None:
    if reference is None or reference.GetNumConformers() == 0:
        rdCoordGen.AddCoords(mol)
        return
    try:
        mcs = rdFMCS.FindMCS(
            [mol, reference],
            timeout=2,
            bondCompare=rdFMCS.BondCompare.CompareOrder,
            atomCompare=rdFMCS.AtomCompare.CompareElements,
        )
        smaller = min(mol.GetNumAtoms(), reference.GetNumAtoms())
        if mcs.numAtoms < MIN_MCS_ATOMS or mcs.numAtoms < MIN_MCS_FRACTION * smaller:
            # A small shared fragment isn't a meaningful anchor -- forcing
            # the rest of the molecule to hang off just a few shared atoms
            # produces a distorted, crossed-bond layout even though the
            # molecule itself is perfectly valid. A fresh layout reads much
            # more cleanly than a badly stretched "aligned" one.
            raise ValueError("MCS too small relative to molecule size to be a good alignment anchor")
        patt = Chem.MolFromSmarts(mcs.smartsString)
        if patt is None or not reference.GetSubstructMatch(patt):
            raise ValueError("Reference has no match for its own MCS pattern")
        AllChem.GenerateDepictionMatching2DStructure(mol, reference, refPatt=patt, acceptFailure=True)
        if mol.GetNumConformers() == 0:
            raise ValueError("Alignment produced no conformer")
    except Exception:
        rdCoordGen.AddCoords(mol)


def _draw_png(mol: Chem.Mol, size: int) -> bytes:
    drawer = rdMolDraw2D.MolDraw2DCairo(size, size)
    rdMolDraw2D.PrepareAndDrawMolecule(drawer, mol)
    drawer.FinishDrawing()
    return drawer.GetDrawingText()


def render_path_frames(smiles_list: List[str], size: int = 420) -> List[bytes]:
    """PNG bytes for each SMILES, in order, each aligned to the previous
    frame's depiction. Meant to run once per generated path and be cached --
    never recomputed on slider movement.
    """
    images: List[bytes] = []
    prev_mol: Optional[Chem.Mol] = None
    for smi in smiles_list:
        mol = Chem.MolFromSmiles(smi)
        _align_to(mol, prev_mol)
        images.append(_draw_png(mol, size))
        prev_mol = mol
    return images


def draw_single(smiles: str, size: int = 480) -> bytes:
    mol = Chem.MolFromSmiles(smiles)
    rdCoordGen.AddCoords(mol)
    return _draw_png(mol, size)


def grid_image(smiles_list: List[str], legends: List[str], mols_per_row: int = 10) -> bytes:
    from rdkit.Chem import Draw

    mols = []
    for smi in smiles_list:
        m = Chem.MolFromSmiles(smi)
        rdCoordGen.AddCoords(m)
        mols.append(m)
    img = Draw.MolsToGridImage(
        mols, molsPerRow=mols_per_row, subImgSize=(220, 220), legends=legends, returnPNG=True,
    )
    return bytes(img)
