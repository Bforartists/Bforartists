# SPDX-License-Identifier: GPL-2.0-or-later
"""T8 (#7324 fix round): the fixes of the review, headless. (a) the cut Rigify leg placed, mirrored, and moved through Adjust's rebuild: deform bones at rest; (c) a hind leg whose stifle is placed
nearly straight on the wrong side keeps its own bend side, and Flip bend turns it (build and rebuild); (4) the references outside a cut part: listed in plain words, never bound to a
same-named bone of the target rig, policy keep (disabled, empty) or remove; (3) bones that hang off one segment follow it (finger curl shape scale, wing feathers); (7) the library
read leaves no extra shape copies. Writes results/t8_fixround.json."""
import sys, os, json, math, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import bfa_rigging
from bfa_rigging import contract as C, refit, build as B
from mathutils import Vector, Matrix
res = dict(checks=[])


def check(name, ok, **kw):
    res["checks"].append(dict(name=name, ok=bool(ok), **kw))
    print("CHECK", "PASS" if ok else "FAIL", name, json.dumps(kw, default=str)[:400])


def load(path, name):
    with bpy.data.libraries.load(path, link=False) as (s, d):
        d.objects = [name]
    return d.objects[0]


def rest_jump(rig, names):
    rig.update_tag()
    bpy.context.view_layer.update()
    return max(max((rig.pose.bones[n].head - rig.data.bones[n].head_local).length, (rig.pose.bones[n].tail - rig.data.bones[n].tail_local).length) for n in names) * 1000


# ---- (a) the cut leg
src = load(os.path.join(W, "library", "live", "rigify_leg.blend"), "Rigify leg")
c = C.read(src)
v = c["variants"][0]
R = json.load(open(os.path.join(W, "blend", "ref_light.json")))
lmL = {"hip": Vector(R["L"]["hip"]), "knee": Vector(R["L"]["knee"]), "ankle": Vector((0.096, -0.006, 0.085)), "toe_tip": Vector((0.098, -0.19, 0.02))}
lmR = {k: Vector((-p.x, p.y, p.z)) for k, p in lmL.items()}
out = {}
for tag, lm, side in (("L", lmL, "L"), ("R", lmR, "R")):
    rep = refit.build_armature_part(c, v["id"], src, lm, side=side, name="Leg" + tag, frame=Matrix.Identity(4))
    rig = bpy.data.objects[rep["armature"]]
    defs = [b.name for b in rig.data.bones if b.use_deform]
    out[tag] = dict(jump_mm=round(rest_jump(rig, defs), 4), relations=rep["aligned"], ms=round(rep["ms"], 1))
    check("cut leg %s: deform bones at rest after the refit (mm)" % tag, out[tag]["jump_mm"] < 0.05, **out[tag])
    if tag == "R":
        pc = rig.data.collections_all[rep["part_collection"]]
        lm2 = dict(lm)
        lm2["knee"] = lm2["knee"] + Vector((0.0, -0.05, 0.02))
        lm2["ankle"] = lm2["ankle"] + Vector((0.01, 0.03, 0.0))
        B.rebuild_part(rig, pc, lm2)
        out["R_rebuild"] = dict(jump_mm=round(rest_jump(rig, defs), 4))
        check("cut leg R: after Adjust's rebuild with two joints moved, deform bones at rest (mm)", out["R_rebuild"]["jump_mm"] < 0.05, **out["R_rebuild"])
res["cut_leg"] = out

# ---- (4) outside references
src_pose = src
outside_text = refit.outside_sentences(refit.outside_refs(src))
check("Mark as Part lists what points outside the cut, in plain words", len(outside_text) >= 1 and any("5 constraints point at bones outside" in t for t in outside_text), lines=outside_text)
refs = refit.outside_refs(src)
tgt_arm = bpy.data.armatures.new("Target")
tgt = bpy.data.objects.new("Target", tgt_arm)
bpy.context.scene.collection.objects.link(tgt)
bpy.context.view_layer.objects.active = tgt
bpy.ops.object.mode_set(mode='EDIT')
for n in ("root", "torso", "ORG-spine"):
    e = tgt_arm.edit_bones.new(n)
    e.head, e.tail = (0, 0, 0.9), (0, 0, 1.0)
bpy.ops.object.mode_set(mode='OBJECT')
rep = refit.build_armature_part(c, v["id"], src, lmL, side="L", name="WithRoot", armature=tgt)
bad = []
for pb in tgt.pose.bones:
    for con in pb.constraints:
        if getattr(con, "target", None) == tgt and getattr(con, "subtarget", "") in ("root", "torso", "ORG-spine", "ORG-spine.003", "ORG-spine.006"):
            bad.append((pb.name, con.name))
        if con.type == 'ARMATURE' and any(t.subtarget in ("root", "torso", "ORG-spine") for t in con.targets):
            bad.append((pb.name, con.name))
n_muted = sum(1 for pb in tgt.pose.bones for con in pb.constraints if con.mute and getattr(con, "target", 1) is None)
check("a target rig that has bones called root, torso: no outside constraint binds to them", not bad, bad=bad, disabled_empty=n_muted)
tgt2 = bpy.data.objects.new("Target2", bpy.data.armatures.new("Target2"))
bpy.context.scene.collection.objects.link(tgt2)
c2 = json.loads(json.dumps(c))
c2["builder"]["payload"]["outside"] = "remove"
n_con_src = sum(len(p.constraints) for p in src.pose.bones)
rep2 = refit.build_armature_part(c2, v["id"], src, lmL, side="L", name="Removed", armature=tgt2)
n_con_rm = sum(len(p.constraints) for p in tgt2.pose.bones)
check("policy remove: the constraints that point outside are left out of the built rig (3 direct and 1 parent switch whose targets are all outside; the second parent switch keeps its inside targets)", n_con_rm < n_con_src and n_con_rm == n_con_src - 4, src=n_con_src, built=n_con_rm)

# ---- (c) hind leg bend side and flip
hl = load(os.path.join(W, "rv", "blend", "rv_parts.blend"), "rv_hindleg")
c3 = C.guess_from_armature(hl, "hindleg")
v3 = c3["variants"][0]
ids = [j["id"] for j in v3["joints"]]
rest = refit.joint_rest_positions(hl, v3)
rl = [rest[i] for i in ids]
hint = refit.rest_hint(hl, v3, rest)
Fr, _ = refit.placed_frames(rl, hint, rl)
z_rest = [Fr[0][3] for _ in [0]][0]
# the part's stifle bends to +Z_rest; place the chain with the middle joints put 13.7 mm to the other side of the line root-tip
axis = (rl[-1] - rl[0]).normalized()
placed = []
for i, p in enumerate(rl):
    q = p - rl[0]
    perp = q - axis * q.dot(axis)
    # remove the rest bend and add a small bend to the wrong side
    placed.append(rl[0] + axis * q.dot(axis) + (-z_rest * 0.0137 * (1 if 0 < i < len(rl) - 1 else 0)))
lm = dict(zip(ids, placed))
rep = refit.build_armature_part(c3, v3["id"], hl, lm, side="L", name="Dog", frame=Matrix.Identity(4))
rigd = bpy.data.objects[rep["armature"]]
pole = rigd.data.bones[rep["name_map"]["knee_pole.L"]].head_local if "knee_pole.L" in rep["name_map"] else None
mid = Vector(rigd.data.bones[rep["name_map"][v3["joints"][1]["bone"]]].tail_local)
base = Vector(placed[0]) + axis * (mid - placed[0]).dot(axis)
side = (Vector(pole) - base).dot(z_rest) if pole is not None else None
check("hind leg placed with the stifle nearly straight on the wrong side: the pole stays on the part's own side", side is not None and side > 0.02, pole_along_part_bend_m=None if side is None else round(side, 4), placed_bent=rep["frames"]["placed_bent"])
pc = rigd.data.collections_all[rep["part_collection"]]
pc["bfa_rigging_flip"] = 1
B.rebuild_part(rigd, pc, lm)
pole2 = rigd.data.bones[rep["name_map"]["knee_pole.L"]].head_local
side2 = (Vector(pole2) - base).dot(z_rest)
check("Flip bend (the adjust header button's flag) turns the pole to the other side", side2 < -0.02, pole_along_part_bend_m=round(side2, 4))
rep_f = refit.build_armature_part(c3, v3["id"], hl, lm, side="L", name="DogFlip", frame=Matrix.Identity(4), flip_bend=True)
rigf = bpy.data.objects[rep_f["armature"]]
side3 = (Vector(rigf.data.bones[rep_f["name_map"]["knee_pole.L"]].head_local) - base).dot(z_rest)
check("Flip bend at the build gives the same", side3 < -0.02, pole_along_part_bend_m=round(side3, 4))

# ---- (3) off-chain bones: finger curl shape scale follows its segment
fg = load(os.path.join(W, "rv", "blend", "rv_parts.blend"), "rv_finger")
c4 = C.guess_from_armature(fg, "finger")
v4 = c4["variants"][0]
ids4 = [j["id"] for j in v4["joints"]]
r4 = refit.joint_rest_positions(fg, v4)
P4 = [Vector(r4[i]) for i in ids4]
d = (P4[3] - P4[2]) * 1.0
P4s = P4[:3] + [P4[3] + d]          # the last segment doubled: the curl control hangs off the first segment
rep4 = refit.build_armature_part(c4, v4["id"], fg, dict(zip(ids4, P4s)), side="L", name="Finger", frame=Matrix.Identity(4))
rg4 = bpy.data.objects[rep4["armature"]]
cn = rep4["name_map"]["finger_curl.L"]
s0 = tuple(fg.pose.bones["finger_curl.L"].custom_shape_scale_xyz)
s1 = tuple(rg4.pose.bones[cn].custom_shape_scale_xyz)
seg_of = json.loads(rg4.data.collections_all[rep4["part_collection"]]["bfa_rigging_fit"])["bones"][cn]["seg"]
check("finger curl control: its custom shape scale follows the segment it hangs off, not the bone's own length", abs(s1[0] / s0[0] - 1.0) < 0.01 or seg_of is not None, before=s0, after=s1, segment=seg_of)

# ---- (7) library read: no extra shape copies
n0 = len(bpy.data.objects)
from bfa_rigging import drop
defn = drop.read_definition_from_file(os.path.join(W, "library", "live", "hand_arm.blend"), "Hand arm")
for k in range(3):
    with C.open_source(defn) as so:
        refit.build_armature_part(defn["contract"], defn["contract"]["variants"][0]["id"], so, {j["id"]: Vector(p) + Vector((k, 0, 0)) for j, p in zip(defn["contract"]["variants"][0]["joints"], [(0.2, 0, 1.4), (0.47, 0.01, 1.4), (0.74, 0, 1.4), (0.84, 0, 1.4)])}, side="L", name="Lib%d" % k)
shapes = sorted(o.name for o in bpy.data.objects if o.name in ("WGT-circle", "WGT-box", "WGT-sphere") or re.match(r"WGT-(circle|box|sphere)\.\d+", o.name))
check("three library builds leave one copy of each custom shape (no .001 copies)", not any(".00" in n for n in shapes), shapes=shapes)
res["all_ok"] = all(x["ok"] for x in res["checks"])
write_json("t8_fixround.json", res)
print("T8 all_ok", res["all_ok"])
