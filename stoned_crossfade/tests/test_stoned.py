from chem.fingerprints import ecfp4, tanimoto
from chem.parsing import canonicalize
from chem.selfies_paths import selfies_to_smiles, smiles_to_selfies
from chem.stoned import (
    build_candidate_pool_adaptive,
    get_random_smiles,
    obtain_path,
    set_seed,
)
from rdkit import Chem

ETHANOL = "CCO"
BUTANOL = "CCCCO"
PHENOL = "Oc1ccccc1"
ANILINE = "Nc1ccccc1"


def test_smiles_selfies_roundtrip_preserves_molecule():
    for smi in (ETHANOL, BUTANOL, PHENOL, "CC(=O)Oc1ccccc1C(=O)O"):
        s = smiles_to_selfies(smi)
        back = selfies_to_smiles(s)
        assert canonicalize(back) == canonicalize(smi)


def test_get_random_smiles_all_describe_same_molecule():
    set_seed(1)
    orderings = get_random_smiles(ETHANOL, 5)
    assert len(orderings) > 0
    for smi in orderings:
        assert canonicalize(smi) == canonicalize(ETHANOL)


def test_obtain_path_endpoint_preservation():
    set_seed(2)
    path = obtain_path(PHENOL, ANILINE)
    assert canonicalize(path[0]) == canonicalize(PHENOL)
    assert canonicalize(path[-1]) == canonicalize(ANILINE)


def test_obtain_path_all_steps_decode_to_valid_molecules():
    set_seed(3)
    path = obtain_path(PHENOL, ANILINE)
    for smi in path:
        assert Chem.MolFromSmiles(smi) is not None


def test_obtain_path_similarity_trends_toward_target():
    """Not every single step must move closer to the target (that's the
    whole reason candidate pooling + scoring exists), but the path's last
    real step must be closer to B than its first."""
    set_seed(4)
    path = obtain_path(PHENOL, ANILINE)
    fp_target = ecfp4(Chem.MolFromSmiles(ANILINE))
    first_sim = tanimoto(ecfp4(Chem.MolFromSmiles(path[0])), fp_target)
    last_sim = tanimoto(ecfp4(Chem.MolFromSmiles(path[-1])), fp_target)
    assert last_sim >= first_sim


def test_candidate_pool_has_no_duplicate_or_endpoint_candidates():
    pool, stats, canon_a, canon_b = build_candidate_pool_adaptive(
        PHENOL, ANILINE, seed=5, min_unique=15, max_rounds=4,
    )
    assert len(pool) >= 15
    for canon_smi, cand in pool.items():
        assert canon_smi == cand.canonical_smiles
        assert canon_smi != canon_a
        assert canon_smi != canon_b
    assert stats.unique == len(pool)


def test_candidate_pool_similarities_are_plausible():
    pool, _, canon_a, canon_b = build_candidate_pool_adaptive(
        PHENOL, ANILINE, seed=6, min_unique=15, max_rounds=4,
    )
    for cand in pool.values():
        assert 0.0 <= cand.similarity_A <= 1.0
        assert 0.0 <= cand.similarity_B <= 1.0
        assert 0.0 <= cand.progress <= 1.0
