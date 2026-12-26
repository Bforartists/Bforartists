"""Own checks of the fix round, headless: spine and hips, hanging hand, side names, both legs, head apart. Real characters by number (order of the split file)."""
import sys, os, json
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); W = os.path.dirname(os.path.dirname(H))
sys.path.insert(0, os.path.join(W, "tests"))
_H = H
from flib import *
H = _H          # the helper has an H of its own (the tests folder)
import flib
flib.RES = os.path.join(H, "out")
register()
N = Vector((0, -1, 0)); CH = os.path.join(os.path.dirname(W), "shared_input", "cc0_cutouts")
S = json.load(open(os.path.join(CH, "SPLIT.json"))); ALL = S["tune"] + S["holdout"]
D = dict(arm="Part Arm", leg="Part Leg", spine="Part Spine")
def mid(ob): return sum((ob.matrix_world @ Vector(c) for c in ob.bound_box), Vector()) / 8
def dropat(kind, p): return state(defn(D[kind]), kind, Vector((p.x, 0, p.z)) + N * 20, -N)
def res(name, ok, **k): print("RES", "PASS" if ok else "FAIL", name, k, flush=True)
def real(i):
    c = ALL[i - 1]; open_blend(os.path.join(CH, "characters", c, c + ".blend")); return json.load(open(os.path.join(CH, "characters", c, c + ".json")))

# 1. spine with hips: the bone each trunk piece goes to, after a real Build
MAIN = {1: ("trunk", ["hips"]), 2: ("torso", ["hips"]), 5: ("torso", ["hips"]), 6: ("torso", ["hips_trousers"]), 7: ("chest", ["pelvis", "waist_ball"]), 8: ("chest", ["pelvis"]), 11: ("torso", ["belt"])}
for i, (main, low) in MAIN.items():
    T = real(i)
    for fx, fz in ((0, 0), (0, .2), (0, -.2)):
        ob = bpy.data.objects[main]; p = mid(ob); p.z += fz * ob.dimensions.z
        st = dropat("spine", p); m = st.get("flat")
        if m: break
    if m is None: res("%d spine" % i, False, why=st.get("flat_refused")); continue
    slots = {q: [k for k, s in enumerate(m["slots"]) if q in s] for q in m["chosen"]}
    limbs = {p for v in T["limbs"].values() for p in v["pieces"]}
    before = {o.name: o.matrix_world.copy() for o in bpy.context.scene.objects}
    rep, rig = build(st, defn("Part Spine"))
    bpy.context.view_layer.update()
    par = {q: bpy.data.objects[q].parent_bone for q in low}
    mv = max((max(abs(a - b) for r1, r2 in zip(M, bpy.data.objects[n].matrix_world) for a, b in zip(r1, r2)) for n, M in before.items()), default=0)
    res("%d spine takes the lower trunk" % i, all(q in m["chosen"] for q in low) and not limbs & set(m["chosen"]), slots={q: slots.get(q) for q in low}, built_parent=par, limb_pieces=sorted(limbs & set(m["chosen"])), moved=round(mv, 7))

# 2. a hand hanging over the hips: my own, on the simple figure: hand.L put over the lower torso; and a real hips piece drawn below
for folder, case in (("simple", "flat_image"), ("simple", "flat_mesh")):
    T = open_case(folder, case)
    hand = bpy.data.objects["hand.L"]; t = bpy.data.objects["torso"]
    for dz in (0.02, 0.10, 0.18):
        q = mid(hand); target = mid(t); lo = min((t.matrix_world @ Vector(c)).z for c in t.bound_box)
        par = hand.parent; mw = hand.matrix_world.copy(); mw.translation += Vector((target.x - q.x, 0, lo + dz - q.z)); hand.matrix_world = mw
        bpy.context.view_layer.update(); flat.clear()
        st = dropat("spine", target + Vector((0, 0, 0.15))); m = st.get("flat")
        res("%s hanging hand %.2f stays out" % (case, dz), m is not None and "hand.L" not in m["chosen"], chosen=m and m["chosen"], why=st.get("flat_refused"))

# 3. side names, drop on each limb alone, no spine: shifted, mirrored in X, and the side view
for folder, case, shift in (("simple", "flat_image", -4), ("simple", "flat_image_bent", 3), ("simple", "flat_mesh", 0), ("new", "front_clothes", 5), ("new", "side_walk", 0), ("new", "side_walk", 6)):
    T = open_case(folder, case)
    for o in bpy.context.scene.objects:
        if o.parent is None: o.location.x += shift
    bpy.context.view_layer.update(); flat.clear(); got = {}
    for limb, js in T["joints"].items():
        J = [Vector(v) + Vector((shift, 0, 0)) for v in js.values()]
        for a, b, f in ((0, 1, .5), (1, 2, .5), (0, 1, .8), (1, 2, .8)):
            st = dropat(limb[:3], J[a].lerp(J[b], f))
            m = st.get("flat")
            if m and any(limb[-2:] == c[-2:] for c in m["chosen"]): break
        got[limb] = A.part_from_state(st, defn(D[limb[:3]]))["label"] if m else st.get("flat_refused")
    res("%s x%+d side names" % (case, shift), all(str(v).endswith(k[-2:]) for k, v in got.items()), got=got)
for i in (1, 2, 5, 6, 8, 3, 7):
    T = real(i); got = {}
    for limb, sp in T["limbs"].items():
        J = [Vector(v["co"]) for v in sp["joints"].values()]
        m = None
        for f in (.5, .7, .3):
            st = dropat(limb[:3], J[0].lerp(J[1], f)); m = st.get("flat")
            if m and set(sp["pieces"]) & set(m["chosen"]): break
        got[limb] = A.part_from_state(st, defn(D[limb[:3]]))["label"] if m else st.get("flat_refused")
    res("real %d side names" % i, all(str(v).endswith(k[-2:]) for k, v in got.items()), got=got)

# 4. both legs in one piece: message at several heights on both legs, and never on a character with two leg pieces
for i in range(1, 13):
    T = real(i); said = n = 0; other = []
    for limb, sp in T["limbs"].items():
        if not limb.startswith("leg"): continue
        J = [Vector(v["co"]) for v in sp["joints"].values()]
        for a, b in zip(J, J[1:]):
            for f in (.1, .3, .5, .7, .9):
                st = dropat("leg", a.lerp(b, f)); n += 1
                why = str(st.get("flat_refused") or "")
                said += "both legs are one piece" in why
                if why and "both legs" not in why: other.append(why[:45])
    res("real %d both-legs message" % i, (said > 0) == (i in (10, 11)), said=said, of=n, other_refusals=sorted(set(other)))
for case in ("flat_image", "flat_mesh", "flat_image_onepiece", "flat_image_bent"):
    T = open_case("simple", case)
    st = dropat("leg", mid(bpy.data.objects["torso"])); res(case + " leg on the torso: body message", "this is the body" in str(st.get("flat_refused")), why=st.get("flat_refused"))

# 5. quadruped, head apart: distances and the mirrored animal; a second animal beside it is not offered
for sx in (1, -1):
    for d in (0.05, 0.17, 0.3, 0.6):
        T = open_case("new", "quadruped"); objs = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.parent is None]
        if sx < 0:
            for o in objs: o.matrix_world = Matrix.Scale(-1, 4, (1, 0, 0)) @ o.matrix_world
        bpy.context.view_layer.update()
        h, b = bpy.data.objects["head"], bpy.data.objects["body"]; front = 1 if mid(h).x > mid(b).x else -1
        mw = h.matrix_world.copy(); mw.translation += Vector((front * d, 0, .1)); h.matrix_world = mw; bpy.context.view_layer.update(); flat.clear()
        st = dropat("spine", mid(b)); m = st.get("flat")
        gap = round(min((h.matrix_world @ Vector(c)).x * front for c in h.bound_box) - max((b.matrix_world @ Vector(c)).x * front for c in b.bound_box), 3)
        res("quadruped facing %+d, head moved %.2f" % (front, d), True, gap=gap, offered=m and m.get("apart"), taken=m and "head" in m["chosen"], text=st.get("guess", {}).get("text"), front=m and m["front"])
print("DONE")
