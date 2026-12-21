from pathlib import Path
import sys

import mido
import pytest
from rdkit import Chem

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from layered_music import reference, make_encoding, decode_core, write_midi


@pytest.fixture
def ref(tmp_path):
    sdf = tmp_path / "reference.sdf"
    with Chem.SDWriter(str(sdf)) as writer:
        for smi in ["C", "CCO", "CC(=O)O", "c1ccccc1", "CCCCCCCCCC", "NCCO"]:
            writer.write(Chem.MolFromSmiles(smi))
    return reference(sdf, tmp_path / "calibration.json")


def test_core_survives_midi_export(ref, tmp_path):
    encoding = make_encoding("CC(=O)O", ref)
    core = {**encoding, "lanes": {"melody": encoding["core_melody"]}}
    path = tmp_path / "core.mid"
    write_midi(core, path)
    notes = [{"pitch": m.note} for m in mido.MidiFile(path)
             if m.type == "note_on" and m.velocity > 0]
    assert decode_core(notes, encoding["key"], ref) == encoding["canonical_smiles"]


def test_arrangement_is_deterministic_and_has_protected_drum_anchors(ref):
    encoding = make_encoding("CC(=O)O", ref)
    assert encoding == make_encoding("CC(=O)O", ref)
    drums = {(n["step"], n["pitch"]) for n in encoding["lanes"]["drums"]}
    for bar in range(encoding["bars"]):
        assert (bar*16, 36) in drums
        assert (bar*16+4, 38) in drums
        assert (bar*16+12, 38) in drums
    assert all(0 <= v <= 1 for v in encoding["descriptors_norm"].values())
    assert all(0 <= v <= 1 for v in encoding["channels"].values())


def test_layers_are_separate_and_fit_the_common_grid(ref, tmp_path):
    encoding = make_encoding("CC(=O)O", ref)
    path = tmp_path / "arrangement.mid"
    write_midi(encoding, path)
    midi = mido.MidiFile(path)
    note_channels = {m.channel for track in midi.tracks for m in track if m.type == "note_on"}
    assert note_channels == {0, 1, 2, 3, 9}
    for lane, notes in encoding["lanes"].items():
        assert notes, lane
        assert all(0 <= n["pitch"] <= 127 and 0 < n["velocity"] <= 127
                   and n["step"] + n["duration"] <= encoding["bars"]*16 for n in notes)
    assert all(sum(m.time for m in track) == encoding["bars"]*16*120 for track in midi.tracks[1:])


def test_short_arrangement_does_not_truncate_the_molecule(ref):
    with pytest.raises(ValueError, match="too short"):
        make_encoding("CCCCCCCCCC", ref, bars=1)


def test_warm_house_preserves_core_and_controls_performance_register(ref):
    import copy
    import numpy as np
    from warm_house import arrange
    encoding = make_encoding("CC(=O)O", ref)
    original = copy.deepcopy(encoding)
    audio, events = arrange(encoding)
    assert encoding == original
    assert np.isfinite(audio).all() and np.any(audio)
    assert events and all(60 <= event["pitch"] < 80 for event in events)
    for event in events:
        i = event["source_token_index"]
        if i % 4:
            assert event["pitch"] % 12 == encoding["core_melody"][i]["pitch"] % 12
