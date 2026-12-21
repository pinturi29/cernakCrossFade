# STONED Molecular Crossfade

## Layered music for three intermediates

From the repository root:

```bash
samples_venv/bin/python stoned_crossfade/render_layered.py
```

This reads `outputs/gefitinib-palbociclib/checkpoints.json` and renders only
the t=0.25, 0.50, and 0.75 molecules. Supply `--checkpoints PATH` for another
checkpoint file, and optionally `--bpm 124 --bars 16`. Each input record
must contain `t` and `smiles`. It sonifies the supplied structures; it does
not replace or regenerate those molecular intermediates.

Outputs are in `outputs/gefitinib-palbociclib/layered_music/`:

- `t025/`, `t050/`, `t075/`: full WAV mix, multitrack MIDI, five WAV/MIDI
  stems, protected monophonic core MIDI, and complete encoding JSON.
- `reference.json`: dataset SHA-256, RDKit version, 32-token vocabulary,
  original key calibration, and p01/p05/p50/p95/p99 descriptor percentiles.
- `manifest.json`: structures, modes, beat families, tempo, durations,
  stem/master gains, and MIDI round-trip validation status.
- `three_intermediates.zip`: all three sets of music files and metadata.

The protected melody uses the original notebook's frequency-ranked SELFIES
token shifts and six-property-sum key mapping. Each token is an eighth note;
the full monophonic motif is retained and repeated only when it fits in full.
The exported `protected_core.mid`, together with the key and vocabulary,
decodes back to the standardized input structure. Arrangement modes never
retune that protected lane. This is not a claim that arbitrary mixed audio
or accompaniment MIDI can be decoded into molecules.

The other four layers implement the supplied SAMPLES-Live design brief:
bass, sustained synth chords, synth arpeggio, and General MIDI drums. Raw
RDKit descriptors are scaled to the bundled reference dataset's 5th–95th
percentiles. LOW/MID/HIGH property channels drive bass/body, articulation,
and detail. Fsp3 selects the accompaniment mode; descriptors select one of
six constrained beat families and control swing, percussion, fills, and
density. Drum variations use SHA-256 deterministic sampling; the first kick
and snare backbeats remain protected. All tracks share a 124 BPM grid.

The 16-bar musical section is approximately 31 seconds, followed by a
FluidSynth release/reverb tail. WAV stems use FatBoy; the complete mix is a
documented weighted stem sum with peak headroom, exported as 24-bit PCM.
MIDI keeps melody, bass, chords, arpeggio, and drums on separate channels.

These accompaniment rules are a new descriptor-sonification prototype,
not a reproduction of a trained MusicVAE or a perceptually validated
chemical similarity metric. Hardware, desktop UI, retrieval, and MusicVAE
are outside this music-only workflow.

Focused checks:

```bash
cd stoned_crossfade
../samples_venv/bin/python -m pytest tests/test_layered_music.py -q
```

A slider-driven molecular "crossfade" between two arbitrary molecules, built on the
STONED-SELFIES chemical-path algorithm:

> Nigam, Pollice, Krenn, dos Passos Gomes, Aspuru-Guzik, *"Beyond generative models:
> superfast traversal, optimization, novelty, exploration and discovery (STONED)
> algorithm for molecules using SELFIES"*, Chem. Sci. 2021, 12, 7079.
> Reference implementation: github.com/aspuru-guzik-group/stoned-selfies

This is a standalone application, separate from `cernaklabDJ`/`samples-live-app`
(the existing molecule-to-music DJ mixer in this repo) -- there was no natural
integration point for a chemistry slider UI into that Electron/React/FastAPI stack,
so this ships as its own Streamlit app sharing the repo's existing `samples_venv`.

## How it works

1. **Randomized SMILES sampling.** The same molecular graph has many valid SMILES
   strings depending on atom traversal order. Both endpoint molecules are
   re-serialized into several random orderings (`chem/stoned.py:randomize_smiles`).
2. **SELFIES token-swap mutation paths.** For every (random ordering of A, random
   ordering of B) pair, both are encoded to SELFIES, padded to equal token length,
   and walked from A's tokens to B's tokens one random position at a time
   (`chem/stoned.py:obtain_path`) -- the same algorithm as the official repo's
   `realize_path.py:obtain_path`. Every step decodes to a valid molecule by
   construction (SELFIES guarantees this).
3. **Fingerprint-based positioning, not token position.** Every decoded candidate is
   canonicalized, deduplicated, and scored by ECFP4/Tanimoto similarity to A and to
   B (`chem/fingerprints.py`, `chem/scoring.py`) -- *not* by how far along the
   mutation walk it was produced. This is what the spec calls "chemical similarity
   progression."
4. **Plausibility filtering.** Blind SELFIES token swapping can produce structures
   RDKit will still sanitize but no chemist would call sensible -- e.g. a ring-
   closure token pasted into the wrong context creating a bridged/caged macrocycle.
   Every candidate is rejected unless it's a single connected fragment, carries no
   formal charge beyond what A/B themselves have, and has no ring larger than the
   bigger of A's and B's own largest ring (+2 tolerance) (`chem/stoned.py:_is_plausible`).
5. **Adaptive generation.** If the candidate pool doesn't yet have >=98 unique
   plausible intermediates with reasonable coverage across the A<->B similarity
   spectrum, generation widens (more random orderings, more mutation-order tries)
   and runs again, accumulating candidates, up to a round cap. An "abundant pool"
   early exit stops escalation once the pool is comfortably oversized even if full
   bin coverage isn't hit -- two very dissimilar molecules may genuinely have no
   candidate above some similarity value, and chasing that indefinitely just burns
   time (`build_candidate_pool_adaptive`).
6. **Median selection.** The candidate maximizing STONED's two-endpoint "Joint
   Similarity" (`chem/scoring.py:joint_similarity` -- the official repo's
   `path_logP_QED.py` cubic reshaping of `mean(simA, simB) - |simA - simB|`) becomes
   the molecule at slider 50. This is the n=2 case of the paper's Equation 1.
7. **Anchored, smooth path assembly.** Index 1 and index 98 are pinned to the
   single closest-available candidate to A and to B respectively -- picked directly
   by similarity, not traded away against smoothness -- so slider~1 is genuinely
   "strongly A-like" and slider~99 "strongly B-like". Two beam searches
   (`chem/path_selection.py`) then fill in the rest: 48 frames from that A-anchor
   converging on the median, 47 from the median converging on the B-anchor,
   minimizing "distance from a target progress *grounded in the anchors' actual
   achieved similarity*" + "distance from the previous frame" + "similarity to at
   least one endpoint" (so a candidate can't win a slot just by matching the
   target *ratio* of simA:simB while being nearly unrelated to both) at every step.
8. **Aligned 2D depiction.** Each frame's RDKit coordinates are generated to match
   the *previous* frame's maximum common substructure, but only when that shared
   substructure is a large enough fraction of the molecule to be a meaningful
   anchor -- otherwise a fresh independent layout is used, since forcing alignment
   onto a tiny shared fragment produces a distorted, crossed-bond drawing even
   though the molecule itself is fine (`chem/depiction.py`). This is what makes the
   slider read as a morph rather than each structure spinning into a random
   orientation, without ever faking the underlying chemistry.

Slider 0, 50, and 100 are pinned to exact A, the exact selected median, and exact B
respectively (`chem/path_selection.py:slider_to_index`) -- all other slider values
snap to the nearest of the 100 precomputed structures.

**Generation is a one-time, cached step.** Clicking GENERATE CROSSFADE runs the
whole pipeline above once (a few seconds to ~20s depending on how much the pool
needs to widen and how many frames need rendering) and stores the 100 structures +
their pre-rendered PNGs in `st.session_state`. Moving the slider afterward is a pure
array lookup -- no chemistry runs again.

Generated structures are chemically *valid* (RDKit-sanitized) but are not claims of
synthesizability, stability, safety, or biological activity -- see the
"Computational intermediate" label in the UI.

## Project layout

```
stoned_crossfade/
  app.py                    Streamlit UI (entry point)
  chem/
    parsing.py               SMILES validation/canonicalization
    fingerprints.py           ECFP4 fingerprints + Tanimoto similarity
    selfies_paths.py          SMILES <-> SELFIES + tokenization
    stoned.py                  STONED mutation-path algorithm + adaptive pool builder
    scoring.py                 Joint similarity + progress coordinate
    path_selection.py          Median selection + beam search + slider mapping
    depiction.py                Aligned 2D rendering (PNG / grid)
  models/
    candidate.py               One pooled STONED candidate
    path_frame.py              One finalized, stored slider frame
  tests/                      pytest suite (24 tests)
  requirements.txt
```

## Running it

The repo already has a Python 3.9 virtualenv at `../samples_venv` with RDKit,
SELFIES, NumPy, and pandas pinned to the versions this app was built against.
Streamlit and pytest have been added to that same venv.

```bash
cd stoned_crossfade
../samples_venv/bin/python3.9 -m streamlit run app.py
```

Then open the URL Streamlit prints (typically http://localhost:8501).

Default inputs are gefitinib (left) and palbociclib (right) as an example pair --
paste any two valid SMILES strings to crossfade different molecules.

### Running the tests

```bash
cd stoned_crossfade
../samples_venv/bin/python3.9 -m pytest -v
```

All 24 tests pass in ~6s (the slowest, `test_full_path_assembly_invariants`, runs
the entire pipeline end-to-end on gefitinib/palbociclib and checks every hard
invariant from the spec: length 100, exact endpoints, 98 unique intermediates,
slider 0/50/100 resolve correctly, and similarity trends toward each endpoint).

### Reinstalling dependencies elsewhere

```bash
python3.9 -m venv venv
source venv/bin/activate
pip install -r stoned_crossfade/requirements.txt
```
