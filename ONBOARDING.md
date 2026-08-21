# SAMPLES-Live — Onboarding Guide

Welcome to the project. This document explains, in full detail, what SAMPLES-Live is, how to install and run it, and exactly how a molecule becomes music — including the physicochemical properties used, the musical mapping rules, and how the crossfade between two molecules actually works under the hood.

Read this top to bottom once, then use it as a reference.

---

## Table of Contents

1. [What this project is](#1-what-this-project-is)
2. [Repository layout](#2-repository-layout)
3. [Installation](#3-installation)
4. [Running the application](#4-running-the-application)
5. [The molecule → music pipeline](#5-the-molecule--music-pipeline)
6. [The physicochemical properties, in detail](#6-the-physicochemical-properties-in-detail)
7. [How the musical key and notes are chosen](#7-how-the-musical-key-and-notes-are-chosen)
8. [The five musical layers](#8-the-five-musical-layers)
9. [Mixing to audio and the 3-band EQ](#9-mixing-to-audio-and-the-3-band-eq)
10. [The crossfade system, in full detail](#10-the-crossfade-system-in-full-detail)
11. [The frontend app, component by component](#11-the-frontend-app-component-by-component)
12. [Backend API reference](#12-backend-api-reference)
13. [Known gotchas and non-obvious behavior](#13-known-gotchas-and-non-obvious-behavior)

---

## 1. What this project is

**SAMPLES** ("Sonification... of Molecular..." — see the ChemRxiv paper linked in `cernaklabDJ/README.md`) is a Cernak-lab research project that maps small-molecule structures to music. The core idea: encode a molecule's structure and physicochemical character as a short musical phrase, so that molecules become audibly (and visually) comparable — two similar drugs should sound similar; two very different molecules should sound different.

**SAMPLES-Live** is a real-time DJ-style application built on top of that research code. It's a two-deck mixer (like a real DJ controller) where:

- Each deck loads a molecule (via SMILES string) and turns it into a full musical arrangement.
- You can crossfade between the two decks, and the crossfader also drives a **molecular interpolation** — a hypothetical "blended molecule" partway between deck A and deck B — shown live in the UI.
- There's a 3-band EQ, MIDI-controller support (for real DJ hardware), and playback happens directly in the browser/Electron app.

There are two independent pieces of code:

| Piece | Location | Role |
|---|---|---|
| **Backend** | `cernaklabDJ/` | Python. Chemistry (RDKit), MIDI generation, audio rendering (fluidsynth), a FastAPI server. |
| **Frontend** | `samples-live-app/` | TypeScript/React, packaged as an Electron desktop app. The DJ mixer UI. Talks to the backend over HTTP on `localhost:8000`. |

There's also a `magenta/` folder — a clone of Google's Magenta library, needed only for the *original* research crossfade method (`musicvae_crossfade.py`), which is a separate, older, ML-based approach not used by the live app (see [§10.4](#104-the-original-research-approach-musicvae-latent-interpolation)).

---

## 2. Repository layout

```
samples-live/
├── cernaklabDJ/                  ← Python backend (the "lab" code)
│   ├── api.py                    ← FastAPI server — the app's backend entry point
│   ├── arrangement.py            ← Builds the 5 MIDI layers + mixes to WAV
│   ├── encode.py                 ← SMILES → SELFIES → key → MIDI pitches
│   ├── normalize.py              ← Computes & normalizes the 9 core descriptors
│   ├── selfies_utils.py          ← SELFIES helpers + the crossfade interpolation
│   ├── eq_filter.py              ← 3-band Butterworth EQ
│   ├── build_reference.py        ← One-time script to build reference_percentiles.json
│   ├── samples_2.py              ← Original notebook helper functions (legacy)
│   ├── musicvae_crossfade.py     ← Legacy MusicVAE latent-space crossfade (research path)
│   ├── vae_interpolate.py        ← Related legacy VAE interpolation code
│   ├── replicate_fig6.py         ← Reproduces a figure from the paper
│   ├── SAMPLES.ipynb             ← The original research notebook
│   ├── structures.sdf            ← DrugBank reference molecule set (used to calibrate everything)
│   ├── reference_percentiles.json← Precomputed 5th/95th percentiles from structures.sdf
│   ├── FatBoy-v0.790.sf2         ← SoundFont used by fluidsynth for audio rendering
│   ├── model/, model.zip         ← Trained MusicVAE checkpoint (legacy path only)
│   ├── test/                     ← Scratch dir for generated .mid files (notebook workflow)
│   ├── api_output/                ← Per-request output dir (MIDI + WAV) created by api.py at runtime
│   └── out_*/                    ← Various one-off generated arrangements, incl. the 5-point
│                                    crossfade sweeps (out_..._t000/t025/t050/t075/t100)
├── samples-live-app/              ← Electron + React frontend
│   └── src/
│       ├── App.tsx               ← Top-level app state, playback, MIDI wiring
│       ├── api.ts                ← Thin fetch wrapper around the FastAPI backend
│       ├── types.ts              ← Shared TS types matching the API responses
│       └── components/
│           ├── Deck.tsx          ← One turntable (A or B): load, play, volume
│           ├── Mixer.tsx         ← Crossfader + EQ sliders + BPM readout
│           ├── CrossfadeMolecule.tsx ← Shows the live interpolated molecule
│           ├── MoleculeCanvas.tsx← 2D molecule drawing (smiles-drawer)
│           ├── DescriptorBars.tsx← Bar-chart readout of the 9 descriptors
│           └── MidiLearn.tsx     ← Bind a physical MIDI controller's CCs to app controls
├── magenta/                       ← Google Magenta clone (legacy MusicVAE dependency only)
└── samples_venv/                  ← Python 3.9 virtualenv for the backend
```

---

## 3. Installation

### 3.1 Backend (`cernaklabDJ/`)

The backend needs a **Python 3.9** virtualenv (3.9 specifically — required for compatibility on Apple Silicon, and because `magenta` pins old dependency versions). One already exists at `samples_venv/`.

Full from-scratch steps (see `cernaklabDJ/README.md` for the original, more verbose version):

```bash
python3.9 -m venv samples_venv
source samples_venv/bin/activate
pip install --upgrade pip

pip install jupyterlab
pip install selfies===1.0.0
pip install rdkit-pypi
pip install python-rtmidi llvmlite numba

# Apple Silicon only:
pip install tensorflow-macos

git clone https://github.com/magenta/magenta.git
cd magenta
# edit setup.py: comment out python-rtmidi, librosa, numba, tensorflow pins
python -m pip install .
cd ..

pip install music21===5.5.0 matplotlib scikit-learn
pip install numpy==1.23.5   # if you hit numpy compatibility errors

# For the live app specifically, also needed:
pip install fastapi uvicorn mido scipy soundfile
```

**External (non-pip) dependency: fluidsynth.** This is the program that actually turns MIDI into audio.

```bash
brew install fluid-synth        # macOS
pacman -S fluidsynth            # Arch Linux
```

**SoundFont.** A `.sf2` file that gives fluidsynth its instrument sounds. This repo already includes `cernaklabDJ/FatBoy-v0.790.sf2` — nothing to download. (If it were missing: `curl -O -L 'https://web.archive.org/web/20220124174052/https://dl.fatboy.site/FatBoy-latest.7z'`.)

**Reference data.** `structures.sdf` (a DrugBank molecule set) must be present in `cernaklabDJ/` — it's what calibrates the key-selection hash range, the token→note vocabulary, and the descriptor percentile normalization. `reference_percentiles.json` is a precomputed cache of the percentile step so the server doesn't have to rescan the whole SDF on every request; it's derived from `structures.sdf` via `build_reference.py`.

**MusicVAE checkpoint** (`model/`, `model.zip`) — only needed if you're running the *legacy* `musicvae_crossfade.py` research path, not the live app.

### 3.2 Frontend (`samples-live-app/`)

Standard Node/npm project, packaged with Electron:

```bash
cd samples-live-app
npm install
```

Requires Node.js. Uses `electron-vite` for dev/build, React 18, Tailwind for styling, `smiles-drawer` for 2D molecule rendering, and `Tone.js` for audio playback in the browser.

---

## 4. Running the application

Two processes, in two terminals:

**Terminal 1 — backend:**
```bash
cd cernaklabDJ
/path/to/samples_venv/bin/python3.9 api.py
```
This starts a `uvicorn` server on `http://0.0.0.0:8000`. On startup it builds the token map and descriptor percentiles from `structures.sdf`, and indexes every DrugBank molecule's descriptor vector for the `/nearest` endpoint (this indexing step is why the first startup takes a little while — watch the console for `Ready — N tokens, M DrugBank molecules indexed.`).

**Terminal 2 — frontend:**
```bash
cd samples-live-app
npm run dev
```
This launches the Electron app. It polls `GET /health` until the backend reports `status: "ok"`, then shows the mixer UI.

---

## 5. The molecule → music pipeline

Every molecule goes through the same pipeline before it makes sound. This is the single most important thing to understand about the codebase — everything else is detail on top of this:

```
SMILES string
   │  standardize (Cleanup → FragmentParent → Uncharger → canonical SMILES)   [api.py]
   ▼
Canonical SMILES
   │  RDKit → SELFIES encoding                                              [encode.py / selfies_utils.py]
   ▼
SELFIES token sequence   (e.g. [C][C][Branch1_2][C][=O]...)
   │  ┌─────────────────────────────────────────────────────────┐
   │  │ tokens → pitch shifts (via a 32-token vocabulary built   │
   │  │ from DrugBank token frequency)                            │
   │  │ a 6-property hash of the molecule → one of 12 musical    │
   │  │ keys                                                     │
   │  └─────────────────────────────────────────────────────────┘
   ▼
melody.mid  (the SELFIES-token melody)
   │
   │  9 normalized physicochemical descriptors computed separately          [normalize.py]
   ▼
bass.mid, chords.mid, drums.mid, arp.mid  (4 more layers, each driven by descriptors)  [arrangement.py]
   │
   │  merge all 5 MIDI files onto separate channels, fluidsynth + FatBoy soundfont
   ▼
mixed.wav
   │
   │  3-band Butterworth EQ (low/mid/high gains)                            [eq_filter.py]
   ▼
mixed_eq.wav  ← served to the frontend and played through Tone.js
```

Two *different* things drive the output, and it's important to keep them distinct:

1. **The SELFIES token sequence** → only the **melody** layer. This is the literal "molecule as notes" idea from the original paper.
2. **The 9 normalized descriptors** (computed independently, from the same molecule) → the **bass, chords, drums, and arp** layers, plus the musical key's scale *mode* (major/dorian/minor/pentatonic) and the drum *beat family*.

So the melody is a direct sonification of molecular structure (token-by-token), while the other four layers are a sonification of the molecule's *character* (how big it is, how greasy/lipophilic, how rigid, how drug-like).

---

## 6. The physicochemical properties, in detail

All descriptors are computed by RDKit. There are two layers of computation:

- **`normalize.py: _descriptors_from_mol()`** computes **14 raw descriptors** from an RDKit `Mol` object.
- **`normalize.py: Percentiles.normalize()`** takes **9** of those 14 and rescales each to **[0, 1]** using the **5th and 95th percentile** of that same descriptor across the entire `structures.sdf` DrugBank reference set (computed once by `build_reference.py`, cached in `reference_percentiles.json`). Values are clipped, so a molecule far outside the DrugBank-typical range just saturates at 0 or 1 rather than exploding the music.

### The 9 percentile-normalized descriptors (`DESCRIPTOR_NAMES`)

| Key | Full name | What it measures (chemistry) | What it drives musically |
|---|---|---|---|
| `mw` | Molecular Weight | Total mass of the molecule (heavier = more atoms) | Bass velocity (via `kick_w`), beat-family selection |
| `logp` | Crippen LogP | Lipophilicity — how much the molecule prefers fat/oil over water | Bass note velocity, beat-family `kick_w`, "LOW" chemical channel |
| `hbd` | # H-Bond Donors | Count of N–H / O–H groups that can donate a hydrogen bond | "MID" chemical channel |
| `hba` | # H-Bond Acceptors | Count of atoms (usually N, O) that can accept a hydrogen bond | Hi-hat probability (`hat_d`), "MID" chemical channel |
| `tpsa` | Topological Polar Surface Area | Surface area contributed by polar atoms — correlates with membrane permeability | Hi-hat probability, "MID" chemical channel |
| `rotb` | # Rotatable Bonds | Count of single bonds that allow free rotation — a proxy for molecular flexibility | Bass rhythm density (sparse/medium/dense), swing amount |
| `fsp3` | Fraction Csp3 | Fraction of carbons that are sp3-hybridized (i.e. "3D"/saturated, vs. flat sp2/aromatic) | Scale *mode* selection (major/dorian/minor/pentatonic), swing amount, "HIGH" chemical channel |
| `arom` | # Aromatic Rings | Count of aromatic ring systems (benzene-like flat rings) | Scale mode selection, arp note density, beat-family `rigidity` |
| `qed` | QED (Quantitative Estimate of Drug-likeness) | RDKit's composite 0–1 score of how "drug-like" the molecule looks (combines several of the above) | Arp velocity, and in the original notebook's key-selection scheme, correlates with which key a molecule lands in |

### The 5 additional raw descriptors (not percentile-normalized, used directly)

| Key | What it measures | Where it's used |
|---|---|---|
| `hetero` | Fraction of heavy atoms that are heteroatoms (not C) | Already naturally in [0,1], so it's copied straight into the normalized descriptor dict without percentile calibration. Drives hi-hat probability and the "HIGH" chemical channel. |
| `ring_count` | Total number of rings (aromatic + aliphatic) | "LOW" chemical channel (as a 0–10 normalized count) |
| `heavy_atom` | Count of non-hydrogen atoms | "LOW" chemical channel (as a 0–100 normalized count) |
| `formal_charge` | Net electric charge of the molecule | "HIGH" chemical channel |
| `stereo_centers` | Count of stereocenters (chiral centers, incl. unassigned) | "HIGH" chemical channel |

### Why percentile normalization, and why DrugBank?

Raw values live on wildly different scales (MW might be 100–1000, TPSA might be 0–200, HBD might be 0–10). Rather than min-max normalizing per-request (which would make one molecule's music depend on what other molecule happens to be loaded), the app calibrates once against a fixed, large reference population — the DrugBank SDF — so that a `mw` of, say, 0.7 always means "heavier than about 70% of typical drug molecules," regardless of what's on the other deck. This is what makes the descriptor bars in the UI (`DescriptorBars.tsx`) meaningfully comparable between decks.

### The "chemical channels" (LOW / MID / HIGH)

`arrangement.py: compute_channels()` produces three summary numbers shown in the UI as colored bars per deck:

```python
low  = 0.35*mw   + 0.35*logp + 0.15*heavy_norm  + 0.15*ring_norm
mid  = 0.35*tpsa + 0.25*hba  + 0.25*hbd          + 0.15*rotb
high = 0.35*fsp3 + 0.25*hetero + 0.15*stereo_norm + 0.15*|charge_norm| + 0.10*tpsa
```

These are a UI-friendly compression of "is this molecule big/greasy," "is this molecule polar," and "is this molecule 3D/complex" into a 3-band EQ-style readout — deliberately mirroring the audio EQ bands so a big/heavy molecule visually correlates with a bass-heavy sound.

---

## 7. How the musical key and notes are chosen

### 7.1 Key selection

`encode.py: _mol_hash()` computes a single scalar from six properties (note: this is a *different*, simpler set than the 9 above — it's the original paper's formula):

```python
hash = MolWt + CrippenLogP + NumHBD + NumHBA + TPSA + NumRotatableBonds
```

This scalar is then linearly mapped into one of **12 major keys**:

```python
KEYS = ["G", "C", "D", "A", "Db", "F", "Ab", "E", "Bb", "F#", "B", "Eb"]
y = ((hash - hash_min) / (hash_max - hash_min)) * (len(KEYS) - 1)
key = KEYS[int(y)]
```

`hash_min`/`hash_max` are the min/max of this same hash computed over every valid molecule in `structures.sdf`, so again — calibrated against the DrugBank population, not per-request.

**Why the keys are ordered this way, not alphabetically:** per the original paper (see `README.md` §"Fourth part of the script"), the key ordering is deliberately chosen so the *most common* key in songs on Spotify (G major) lands on the *most drug-like* end of the hash range, since more "normal," lower-molecular-hash molecules statistically skew more drug-like (lower QED-correlated hash). This means popular drugs disproportionately end up sonified in G major, mirroring how G major is disproportionately common in real music.

### 7.2 Token → note vocabulary

`encode.py: build_token_map()`:

1. Parse every molecule in `structures.sdf`, encode each to SELFIES, and split into tokens (e.g. `[C]`, `[Branch1_2]`, `[=O]`, `[Ring1]`, ...).
2. Count frequency of every distinct token across the whole reference set.
3. Take the **32 most frequent tokens**.
4. Assign them, in frequency order, to the 32 entries of a hand-built major-scale pitch table (`MAJOR_SCALE`, five octaves of 0,2,4,5,7,9,11 semitone offsets — i.e. `[0,2,4,5,7,9,11, 12,14,16,17,19,21,23, ...]`).

So the *single most common SELFIES token in DrugBank* (almost always `[C]`, plain carbon) maps to scale degree 0 (the tonic), the second most common maps to the next scale step, and so on. Any molecule containing a token outside this top-32 set simply can't be fully encoded (`encode_smiles` raises if there are zero mappable tokens; `create_midi_file`/`smiles_to_midi` silently skip unmapped ones).

### 7.3 Building the melody

`encode.py: encode_smiles()` → for a given molecule: SMILES → canonical → SELFIES → tokens → look up each token's scale-degree shift → add to the key's MIDI root note (`KEY_TO_MIDI[key]`) → a list of absolute MIDI pitches.

`smiles_to_midi()` then writes these as eighth notes into a `music21` Stream, capped at `max_notes=16` (so melodies stay to about 2 bars regardless of molecule size), with velocity accents on strong beats (every 8th note hit harder, giving the melody a pulse) — this becomes `melody.mid`.

---

## 8. The five musical layers

All five layers share **BPM = 124**, **4/4 time**, a 16-step-per-bar grid (`STEPS=16`), and the same musical key. Ticks: 480 per beat, so a 16th-note step is 120 ticks, a bar is 1920 ticks.

### 8.1 Melody (`melody.mid`)
Covered above — direct SELFIES-token sonification, up to 16 notes / ~2 bars, plays once (not looped) in the final mix.

### 8.2 Scale mode and chord progression selection

Every non-melody layer first picks a **mode** via `_mol_mode()`, based on `arom` and `fsp3`:

```
arom > 0.55 AND fsp3 < 0.35   → minor        (very flat/aromatic, low 3D character)
fsp3 > 0.65                    → pentatonic   (very saturated/3D)
fsp3 > 0.45  OR  arom < 0.30   → major
else                            → dorian
```

Each mode has its own scale (`SCALE_MODES`) and a fixed 4-chord progression, one chord per beat, looping every bar (`CHORD_PROGRESSIONS`):

| Mode | Scale (semitones) | Progression (as roman numerals) |
|---|---|---|
| major | 0,2,4,5,7,9,11 | I–V–vi–IV |
| dorian | 0,2,3,5,7,9,10 | i–IV–i–VII |
| minor | 0,2,3,5,7,8,10 | i–VI–III–VII |
| pentatonic | 0,2,4,7,9 | I–V–IV–V |

**Intuition:** aromatic, rigid, "flat" molecules (think steroids, planar aromatic drugs) sound minor/moody; very saturated, floppy, 3D molecules sound pentatonic (open, ambiguous); everything in between is dorian; broadly balanced molecules default to major.

### 8.3 Bass (`bass.mid`)
`_make_bass()`: root note is the key root, two octaves down. For each of the 4 progression chords, the **rhythmic density** is chosen by `rotb` (rotatable bonds — i.e. flexibility):

- `rotb < 0.3` (rigid): **sparse** — root note held for the whole beat.
- `0.3 ≤ rotb < 0.6`: **medium** — root on the beat, fifth on the off-beat.
- `rotb ≥ 0.6` (very flexible): **dense** — 16th-note pattern: root–fifth–octave–fifth.

Velocity scales with `logp` (greasier molecules hit harder, 80–120 range).

### 8.4 Chords (`chords.mid`)
`_make_chords()`: plays the full triad (all 3 notes of each progression chord) at the key's actual octave, one chord per beat, alternating velocity (58 on even chords, 46 on odd) for a subtle downbeat accent.

### 8.5 Drums (`drums.mid`)

This is the most elaborate layer. Steps:

1. **Pick a beat family** (`_beat_family()`) — one of 6 archetypes (`techno`, `electro`, `downtempo`, `house`, `minimal`, `breakbeat`), from three combined signals:
   - `kick_w = 0.6*logp + 0.4*mw` (weight/greasiness → kick emphasis)
   - `hat_d = 0.45*tpsa + 0.35*hetero + 0.20*hba` (polarity/heteroatom content → hat density)
   - `rigidity = arom`

   ```
   kick_w > 0.65 AND rigidity > 0.50   → techno
   kick_w > 0.50 AND hat_d > 0.55      → electro
   fsp3 > 0.60                          → downtempo
   kick_w > 0.40                        → house
   mw < 0.30 AND hat_d < 0.45          → minimal
   else                                  → breakbeat
   ```

2. Each family has a **fixed 16-step binary pattern** per drum lane (`BEAT_PATTERNS`) — `kick`, `snare`, `closedHat`, `openHat`, `perc` — each on its own MIDI channel/pitch (GM drum notes: kick=36, snare=40, closedHat=42, openHat=46, perc=37).

3. That binary pattern is turned into a **probability matrix** (`_get_beat_probability_matrix`): certain "anchor" steps (e.g. kick on steps 0/4/8/12, snare on 4/12) always fire (probability 1.0); hat steps fire with a probability computed from `hat_d` (so more polar/heteroatom-rich molecules get busier, more probable hi-hats); everything else is silent.

4. The matrix is **sampled deterministically** (`_render_probs_to_midi`) using a seeded `random.Random` — the seed is the MD5 hash of the molecule's SMILES string, truncated to 8 hex digits. This means **the same molecule always produces exactly the same drum pattern** (reproducible), while different molecules with the same probability profile still vary in their exact hit pattern.

5. **Swing**: `_swing_amount() = (0.55*fsp3 + 0.45*rotb) * 0.22` — up to 22% of a 16th-note's length of timing offset applied to odd-numbered steps (and only to hat/perc lanes), giving flexible/3D molecules a looser, swung feel.

### 8.6 Arp (`arp.mid`)
`_make_arp()`: an ascending-scale arpeggio. Number of active notes (`n_active`, 2–8) is driven by **aromatic ring count** (`arom`) — more aromatic rings, busier arpeggio. Velocity is driven by **QED** (drug-likeness) — more drug-like molecules play louder/brighter arps. Notes are evenly spaced across the 16 steps and use the mode's scale.

---

## 9. Mixing to audio and the 3-band EQ

`arrangement.py: mix_to_wav()`:

- Melody, bass, chords → General MIDI instruments: melody = vibraphone (program 11, scaled to 50% velocity — kept textural/behind the groove), bass = electric bass (program 33, 105% velocity), chords = string ensemble 2 (program 49, 60% velocity).
- Drums are remapped from their individual channels onto **MIDI channel 9**, the reserved General MIDI percussion channel, so fluidsynth triggers actual drum-kit sounds instead of a pitched instrument.
- Melody plays **once** (it's the "lead" phrase); bass/chords/drums **loop** to fill however many bars the melody takes up (rounded up to a whole bar).
- Everything is merged into one type-1 MIDI file (`merged.mid`) and rendered with `fluidsynth -ni -F <wav> -r 44100 <soundfont> <merged.mid>` using the FatBoy soundfont → `mixed.wav`.

`eq_filter.py: apply_eq()` — a genuine 3-band audio EQ (not MIDI-level), using 4th-order Butterworth filters:

| Band | Range | Content |
|---|---|---|
| Low | 0–200 Hz | kick, bass fundamentals |
| Mid | 200 Hz–2 kHz | melody, chords, snare body |
| High | 2 kHz–20 kHz | hats, arp transients, brightness |

Each band is filtered independently, scaled by its gain (0.0–2.0, where 1.0 = unity), summed back together, then peak-normalized to −0.1 dBFS so different EQ settings don't change the overall loudness — only the tonal balance. This is what the LOW/MID/HIGH sliders in the Mixer UI actually control.

---

## 10. The crossfade system, in full detail

This is the part that needs the most care, because there are **three separate things** in this codebase that could be called "the crossfade," and they behave differently. Understanding which one you're looking at matters.

### 10.1 Molecular-level crossfade — `selfies_utils.py: interpolate_selfies()`

This is what actually generates a *new, hypothetical intermediate molecule* between molecule A and molecule B, for a blend fraction `t ∈ [0, 1]`.

**Algorithm:**

1. `t == 0.0` → return SELFIES A unchanged. `t == 1.0` → return SELFIES B unchanged. (Guaranteed exact roundtrip at the endpoints.)
2. Otherwise, split both SELFIES strings into their token lists, and **truncate both to the length of the shorter one** (position `i` in A is compared against position `i` in B).
3. Walk token-by-token. Two kinds of tokens are treated differently:
   - **Structural tokens** — anything containing `Ring` or `Branch`, or the `[nop]` placeholder token. These encode the molecule's *scaffold* (which atoms bond to which, ring closures). They are **never blended token-by-token** — a structural token is taken wholesale from A if `t ≤ 0.5`, or from B if `t > 0.5`.
   - **Atom tokens** — everything else (element/charge/stereo tokens like `[C]`, `[=O]`, `[N+1]`, ...). These use the actual blend rule:
     - `t < 0.5` → take from A
     - `t > 0.5` → take from B
     - `t == 0.5` exactly → **alternate**: even token index from A, odd index from B.

**Why split tokens this way at all, instead of a smooth atom-by-atom morph?** SELFIES's core guarantee is that *any* syntactically valid token sequence decodes to a chemically valid molecule — but only if the ring-closure and branch bookkeeping stays internally consistent. If you freely swapped ring/branch tokens between two different molecules, you'd very easily produce nonsense (a ring-closure token pointing at a ring that no longer exists in the blended sequence). By locking all structural tokens to a single side of the blend (whichever side `t` currently favors) and only mixing atom identities, every output is guaranteed valid by construction — no chemistry check even needs to run.

**The practical consequence — the "5 intermediates" grid.** The demo block at the bottom of `selfies_utils.py` sweeps:

```python
for t in [0.0, 0.25, 0.5, 0.75, 1.0]:
    ...
```

Given the algorithm above, this 5-point sweep only actually produces **3 distinct outcomes**, not 5:

| t | Structural tokens from | Atom tokens from | Net result |
|---|---|---|---|
| 0.00 | A | A | **pure A** |
| 0.25 | A (since ≤0.5) | A (since <0.5) | **pure A** — identical to t=0.00 |
| 0.50 | A (since ≤0.5) | alternating A/B by index | **the actual blend** — A's scaffold, mixed atom identities |
| 0.75 | B (since >0.5) | B (since >0.5) | **pure B** |
| 1.00 | B | B | **pure B** — identical to t=0.75 |

So there is exactly **one genuinely interpolated molecule** in the whole path — the one at `t=0.5` — and it always uses **molecule A's ring/branch scaffold** with atom identities alternating token-by-token between A and B. Everywhere else in `[0, 0.5)` is indistinguishable from pure A, and everywhere in `(0.5, 1]` is indistinguishable from pure B. This is a hard step function around the midpoint, not a smooth morph — worth knowing if you're trying to reason about "what should happen at t=0.3" (answer: nothing different from t=0, by design).

The `out_..._t000/t025/t050/t075/t100` and `out_..._t0_0/t0_25/t0_5/t0_75/t1_0` directories scattered in `cernaklabDJ/` are pre-rendered full arrangements (all 5 MIDI layers + audio) from exactly this 5-point sweep, for specific molecule pairs (glutamine↔acetylcholine, gefitinib↔palbociclib, etc.) — generated to audit/demo this behavior.

### 10.2 Turning an interpolated molecule into a full arrangement — `arrangement.py: generate_crossfade_arrangement()`

```python
def generate_crossfade_arrangement(smiles_a, smiles_b, t, out_dir):
    if t == 0.0: interp_smi = smiles_a
    elif t == 1.0: interp_smi = smiles_b
    else:
        interp_sel = interpolate_selfies(smiles_to_selfies(smiles_a), smiles_to_selfies(smiles_b), t)
        interp_smi = selfies_to_smiles(interp_sel)
    return generate_arrangement(interp_smi, out_dir)   # ← the SAME single-molecule pipeline from §5–§9
```

This takes the *one* interpolated molecule from §10.1 and runs it through the **exact same pipeline** used for a single deck — its own descriptors are computed fresh, its own key/mode/beat-family/scaffold are derived, and all 5 layers (melody/bass/chords/drums/arp) are generated for *that molecule alone*. There is no cross-blending of, say, deck A's drum pattern with deck B's drum pattern here — the interpolated molecule is treated as a normal, independent molecule once its SMILES exists.

### 10.3 A drum-specific probability blend exists in the code but is currently unused

`arrangement.py` also defines `make_crossfade_drums(d_a, d_b, t, seed_a, seed_b)` — a genuinely different, *continuous* crossfade: it linearly interpolates the two molecules' **beat probability matrices** lane-by-lane (`P_mix = (1-t)*P_A + t*P_B`) and their swing amounts, and picks whichever molecule's seed to sample with based on whether `t` is above or below 0.5. This would produce an actually smooth drum-pattern morph across the full `t` range, unlike the step-function behavior in §10.1.

**As of this codebase, `make_crossfade_drums` is not called anywhere** — `generate_crossfade_arrangement` doesn't use it. It's present but dormant. Worth knowing if you're asked "why doesn't the drum pattern smoothly change as I move the crossfader" — the plumbing for that exists, it's just not wired in yet.

### 10.4 The original research approach: MusicVAE latent interpolation

`musicvae_crossfade.py` is a separate, older approach — the one actually described in the ChemRxiv paper. Instead of string-token blending, it:

1. Writes each molecule's melody to a real 2-bar MIDI file (`create_midi_file`, using the *original* notebook token/key logic in `samples_2.py`, which is a slightly different, older scheme than `encode.py`).
2. Loads a pretrained **MusicVAE** model (`cat-mel_2bar_big` config) via TensorFlow/Magenta.
3. Encodes both MIDI melodies into the model's continuous latent space.
4. Samples a point on the line between the two latent vectors (`model.interpolate(..., num_steps=3)` — 3 points: A, midpoint, B) and **decodes** that latent point back into a new melody.
5. Converts that decoded melody back to a molecule (`seq_to_smiles`), with a "druglike" atom-type filter (only C/N/O/S/F/Cl/Br/I allowed) as a sanity check.

This is a genuine machine-learning interpolation — the intermediate molecule isn't a token blend, it's whatever the VAE's decoder produces from a point in-between in *learned musical space*. It requires TensorFlow, Magenta, and the trained checkpoint (`model/`), and is comparatively slow to run. **It is not used by the live app or `api.py`** — it exists for the research notebook / offline exploration only.

### 10.5 The audio-level ("DJ") crossfade you actually hear in the app

This is the one most likely to surprise you: **the live app's Play buttons do not play the interpolated molecule's audio.**

Look at `App.tsx: playDeck()`:

```ts
if (deckA?.result && deckB?.result) {
  const res = await mixCrossfade(
    deckA.result.smiles, deckB.result.smiles,
    deck === 'A' ? 0.0 : 1.0,   // ← always exactly 0 or 1, never the slider's t!
    eqLow, eqMid, eqHigh
  )
  ...
```

When you hit Play on deck A, it calls `/mix_crossfade` with `t=0.0` — which, per §10.2, resolves to `interp_smi = smiles_a`, i.e. **exactly deck A's own molecule, rendered through the crossfade-arrangement code path (which happens to be identical to the normal single-molecule path at the endpoints)**. Deck B's Play button does the mirror image with `t=1.0`.

So **each deck always plays its own, unblended molecule's audio, in full**, as two separate looping `Tone.Player` instances. What the crossfader slider actually does to the *audio* is a straightforward DJ-style **gain automation** between the two already-playing tracks:

```ts
// App.tsx, runs whenever crossfadeT changes:
playerARef.current.volume.value = Tone.gainToDb(1 - crossfadeT)
playerBRef.current.volume.value = Tone.gainToDb(crossfadeT)
```

That's a linear volume crossfade — at `t=0` you hear only A, at `t=1` only B, and in between you hear both tracks simultaneously at partial volume (not a musically blended single track).

**Separately and in parallel**, moving the crossfader also triggers (debounced 300ms) a call to `POST /crossfade` with the slider's actual `t` value — this is the molecular-level interpolation from §10.1, and its result populates the **`CrossfadeMolecule` panel** at the bottom of the UI (the molecule structure drawing, SMILES/SELFIES text, and descriptor bars for "what molecule is currently between A and B"). This call **does not affect what you hear** — it's a live visualization of the hypothetical blended molecule, decoupled from playback.

**Summary of the three crossfade concepts:**

| | What blends | When it runs | What you perceive |
|---|---|---|---|
| Molecular interpolation (`interpolate_selfies`) | SELFIES tokens of A and B → one new molecule | On every crossfader move (debounced) | Visual: the `CrossfadeMolecule` panel updates |
| Audio gain crossfade (`Tone.js` volume) | Pre-rendered full tracks of A and B | Instantly, on every crossfader move | Audio: what you actually hear blend |
| MusicVAE latent interpolation | Learned latent vectors of A and B | Only if you run `musicvae_crossfade.py` directly | Not part of the live app at all |

If a future task is "make the crossfader actually play the blended molecule's own music," that would mean wiring `/mix_crossfade` with the slider's live `t` into playback instead of the current `0.0`/`1.0`-only calls — and probably also finishing the `make_crossfade_drums` wiring from §10.3 so the drums morph continuously too.

---

## 11. The frontend app, component by component

- **`App.tsx`** — owns all top-level state (`deckA`, `deckB`, `crossfadeT`, EQ values), polls `/health` on boot, owns the two `Tone.Player` refs, wires Web MIDI input (`navigator.requestMIDIAccess`) to whichever controls are mapped via MIDI Learn, and implements `playDeck`/`stopDeck`/volume handlers.
- **`Deck.tsx`** — one turntable. Has 5 preset molecules (Aspirin, Caffeine, Morphine, Ibuprofen, Dopamine) as quick-load pills, plus a free-text SMILES input (Enter to load, calls `POST /encode`). Shows the molecule drawing, key/mode/beat-family badges, the LOW/MID/HIGH chemical-channel bars, the full descriptor bars, Play/Stop, and a volume fader.
- **`Mixer.tsx`** — the center column: a fixed BPM readout (124, hardcoded — every arrangement uses the same tempo so decks always stay in sync), 3 vertical EQ sliders (0–2 gain), and the horizontal crossfader (0–1, debounced 200ms before firing `onCrossfadeChange`) with a gradient bar visualizing the current blend.
- **`CrossfadeMolecule.tsx`** — renders whatever `crossfadeMol` currently holds (the last `/crossfade` response): the interpolated molecule's structure, SMILES, SELFIES, key, beat family, and descriptor bars. Shows a placeholder until both decks are loaded.
- **`MoleculeCanvas.tsx`** — thin wrapper around the `smiles-drawer` library; parses a SMILES string and draws a 2D skeletal structure onto a `<canvas>`, dark theme.
- **`DescriptorBars.tsx`** — renders the 9 normalized descriptors (`mw`, `logp`, `hbd`, `hba`, `tpsa`, `rotb`, `fsp3`, `arom`, `qed`) as horizontal bar meters, colored by category (size/lipophilicity/polarity/drug-likeness), with the raw value shown alongside the normalized bar.
- **`MidiLearn.tsx`** — lets you bind a physical MIDI controller's CC numbers to 6 app controls (crossfader, EQ low/mid/high, volume A/B). Click "LEARN," move the physical knob/fader, it captures the CC number and persists the mapping to `localStorage`. Once mapped, incoming MIDI CC messages in `App.tsx` directly update the corresponding React state.

---

## 12. Backend API reference

All endpoints are on the FastAPI app in `api.py`, served at `http://localhost:8000`.

| Endpoint | Method | Body | Returns |
|---|---|---|---|
| `/health` | GET | – | `{status, token_map_size, drugbank_size}` |
| `/encode` | POST | `{smiles}` | Full single-molecule arrangement result: smiles, selfies, key, mode, beat_family, channels, descriptors_raw, descriptors_norm, midi_files (paths) |
| `/crossfade` | POST | `{smiles_a, smiles_b, t}` | Same shape as `/encode`, for the `interpolate_selfies`-blended molecule at `t`, plus `selfies_a`, `selfies_b`, `t`, `interpolated_selfies` |
| `/nearest` | POST | `{descriptors_norm, eq_low, eq_mid, eq_high}` | Nearest DrugBank molecule to a given descriptor vector, EQ-weighted (weights which descriptor groups matter more) |
| `/mix` | POST | `{smiles, low, mid, high}` | Renders one molecule to audio: `{smiles, wav (URL), low, mid, high}` |
| `/mix_crossfade` | POST | `{smiles_a, smiles_b, t, low, mid, high}` | Renders the interpolated-at-`t` molecule to audio: `{smiles_a, smiles_b, t, wav (URL), low, mid, high}` |

Generated audio files are served statically under `/audio/...` (mounted from `api_output/`), keyed by an MD5 hash of the request parameters so identical requests reuse cached output.

---

## 13. Known gotchas and non-obvious behavior

- **The crossfade is a step function, not a ramp.** See §10.1 — everything in `[0, 0.5)` behaves identically to `t=0`, everything in `(0.5, 1]` behaves identically to `t=1`. Only `t=0.5` exactly is a genuine blend.
- **SELFIES token lists are truncated to the shorter molecule's length** before blending — atoms past that length in the longer molecule are simply dropped from consideration in the blend (though the whole molecule identity flips wholesale outside t=0.5, so this mostly only matters exactly at the midpoint).
- **The live crossfader does not change what you hear as a blended track** — it only cross-fades the volume of two independently, fully-rendered decks (§10.5). The molecule visualization and the audio are decoupled.
- **`make_crossfade_drums` exists but is unused** (§10.3) — don't assume drum blending happens continuously; it doesn't yet.
- **`encode.py`'s key-hash formula and `samples_2.py`'s (used by the legacy MusicVAE path) are not identical** — the live app and the original notebook can assign different keys to the same molecule. If key output looks inconsistent with the paper/notebook, check which code path produced it.
- **BPM is fixed at 124 for everything** — there's no per-molecule tempo variation; only the internal rhythm density/swing changes.
- **Determinism**: drum patterns are seeded from `md5(smiles)`, so the same molecule always produces the same drum hits — useful for debugging ("why did this change" → check if the SMILES string actually changed, e.g. after standardization).
- **`/encode` and `/mix` standardize the input SMILES first** (`rdMolStandardize`: Cleanup → FragmentParent → Uncharger) — the molecule you get back may not be byte-identical to what you typed in (salts stripped, charges neutralized), which is expected.
- **Python 3.9 is a hard requirement** for the backend venv on Apple Silicon, driven by `magenta`'s old pinned dependencies — don't "helpfully" upgrade it without checking `magenta` compatibility first.
