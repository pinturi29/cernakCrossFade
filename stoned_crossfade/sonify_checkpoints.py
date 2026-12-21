"""Render checkpoint molecules using the original SAMPLES notebook mapping.

Run from the repository root with samples_venv/bin/python
stoned_crossfade/sonify_checkpoints.py. No Magenta model is needed: this
sonifies existing molecules rather than generating them with MusicVAE.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

import mido
import numpy as np
import selfies
from rdkit import Chem
from rdkit.Chem import Descriptors  # registers descriptors used by samples_2

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "cernaklabDJ"
sys.path.insert(0, str(BACKEND))
from samples_2 import getHashes, hash_selfie, hash_to_key

KEYS = ["G", "C", "D", "A", "Db", "F", "Ab", "E", "Bb", "F#", "B", "Eb"]
KEY_TO_MIDI = {"C": 48, "Db": 49, "D": 50, "Eb": 51, "E": 52,
               "F": 53, "F#": 54, "G": 55, "Ab": 56, "A": 57,
               "Bb": 58, "B": 59}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoints", type=Path,
                        default=ROOT / "outputs/gefitinib-palbociclib/checkpoints.json")
    parser.add_argument("--bpm", type=int, default=120)
    args = parser.parse_args()
    if args.bpm <= 0:
        parser.error("BPM must be positive")
    checkpoints = json.loads(args.checkpoints.read_text())
    soundfont = BACKEND / "FatBoy-v0.790.sf2"
    if not soundfont.is_file():
        raise FileNotFoundError(soundfont)
    output = args.checkpoints.parent / "music"
    output.mkdir(parents=True, exist_ok=True)
    original_cwd = Path.cwd()
    try:
        os.chdir(BACKEND)
        hashes, shifts, scale, _, _ = getHashes()
    finally:
        os.chdir(original_cwd)
    manifest = []
    for checkpoint in checkpoints:
        smiles = Chem.MolToSmiles(Chem.MolFromSmiles(checkpoint["smiles"]))
        encoded = selfies.encoder(smiles)
        tokens = list(selfies.split_selfies(encoded))
        missing = set(tokens) - shifts.keys()
        if missing:
            raise ValueError(f"Tokens absent from original notebook vocabulary: {missing}")
        key = hash_to_key(hash_selfie(encoded), np.min(hashes), np.max(hashes), KEYS)
        midi = mido.MidiFile(ticks_per_beat=480)
        track = mido.MidiTrack()
        midi.tracks.append(track)
        track.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(args.bpm)))
        track.append(mido.MetaMessage("key_signature", key=key))
        track.append(mido.Message("program_change", program=0))
        for i, token in enumerate(tokens):
            shift = shifts[token]
            pitches = [KEY_TO_MIDI[key] + shift]
            if i % 4 == 0:
                index = scale.index(shift)
                pitches += [KEY_TO_MIDI[key] + scale[index + offset] for offset in (2, 4)]
            for pitch in pitches:
                track.append(mido.Message("note_on", note=pitch, velocity=80, time=0))
            for j, pitch in enumerate(pitches):
                track.append(mido.Message("note_off", note=pitch, velocity=0,
                                          time=240 if j == 0 else 0))
        track.append(mido.MetaMessage("end_of_track", time=480))
        label = f"t{round(checkpoint['t'] * 100):03d}"
        midi_path = output / f"{label}.mid"
        wav_path = output / f"{label}.wav"
        midi.save(midi_path)
        subprocess.run(["fluidsynth", "-ni", "-q", "-F", str(wav_path),
                        "-r", "44100", str(soundfont), str(midi_path)], check=True,
                       stdout=subprocess.DEVNULL)
        manifest.append({**checkpoint, "smiles": smiles, "key": key,
                         "bpm": args.bpm, "token_count": len(tokens),
                         "midi": midi_path.name, "wav": wav_path.name})
        print(f"Rendered {label}: {key} major, {len(tokens)} tokens", flush=True)
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"Audio and MIDI saved to {output}")


if __name__ == "__main__":
    main()
