from chem.fingerprints import tanimoto_smiles
from chem.scoring import joint_similarity, raw_progress

ETHANOL = "CCO"
PROPANOL = "CCCO"
BENZENE = "c1ccccc1"


def test_self_similarity_is_one():
    assert tanimoto_smiles(ETHANOL, ETHANOL) == 1.0


def test_dissimilar_molecules_score_lower_than_self():
    sim = tanimoto_smiles(ETHANOL, BENZENE)
    assert 0.0 <= sim < 1.0


def test_similar_molecules_score_higher_than_dissimilar():
    close = tanimoto_smiles(ETHANOL, PROPANOL)
    far = tanimoto_smiles(ETHANOL, BENZENE)
    assert close > far


def test_raw_progress_endpoints():
    assert raw_progress(1.0, 0.0) == 0.0
    assert raw_progress(0.0, 1.0) == 1.0
    assert raw_progress(0.5, 0.5) == 0.5


def test_raw_progress_zero_zero_fallback():
    assert raw_progress(0.0, 0.0) == 0.5


def test_joint_similarity_penalizes_imbalance_over_raw_average():
    """The spec's explicit example: a candidate close to only one endpoint
    (0.80 / 0.20) must NOT outscore a genuinely balanced candidate (0.52 /
    0.51), even though its average similarity is higher.
    """
    imbalanced = joint_similarity(0.80, 0.20)
    balanced = joint_similarity(0.52, 0.51)
    assert balanced > imbalanced


def test_joint_similarity_symmetric():
    assert joint_similarity(0.3, 0.7) == joint_similarity(0.7, 0.3)


def test_joint_similarity_favors_higher_balanced_pair():
    low_balanced = joint_similarity(0.2, 0.2)
    high_balanced = joint_similarity(0.6, 0.6)
    assert high_balanced > low_balanced
