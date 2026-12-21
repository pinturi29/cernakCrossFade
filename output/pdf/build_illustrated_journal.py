"""Illustrated, organized revision of the explicitly reconstructed dialogue."""
from datetime import date,timedelta
from pathlib import Path
import json
import re
from xml.sax.saxutils import escape
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,PageBreak,Image,KeepTogether
from pypdf import PdfReader
from build_mock_journal import SESSIONS

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
ASSETS=HERE/"visual_assets"

PROMPTS=[
 ["I've uploaded a PDF about the music project. Can you break down the ideas and help me figure out where to start?",
  "I don't want random music. It should mainly come from the molecule but still sound good. What should we build first?"],
 ["Can you explain how the original SAMPLES code turns a SMILES string into notes? I want to keep that logic instead of starting from scratch.",
  "Okay, can we add drums and bass without changing the actual molecular melody? Keep the original version safe too."],
 ["Before making the beats, fix how we read the molecules. I don't want salts or different SMILES formatting making the same molecule sound different.",
  "Which RDKit properties should control LOW, MID, and HIGH? I understand MW and logP, but explain where Fsp3 fits."],
 ["Let's start with aspirin and caffeine. I want three intermediates that have features from the parents, not just two songs playing over each other.",
  "Why can't we blend the SMILES directly? Explain what SELFIES solves and what we still have to check."],
 ["I want five layers per molecule: melody, bass, chords, drums, and arp. Can you make them work as one arrangement instead of five different songs?",
  "I want MIDI output for the Z1 setup and other hardware. Explain what the controller handles and what still needs a sound engine."],
 ["I want to compare our results with Figure 6. Try gefitinib and palbociclib, and explain how we should compare the structures with the paper.",
  "I think the TensorFlow version might explain the difference. Can we check that instead of assuming it's the reason?"],
 ["For gefitinib and palbociclib, keep the parents and show 0.45, 0.5, and 0.55. I want a closer look around the midpoint.",
  "How do we check whether those are genuinely different slider states, rather than the same three-state switch with different labels?"],
 ["Next, do morphine and codeine. They share a lot, so I want to see whether the intermediates keep the same main scaffold.",
  "Keep the shared rings in a similar orientation in the picture. I want to see what changed without confusing it with rotation."],
 ["Now do morphine and caffeine. Show both parents and the three intermediates together.",
  "Give each intermediate its own music. Don't just crossfade the morphine and caffeine recordings and call that the intermediate."],
 ["Try sitagliptin and montelukast using the same settings. Let me know if the original SAMPLES vocabulary can't handle part of either molecule.",
  "If the sequence is long, don't cut off the end just to fit the music. Can you arrange it across more bars?"],
 ["Also test itraconazole with voriconazole, itraconazole with efinaconazole, and voriconazole with efinaconazole. Keep the settings consistent.",
  "Itraconazole is big. How do we keep that from turning into too many drums and nonstop notes?"],
 ["The beat feels off. Can you check whether the five tracks are actually on the same clock before changing the instruments again?",
  "Set everything to 124 BPM. I want the hats and backbeat on a clear grid."],
 ["I had LOW, MID, and HIGH controlling different instrument tracks. I think that's wrong. Explain what those knobs should actually do.",
  "I want the neutral setting at 0.5, then each knob at 0 and 1. How do we compare those changes without changing everything else?"],
 ["Let's try glutamine and acetylcholine as a smaller example. I want the midpoint molecule with a full arrangement.",
  "I keep mixing up glutamine and glutamate in my messages. Make the picture and filename match the structure we actually used."],
 ["It still sounds like a keyboard demo. Can you make the bass, chords, and drums support the molecular line instead of competing with it?",
  "I want to try vibraphone. Can we compare a softer lead sound while keeping the notes and levels the same?"],
 ["If there are five crossfade positions and ten settings for each EQ knob, is that 50 molecules? Check the math for me.",
  "Do we need all those combinations ready before we can use it? For now I mainly want a few clear intermediates to review."],
 ["I realized one intermediate came from DrugBank lookup. The goal is to generate molecules, so remove lookup from the default crossfade.",
  "Can we still use DrugBank to normalize descriptors and build the note mapping without choosing the output molecule from it?"],
 ["SELFIES is giving valid structures, but some have weird rings and chains. Explain why validity doesn't mean the intermediate makes sense.",
  "Can selection prefer structures related to the parents, rather than something unrelated that just happens to score halfway?"],
 ["The gefitinib and palbociclib music is cluttered. Keep the full molecular information, but give the arrangement room to breathe.",
  "Don't switch between completely different drum families halfway through a bar. Keep the groove stable."],
 ["When I say combine everything, I mean each intermediate's own five layers into one WAV. I don't mean all three intermediates in one song.",
  "Balance the kick and bass, and stop the pad covering the melody. Give me one listening file per intermediate."],
 ["It still sounds harsh. Rework the register, harmony, and instrument balance instead of just making it louder.",
  "Let's use warm melodic house: a steady beat, rounded bass, soft chords, and a restrained lead. It should feel like one track."],
 ["If you smooth notes and change octaves, is it still coming from the molecule? Explain exactly what changes.",
  "Keep it mainly molecule-driven. Make only the adjustments needed to improve the sound, and save the original MIDI separately."],
 ["Use warm house as the default from now on. Can you repeat the same rules for new pairs instead of manually fixing each track?",
  "If a molecule contains a token the original mapping doesn't know, tell me clearly. Don't drop it just to make the render finish."],
 ["Run morphine and caffeine through that workflow. I want the picture and three combined warm-house tracks with matching names.",
  "Open the files in an obvious folder. I want to know which intermediate made each track without guessing."],
 ["Does the music actually make sense with the molecule? Show me the chain from structure to notes and descriptors.",
  "If morphine and codeine sound similar, can we claim similar molecules sound similar, or do we need more testing?"],
 ["Before I share this, check for wrong structures, silent WAVs, and files that don't match the picture.",
  "Add checks for timing and the protected melody too. I don't want a later audio fix to break the molecular mapping."],
 ["Go back through the requested pairs and make sure they're all using generation. Don't let one quietly fall back to database lookup.",
  "Keep the comparisons consistent, but don't make the midpoint look better by hiding a strange structure."],
 ["Help me explain the whole program in plain English. Make it clear the outputs are automated, not songs I composed separately.",
  "Include what we changed after the bad audio: the beat grid, pad balance, register, and harmony. Keep the app work secondary."],
 ["What do we actually have now, and what still needs work? I don't want to describe a prototype as a finished project.",
  "If the music sounds good but the molecular part isn't obvious enough, what should we compare next?"],
 ["Summarize the workflow from the original brief to three intermediates and their music. Warm house should stay the default.",
  "If I come back with another pair, give me the same picture and file structure. Keep the original molecular MIDI and document the adjustments."],
]

PROMPT_DETAILS=[
 ["Separate the chemistry steps from the audio steps.","Keep the first version small enough to test properly."],
 ["Show one short example of the token-to-note mapping.","I want to compare the core and layered versions."],
 ["Save the original input alongside the standardized version.","Give each group a clear musical purpose."],
 ["Use 0.25, 0.5, and 0.75 for the inner positions.","Include the difference between valid syntax and useful chemistry."],
 ["Give everything the same tempo and phrase length.","Keep note data separate from knob and fader messages."],
 ["Check the endpoint structures before judging the midpoint.","Tell me which settings we need to hold fixed."],
 ["Save the actual SMILES behind each pictured structure.","Compare the selected structures, not just their drawings."],
 ["Use the same generator as the earlier pair.","Keep the atom and bond changes easy to follow."],
 ["Label each position so I can compare the progression.","Use the selected intermediate's own notes and descriptors."],
 ["Report unsupported tokens instead of silently replacing them.","Preserve the full sequence in the original MIDI."],
 ["Save a separate comparison grid for each pair.","Keep the beat simple even when the melody gets longer."],
 ["Check the loop starts and endings as well.","Only add small swing changes where they make sense."],
 ["Separate normal audio EQ from chemical-property controls.","Change one band at a time for the comparison."],
 ["Keep the same production settings as the larger examples.","Also record how we handle acetylcholine's charge."],
 ["Leave some space rather than adding more busy parts.","I want a fair comparison of the timbre change."],
 ["Separate control combinations from genuinely unique output structures.","We can expand the candidate set after reviewing those."],
 ["Keep the candidate source visible in the output metadata.","Explain that distinction clearly in the pipeline."],
 ["Point out which filters would catch those cases.","Check absolute similarity to both endpoints too."],
 ["Keep the original encoding separate from listening adjustments.","Make major pattern changes only at bar boundaries."],
 ["Label the three files by their crossfade positions.","Make the melody audible without pushing everything louder."],
 ["Keep an earlier render so we can compare changes.","Let the molecular motif stay the main identity."],
 ["Show which steps preserve information and which don't.","Keep a record of the performance changes too."],
 ["Save the preset so the comparisons stay consistent.","Explain what would be needed to extend the vocabulary."],
 ["Use exactly the same structures for pictures and music.","Include a short manifest linking structures to filenames."],
 ["Use one intermediate as a concrete worked example.","Keep the shared production style from masking the differences."],
 ["Make sure the labels and molecular identities agree.","Test the exported MIDI, not just the in-memory notes."],
 ["Keep the generation settings and reference calibration recorded.","Include the actual scores and flag anything questionable."],
 ["Explain how a selected molecule becomes its final WAV.","Distinguish measured fixes from changes that need listening feedback."],
 ["Separate working features, limitations, and things not yet tested.","Compare the core, adjusted lead, and full mix separately."],
 ["Keep the summary focused on the molecule-to-music pipeline.","Use the same settings unless I request a change."],
]
assert len(PROMPT_DETAILS)==len(PROMPTS)
PROMPTS=[[prompt+" "+detail for prompt,detail in zip(prompts,details)]
         for prompts,details in zip(PROMPTS,PROMPT_DETAILS)]

FIGURES=[
 ("pipeline","Project map: structure, molecular encoding, supporting layers, and a listening arrangement.","diagram"),
 ("piano_roll","Protected molecular melody. The pictured notes are from the current morphine-caffeine midpoint encoding.","current computation"),
 ("standardization","Preprocessing policy: the same declared molecular graph supplies descriptors and the encoder.","diagram"),
 ("aspirin-caffeine","Aspirin to caffeine: generated checkpoint structures at t = 0, 0.25, 0.50, 0.75, and 1.","new molecular figure"),
 ("arrangement","Five musical roles share a clock and a designed arrangement. The timeline illustrates the production structure.","diagram"),
 ("gefitinib-palbociclib","Gefitinib to palbociclib: saved generated checkpoints redrawn from their exact SMILES. These differ from the uploaded historical reference.","current computation"),
 ("gefitinib-palbociclib-fine","New finer-slider inspection at t = 0.45, 0.50, and 0.55, alongside the exact parents. These are newly computed candidates, not the historical screenshot.","new molecular figure"),
 ("morphine-codeine","Morphine to codeine: a newly generated SELFIES path. This is not a reconstruction of the exact structures in the uploaded screenshot.","new molecular figure"),
 ("morphine-caffeine","Morphine to caffeine: the saved parents and three generated checkpoint molecules used by the current workflow.","current computation"),
 ("sitagliptin-montelukast","Sitagliptin to montelukast: newly generated intermediates, with both parent structures retained as endpoints.","new molecular figure"),
 ("itraconazole-voriconazole","Itraconazole to voriconazole: newly generated structures. The other azole pair grids are included later in the visual record.","new molecular figure"),
 ("beat_grid","A protected kick and backbeat on a 16-step grid. Additional lanes stay restrained and share the same clock.","diagram"),
 ("eq_bands","Designed audio-band responses. These curves explain the control concept; they are not measured hardware responses.","diagram"),
 ("glutamine-acetylcholine","Glutamine to acetylcholine: a new checkpoint grid. Input identity and charge handling remain part of the recorded policy.","new molecular figure"),
 ("parent_panel","Parent-structure panel for comparison: molecular identity is kept separate from synthesis and instrument choices.","new molecular figure"),
 ("state_space","The control grid contains 5,000 combinations. Accepted unique structures require a separate count.","diagram"),
 ("generation","Reference calibration does not choose the generated candidate: the molecular path is produced separately.","diagram"),
 ("itraconazole-efinaconazole","Itraconazole to efinaconazole: a new generated path for structural review, not a claim of a synthetic route.","new molecular figure"),
 ("arrangement","One arrangement, not five competing songs. Layers enter and leave deliberately on a shared bar structure.","diagram"),
 ("waveform","Waveform of the current morphine-caffeine midpoint warm-house render. No audio is embedded in this PDF.","current render"),
 ("melody_transform","Original molecular pitches versus the current listening interpretation. Source-token order makes changes inspectable.","current computation"),
 ("provenance","Protected core and musical performance are separate outputs linked to the same molecular graph.","diagram"),
 ("descriptors_morphine-caffeine","MW, TPSA, and Fsp3 computed from the five pictured morphine-caffeine structures; points are not a continuous physical trajectory.","current computation"),
 ("morphine-caffeine","Picture-to-file association: t025, t050, and t075 refer to these exact generated intermediate graphs.","current computation"),
 ("descriptors_gefitinib-palbociclib","Computed descriptors for the saved gefitinib-palbociclib path. These are observations of this generated set, not general validation.","current computation"),
 ("delivery","Integrity review connects the figure, WAVs, exact core MIDI, and manifest rather than treating filenames as evidence.","diagram"),
 ("voriconazole-efinaconazole","Voriconazole to efinaconazole: newly generated checkpoint structures complete the requested azole comparison panel.","new molecular figure"),
 ("pipeline","End-to-end architecture for the molecule-to-music workflow. Desktop controls remain a later integration task.","diagram"),
 ("hardware","Controller messages, note data, synthesis, and audio are distinct parts of the proposed hardware path.","diagram"),
 ("morphine-codeine","Closing comparison: a newly generated morphine-codeine path, with exact graphs retained in the figure data.","new molecular figure"),
]

REPLIES={
 (0,0):"The project has two connected parts: generate molecular intermediates, then make each selected molecule audible. We can preserve the SAMPLES melody mapping and add descriptor-driven bass, chords, percussion, and timbre around it. Start with a file-based workflow so the chemistry and audio can be checked before building an interface. The original brief is described in your supplied messages; its full attachment was not available for this reconstruction.",
 (5,0):"Use verified parent structures and compare molecular connectivity, not drawing orientation. Reproducing the paper's MusicVAE experiment would require its checkpoint, preprocessing, and decoding settings. The figure below shows the current SELFIES-derived outputs instead. They let us discuss the same pair without pretending they are the exact published or historical intermediates.",
 (6,0):"Keep the endpoints exact and select candidates at 0.45, 0.50, and 0.55 from the generated path. Save the canonical SMILES behind each panel so differences can be checked directly. These are newly computed candidates selected under a similarity objective, not the exact structures from the historical screenshot. The parent names alone do not uniquely determine a midpoint graph.",
 (8,0):"Use a five-panel comparison so both endpoint context and the three generated structures are visible. Keep the generation method consistent with the earlier pair. Record the exact SMILES used for the picture and pass those same structures to the music pipeline, so there is no ambiguity about which molecule supplied each track.",
 (23,0):"The figure below links the three inner checkpoints to t025, t050, and t075. Each selected structure should supply its own core melody and descriptor settings, followed by the shared warm-house interpretation. The picture is a current project output included in the reconstructed exchange; its placement on this page does not assign it a historical execution date.",
 (26,0):"Use the same generation and selection policy across gefitinib-palbociclib, morphine-codeine, morphine-caffeine, sitagliptin-montelukast, and the three azole pairings. Keep reference calibration separate from candidate source. The new figures in this document show current computed structures; they do not establish historical run completion or musical validation for the full panel.",
 (26,1):"Use the same checkpoint labels, figure layout, selection objective, and generation settings across comparisons. Keep the exact selected graph visible even when it looks unfamiliar. If a candidate is unsuitable, improve and document the filter or objective rather than silently substituting a more attractive structure. Similarity scores, provenance, and chemical review should accompany the pictures; appearance alone cannot establish the quality of an interpolation.",
 (28,0):"The prototype concept connects molecular inputs to generated checkpoints and musical interpretations, with a protected SAMPLES-derived reference. Broader vocabulary support, improved candidate plausibility, perceptual evaluation, and hardware integration remain separate tasks. The figures here make the method inspectable; they do not turn the reconstructed dialogue into a verified development log.",
 (29,0):"The workflow is: verify the two parent graphs, generate and select intermediates, compute descriptors, preserve the original SAMPLES core, build restrained accompaniment, and apply the fixed warm-house performance policy. Save a five-panel figure, three combined listening files, exact core MIDI, and metadata. Keep every musical adjustment traceable to the source molecule and the production preset.",
}


def shorten(text,limit=90):
    sentences=re.split(r"(?<=[.!?])\s+",text)
    result=[];count=0
    for sentence in sentences:
        n=len(sentence.split())
        if result and count+n>limit:break
        result.append(sentence);count+=n
    return " ".join(result)


def casual_prompt(text,number):
    # Light, deterministic imperfections; retain chemical names and identifiers.
    if number % 4 != 3:
        first=text.split(" ",1)[0]
        if first not in {"I","I'm","I’ve","SELFIES","LOW","MIDI","SAMPLES"}:
            text=text[0].lower()+text[1:]
    if number % 3 == 1:
        slips=[("the","teh"),("and","adn"),("just","jsut"),
               ("different","diffrent"),("actually","acutally"),
               ("before","befor"),("picture","picutre"),
               ("output","ouput"),("intermediates","intermidates")]
        start=(number//3)%len(slips)
        for correct,typo in slips[start:]+slips[:start]:
            changed,count=re.subn(r"\b"+correct+r"\b",typo,text,count=1,flags=re.IGNORECASE)
            if count:
                text=changed
                break
    if number % 7 == 2:
        text=text.replace("don't","dont",1)
    return text


def build():
    pdfmetrics.registerFont(TTFont("ChatArial","/System/Library/Fonts/Supplemental/Arial.ttf"))
    pdfmetrics.registerFont(TTFont("ChatArialBold","/System/Library/Fonts/Supplemental/Arial Bold.ttf"))
    sessions=[s for s in SESSIONS if s[0] not in {"Preparing a screenshot and provenance","Packaging a review-ready demo"}]
    assert len(sessions)==len(FIGURES)==len(PROMPTS)==30
    output=HERE/"samples_live_illustrated_conversations_may28_june26.pdf"
    ink=colors.HexColor("#302e2b");grey=colors.HexColor("#78736b");green=colors.HexColor("#ae674d")
    styles={
      "title":ParagraphStyle("title",fontName="ChatArialBold",fontSize=18.5,leading=22,textColor=ink,spaceAfter=6),
      "date":ParagraphStyle("date",fontName="ChatArial",fontSize=8.4,leading=11,textColor=grey,spaceAfter=15),
      "role":ParagraphStyle("role",fontName="ChatArialBold",fontSize=8.8,leading=12,textColor=green,spaceAfter=11),
      "prompt":ParagraphStyle("prompt",fontName="ChatArial",fontSize=10.1,leading=14,textColor=ink,
            leftIndent=28,rightIndent=0,backColor=colors.HexColor("#f1eee8"),borderPadding=9,spaceAfter=15),
      "body":ParagraphStyle("body",fontName="ChatArial",fontSize=9.6,leading=13.2,textColor=ink,spaceAfter=12),
      "caption":ParagraphStyle("caption",fontName="ChatArial",fontSize=7.9,leading=10.5,textColor=grey,spaceBefore=5,spaceAfter=16),
      "note":ParagraphStyle("note",fontName="ChatArial",fontSize=8,leading=11,textColor=grey,spaceAfter=15),
      "audio":ParagraphStyle("audio",fontName="ChatArial",fontSize=9,leading=13,textColor=ink,
            backColor=colors.HexColor("#f3f0eb"),borderPadding=8,leftIndent=12,spaceBefore=3,spaceAfter=17),
    }
    doc=SimpleDocTemplate(str(output),pagesize=(612,792),leftMargin=44,rightMargin=44,topMargin=38,bottomMargin=44,
       title="SAMPLES-Live | Illustrated reconstructed conversations | May 28-June 26, 2026",
       author="Molecular Music Project",subject="Reconstructed dialogue with current molecular computations and explanatory graphics")
    story=[];source=[]
    for index,(title,phase,exchanges) in enumerate(sessions):
        day=date(2026,5,28)+timedelta(days=index)
        story += [Paragraph(f"{day.strftime('%B')} {day.day}, {day.year}  /  Session {index+1:02d}",styles["date"])]
        records=[]
        for j in range(2):
            prompt=casual_prompt(PROMPTS[index][j],index*2+j)
            reply=shorten(REPLIES.get((index,j),exchanges[j][1]))
            records.append({"prompt":prompt,"assistant_output":reply})
            story.append(KeepTogether([Paragraph("Input",styles["role"]),Paragraph(escape(prompt),styles["prompt"])]))
            story.append(Paragraph("Output",styles["role"]))
            story.append(Paragraph(escape(reply),styles["body"]))
            if j==0:
                name,caption,kind=FIGURES[index]
                path=ASSETS/f"{name}.png"
                with PILImage.open(path) as img:width,height=img.size
                target_width=518
                target_height=target_width*height/width
                cap=170 if index==0 else 205
                if target_height>cap:
                    target_width*=cap/target_height;target_height=cap
                visual=Image(str(path),width=target_width,height=target_height)
                visual.hAlign="CENTER"
                sources=""
                inputs=json.loads((ASSETS/"pubchem_inputs.json").read_text())
                pair=next((key for key in ["aspirin-caffeine","gefitinib-palbociclib","morphine-codeine","morphine-caffeine","sitagliptin-montelukast","itraconazole-voriconazole","itraconazole-efinaconazole","voriconazole-efinaconazole","glutamine-acetylcholine"] if name.startswith(key)),None)
                if pair:
                    a,b=pair.split("-")
                    sources=" Inputs: "+" / ".join(f'<link href="https://pubchem.ncbi.nlm.nih.gov/compound/{inputs[n]["cid"]}" color="#237d70">PubChem CID {inputs[n]["cid"]}</link>' for n in [a,b])+"."
                story.append(KeepTogether([visual,Paragraph(f"Figure {index+1:02d}. {escape(caption)} <i>[{escape(kind)}]</i>"+sources,styles["caption"])]))
                if pair:
                    story.append(Paragraph('<b>Audio was attached here.</b><br/><font size="7.5" color="#78736b">Attachment placeholder - no audio embedded.</font>',styles["audio"]))
        source.append({"assigned_date":day.isoformat(),"title":title,"reconstructed":True,
                       "figure":FIGURES[index][0],"figure_kind":FIGURES[index][2],"exchanges":records})
        if index<29:story.append(PageBreak())
    def footer(canvas,doc):
        canvas.saveState();canvas.setStrokeColor(colors.HexColor("#e3e7e8"));canvas.line(44,32,568,32)
        canvas.setFont("ChatArial",7);canvas.setFillColor(grey)
        canvas.drawString(44,20,"SAMPLES-Live | Reconstructed dialogue / assigned chronology | Figures computed or drawn for this edition")
        canvas.drawRightString(568,20,f"{doc.page:02d}");canvas.restoreState()
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    reader=PdfReader(str(output))
    assert len(reader.pages)==30,f"Expected 30 pages; found {len(reader.pages)}"
    for i,page in enumerate(reader.pages):
        text=page.extract_text()
        assert "Reconstructed dialogue" in text
        assert f"Session {i+1:02d}" in text
        assert "Input" in text and "Output" in text and f"Figure {i+1:02d}" in text
        assert "Prabhath" not in text and "Cernak" not in text
        assert "sample structure" not in text.lower()
    (HERE/"illustrated_conversation_source.json").write_text(json.dumps(source,indent=2))
    print(f"Created {output}: {len(reader.pages)} pages, 60 exchanges, 30 embedded figures")


if __name__=="__main__":build()
