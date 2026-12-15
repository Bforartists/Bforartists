# Defect (a): unclamped blend modes in scene-linear float flatten. Defect (b): flat regenerated -> re-blend.
# Run: bforartists --factory-startup -b --python t04_defects.py
import bpy, numpy as np, sys, os
sys.path.insert(0, r"D:\bfa_wt\paint-spike\src\_misc\spikes\paint-01-image-layers\cpp")
from common import make_img, set_color, build_stack
OUT = r"D:\bfa_wt\paint-spike\tmp\gpu\t04_out.txt"
def log(*a):
    s = " ".join(str(x) for x in a); print("RESULT", s, flush=True)
    open(OUT, "a").write(s + "\n")
def px(img):
    p = np.empty(img.size[0] * img.size[1] * 4, np.float32); img.pixels.foreach_get(p); return p.reshape(-1, 4)
def flat_of(layers, flt=True, name="d"):
    f = make_img(name, 4, 4, flt); set_color(f, [0, 0, 0, 0]); build_stack(f, layers)
    bpy.ops.image.bfa_layers_flatten(image=name); return px(f)[0]
IMB = dict(ADD=1, SUB=2, MUL=3, LIGHTEN=4, DARKEN=5, SCREEN=13, DIFF=18)
base = [dict(name="b", color=[6.0, 6.0, 6.0, 1.0])]
cases = [("multiply 0.5 over 6.0 (want 3.0)", "MUL", 0.5, 3.0), ("add 2.0 over 6.0 (want 8.0)", "ADD", 2.0, 8.0),
         ("subtract 8.0 from 6.0 (want -2.0)", "SUB", 8.0, -2.0), ("lighten 7.0 over 6.0 (want 7.0)", "LIGHTEN", 7.0, 7.0),
         ("darken 7.0 over 6.0 (want 6.0)", "DARKEN", 7.0, 6.0), ("difference 8.0 vs 6.0 (want 2.0)", "DIFF", 8.0, 2.0)]
ok = True
for i, (label, mode, v, want) in enumerate(cases):
    got = flat_of(base + [dict(name="t", color=[v, v, v, 1.0], blend=IMB[mode])], name="d%d" % i)[0]
    good = abs(got - want) < 1e-4; ok &= good
    log("(a)", label, "got", got, "PASS" if good else "FAIL")
# screen keeps the clamp on the blend term: cb=6 -> 1, cs=0.5 -> B = 1+0.5-0.5 = 1.0
got = flat_of(base + [dict(name="t", color=[0.5, 0.5, 0.5, 1.0], blend=IMB["SCREEN"])], name="dsc")[0]
log("(a) screen 0.5 over 6.0 (blend term clamped, want 1.0)", got, "PASS" if abs(got - 1.0) < 1e-4 else "FAIL")
# (b) flat buffer regenerated while stack hash is unchanged
f = make_img("rb", 16, 16, True); set_color(f, [0, 0, 0, 0])
build_stack(f, [dict(name="a", color=[0.25, 0.5, 0.75, 1.0])])
bpy.ops.image.bfa_layers_flatten(image="rb")
log("(b) flat after first flatten", px(f)[0].tolist())
bpy.ops.ed.undo_push(message="step A")
f.colorspace_settings.name = 'Linear Rec.709'     # drops the generated flat's pixels
f.update()
after_cs = px(f)[0].tolist()
log("(b) flat after colour space write (pixels dropped = black):", after_cs)
bpy.ops.ed.undo_push(message="step B")
bpy.ops.ed.undo(); bpy.ops.ed.redo()                # memfile undo/redo -> reflatten_all
fin = px(bpy.data.images["rb"])[0].tolist()
log("(b) flat after undo+redo (want 0.25 0.5 0.75 1.0):", fin, "PASS" if abs(fin[0] - 0.25) < 1e-4 and abs(fin[3] - 1) < 1e-4 else "FAIL")
bpy.ops.wm.quit_blender()
