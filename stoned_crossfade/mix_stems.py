"""Mix and master each intermediate's own stems into one listening WAV."""
from pathlib import Path
import json
import subprocess
import tempfile

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt
from scipy.ndimage import uniform_filter1d


def main():
    root = Path(__file__).resolve().parents[1]
    folder = root / "outputs/gefitinib-palbociclib/layered_music"
    report = []
    for label in ("t025", "t050", "t075"):
        source = folder / label
        encoding = json.loads((source / "encoding.json").read_text())
        settings = {"melody": (160, 6500, .045), "bass": (32, 1400, .040),
                    "chords": (220, 5000, .022), "arpeggio": (400, 6000, .018),
                    "drums": (30, 15000, .060)}
        stems = {}
        rate = None
        for lane, (low, high, target) in settings.items():
            data, sr = sf.read(source / f"{lane}.wav", always_2d=True)
            if rate is not None and sr != rate:
                raise ValueError("Stem sample rates differ")
            rate = sr
            data = sosfilt(butter(2, [low, high], btype="bandpass", fs=rate, output="sos"), data, axis=0)
            if lane == "bass":
                data[:] = data.mean(axis=1, keepdims=True)
            # Gentle level compression; no changes to note pitch or timing.
            envelope = np.sqrt(np.maximum(uniform_filter1d(np.mean(data*data, axis=1), size=round(sr*.025)), 1e-12))
            threshold = .055 if lane == "drums" else .035
            reduction = np.minimum(1., (np.maximum(envelope, threshold)/threshold)**(-.35))
            data *= reduction[:, None]
            rms = np.sqrt(np.mean(data*data))
            if rms == 0 or not np.isfinite(data).all():
                raise ValueError(f"Invalid stem {lane}")
            data *= target/rms
            stems[lane] = data
        length = max(len(data) for data in stems.values())
        duck = np.ones(length)
        for note in encoding["lanes"]["drums"]:
            if note["pitch"] != 36:
                continue
            start = round(note["step"]*60/encoding["bpm"]/4*rate)
            count = min(round(.18*rate), length-start)
            if count > 0:
                curve = 1 - .30*np.exp(-np.arange(count)/(rate*.055))
                duck[start:start+count] = np.minimum(duck[start:start+count], curve)
        mix = np.zeros((length, 2))
        for lane, data in stems.items():
            if lane in ("bass", "chords", "arpeggio"):
                data *= duck[:len(data), None]
            mix[:len(data)] += data
        # Smooth beginning and reverb-tail ending without cutting notes.
        fade_in = min(round(.012*rate), length)
        mix[:fade_in] *= np.linspace(0, 1, fade_in)[:, None]
        fade_out = min(round(3*rate), length)
        mix[-fade_out:] *= np.linspace(1, 0, fade_out)[:, None]
        mix *= .85/max(np.max(np.abs(mix)), 1e-9)
        destination = source / "listening_mix.wav"
        with tempfile.TemporaryDirectory() as temp:
            premaster = Path(temp) / "premaster.wav"
            sf.write(premaster, mix, rate, subtype="FLOAT")
            measure = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(premaster),
                "-af", "loudnorm=I=-16:TP=-1.5:LRA=9:print_format=json", "-f", "null", "-"],
                capture_output=True, text=True, check=True)
            stats, _ = json.JSONDecoder().raw_decode(measure.stderr[measure.stderr.rfind("{"):])
            normalize = ("loudnorm=I=-16:TP=-1.5:LRA=9:"
                f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
                f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
                f"offset={stats['target_offset']}:linear=true:print_format=json")
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(premaster),
                "-af", normalize, "-ar", str(rate), "-c:a", "pcm_s24le", str(destination)], check=True)
        audio, sr = sf.read(destination)
        assert np.isfinite(audio).all() and 0 < np.max(np.abs(audio)) < 1
        check = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(destination),
            "-af", "loudnorm=I=-16:TP=-1.5:LRA=9:print_format=json", "-f", "null", "-"],
            capture_output=True, text=True, check=True)
        levels, _ = json.JSONDecoder().raw_decode(check.stderr[check.stderr.rfind("{"):])
        report.append({"intermediate": label, "file": str(destination.relative_to(folder)),
                       "seconds": len(audio)/sr, "integrated_lufs": float(levels["input_i"]),
                       "true_peak_dbtp": float(levels["input_tp"]), "stem_rms_targets": {k: v[2] for k,v in settings.items()}})
        print(f"{label}: {levels['input_i']} LUFS, {levels['input_tp']} dBTP — {destination}", flush=True)
    (folder / "listening_mix_report.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
