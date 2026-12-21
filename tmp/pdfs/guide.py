from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import simpleSplit
c=Canvas('SAMPLES-Live-Guide.pdf',pagesize=(612,792))
c.setTitle('SAMPLES Live | A guide to molecular music and project progress')
ink='#172D42'; teal='#006D68'
def line(y,t,size=12,b=False,x=48,color=ink):
 c.setFillColor(color);c.setFont('Helvetica-Bold' if b else 'Helvetica',size);c.drawString(x,792-y,t)
def para(y,t,x=48,w=510):
 for s in simpleSplit(t,'Helvetica',12.5,w):
  line(y,s,12.5,x=x);y+=18
 return y
def page(n,label,title,lead):
 if n>1:c.showPage()
 line(47,'SAMPLES  /  LIVE                                     '+label,10,True,color=teal)
 line(97,title,28,True,color='#101820')
 para(130,lead)
 c.setStrokeColor('#B7CFCE');c.line(48,57,564,57)
 line(755,'Cernak Lab     /     Project overview                                      December 2026',10,color=teal)
 line(755,f'{n} / 3',10,True,537)
def item(y,title,t):
 line(y,title,16,True,color=teal);end=para(y+24,t);print(end)
page(1,'THE IDEA','How molecules become music','SAMPLES Live turns a description of a molecule into a piece of music. The team can already make pictures and recordings for a pair of molecules. The next goal is to let a listener control both at once with a DJ slider.')
c.drawImage('outputs/gefitinib-palbociclib/sample/structures.png',36,486,540,94)
line(325,'Five snapshots from the gefitinib to palbociclib example',11,True,color=teal)
para(351,'Read the pictures from left to right. The two ends show the starting and ending molecules. The three middle drawings show possible structures the computer selected along the way. The percentages mark slider positions, not amounts of either drug.')
item(456,'What you would hear','The music program made a separate track for each picture. In the 46-second preview, one track fades out as the next fades in. Listen for changes in the tune and the drums while the beat stays at 124 beats per minute.')
item(566,'What the example shows','The recording demonstrates how a listener could explore a change in molecular structure through sound. The transitions were arranged in advance. A live performance would let the listener pause in the middle or reverse direction at any time.')
para(685,'The middle structures are computer-generated ideas. The project has not established whether they can be made in a lab or how they would behave.')
page(2,'HOW IT WORKS','From two molecules to five tracks','The project has three main parts. One finds and draws molecules, one writes music, and one provides the controls a DJ would use. Here is how each contributes to the example.')
item(215,'1    Find a path between the molecules','Each molecule has a written shorthand that lists its atoms and how they connect. The program changes that shorthand in small steps to create many candidates. It filters out some unlikely structures and compares the remaining ones with both originals.')
para(333,'The aim is a sequence of 100 pictures, including the two originals. The program puts candidates that resemble gefitinib near one end and those that resemble palbociclib near the other. The example uses five stops along that path.')
item(439,'2    Write music for each stop','The original research code assigns musical notes to pieces of the molecular shorthand. Their order gives the melody. Properties such as molecular weight and flexibility help choose the musical key and shape the accompaniment.')
para(545,'For each picture, the music program combines five parts. A lead instrument plays the melody, bass adds low notes, chords fill out the harmony, a second instrument plays the chord notes one at a time, and drums set the rhythm.')
item(649,'3    Give the listener control','The chemistry viewer already lets a person move through the pictures. The separate DJ screen has two players and a slider between them. Connecting those controls to the same pictures and music is the main unfinished step.')
page(3,'PROJECT STATUS','What works and what remains','The team can demonstrate the idea today with a picture sequence and a recording. The next milestone is a single application where a person can choose two molecules and move between them while the music plays.')
item(211,'What has been demonstrated','The chemistry viewer can generate and display a path. The music tools produced five playable recordings and a continuous preview for the example on page 1. They can also save the individual instruments for editing.')
para(318,'All 29 automated checks for the chemistry and music tools passed. The DJ screen also passed a code check. Those checks did not test a complete live performance or a physical DJ controller.')
line(409,'What remains, in priority order',17,True,color=teal)
for y,num,t in [(443,'1','Locate or rebuild the missing connection. The DJ screen expects a background program that handles its requests. The project copy reviewed here lacks that program. Check the original project version first.'),(520,'2','Make the slider control both sound and picture. Prepare the music ahead of playback so a listener can move quickly in either direction without waiting for a new recording.'),(597,'3','Test the full experience. Try several molecule pairs, reverse direction mid-song, and listen for gaps or changes in timing. Verify the physical controls and try installing the app on another computer.')]:
 line(y,num,16,True,color=teal);print(para(y,t,77,485))
line(687,'Open research question',12,True,color=teal)
para(703,'Can listeners reliably hear which molecules are chemically similar? A listening study would help answer that question.')
c.save()
