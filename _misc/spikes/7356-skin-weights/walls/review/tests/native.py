# What it is: today's automatic weights on the review's toe and thick sleeve shapes, for comparison (issue #7356).
# Must never: save .blend files.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
import adv
def native(v, f, bones):
    reset(); ob = mesh(v, f); arm = armature(bones)
    for o in bpy.context.view_layer.objects: o.select_set(False)
    ob.select_set(True); arm.select_set(True); bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    nm = [b[0] for b in bones if b[4]]; w = np.zeros((len(v), len(nm))); ix = {g.index: nm.index(g.name) for g in ob.vertex_groups if g.name in nm}
    for p in ob.data.vertices:
        for g in p.groups:
            if g.group in ix: w[p.index, ix[g.group]] = g.weight
    return w / np.maximum(w.sum(1, keepdims=True), 1e-9)
r = 0.08; h = 2 * r / 5
for gap in (0.3, 0.7, 1.5):
    st = 2 * r + gap * h
    v, f, lab = join([box((-0.6, -st - r, -r), (0, st + r, r), 24)] + [tube((-0.06, y, 0), (0.4, y, 0), r, 16, 24) for y in (-st, 0, st)])
    w = native(v, f, [("foot", (-0.55, 0, 0), (0, 0, 0), None, True), ("toe", (0, 0, 0), (0.38, 0, 0), "foot", True)])
    tip = np.array(v)[:, 0] > 0.2; say(case="toes today", gap=gap, middle=w[tip & (lab == 2), 1].mean(), outer=w[tip & (lab != 2), 1].mean())
R = adv.R; h = 2 * R / 6; bones = [("a", (-0.5, 0, 0), (0, 0, 0), None, True), ("b", (0, 0, 0), (0.5, 0, 0), "a", True)]
for gap in (0.3, 1.0, 2.0):
    v, f, lab = join([tube((-0.5, 0, 0), (0.5, 0, 0), R), adv.solid_sleeve(lambda x: R - 0.3 * h if x < -0.3 else R + gap * h, lambda x: R + (gap + 1.2) * h)])
    w = native(v, f, bones); x = np.array(v)[:, 0]; say(case="thick sleeve attached at the upper end, today", gap=gap, lower_sleeve=w[(lab == 1) & (x > .15), 1].mean(), skin=w[(lab == 0) & (x > .15), 1].mean())
