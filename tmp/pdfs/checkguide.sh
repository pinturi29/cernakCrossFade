samples_venv/bin/python tmp/pdfs/detail.py
pdftoppm -scale-to 360 -png SAMPLES-Live-Guide.pdf tmp/pdfs/check 2>/dev/null
samples_venv/bin/python - <<'PY'
from PIL import Image
o=Image.new('RGB',(1120,730),'#cccccc')
for i in range(7):o.paste(Image.open('tmp/pdfs/check-%d.png'%(i+1)),(280*(i%4),365*(i//4)))
o.save('tmp/pdfs/all.png')
PY
