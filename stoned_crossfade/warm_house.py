"""Warm house listening arrangements, with the original core kept separately.

Performance melody is octave-folded and its strong beats harmonized. This
audible interpretation is not the reversible scientific encoding; the
unchanged protected_core.mid remains that encoding.
"""
from pathlib import Path
import argparse
import json
import shutil
import subprocess
import tempfile

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt

SR = 44100


def frequency(pitch):
    return 440 * 2**((pitch-69)/12)


def tone(pitch, seconds, kind):
    t = np.arange(round(seconds*SR))/SR
    f = frequency(pitch)
    if kind == "pad":
        wave = sum(np.sin(2*np.pi*f*ratio*t) * gain for ratio, gain in
                   [(1,.65), (1.002,.18), (.998,.17), (2,.12), (3,.025)])
        attack, release = .16, .30
        envelope = np.minimum(t/attack, 1) * np.minimum((seconds-t)/release, 1)
    elif kind == "bass":
        wave = np.sin(2*np.pi*f*t) + .22*np.sin(4*np.pi*f*t) + .05*np.sin(6*np.pi*f*t)
        envelope = np.minimum(t/.012, 1)*np.exp(-t*2.4)*np.minimum((seconds-t)/.07, 1)
    else:
        wave = np.sin(2*np.pi*f*t) + .22*np.sin(4*np.pi*f*t)*np.exp(-t*9)
        wave += .08*np.sin(6*np.pi*f*t)*np.exp(-t*14)
        envelope = np.minimum(t/.009, 1)*np.exp(-t*(5 if kind == "arp" else 3))*np.minimum((seconds-t)/.10, 1)
    return wave*np.clip(envelope, 0, 1)


def drum(kind, rng):
    seconds = {"kick": .42, "clap": .19, "hat": .10, "openhat": .25}[kind]
    t = np.arange(round(seconds*SR))/SR
    if kind == "kick":
        phase = 2*np.pi*np.cumsum(49+85*np.exp(-t*38))/SR
        return np.sin(phase)*np.minimum(t/.002, 1)*np.exp(-t*11) + .025*rng.normal(size=len(t))*np.exp(-t*450)
    noise = rng.normal(size=len(t))
    if kind == "clap":
        filtered = sosfilt(butter(2,[850,6500],btype="bandpass",fs=SR,output="sos"),noise)
        env = sum(np.where(t >= offset, np.exp(-np.maximum(0,t-offset)*75),0) for offset in [0,.012,.026])
        return filtered*env*.38
    filtered = sosfilt(butter(2,[5500,11000],btype="bandpass",fs=SR,output="sos"),noise)
    return filtered*np.exp(-t*(65 if kind == "hat" else 22))*.25


def put(buffer, wave, start, gain=1., pan=0.):
    offset = round(start*SR)
    count = min(len(wave),len(buffer)-offset)
    if count <= 0 or offset < 0:
        return
    buffer[offset:offset+count,0] += wave[:count]*gain*np.sqrt((1-pan)/2)
    buffer[offset:offset+count,1] += wave[:count]*gain*np.sqrt((1+pan)/2)


def master(data, path):
    data *= .8/max(np.max(np.abs(data)),1e-9)
    with tempfile.TemporaryDirectory() as temp:
        pre = Path(temp)/"mix.wav"
        sf.write(pre,data,SR,subtype="FLOAT")
        command = ["ffmpeg","-hide_banner","-nostats","-i",str(pre),"-af",
                   "loudnorm=I=-16:TP=-1.5:LRA=9:print_format=json","-f","null","-"]
        measured = subprocess.run(command,capture_output=True,text=True,check=True)
        stats,_ = json.JSONDecoder().raw_decode(measured.stderr[measured.stderr.rfind("{"):])
        filt = ("loudnorm=I=-16:TP=-1.5:LRA=9:linear=true:"
                f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
                f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:offset={stats['target_offset']}")
        subprocess.run(["ffmpeg","-y","-v","error","-i",str(pre),"-af",filt,
                        "-ar",str(SR),"-c:a","pcm_s24le",str(path)],check=True)


def arrange(encoding):
    beat = 60/encoding["bpm"]
    bar_time = 4*beat
    bars = 16
    length = round((bars*bar_time+2.5)*SR)
    layers = {lane: np.zeros((length,2)) for lane in ("lead","bass","pad","arp","drums")}
    # Recover original key root rather than first token's scale offset.
    from layered_music import ROOTS
    root = ROOTS[encoding["key"]]
    major = [0,2,4,5,7,9,11]
    chords = []
    for degree in [0,5,3,4]:
        chords.append([root+major[(degree+d)%7]+12*((degree+d)//7) for d in (0,2,4)])
    rng = np.random.default_rng(int(encoding["reference_sha256"][:8],16))
    swing = .04 + encoding["descriptors_norm"]["Fsp3"]*.025
    for bar in range(bars):
        chord = chords[(bar//2)%4]
        start = bar*bar_time
        for i,pitch in enumerate(chord):
            put(layers["pad"],tone(pitch+12,bar_time+.35,"pad"),start,.045 if bar<14 else .028,(-.5,0,.5)[i])
        if bar >= 1:
            for step in [2,6,10,14]:
                put(layers["bass"],tone(chord[0]-12,beat*.65,"bass"),start+step*beat/4,.24 if bar!=8 else .12)
        if 4 <= bar < 14:
            for i,step in enumerate([2,6,10,14]):
                put(layers["arp"],tone(chord[(i+bar)%3]+12,beat*.8,"arp"),start+step*beat/4,.028,(-.35 if i%2 else .35))
        for b in range(4):
            # Consistent four-on-the-floor, with a short middle breakdown.
            if bar != 8:
                put(layers["drums"],drum("kick",rng),start+b*beat,.65 if bar<14 else .50)
            if bar >= 2 and b in (1,3) and bar != 8:
                put(layers["drums"],drum("clap",rng),start+b*beat,.16)
            if 1 <= bar < 15:
                put(layers["drums"],drum("hat",rng),start+(b+.5+swing)*beat,.22, .18 if b%2 else -.18)
            if 4 <= bar < 14 and b==3 and bar!=8:
                put(layers["drums"],drum("openhat",rng),start+(b+.5)*beat,.10,.25)
    core = encoding["core_melody"]
    phrase_bars = int(np.ceil(len(core)*2/16))
    performance = []
    for first_bar in range(2,14,phrase_bars):
        if first_bar*16+len(core)*2 > 16*16:
            continue
        previous = root+12
        for i,note in enumerate(core):
            absolute_step = first_bar*16+note["step"]
            bar = int(absolute_step//16)
            chord = chords[(bar//2)%4]
            pcs = [p%12 for p in chord] if i%4==0 else [note["pitch"]%12]
            options = [pitch for pitch in range(60,80) if pitch%12 in pcs]
            pitch = min(options,key=lambda p: abs(p-previous)+.20*abs(p-(root+12)))
            previous = pitch
            onset = absolute_step*beat/4
            velocity = .100 if i%4==0 else .073
            put(layers["lead"],tone(pitch,beat*.95,"lead"),onset,velocity)
            performance.append({"step":absolute_step,"pitch":pitch,"source_token_index":i})
    # Quiet tempo-synced stereo echoes add space without a loud synth wash.
    for lane in ("lead","arp"):
        dry = layers[lane].copy()
        for delay,level in [(beat*.75,.15),(beat*1.5,.07)]:
            shift = round(delay*SR)
            layers[lane][shift:] += dry[:-shift,::-1]*level
    duck = np.ones(length)
    for bar in range(bars):
        if bar == 8:
            continue
        for b in range(4):
            start = round((bar*bar_time+b*beat)*SR)
            count = min(round(.23*SR),length-start)
            duck[start:start+count] = 1-.32*np.exp(-np.arange(count)/(SR*.07))
    for lane in ("bass","pad","arp"):
        layers[lane] *= duck[:,None]
    mixed = sum(layers.values())
    fade = round(2.5*SR)
    mixed[-fade:] *= np.linspace(1,0,fade)[:,None]
    mixed[:round(.01*SR)] *= np.linspace(0,1,round(.01*SR))[:,None]
    return mixed,performance


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=Path(__file__).resolve().parents[1]/"outputs/gefitinib-palbociclib/layered_music")
    args = parser.parse_args()
    folder = args.folder.resolve()
    output = folder/"warm_house_v2"
    output.mkdir(exist_ok=True)
    for label in ("t025","t050","t075"):
        encoding = json.loads((folder/label/"encoding.json").read_text())
        audio,events = arrange(encoding)
        path = output/f"{label}_warm_house.wav"
        master(audio,path)
        data,rate = sf.read(path)
        assert np.isfinite(data).all() and 0 < np.max(np.abs(data)) < 1
        assert all(60<=event["pitch"]<80 for event in events)
        shutil.copy2(folder/label/"protected_core.mid",output/f"{label}_protected_core.mid")
        (output/f"{label}_performance.json").write_text(json.dumps({
            "smiles":encoding["canonical_smiles"],"bpm":encoding["bpm"],
            "key":encoding["key"],"mode":"major", "performance_melody":events,
            "note":"Listening melody is octave-folded with chord tones on strong beats; protected core MIDI is unchanged."
        },indent=2))
        print(f"Rendered {path} ({len(data)/rate:.1f}s)",flush=True)


if __name__ == "__main__":
    main()
