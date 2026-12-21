from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import simpleSplit
c=Canvas('SAMPLES-Live-Guide.pdf',pagesize=(612,792))
c.setTitle('SAMPLES Live | A guide to molecular music and project progress')
ink='#172D42'; teal='#006D68'
def line(y,t,size=12,b=False,x=48,color=ink):
 c.setFillColor(color);c.setFont('Helvetica-Bold' if b else 'Helvetica',size);c.drawString(x,792-y,t)
def para(y,t,x=48,w=514):
 for s in simpleSplit(t,'Helvetica',12.5,w):
  line(y,s,12.5,x=x);y+=18
 return y
def page(n,label,title,lead):
 if n>1:c.showPage()
 line(47,'SAMPLES  /  LIVE                                     '+label,10,True,color=teal)
 line(97,title,25,True,color='#101820')
 para(130,lead)
 c.setStrokeColor('#B7CFCE');c.line(48,57,564,57)
 line(755,'Cernak Lab     /     Project overview                                      December 2026',10,color=teal)
 line(755,f'{n} / 7',10,True,537)
def item(y,title,t):
 line(y,title,16,True,color=teal);end=para(y+24,t);print(end)
def block(title,body):
 global y
 line(y,title,15,True,color=teal)
 y=para(y+22,body)+23
def source(s):
 print(y-23,s)
 line(716,s,9,False,color=teal)
def start(n,label,title,lead):
 global y
 page(n,label,title,lead);y=216
start(1,'PROJECT OVERVIEW','How molecules become music','SAMPLES Live lets people explore chemistry by listening. It can already draw a sequence of molecules and produce music for selected points. The main work left is to make one slider control the pictures and sound together during playback.')
c.drawImage('outputs/gefitinib-palbociclib/sample/structures.png',36,484,540,94)
line(329,'Gefitinib and palbociclib with three computer-generated structures between them',11,True,color=teal)
y=374
block('A demonstration you can give today','Start the 46-second preview and follow the pictures from left to right. The recording begins with gefitinib. As one track fades, the next becomes louder. The final track belongs to palbociclib. All five share a steady pulse of 124 beats per minute.')
block('The meaning of the slider','The percentages mark positions in a sequence. At 50%, the computer selects one structure that shares features with both ends. The number describes where you are in the demonstration. It says nothing about drug concentration or dose.')
block('The goal for a live performance','A listener should be able to stop at the middle picture, hear its own tune, then move backward without losing the beat. The saved preview follows a fixed timeline. The desktop mixer still needs a way to play those middle tunes on demand.')
source('Example files    outputs/gefitinib-palbociclib/sample/structures.png   and   crossfade.mp3')
start(2,'PROJECT MAP','The pieces of the project','The project contains two separate screens and several tools that run behind the scenes. Each folder has a different job. The names below are the ones you will see when you open the project.')
block('cernaklabDJ   /   The original musical rules','The research notebook SAMPLES.ipynb and the file samples_2.py describe how to translate molecular information into notes. The collection in structures.sdf gives the program a reference for comparing molecular properties and assigning musical keys.')
block('stoned_crossfade   /   The chemistry viewer','The file app.py runs a screen called Streamlit. A user enters two structures, generates a sequence and moves a slider to inspect the drawings. The chem folder contains the rules for creating, comparing and choosing structures. The viewer can save pictures and a table of results.')
block('stoned_crossfade   /   The recording tools','Separate programs in the same folder take selected structures and turn them into recordings. render_layered.py makes individual instrument parts. render_pair.py creates a picture and three warm house tracks for the middle positions. These tools can run independently of the desktop mixer.')
block('samples-live-app   /   The DJ controls','The desktop window provides two music players, called decks, and a mixer. Its controls send requests to a separate program on the same computer. The interface is present in this project copy. The service it expects is missing, which prevents a complete desktop demonstration.')
source('Project map    ONBOARDING.md   /   stoned_crossfade/README.md   /   samples-live-app/src/App.tsx')
start(3,'MOLECULAR PATH','How the computer chooses the pictures','A chemical structure describes atoms and the bonds between them. The viewer works from a written version of that structure called SMILES. Many different strings can describe the same molecule, just as a walk around a ring can start at different points.')
block('1    Generate several routes','The STONED method writes each starting structure in several orders. It converts each version to SELFIES, a format designed for changing molecular descriptions one symbol at a time. The program swaps symbols in different orders to explore many routes from the first molecule to the second.')
block('2    Remove duplicates and unlikely results','The program rewrites equivalent structures in a consistent form so it can spot repeats. It rejects disconnected pieces and limits charge and ring size relative to the two originals. If there are too few candidates, it tries more combinations up to a set limit. These filters cannot establish whether a lab could make a candidate.')
block('3    Select 98 intermediate structures','The chemistry library RDKit records local patterns of atoms and bonds in a chemical fingerprint. A similarity score measures the overlap between fingerprints. The program reserves close matches near each end, selects a middle structure using both scores and fills in the gaps while favoring similar neighbors.')
block('4    Draw and save the sequence','With enough candidates, the two originals and 98 intermediates make 100 pictures. The viewer keeps the sequence in memory so moving the slider is fast. RDKit lays out the atoms on a flat page and draws their bonds. The viewer can export a five-picture strip, a full grid, a data table or a collection of individual frames.')
source('Chemistry files    chem/stoned.py   /   chem/fingerprints.py   /   chem/path_selection.py   /   app.py')
start(4,'MUSICAL RULES','How a structure becomes a melody','The music program makes two separate decisions. It chooses a musical home note from measured properties, then uses the order of the molecular symbols to create a tune. This is why two structures in the same key can sound different.')
block('Prepare a consistent starting point','The program cleans up the chemical description, selects the main fragment and removes charge where possible. It writes the result in a standard form. That standardized structure is the one the melody is designed to preserve.')
block('Choose the key from six measurements','The code adds molecular weight, a measure of preference for oily or watery surroundings, two counts of sites that can form hydrogen bonds, the area of the polar surface and the number of bonds that can rotate. It compares the total with the range in the reference collection to choose a key.')
block('Give each symbol a note','Each SELFIES symbol has an assigned distance from the home note. Reading the symbols in order gives a sequence of pitches. Each lasts half a beat. In the standard 16-bar arrangement, the program repeats the tune only when the complete sequence fits. An unfamiliar symbol or a tune too long to fit triggers an error.')
block('Keep a copy that can be read back','MIDI is an electronic score that records which notes to play and when. The program can use the original single-note melody, the key and the same symbol dictionary to reconstruct the standardized molecule. It needs that clean score. A finished recording includes other sounds and may change some lead notes.')
source('Musical rules    layered_music.py   /   standardize, property_hash, make_encoding and decode_core')
start(5,'LISTENING GUIDE','The five recordings in the example','All five structures produced the same home note, G. Their tunes differ in length and pitch order. The table shows the original note counts and the rhythm style the layered music program assigns before any performance changes.')
for i,r in enumerate([('Position','Structure','Key','Notes','Layered rhythm'),('0%','Gefitinib','G','46','Techno'),('25%','Intermediate 1','G','45','House'),('50%','Intermediate 2','G','53','Downtempo'),('75%','Intermediate 3','G','49','Techno'),('100%','Palbociclib','G','56','Techno')]):
 if i%2==0:
  c.setFillColor('#E6F3F1');c.rect(48,792-y-7,516,25,fill=1,stroke=0)
 for x,t in zip([56,142,280,342,418],r):line(y,t,11.5,i==0,x)
 y+=25
y+=20
block('The layered version keeps the original melody','Bass provides the low notes. Sustained chords give the tune harmony, an arpeggio plays chord notes in succession, and drums set the pulse. Molecular properties influence the rhythm. For example, a high count of rotatable bonds can contribute to a more uneven, swinging beat. Each part can be saved separately.')
block('The preview uses a warm house arrangement','The preview uses one dance style across all five tracks. After a two-bar introduction, the lead enters. The program guides every fourth note, starting with the first, toward the current chord and keeps nearby notes within a comfortable range. Echoes and brief dips in bass volume make room for the drums.')
block('Reading the timing','The five full tracks last about 33 seconds each. The preview overlaps shorter excerpts. About every eight seconds another tune begins to enter, so the full transition takes roughly 46 seconds.')
source('Example data    checkpoints.json   /   layered_music.py   /   warm_house.py   /   sample/crossfade.mp3')
start(6,'DESKTOP MIXER','What the DJ controls actually do','The desktop screen already contains playback and mixing instructions. They depend on a local service that supplies molecular data and audio. The following describes the instructions in the files. Live playback remains unverified.')
block('Loading a molecule','The screen checks whether the service is available using a request named /health. When the user loads a structure, /encode asks for its musical and chemical information. The deck can then show the molecule and bars representing its measured properties.')
block('Starting the music','With a single deck loaded, Play requests a recording through /mix. With both decks loaded, the screen calls /mix_crossfade at the far left for deck A and the far right for deck B. Each player loops the recording it receives. The bass, middle and treble settings travel with these requests.')
block('Moving the slider','The mixer changes the two playback levels. Halfway across, each recording receives half its full playback gain. The picture follows a separate route. After the slider rests for 0.3 seconds, the screen asks /crossfade for the structure at that position.')
block('The gap at the midpoint','In the example, the 50% structure has its own 53-note tune. Moving the desktop slider to the middle currently blends the two end recordings. It does not load that 53-note tune. A working five-position performance needs to connect the selected picture to its own audio and keep the players on the same beat.')
source('Desktop files    samples-live-app/src/api.ts   /   src/App.tsx   /   src/components/MidiLearn.tsx')
start(7,'DELIVERY PLAN','Progress and completion criteria','The project has demonstrated a recorded transition. The next deliverable is a live five-position demonstration using the same pair of molecules. The steps below define a practical way to verify it.')
block('Evidence from the current project','All 29 automated tests passed for chemistry and music. The desktop source passed its type check, which catches inconsistent data formats. For all five example structures, the original note sequence decoded back to the standardized molecule. These checks do not exercise speakers or a physical DJ controller.')
block('1    Restore the local service','The project points to a different version of cernaklabDJ from the one installed here. Check that version for the missing service before rebuilding it. This step is complete when both decks can load a molecule, display its properties and play a recording, and invalid input produces a clear message.')
block('2    Synchronize the picture and the sound','Prepare the five tracks before playback. Associate each with its picture and blend neighboring tracks on a common beat. Test the slider forward and backward. At each marked position the matching tune should play, including the 53-note midpoint. Rapid changes should leave the correct picture visible without gaps in the sound.')
block('3    Verify performance and installation','Test bass, middle and treble changes while sound is playing. Assign physical knobs and sliders to the on-screen controls, reconnect the controller and repeat the test. Finally, install on a second Mac and confirm that one launch opens the mixer, starts its service and plays a second pair of molecules.')
source('Checks    stoned_crossfade/tests   /   samples-live-app/src   /   samples-live-app/electron/main.ts')
c.save()
