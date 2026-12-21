"""Build new molecular figures and engineering graphics for the reconstruction.

All molecular intermediate figures are newly generated, not recovered
historical screenshots. Input structures are resolved from PubChem.
"""
from pathlib import Path
import json
import os
import sys
from urllib.request import urlopen, Request
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("MPLCONFIGDIR",str(ROOT/"tmp/pdfs/mpl"))
sys.path.insert(0,str(ROOT/"stoned_crossfade"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from rdkit import Chem
from rdkit.Chem import Draw, rdCoordGen
from rdkit.Chem.Draw import rdMolDraw2D
from chem.stoned import build_candidate_pool_adaptive
from chem.path_selection import assemble_path,slider_to_index
from chem.selfies_paths import smiles_to_selfies

ASSETS=ROOT/"output/pdf/visual_assets"
ASSETS.mkdir(parents=True,exist_ok=True)
PAIRS=[("aspirin","caffeine"),("gefitinib","palbociclib"),("morphine","codeine"),
       ("morphine","caffeine"),("sitagliptin","montelukast"),("itraconazole","voriconazole"),
       ("itraconazole","efinaconazole"),("voriconazole","efinaconazole"),("glutamine","acetylcholine")]


def fetch():
    path=ASSETS/"pubchem_inputs.json"
    saved=json.loads(path.read_text()) if path.exists() else {}
    names=sorted({n for pair in PAIRS for n in pair})
    for name in names:
        if name in saved:
            continue
        url=f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/{quote(name)}/property/IsomericSMILES/JSON"
        with urlopen(Request(url,headers={"User-Agent":"MolecularFigureBuilder/1.0"}),timeout=45) as response:
            row=json.load(response)["PropertyTable"]["Properties"][0]
        saved[name]={"smiles":row.get("SMILES",row.get("IsomericSMILES")),"cid":row["CID"],"source":url}
        path.write_text(json.dumps(saved,indent=2))
        print(f"Resolved {name}: CID {row['CID']}",flush=True)
    return saved


def draw_grid(rows,labels,destination):
    mols=[]
    for row in rows:
        mol=Chem.MolFromSmiles(row["smiles"])
        if mol is None:
            raise ValueError(row["smiles"])
        rdCoordGen.AddCoords(mol)
        mols.append(mol)
    options=rdMolDraw2D.MolDrawOptions()
    options.legendFontSize=25
    options.bondLineWidth=2.2
    picture=Draw.MolsToGridImage(mols,molsPerRow=3,subImgSize=(540,340),legends=labels,returnPNG=True,drawOptions=options)
    destination.write_bytes(picture)


def structures(inputs):
    for a,b in PAIRS:
        key=f"{a}-{b}"
        data=ASSETS/f"{key}.json"
        if data.exists():
            rows=json.loads(data.read_text())
        elif (ROOT/"outputs"/key/"checkpoints.json").exists():
            rows=json.loads((ROOT/"outputs"/key/"checkpoints.json").read_text())
            data.write_text(json.dumps(rows,indent=2))
        else:
            print(f"Generating molecular figure: {key}",flush=True)
            pool,stats,aa,bb=build_candidate_pool_adaptive(inputs[a]["smiles"],inputs[b]["smiles"],seed=42)
            path=assemble_path(pool,aa,bb,smiles_to_selfies(aa),smiles_to_selfies(bb))
            rows=[{"t":t/100,"smiles":path[slider_to_index(t)].smiles,
                   "similarity_A":path[slider_to_index(t)].similarity_A,
                   "similarity_B":path[slider_to_index(t)].similarity_B} for t in [0,25,50,75,100]]
            data.write_text(json.dumps(rows,indent=2))
        draw_grid(rows,[f"{a.title()} | t = 0","t = 0.25","t = 0.50","t = 0.75",f"{b.title()} | t = 1"],ASSETS/f"{key}.png")
    # Input-only comparison: no fictitious intermediate structures.
    rows=[{"smiles":inputs[n]["smiles"]} for n in ["aspirin","caffeine","morphine","codeine","gefitinib","palbociclib"]]
    draw_grid(rows,["Aspirin","Caffeine","Morphine","Codeine","Gefitinib","Palbociclib"],ASSETS/"parent_panel.png")
    fine=ASSETS/"gefitinib-palbociclib-fine.json"
    if fine.exists():
        rows=json.loads(fine.read_text())
    else:
        pool,stats,aa,bb=build_candidate_pool_adaptive(inputs["gefitinib"]["smiles"],inputs["palbociclib"]["smiles"],seed=42)
        path=assemble_path(pool,aa,bb,smiles_to_selfies(aa),smiles_to_selfies(bb))
        rows=[{"t":t/100,"smiles":path[slider_to_index(t)].smiles} for t in [0,45,50,55,100]]
        fine.write_text(json.dumps(rows,indent=2))
    draw_grid(rows,["Gefitinib | t = 0","t = 0.45","t = 0.50","t = 0.55","Palbociclib | t = 1"],ASSETS/"gefitinib-palbociclib-fine.png")


def base(title):
    fig,ax=plt.subplots(figsize=(10.4,3.35),dpi=170)
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")
    ax.set_title(title,loc="left",fontsize=14,fontweight="bold",color="#20323d",pad=13)
    for spine in ax.spines.values():spine.set_visible(False)
    return fig,ax


def save(fig,name):
    fig.tight_layout(pad=1.4)
    fig.savefig(ASSETS/f"{name}.png",facecolor="white")
    plt.close(fig)


def diagrams():
    for name,title,items in [
        ("pipeline","From chemical structure to listening track",["SMILES","SELFIES","Core MIDI","Layers","Warm house"]),
        ("standardization","One input graph, one declared preprocessing policy",["User input","Parse","Parent / charge","Canonical graph","Descriptors"]),
        ("generation","Generate candidates; use reference data only for calibration",["Parent A + B","SELFIES walks","Filter","Similarity select","Three checkpoints"]),
        ("provenance","Keep the chemical core and the listening interpretation distinct",["Graph","Token mapping","Protected MIDI","Performance edits","Combined WAV"]),
        ("hardware","Separate controller messages from musical notes and audio",["Z1 controls","Control mapping","Audio engine","Synth / mixer","Speakers"]),
        ("delivery","A review package that links pictures to music",["Five structures","Three WAVs","Core MIDI","Manifest","Review folder"]),
    ]:
        fig,ax=base(title)
        ax.set_xlim(0,10);ax.set_ylim(0,3);ax.axis("off")
        for i,item in enumerate(items):
            x=.15+i*2
            ax.text(x+.75,1.55,item,ha="center",va="center",fontsize=10,
                bbox=dict(boxstyle="round,pad=.8",facecolor="#edf4f3",edgecolor="#9abcb8"))
            if i<4:ax.annotate("",xy=(x+1.9,1.55),xytext=(x+1.55,1.55),arrowprops=dict(arrowstyle="->",color="#4d7972",lw=1.5))
        save(fig,name)
    fig,ax=base("124 BPM / one shared 16-step grid")
    pattern=np.zeros((5,16))
    pattern[0,[0,4,8,12]]=1;pattern[1,[4,12]]=.85
    pattern[2,[2,6,10,14]]=.55;pattern[3,[6,14]]=.4;pattern[4,[7,15]]=.25
    ax.imshow(pattern,cmap="GnBu",vmin=0,vmax=1,aspect="auto")
    ax.set_yticks(range(5),["Kick","Backbeat","Closed hat","Open hat","Percussion"])
    ax.set_xticks(range(16),[str(i+1) for i in range(16)])
    ax.set_xticks(np.arange(-.5,16,1),minor=True);ax.set_yticks(np.arange(-.5,5,1),minor=True)
    ax.grid(which="minor",color="white",linewidth=2);ax.tick_params(which="both",length=0)
    save(fig,"beat_grid")
    fig,ax=base("Five musical roles, all following one clock")
    for i,(lane,spans) in enumerate([("Melody",[(2,6),(8,6)]),("Bass",[(1,15)]),("Chords",[(0,16)]),("Arpeggio",[(4,10)]),("Drums",[(0,8),(9,7)])]):
        ax.broken_barh(spans,(4-i-.28,.56),facecolors=["#458f89","#2c6577","#a1bfc1","#76a8ad","#344b69"][i])
    ax.set_yticks(range(5),["Drums","Arpeggio","Chords","Bass","Melody"])
    ax.set_xticks([0,4,8,12,16]);ax.set_xlabel("Bars / designed arrangement")
    ax.grid(axis="x",alpha=.15);save(fig,"arrangement")
    fig,ax=base("LOW / MID / HIGH are frequency bands, not instrument tracks")
    frequency=np.geomspace(25,16000,600)
    low=1/np.sqrt(1+(frequency/250)**4)
    high=1/np.sqrt(1+(3500/frequency)**4)
    mid=np.minimum(1-low,1-high)
    for curve,label,color in [(low,"LOW - body / bass","#2c6577"),(mid,"MID - articulation","#458f89"),(high,"HIGH - detail / air","#a77b4a")]:
        ax.semilogx(frequency,curve,label=label,color=color,lw=2.5)
    ax.set_xlabel("Frequency (Hz)");ax.set_ylabel("Relative response")
    ax.legend(frameon=False,fontsize=9,loc="upper center");ax.set_ylim(0,1.28)
    ax.grid(alpha=.12);save(fig,"eq_bands")
    # Measured descriptors from the already saved generated checkpoint graphs.
    from layered_music import descriptors
    for pair in ["gefitinib-palbociclib","morphine-caffeine"]:
        rows=json.loads((ASSETS/f"{pair}.json").read_text())
        values=[descriptors(Chem.MolFromSmiles(r["smiles"])) for r in rows]
        fig,axes=plt.subplots(1,3,figsize=(10.4,3.35),dpi=170)
        for ax,name in zip(axes,["MW","TPSA","Fsp3"]):
            ax.plot([0,.25,.5,.75,1],[r[name] for r in values],"o-",color="#458f89",lw=2)
            ax.set_title(name,fontweight="bold");ax.set_xlabel("t");ax.grid(alpha=.18)
            ax.spines[["top","right"]].set_visible(False)
        fig.suptitle("Computed descriptors of the pictured path",x=.04,ha="left",fontsize=13,fontweight="bold")
        save(fig,f"descriptors_{pair}")
    encoding_path=ROOT/"outputs/morphine-caffeine/warm_house/t050_encoding.json"
    e=json.loads(encoding_path.read_text())
    fig,ax=base("Molecular core: token order is retained in the protected MIDI")
    for note in e["core_melody"]:
        ax.broken_barh([(note["step"],note["duration"]*.9)],(note["pitch"]-.35,.7),facecolors="#458f89")
    ax.set_xlabel("Sixteenth-note steps");ax.set_ylabel("MIDI pitch");ax.grid(alpha=.15)
    save(fig,"piano_roll")
    fig,ax=base("Original core and listening melody: a documented transformation")
    performance=e.get("performance_melody",[])
    core=e["core_melody"]
    ax.plot(range(len(core)),[n["pitch"] for n in core],".-",color="#9ca7b1",label="Original token pitches")
    heard=performance[:len(core)]
    ax.plot(range(len(heard)),[n["pitch"] for n in heard],".-",color="#458f89",label="Warm-house performance")
    ax.set_xlabel("Source token index");ax.set_ylabel("MIDI pitch");ax.legend(frameon=False);ax.grid(alpha=.15)
    save(fig,"melody_transform")
    import soundfile as sf
    data,sr=sf.read(ROOT/"outputs/morphine-caffeine/warm_house/t050_warm_house.wav")
    fig,ax=base("Warm-house output: rendered waveform from the current project")
    hop=500;times=np.arange(0,len(data),hop)/sr
    ax.plot(times,data[::hop,0],lw=.5,color="#458f89")
    ax.set_xlabel("Time (seconds)");ax.set_ylabel("Amplitude");ax.grid(alpha=.15)
    save(fig,"waveform")
    fig,ax=base("Control combinations and unique molecules are different counts")
    ax.axis("off")
    ax.text(.5,.67,"5 crossfade positions x 10 LOW x 10 MID x 10 HIGH",ha="center",fontsize=15,color="#344b69")
    ax.text(.5,.36,"= 5,000 control combinations",ha="center",fontsize=24,color="#458f89",fontweight="bold")
    ax.text(.5,.08,"Distinct accepted molecules must be counted separately.",ha="center",fontsize=11,color="#657580")
    save(fig,"state_space")


if __name__=="__main__":
    if "--fetch" in sys.argv:
        fetch()
    else:
        inputs=json.loads((ASSETS/"pubchem_inputs.json").read_text())
        structures(inputs)
        diagrams()
        print("Molecular figures and engineering diagrams prepared",flush=True)
