"""STONED-SELFIES molecular crossfade.

Accepts two arbitrary molecules (SMILES), generates a STONED chemical path
between them (SELFIES token mutation across many randomized SMILES
orderings, positioned by RDKit ECFP4/Tanimoto similarity -- see chem/stoned.py
and chem/path_selection.py), and lets you scrub a 0-100 slider across the
resulting 100-structure path (A, 98 unique intermediates, B) instantly,
since the whole path is generated once and cached.
"""
from __future__ import annotations

import io
import time
import zipfile

import pandas as pd
import streamlit as st
from rdkit.Chem import Descriptors, QED
from rdkit import Chem

from chem.depiction import draw_single, grid_image, render_path_frames
from chem.parsing import InvalidSmilesError, canonicalize, parse_smiles
from chem.path_selection import NUM_INTERMEDIATES, PATH_LENGTH, assemble_path, slider_to_index
from chem.selfies_paths import smiles_to_selfies
from chem.stoned import build_candidate_pool_adaptive

GEFITINIB = "COc1cc2ncnc(Nc3ccc(F)c(Cl)c3)c2cc1OCCCN1CCOCC1"
PALBOCICLIB = "CC(=O)c1c(C)c2cnc(Nc3ccc(N4CCNCC4)cn3)nc2n(C2CCCC2)c1=O"

st.set_page_config(page_title="STONED Molecular Crossfade", layout="wide")


def _init_state() -> None:
    st.session_state.setdefault("smiles_a", GEFITINIB)
    st.session_state.setdefault("smiles_b", PALBOCICLIB)
    st.session_state.setdefault("path_result", None)  # cached generation output
    st.session_state.setdefault("slider", 50)


_init_state()


def _molecule_panel(label: str, key: str, default: str):
    st.subheader(label)
    smiles = st.text_input(f"{label} SMILES", value=st.session_state[key], key=f"{key}_input")
    st.session_state[key] = smiles
    try:
        mol = parse_smiles(smiles)
        st.image(draw_single(canonicalize(smiles)), use_container_width=True)
        return canonicalize(smiles), None
    except InvalidSmilesError as exc:
        st.error(f"Invalid SMILES: {exc}")
        return None, str(exc)


left_col, right_col = st.columns(2)
with left_col:
    canon_a, err_a = _molecule_panel("Molecule A (left)", "smiles_a", GEFITINIB)
with right_col:
    canon_b, err_b = _molecule_panel("Molecule B (right)", "smiles_b", PALBOCICLIB)

st.divider()

gen_col1, gen_col2 = st.columns([3, 1])
with gen_col2:
    seed = st.number_input("Random seed", min_value=0, max_value=2**31 - 1, value=42, step=1)
with gen_col1:
    generate_clicked = st.button(
        "GENERATE CROSSFADE", type="primary", use_container_width=True,
        disabled=(canon_a is None or canon_b is None),
    )

if generate_clicked and canon_a and canon_b:
    status = st.status("Generating STONED chemical path...", expanded=True)
    progress_bar = st.progress(0.0)
    t0 = time.time()

    def _progress_cb(round_idx, max_rounds, unique_count, stats):
        progress_bar.progress(min(1.0, round_idx / max_rounds))
        status.write(
            f"Round {round_idx}/{max_rounds} -- {unique_count} unique candidates so far "
            f"({stats.raw_candidates} raw, {stats.invalid} invalid, {stats.duplicates} duplicate)"
        )

    try:
        pool, stats, resolved_a, resolved_b = build_candidate_pool_adaptive(
            canon_a, canon_b, seed=int(seed), min_unique=NUM_INTERMEDIATES, progress_cb=_progress_cb,
        )
        status.write(f"Candidate generation complete: {len(pool)} unique intermediates.")
        status.write("Assembling smooth 100-frame path (median + beam search)...")
        selfies_a = smiles_to_selfies(resolved_a)
        selfies_b = smiles_to_selfies(resolved_b)
        path = assemble_path(pool, resolved_a, resolved_b, selfies_a, selfies_b)
        status.write("Rendering aligned 2D depictions for all 100 frames...")
        images = render_path_frames([f.smiles for f in path])

        st.session_state["path_result"] = {
            "path": path,
            "images": images,
            "stats": stats,
            "canon_a": resolved_a,
            "canon_b": resolved_b,
            "sim_ab": path[0].similarity_B,  # A's similarity to B
            "elapsed": time.time() - t0,
        }
        st.session_state["slider"] = 50
        status.update(label=f"Done in {time.time() - t0:.1f}s.", state="complete", expanded=False)
    except ValueError as exc:
        status.update(label="Generation failed", state="error")
        st.error(str(exc))

result = st.session_state["path_result"]

if result is None:
    st.info("Enter two valid molecules and click GENERATE CROSSFADE to build the chemical path.")
    st.stop()

path = result["path"]
images = result["images"]
stats = result["stats"]

st.divider()
st.subheader("Crossfade checkpoints")
st.caption(
    "Generated structures at the five reference positions. These are algorithm outputs; "
    "an exact match to an external reference requires its intermediate SMILES."
)
checkpoint_positions = [0, 25, 50, 75, 100]
checkpoint_frames = [path[slider_to_index(t)] for t in checkpoint_positions]
for row_positions in ([0, 1, 2], [3, 4]):
    for col, checkpoint in zip(st.columns(3), row_positions):
        t = checkpoint_positions[checkpoint]
        checkpoint_frame = checkpoint_frames[checkpoint]
        with col:
            st.image(images[slider_to_index(t)], use_container_width=True)
            st.markdown(f"**t = {t / 100:g}**")
            st.code(checkpoint_frame.smiles, language=None)

st.divider()
st.markdown("### Current molecule")
st.caption(
    "Computational intermediate -- structurally valid per RDKit/SELFIES, "
    "**not** a claim of synthesizability, stability, or biological activity."
)

slider_col, img_col = st.columns([1, 1])

slider_value = st.slider(
    "A |--------------------------------------------------| B",
    min_value=0, max_value=100, value=st.session_state["slider"], step=1, key="slider",
)
idx = slider_to_index(slider_value)
frame = path[idx]

img_col.image(images[idx], use_container_width=True, caption=f"Path molecule: {idx + 1} / {PATH_LENGTH}")

m1, m2, m3 = st.columns(3)
m1.metric("Similarity to A", f"{frame.similarity_A:.3f}")
m2.metric("Similarity to B", f"{frame.similarity_B:.3f}")
m3.metric("Joint similarity", f"{frame.joint_similarity:.3f}")

st.text_input("SMILES", value=frame.smiles, disabled=True)
st.text_input("SELFIES", value=frame.selfies, disabled=True)

with st.expander("Basic descriptive properties (not used for interpolation)"):
    mol = Chem.MolFromSmiles(frame.smiles)
    d1, d2, d3 = st.columns(3)
    d1.metric("Molecular weight", f"{Descriptors.MolWt(mol):.1f}")
    d2.metric("LogP", f"{Descriptors.MolLogP(mol):.2f}")
    d3.metric("QED", f"{QED.qed(mol):.3f}")
    st.caption(
        "Structural similarity (ECFP4 / Tanimoto) is the only interpolation metric. "
        "These descriptors are informational only."
    )

with st.expander("Generation details"):
    st.write(f"Rounds run: {stats.rounds}")
    st.write(f"Raw mutation paths generated: {stats.raw_paths}")
    st.write(f"Raw molecular candidates produced: {stats.raw_candidates}")
    st.write(f"Invalid RDKit candidates discarded: {stats.invalid}")
    st.write(f"Implausible candidates discarded (disconnected / stray charge / oversized ring): {stats.implausible}")
    st.write(f"Duplicate candidates discarded: {stats.duplicates}")
    st.write(f"Unique candidates in pool: {stats.unique}")
    st.write(f"Final selected intermediates: {NUM_INTERMEDIATES} (+ 2 endpoints = {PATH_LENGTH} total)")
    st.write(f"Generation time: {result['elapsed']:.1f}s")
    for line in stats.log:
        st.text(line)

st.divider()
st.markdown("### Export")

checkpoint_grid = grid_image(
    [f.smiles for f in checkpoint_frames],
    legends=[f"t = {t / 100:g}" for t in checkpoint_positions],
    mols_per_row=3,
)
st.download_button(
    "Export five checkpoints (PNG)", data=checkpoint_grid,
    file_name="crossfade_checkpoints.png", mime="image/png",
)

export_col1, export_col2, export_col3 = st.columns(3)

df = pd.DataFrame([
    {
        "path_index": f.path_index,
        "slider_position": f.slider_position,
        "canonical_smiles": f.smiles,
        "selfies": f.selfies,
        "similarity_A": f.similarity_A,
        "similarity_B": f.similarity_B,
        "joint_similarity": f.joint_similarity,
        "progress": f.progress,
    }
    for f in path
])

with export_col1:
    st.download_button(
        "Export path CSV", data=df.to_csv(index=False).encode("utf-8"),
        file_name="stoned_crossfade_path.csv", mime="text/csv", use_container_width=True,
    )

with export_col2:
    grid = grid_image(
        [f.smiles for f in path[::5]],
        legends=[f"slider {f.slider_position}" for f in path[::5]],
    )
    st.download_button(
        "Export path grid (PNG)", data=grid, file_name="stoned_crossfade_grid.png",
        mime="image/png", use_container_width=True,
    )

with export_col3:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for f, png in zip(path, images):
            zf.writestr(f"{f.path_index:03d}_slider{f.slider_position:03d}.png", png)
    st.download_button(
        "Export all frame images (ZIP)", data=buf.getvalue(),
        file_name="stoned_crossfade_frames.zip", mime="application/zip", use_container_width=True,
    )
