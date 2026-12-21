"""Generate three layered intermediate tracks, stems, MIDI, and provenance."""
from pathlib import Path
import argparse
import json
import zipfile

import mido
import numpy as np
import soundfile as sf

from layered_music import reference, make_encoding, decode_core, write_midi, render_midi


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoints", type=Path, default=root / "outputs/gefitinib-palbociclib/checkpoints.json")
    parser.add_argument("--bpm", type=int, default=124)
    parser.add_argument("--bars", type=int, default=16)
    args = parser.parse_args()
    if not 40 <= args.bpm <= 240 or args.bars < 1:
        parser.error("Choose 40–240 BPM and a positive bar count")
    out = args.checkpoints.parent / "layered_music"
    out.mkdir(parents=True, exist_ok=True)
    backend = root / "cernaklabDJ"
    soundfont = backend / "FatBoy-v0.790.sf2"
    if not soundfont.exists():
        raise FileNotFoundError(soundfont)
    print("Calibrating against the bundled reference dataset…", flush=True)
    ref = reference(backend / "structures.sdf", out / "reference.json")
    manifest = []
    for checkpoint in json.loads(args.checkpoints.read_text()):
        if checkpoint["t"] not in (.25, .5, .75):
            continue
        label = f"t{round(checkpoint['t']*100):03d}"
        print(f"Arranging {label}…", flush=True)
        encoding = make_encoding(checkpoint["smiles"], ref, args.bpm, args.bars)
        assert decode_core(encoding["core_melody"], encoding["key"], ref) == encoding["canonical_smiles"]
        folder = out / label
        folder.mkdir(exist_ok=True)
        (folder / "encoding.json").write_text(json.dumps(encoding, indent=2))
        stems = []
        for lane in encoding["lanes"]:
            mid, wav = folder / f"{lane}.mid", folder / f"{lane}.wav"
            write_midi(encoding, mid, {lane})
            render_midi(mid, wav, soundfont)
            data, rate = sf.read(wav, always_2d=True)
            if not np.isfinite(data).all() or not np.any(data):
                raise ValueError(f"Invalid or silent stem: {wav}")
            stems.append((lane, data))
        # Mix the stems so the audible file is exactly reconstructible.
        length = max(len(data) for _, data in stems)
        mix = np.zeros((length, 2))
        gains = {"melody": .85, "bass": 1.05, "chords": .60, "arpeggio": .55, "drums": 1.0}
        for lane, data in stems:
            mix[:len(data)] += gains[lane]*data
        peak = float(np.max(np.abs(mix)))
        gain = .89 / peak
        sf.write(folder / "full_mix.wav", mix*gain, rate, subtype="PCM_24")
        write_midi(encoding, folder / "full_arrangement.mid")
        # Export one unmodified monophonic motif separately for decoding.
        core = {**encoding, "lanes": {"melody": encoding["core_melody"]}}
        write_midi(core, folder / "protected_core.mid")
        midi = mido.MidiFile(folder / "protected_core.mid")
        readback = [{"pitch": m.note} for m in midi if m.type == "note_on" and m.velocity]
        assert decode_core(readback, encoding["key"], ref) == encoding["canonical_smiles"]
        summary = {"t": checkpoint["t"], "smiles": encoding["canonical_smiles"],
                   "key": encoding["key"], "performance_mode": encoding["performance_mode"],
                   "beat_family": encoding["beat_family"], "bpm": args.bpm, "bars": args.bars,
                   "duration_seconds": len(mix)/rate, "mix": f"{label}/full_mix.wav",
                   "stems": list(encoding["lanes"]), "stem_gains": gains, "master_gain": gain,
                   "core_midi_roundtrip_verified": True}
        manifest.append(summary)
        print(f"Finished {label}: {summary['beat_family']}, {summary['performance_mode']}, {len(mix)/rate:.1f}s", flush=True)
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    with zipfile.ZipFile(out / "three_intermediates.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for folder in sorted(out.glob("t[0-9][0-9][0-9]")):
            for file in folder.iterdir():
                archive.write(file, file.relative_to(out))
        archive.write(out / "manifest.json", "manifest.json")
    print(out, flush=True)


if __name__ == "__main__":
    main()
