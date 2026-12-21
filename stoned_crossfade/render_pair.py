"""Two SMILES -> molecular path, five-panel picture, three warm-house WAVs."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import zipfile

import mido
import numpy as np
import soundfile as sf
from rdkit import Chem
from rdkit.Chem import Draw, rdCoordGen

from chem.stoned import build_candidate_pool_adaptive
from chem.path_selection import assemble_path, slider_to_index
from chem.selfies_paths import smiles_to_selfies
from layered_music import reference, make_encoding, decode_core, write_midi
from warm_house import arrange, master


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smiles-a", required=True)
    parser.add_argument("--smiles-b", required=True)
    parser.add_argument("--name-a", required=True)
    parser.add_argument("--name-b", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    root = Path(__file__).resolve().parents[1]
    print(f"Generating {args.name_a} → {args.name_b}…", flush=True)
    pool, stats, a, b = build_candidate_pool_adaptive(
        args.smiles_a, args.smiles_b, seed=args.seed,
        progress_cb=lambda round_idx, maximum, count, stats: print(f"Round {round_idx}: {count} candidates",flush=True))
    path = assemble_path(pool, a, b, smiles_to_selfies(a), smiles_to_selfies(b))
    positions = [0,25,50,75,100]
    checkpoints = [{"t":t/100, **asdict(path[slider_to_index(t)])} for t in positions]
    (out/"checkpoints.json").write_text(json.dumps(checkpoints,indent=2))
    (out/"path.json").write_text(json.dumps([asdict(frame) for frame in path],indent=2))
    mols = [Chem.MolFromSmiles(row["smiles"]) for row in checkpoints]
    for mol in mols:
        rdCoordGen.AddCoords(mol)
    legends = [f"{args.name_a} | t = 0", "Intermediate 1 | t = 0.25", "Intermediate 2 | t = 0.50",
               "Intermediate 3 | t = 0.75",f"{args.name_b} | t = 1"]
    picture = Draw.MolsToGridImage(mols,molsPerRow=3,subImgSize=(480,380),legends=legends,returnPNG=True)
    (out/"checkpoints.png").write_bytes(picture)
    music = out/"warm_house"
    music.mkdir(exist_ok=True)
    ref = reference(root/"cernaklabDJ/structures.sdf",root/"outputs/reference_samples.json")
    manifest = {"molecule_a":args.name_a,"molecule_b":args.name_b,"seed":args.seed,
                "generator":"STONED-SELFIES; similarity-selected computational intermediates",
                "reference_sha256":ref["sha256"],"tracks":[]}
    for checkpoint in checkpoints[1:4]:
        label = f"t{round(checkpoint['t']*100):03d}"
        print(f"Rendering {label} warm house…",flush=True)
        encoding = make_encoding(checkpoint["smiles"],ref)
        assert decode_core(encoding["core_melody"],encoding["key"],ref)==encoding["canonical_smiles"]
        core = {**encoding,"lanes":{"melody":encoding["core_melody"]}}
        core_file = music/f"{label}_protected_core.mid"
        write_midi(core,core_file)
        notes = [{"pitch":message.note} for message in mido.MidiFile(core_file)
                 if message.type=="note_on" and message.velocity]
        assert decode_core(notes,encoding["key"],ref)==encoding["canonical_smiles"]
        audio, events = arrange(encoding)
        wav = music/f"{label}_warm_house.wav"
        master(audio,wav)
        data,rate = sf.read(wav)
        assert np.isfinite(data).all() and 0<np.max(np.abs(data))<1
        (music/f"{label}_encoding.json").write_text(json.dumps({**encoding,"performance_melody":events},indent=2))
        manifest["tracks"].append({"t":checkpoint["t"],"smiles":checkpoint["smiles"],
            "key":encoding["key"],"bpm":encoding["bpm"],"wav":wav.name,
            "seconds":len(data)/rate,"peak":float(np.max(np.abs(data))),
            "core_midi_roundtrip_verified":True})
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2))
    with zipfile.ZipFile(out/"picture_and_three_tracks.zip","w",zipfile.ZIP_DEFLATED) as bundle:
        for file in [out/"checkpoints.png",out/"checkpoints.json",out/"manifest.json",*music.iterdir()]:
            bundle.write(file,file.relative_to(out))
    print(f"Finished: {out}",flush=True)


if __name__=="__main__":
    main()
