"""montage.py - stack chosen rows of compare sheets into one picture for viewing. Usage: montage.py out.png scale dir name:rows ..."""
import sys, os
from PIL import Image
out, scale, d = sys.argv[1], float(sys.argv[2]), sys.argv[3]
P = 380
parts = []
for arg in sys.argv[4:]:
    name, rows = arg.split(':')
    im = Image.open(os.path.join(d, name + '.png'))
    for r in rows:
        r = int(r)
        top = 22 + r * P if r > 0 else 0
        parts.append(im.crop((0, top, im.width, 22 + (r + 1) * P)))
W = max(p.width for p in parts); H = sum(p.height for p in parts)
sheet = Image.new('RGB', (W, H), (43, 43, 43)); y = 0
for p in parts:
    sheet.paste(p, (0, y)); y += p.height
sheet = sheet.resize((int(W * scale), int(H * scale)), Image.LANCZOS)
sheet.save(out); print(sheet.size)
