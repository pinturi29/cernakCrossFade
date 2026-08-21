from chem.parsing import InvalidSmilesError, canonicalize, is_valid_smiles, parse_smiles

VALID = "c1ccccc1"          # benzene
INVALID = "not a smiles ("


def test_valid_smiles_parses():
    mol = parse_smiles(VALID)
    assert mol is not None
    assert mol.GetNumAtoms() == 6


def test_invalid_smiles_rejected():
    assert not is_valid_smiles(INVALID)
    try:
        parse_smiles(INVALID)
        assert False, "expected InvalidSmilesError"
    except InvalidSmilesError:
        pass


def test_empty_smiles_rejected():
    assert not is_valid_smiles("")
    assert not is_valid_smiles("   ")


def test_canonicalize_is_idempotent():
    c1 = canonicalize(VALID)
    c2 = canonicalize(c1)
    assert c1 == c2


def test_canonicalize_agrees_across_equivalent_input():
    assert canonicalize("CCO") == canonicalize("OCC")
