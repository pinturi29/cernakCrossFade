"""Descriptor-driven SAMPLES arrangements; independent of any desktop UI.

The protected core uses the original notebook's token shifts and key hash.
Performance layers are new sonification rules from the SAMPLES-Live brief.
"""
from __future__ import annotations

from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import subprocess

import mido
import numpy as np
import selfies
from rdkit import Chem, rdBase
from rdkit.Chem import Crippen, Descriptors, QED, rdMolDescriptors as D
from rdkit.Chem.MolStandardize import rdMolStandardize

KEYS = ["G", "C", "D", "A", "Db", "F", "Ab", "E", "Bb", "F#", "B", "Eb"]
ROOTS = dict(zip(["C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"], range(48, 60)))
SCALE = [12 * octave + degree for octave in range(5) for degree in [0, 2, 4, 5, 7, 9, 11]]
MODES = {"Aeolian": [0, 2, 3, 5, 7, 8, 10], "Dorian": [0, 2, 3, 5, 7, 9, 10],
         "Mixolydian": [0, 2, 4, 5, 7, 9, 10]}


def standardize(smiles):
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError(f"Invalid SMILES: {smiles}")
    mol = rdMolStandardize.Cleanup(mol)
    mol = rdMolStandardize.FragmentParent(mol)
    mol = rdMolStandardize.Uncharger().uncharge(mol)
    return Chem.MolToSmiles(mol)


def descriptors(mol):
    heavy = mol.GetNumHeavyAtoms()
    return {
        "MW": Descriptors.MolWt(mol), "logP": Crippen.MolLogP(mol),
        "TPSA": D.CalcTPSA(mol), "HBA": D.CalcNumHBA(mol),
        "HBD": D.CalcNumHBD(mol), "Fsp3": D.CalcFractionCSP3(mol),
        "RotB": D.CalcNumRotatableBonds(mol), "RingCount": D.CalcNumRings(mol),
        "AromaticRingCount": D.CalcNumAromaticRings(mol), "HeavyAtomCount": heavy,
        "HeteroatomCount": sum(a.GetAtomicNum() not in (1, 6) for a in mol.GetAtoms()),
        "HeteroatomFraction": sum(a.GetAtomicNum() not in (1, 6) for a in mol.GetAtoms()) / max(heavy, 1),
        "FormalCharge": Chem.GetFormalCharge(mol),
        "AbsFormalCharge": abs(Chem.GetFormalCharge(mol)),
        "StereoCenters": len(Chem.FindMolChiralCenters(mol, includeUnassigned=True)),
        "QED": QED.qed(mol),
    }


def property_hash(mol):
    # Same six-property sum and order as samples_2.getAll/hash_selfie.
    return sum([Descriptors.MolWt(mol), D.CalcCrippenDescriptors(mol)[0],
                D.CalcNumHBD(mol), D.CalcNumHBA(mol), D.CalcTPSA(mol),
                D.CalcNumRotatableBonds(mol)])


def reference(sdf, cache):
    digest = hashlib.sha256(sdf.read_bytes()).hexdigest()
    if cache.exists():
        saved = json.loads(cache.read_text())
        if saved.get("sha256") == digest and saved.get("rdkit") == rdBase.rdkitVersion:
            return saved
    counts, encoded, rows = Counter(), [], []
    for mol in Chem.SDMolSupplier(str(sdf)):
        if mol is None:
            continue
        try:
            text = selfies.encoder(Chem.MolToSmiles(mol))
            if not text:
                continue
            tokens = list(selfies.split_selfies(text))
            values = descriptors(mol)
            # Original key calibration hashes the decoded SELFIES graph.
            h = property_hash(Chem.MolFromSmiles(selfies.decoder(text)))
        except Exception:
            continue
        counts.update(tokens)
        encoded.append((tokens, h))
        rows.append(values)
    if not rows:
        raise ValueError("Reference dataset has no encodable molecules")
    shifts = {token: SCALE[i] for i, (token, _) in enumerate(counts.most_common(32))}
    hashes = [h for tokens, h in encoded if all(token in shifts for token in tokens)]
    quantiles = {name: dict(zip(["p01", "p05", "p50", "p95", "p99"],
                    map(float, np.percentile([r[name] for r in rows], [1, 5, 50, 95, 99]))))
                 for name in rows[0]}
    result = {"sha256": digest, "rdkit": rdBase.rdkitVersion,
              "count": len(rows), "shifts": shifts, "hash_min": min(hashes),
              "hash_max": max(hashes), "percentiles": quantiles}
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(result, indent=2))
    return result


def normalize(raw, ref):
    result = {}
    for name, value in raw.items():
        p = ref["percentiles"][name]
        span = p["p95"] - p["p05"]
        result[name] = float(np.clip((value - p["p05"]) / span, 0, 1)) if span else float(value > p["p05"])
    return result


def stable_random(seed, *parts):
    return int.from_bytes(hashlib.sha256((seed + ":" + ":".join(map(str, parts))).encode()).digest()[:8], "big") / 2**64


def make_encoding(smiles, ref, bpm=124, bars=16):
    canonical = standardize(smiles)
    mol = Chem.MolFromSmiles(canonical)
    text = selfies.encoder(canonical)
    tokens = list(selfies.split_selfies(text))
    missing = set(tokens) - ref["shifts"].keys()
    if missing:
        raise ValueError(f"Original SAMPLES vocabulary cannot encode {sorted(missing)}")
    index = int((property_hash(Chem.MolFromSmiles(selfies.decoder(text))) - ref["hash_min"]) /
                (ref["hash_max"] - ref["hash_min"]) * 11)
    if not 0 <= index < len(KEYS):
        raise ValueError("Molecule is outside the original key calibration range")
    key = KEYS[index]
    root = ROOTS[key]
    raw = descriptors(mol)
    n = normalize(raw, ref)
    channels = {
        "low": .35*n["MW"] + .35*n["logP"] + .15*n["HeavyAtomCount"] + .15*n["RingCount"],
        "mid": .35*n["TPSA"] + .25*n["HBA"] + .25*n["HBD"] + .15*n["RotB"],
        "high": .35*n["Fsp3"] + .25*n["HeteroatomFraction"] + .15*n["StereoCenters"] + .15*n["AbsFormalCharge"] + .10*n["TPSA"],
    }
    mode = "Aeolian" if n["Fsp3"] < .33 else "Dorian" if n["Fsp3"] < .66 else "Mixolydian"
    # Modes color the accompaniment only; never retune the decodable core.
    mode_scale = MODES[mode]
    swing = .55*n["Fsp3"] + .45*n["RotB"]
    hat_density = .45*n["TPSA"] + .35*n["HeteroatomFraction"] + .20*n["HBA"]
    weight = .6*n["logP"] + .4*n["MW"]
    family = ("minimal" if n["MW"] < .25 else "techno" if n["AromaticRingCount"] > .65
              else "house" if weight > .55 else "breakbeat" if swing > .55
              else "electro" if hat_density > .55 else "downtempo")
    core = [{"step": 2*i, "pitch": root + ref["shifts"][token], "duration": 2, "velocity": 84}
            for i, token in enumerate(tokens)]
    if len(tokens)*2 > bars*16:
        raise ValueError("Arrangement too short to preserve the full molecular motif")
    lanes = {name: [] for name in ("melody", "bass", "chords", "arpeggio", "drums")}
    phrase_steps = math.ceil(len(tokens)*2 / 16)*16
    for start in range(0, bars*16, phrase_steps):
        # Repeat only complete motifs, leaving space for the accompaniment.
        if start + len(tokens)*2 <= bars*16:
            lanes["melody"].extend({**note, "step": note["step"] + start} for note in core)
    seed = hashlib.sha256(canonical.encode()).hexdigest()
    pitches = {"kick": 36, "snare": 38, "closedHat": 42, "openHat": 46, "perc": 75}
    probability = {lane: [0.] * 16 for lane in pitches}
    kick_steps = {"minimal": [0, 8], "techno": [0, 4, 8, 12], "house": [0, 4, 8, 12],
                  "breakbeat": [0, 6, 10], "electro": [0, 7, 10], "downtempo": [0, 10]}[family]
    for step in kick_steps:
        probability["kick"][step] = 1.
    for step in [4, 12]:
        probability["snare"][step] = 1.
    for step in range(16):
        probability["closedHat"][step] = .75 if step % 2 == 0 else .10 + .55*hat_density
        probability["openHat"][step] = .2 + .5*n["HBA"] if step in (6, 14) else 0.
        probability["perc"][step] = .12 + .38*n["HBD"] if step in (3, 7, 11, 15) else 0.
    for bar in range(bars):
        # Four-bar harmonic motion; original motif's key remains unchanged.
        degree = [0, 5, 3, 4][(bar // 2) % 4]
        chord = [root + mode_scale[(degree+d) % 7] + (12 if degree+d >= 7 else 0) for d in (0, 2, 4)]
        for pitch in chord:
            lanes["chords"].append(dict(step=bar*16, pitch=pitch, duration=15.5, velocity=42+int(20*channels["mid"])))
        for step in ([0, 6, 8, 14] if weight > .4 else [0, 8]):
            lanes["bass"].append(dict(step=bar*16+step, pitch=root-24+mode_scale[degree], duration=1.5,
                                       velocity=70+int(25*channels["low"])))
        for step in range(2, 16, 2):
            offset = .28*swing if step % 4 == 2 else 0
            lanes["arpeggio"].append(dict(step=bar*16+step+offset, pitch=chord[(step//2+bar) % 3]+12,
                                           duration=.8, velocity=40+int(20*channels["high"])))
        for lane, probabilities in probability.items():
            for step, p in enumerate(probabilities):
                fill = bar % 4 == 3 and step >= 13 and lane == "snare"
                if fill:
                    p = max(p, .3 + .4*n["RotB"])
                if stable_random(seed, lane, step, bar) < p:
                    offset = .28*swing if step % 2 and lane not in ("kick", "snare") else 0
                    lanes["drums"].append(dict(step=bar*16+step+offset, pitch=pitches[lane], duration=.4,
                                               velocity=(95 if lane == "kick" else 76 if lane == "snare" else 44)+int(10*stable_random(seed,lane,step,bar,"velocity"))))
    return {"user_smiles": smiles, "canonical_smiles": canonical, "selfies": text,
            "descriptors_raw": raw, "descriptors_norm": n, "channels": channels,
            "key": key, "performance_mode": mode, "core_mode": "major",
            "bpm": bpm, "bars": bars, "beat_family": family,
            "beat_probability": probability, "params": {"swing": swing, "kick_weight": weight, "hat_density": hat_density},
            "core_melody": core, "lanes": lanes,
            "reference_sha256": ref["sha256"], "source": "STONED intermediates; SAMPLES core; new descriptor accompaniment"}


def decode_core(notes, key, ref):
    inverse = {shift: token for token, shift in ref["shifts"].items()}
    encoded = "".join(inverse[note["pitch"] - ROOTS[key]] for note in notes)
    return Chem.MolToSmiles(Chem.MolFromSmiles(selfies.decoder(encoded)))


INSTRUMENTS = {"melody": (0, 10), "bass": (1, 38), "chords": (2, 89),
               "arpeggio": (3, 81), "drums": (9, 0)}


def write_midi(encoding, path, selected=None):
    midi = mido.MidiFile(ticks_per_beat=480)
    tempo = mido.MidiTrack()
    tempo.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(encoding["bpm"])))
    tempo.append(mido.MetaMessage("time_signature", numerator=4, denominator=4))
    tempo.append(mido.MetaMessage("key_signature", key=encoding["key"]))
    midi.tracks.append(tempo)
    end = encoding["bars"]*16*120
    for lane, notes in encoding["lanes"].items():
        if selected is not None and lane not in selected:
            continue
        channel, program = INSTRUMENTS[lane]
        track = mido.MidiTrack()
        midi.tracks.append(track)
        track.append(mido.MetaMessage("track_name", name=lane))
        track.append(mido.Message("program_change", channel=channel, program=program))
        track.append(mido.Message("control_change", channel=channel, control=7, value={"melody":100,"bass":100,"chords":65,"arpeggio":65,"drums":100}[lane]))
        events = []
        for note in notes:
            on = round(note["step"]*120)
            off = round((note["step"]+note["duration"])*120)
            events += [(on, 1, note), (off, 0, note)]
        last = 0
        for tick, kind, note in sorted(events, key=lambda e: (e[0], e[1])):
            track.append(mido.Message("note_on" if kind else "note_off", channel=channel,
                                      note=note["pitch"], velocity=note["velocity"] if kind else 0,
                                      time=tick-last))
            last = tick
        track.append(mido.MetaMessage("end_of_track", time=max(0,end-last)))
    midi.save(path)


def render_midi(midi, wav, soundfont):
    subprocess.run(["fluidsynth", "-ni", "-q", "-R", ".25", "-C", ".15",
                    "-F", str(wav), "-r", "44100", str(soundfont), str(midi)],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
