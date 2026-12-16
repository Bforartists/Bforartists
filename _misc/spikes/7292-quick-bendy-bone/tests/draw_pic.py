"""Draws results/bent_pose.json (front view, x right, z up) with Pillow: mesh edges grey, plain bones blue, bendy bone curves orange, controls green.
Run with the system Python:  python tests/draw_pic.py"""
import json, os
from PIL import Image, ImageDraw, ImageFont
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
d = json.load(open(os.path.join(W, "results", "bent_pose.json")))
panels = [("rest pose", "rest"), ("plain chain, bent 60 deg", "plain"), ("converted, 3 units, controls on the same bend", "bendy_same_pose"), ("converted, only the tail control moved and turned", "bendy_tail_control_only")]
PW, PH = 420, 520
img = Image.new("RGB", (PW * len(panels), PH), "#2b2b2b")
dr = ImageDraw.Draw(img)
xs = [v[0] for k in d for v in d[k]["verts"]]; zs = [v[2] for k in d for v in d[k]["verts"]]
x0, x1, z0, z1 = min(xs), max(xs), min(zs), max(zs)
s = min((PW - 60) / (x1 - x0), (PH - 90) / (z1 - z0))
def P(i, v): return (i * PW + 30 + (v[0] - x0) * s, PH - 40 - (v[2] - z0) * s)
for i, (title, key) in enumerate(panels):
    g = d[key]
    V = g["verts"]
    for a, b in g["edges"]:
        dr.line([P(i, V[a]), P(i, V[b])], fill="#6b6b6b", width=1)
    for b in g["bones"]:
        if b["deform"] and b["curve"]:
            dr.line([P(i, p) for p in b["curve"]], fill="#e8963c", width=3)
        elif b["deform"]:
            dr.line([P(i, b["head"]), P(i, b["tail"])], fill="#6fb6e8", width=3)
        else:
            a, c = P(i, b["head"]), P(i, b["tail"])
            dr.line([a, c], fill="#9bd36a", width=3)
            dr.ellipse([a[0] - 5, a[1] - 5, a[0] + 5, a[1] + 5], outline="#9bd36a", width=2)
    dr.text((i * PW + 10, 8), title, fill="#dddddd")
os.makedirs(os.path.join(W, "screens"), exist_ok=True)
img.save(os.path.join(W, "screens", "bent_pose_front.png"))
print("saved")
