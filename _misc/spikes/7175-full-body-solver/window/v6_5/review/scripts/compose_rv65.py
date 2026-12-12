"""RV65: side-by-side pictures from the window-faithful renders (g_main.py, out/<label>/png). python compose_rv65.py <review dir> <out dir> <label left> <label right> [<label 3>] -- names
Left to right with a caption strip over each panel."""
import sys, os
from PIL import Image, ImageDraw, ImageFont
RV, OUTD = sys.argv[1], sys.argv[2]; rest = sys.argv[3:]; k = rest.index("--"); labs = rest[:k]; names = rest[k + 1:]
CAP = {"v64": "v6.4", "v65": "v6.5 as delivered", "rv65": "v6.5 + review patch"}
DIRS = {"v64": "g_v64", "v65": "g_v65", "rv65": "g_rv65"}
try: font = ImageFont.truetype("segoeui.ttf", 22)
except Exception: font = ImageFont.load_default()
os.makedirs(OUTD, exist_ok=True)
for nm in names:
    ims = [Image.open(os.path.join(RV, "out", DIRS[l], "png", "%s_%s.png" % (l, nm))).convert("RGB") for l in labs]
    w = sum(i.width for i in ims) + 8 * (len(ims) - 1); h = max(i.height for i in ims) + 34
    out = Image.new("RGB", (w, h), (255, 255, 255)); d = ImageDraw.Draw(out); x = 0
    for l, i in zip(labs, ims):
        out.paste(i, (x, 34)); d.text((x + 8, 4), CAP[l], fill=(0, 0, 0), font=font); x += i.width + 8
    tag = "_".join(CAP[l].split()[0].replace(".", "") for l in labs)
    fn = os.path.join(OUTD, "rv65_%s_%s.png" % ("BEFORE_left_AFTER_right" if labs == ["v64", "rv65"] else "_".join(labs), nm)); out.save(fn); print(fn)
