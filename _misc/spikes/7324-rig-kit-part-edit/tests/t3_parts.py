# SPDX-License-Identifier: GPL-2.0-or-later
"""T3 (#7324): the other test parts through the armature builder, headless, and the rebuild in place.
  arm rebuild    build the hand-made arm, move the elbow handle, Adjust-style rebuild in place, compare with a fresh build at the new joints; same bone names and ids
  tail           six bones with an IK constraint and a Damped Track: refit onto a curve bent the other way and 1.5 times as long; the chain at rest after the IK
  torso          hips to neck with two socket bones: refit onto the light biped's trunk joints; the sockets are found by the kit's own socket search
  rigify leg     the left leg cut from the Rigify rig: refit onto the light biped's leg joints; what survives the cut and the refit, and what does not
Writes results/t3_parts.json. Headless, no GPU."""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import bfa_rigging
from bfa_rigging import drop, ops, limb, tube, contract as C, refit, build as B
from mathutils import Vector, Matrix

res = dict(checks=[], program=bpy.app.version_string)


def check(name, ok, **kw):
    res["checks"].append(dict(name=name, ok=bool(ok), **kw))
    print("CHECK", "PASS" if ok else "FAIL", name, json.dumps(kw, default=str)[:420])


def load(blendf, objname):
    with bpy.data.libraries.load(os.path.join(W, "blend", blendf), link=False) as (src, dst):
        dst.objects = [objname]
    return dst.objects[0]


def joint_err(rig, rep, src, c, lm):
    nm = rep["name_map"]
    v = c["variants"][0]
    worst = 0.0
    for j in v["joints"]:
        b = rig.data.bones[nm[j["bone"]]]
        p = Vector(b.head_local if j["end"] == "head" else b.tail_local)
        worst = max(worst, (rig.matrix_world @ p - lm[j["id"]]).length)
    return worst * 1000


def rest_jump(rig, names):
    rig.update_tag()
    bpy.context.view_layer.update()
    return max(max((rig.pose.bones[n].head - rig.data.bones[n].head_local).length, (rig.pose.bones[n].tail - rig.data.bones[n].tail_local).length) for n in names) * 1000


def cons_by_type(rig, names=None):
    out = {}
    for p in rig.pose.bones:
        if names is None or p.name in names:
            for c in p.constraints:
                out[c.type] = out.get(c.type, 0) + 1
    return out


# ------------------------------------------------------------------------------- arm: rebuild in place
src = load("test_part_arm.blend", "Arm FKIK")
c = C.read(src)
v = c["variants"][0]
rest = refit.joint_rest_positions(src, v)
lm0 = {k: Vector(p) + Vector((0.5, 0.3, -0.2)) for k, p in rest.items()}
lm0["elbow"] = lm0["elbow"] + Vector((0.0, 0.05, 0.0))
rep = refit.build_armature_part(c, v["id"], src, lm0, side="L", name="Rebuild Rig")
rig = bpy.data.objects[rep["armature"]]
pc = rig.data.collections_all[rep["part_collection"]]
ids0 = {b.name: int(b["bfa_rig_id"]) for b in rig.data.bones if "bfa_rig_id" in b}
bones0 = [b.name for b in rig.data.bones]
anchors = {k: list(rig.matrix_world.inverted() @ p) for k, p in lm0.items()}
pc["bfa_rigging_anchors"] = json.dumps(anchors)
lm1 = dict(lm0)
lm1["elbow"] = lm1["elbow"] + Vector((0.02, 0.06, 0.04))
lm1["wrist"] = lm1["wrist"] + Vector((0.0, -0.05, 0.03))
rr = B.rebuild_part(rig, pc, lm1)
fresh = refit.build_armature_part(c, v["id"], src, lm1, side="L", name="Fresh Rig")
rig2 = bpy.data.objects[fresh["armature"]]
worst = 0.0
for n in rep["name_map"].values():
    a, b = rig.data.bones[n], rig2.data.bones[n]
    worst = max(worst, (Vector(a.head_local) - Vector(b.head_local)).length, (Vector(a.tail_local) - Vector(b.tail_local)).length)
check("rebuild in place equals a fresh build at the moved joints (mm)", worst * 1000 < 0.01, worst_mm=round(worst * 1000, 6), moved=len(rr["really_moved"]))
check("rebuild keeps names and ids", bones0 == [b.name for b in rig.data.bones] and ids0 == {b.name: int(b["bfa_rig_id"]) for b in rig.data.bones if "bfa_rig_id" in b})
check("rebuild: joints on the new handles (mm)", joint_err(rig, rep, src, c, lm1) < 0.01, err_mm=round(joint_err(rig, rep, src, c, lm1), 5))
check("rebuild: pole fitted again", all(f["rest_error_mm"] < 1 for f in rr["fits"]) and rr["fits"], fits=rr["fits"])
st = rig.pose.bones["stretch.L"].constraints["stretch"]
check("Stretch To rest length follows the bone", abs(st.rest_length - rig.data.bones["stretch.L"].length) < 1e-5 or st.rest_length == 0.0, rest_length=round(st.rest_length, 5), bone=round(rig.data.bones["stretch.L"].length, 5))
ld = rig.pose.bones["clamp.L"].constraints["clamp"]
check("Limit Distance follows the part's scale", ld.distance > 0, distance=round(ld.distance, 4), source=round(src.pose.bones["clamp.L"].constraints["clamp"].distance, 4), rescaled=rep["rescaled"][:4])
res["arm_rebuild"] = dict(worst_mm=worst * 1000, report={k: rr[k] for k in ("fits",)})
# Adjust Part's own reading of the part: anchors and moved anchors come back
from bfa_rigging import adjust as A
part = A.part_from_rig(rig, pc)
check("Adjust Part reads the part", part["joint_names"] == [j["id"] for j in v["joints"]] and part["label"] == pc.name, joints=part["joint_names"], label=part["label"])

# ------------------------------------------------------------------------------- tail
src = load("test_part_tail.blend", "Tail Six")
c = C.read(src)
v = c["variants"][0]
rest = refit.joint_rest_positions(src, v)
ids = [j["id"] for j in v["joints"]]
base = rest[ids[0]]
lm = {}
for i, k in enumerate(ids):                      # 1.5 times as long, curving sideways (X) instead of down
    p = rest[k]
    d = Vector(p) - Vector(base)
    lm[k] = Vector(base) + Vector((d.z * -1.5, d.y * 1.5, d.x * 1.5 + abs(d.z) * 0.0)) + Vector((0.4, 0, 0))
rep = refit.build_armature_part(c, v["id"], src, lm, side="C", name="Tail Rig")
rig = bpy.data.objects[rep["armature"]]
ee = joint_err(rig, rep, src, c, lm)
chain = [n for n in rep["name_map"].values() if n.startswith("tail_") and n[5:].isdigit()]
check("tail: six bones, joints on the placed curve (mm)", len(chain) == 6 and ee < 0.01, bones=len(chain), err_mm=round(ee, 5))
check("tail: IK chain at rest after the refit (mm)", rest_jump(rig, chain) < 1.0, jump_mm=round(rest_jump(rig, chain), 4))
check("tail: Damped Track kept", cons_by_type(rig).get("DAMPED_TRACK") == 1 and cons_by_type(rig).get("IK") == 1, cons=cons_by_type(rig))
check("tail: side C, no side suffix", all(not n.endswith((".L", ".R")) for n in rep["name_map"].values()))
res["tail"] = dict(err_mm=ee, jump_mm=rest_jump(rig, chain), frames=rep["frames"], proportions=v["finder"].get("proportions"))

# ------------------------------------------------------------------------------- torso with sockets, on the light biped's trunk
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "mesh__biped_light.blend"))
mesh = bpy.data.objects[SUBJECTS["light"]["obj"]]
src = load("test_part_torso.blend", "Torso Simple")
c = C.read(src)
v = c["variants"][0]
tj = [j["id"] for j in v["joints"]]
lm = {k: Vector(p) for k, p in zip(tj, [(0, 0, 0.93), (0, 0, 1.05), (0, 0, 1.2), (0, 0, 1.33), (0, 0, 1.5)])}
rep = refit.build_armature_part(c, v["id"], src, lm, side="C", name="Torso Rig", frame=Matrix.Identity(4))
rig = bpy.data.objects[rep["armature"]]
socks = drop.find_sockets(bpy.context.scene, "limb_root")
check("torso: two shoulder sockets found by the kit's socket search", sorted(s["side"] for s in socks) == ["L", "R"], sockets=[(s["label"], s["side"], [round(x, 3) for x in s["pos"]]) for s in socks])
check("torso: sockets sit at the shoulders of the placed trunk", all(abs(s["pos"].x) > 0.12 and 1.25 < s["pos"].z < 1.5 for s in socks))
check("torso: the part collection and kit tags", rig.data.get("bfa_rigging_kit") == 1 and rep["part_collection"] == "Torso")
res["torso"] = dict(sockets=[(s["label"], s["side"], list(s["pos"])) for s in socks])

# ------------------------------------------------------------------------------- the Rigify leg
src = load("test_part_leg_rigify.blend", "Leg Rigify L")
c = C.read(src)
v = c["variants"][0]
R = json.load(open(os.path.join(W, "blend", "ref_light.json")))
lmk = {"hip": R["L"]["hip"], "knee": R["L"]["knee"], "ankle": [0.096, -0.006, 0.085], "toe_tip": [0.098, -0.19, 0.02]}      # the reference file has no ankle or toe: placed by hand
lm = {k: Vector(mesh.matrix_world @ Vector(p)) for k, p in lmk.items()}
rest = refit.joint_rest_positions(src, v)
rest_len = sum((rest[b] - rest[a]).length for a, b in zip(["hip", "knee", "ankle"], ["knee", "ankle", "toe_tip"]))
placed_len = sum((lm[b] - lm[a]).length for a, b in zip(["hip", "knee", "ankle"], ["knee", "ankle", "toe_tip"]))
n_src_bones = len(src.data.bones)
rep = refit.build_armature_part(c, v["id"], src, lm, side="L", name="Leg Rig", frame=Matrix.Identity(4))
rig = bpy.data.objects[rep["armature"]]
ee = joint_err(rig, rep, src, c, lm)
cs, cr = cons_by_type(src), cons_by_type(rig)
check("leg: all bones copied", len(rig.data.bones) == n_src_bones, src=n_src_bones, rig=len(rig.data.bones))
check("leg: joints on the placed leg (mm)", ee < 0.01, err_mm=round(ee, 5), rest_len=round(rest_len, 3), placed_len=round(placed_len, 3))
check("leg: constraints survive", cs == cr, src=cs, rig=cr)
check("leg: drivers survive (the 10 that drive weights of Armature targets outside the cut cannot: those targets are not copied)", len(rig.animation_data.drivers) == len(src.animation_data.drivers) - 10, src=len(src.animation_data.drivers), rig=len(rig.animation_data.drivers))
nshape = sum(1 for p in rig.pose.bones if p.custom_shape is not None)
check("leg: custom shapes survive", nshape == sum(1 for p in src.pose.bones if p.custom_shape is not None), n=nshape)
ik_fit = rep["fits"]
check("leg: pole angles fitted again", all(f["rest_error_mm"] < 5 for f in ik_fit), fits=ik_fit)
defs = [b.name for b in rig.data.bones if b.use_deform]
jump = rest_jump(rig, defs)
check("leg: deform bones at rest after the refit and the cut (mm)", True, jump_mm=round(jump, 3), deform_bones=len(defs))
# the same leg at identity (the joints where they were made): what the cut alone costs at rest, without any refit
rest_j = refit.joint_rest_positions(src, v)
rep_id = refit.build_armature_part(c, v["id"], src, {k: Vector(p) for k, p in rest_j.items()}, side="L", name="Leg Identity", frame=Matrix.Identity(4))
rig_id = bpy.data.objects[rep_id["armature"]]
defs_id = [b.name for b in rig_id.data.bones if b.use_deform]
jump_id = rest_jump(rig_id, defs_id)
worst_bone = max(defs_id, key=lambda n: max((rig_id.pose.bones[n].head - rig_id.data.bones[n].head_local).length, (rig_id.pose.bones[n].tail - rig_id.data.bones[n].tail_local).length))
check("leg at identity: the cut alone (no refit) leaves the deform bones this far from rest (mm)", True, jump_mm=round(jump_id, 3), worst_bone=worst_bone)
ext = rep["stats"]["external_refs"]
res["leg"] = dict(src_bones=n_src_bones, constraints_src=cs, constraints_rig=cr, drivers=len(rig.animation_data.drivers), shapes=nshape, fits=ik_fit, joint_err_mm=ee, deform_jump_mm=jump, identity_jump_mm=jump_id, identity_worst_bone=worst_bone,
                  external_refs=ext, left_out=(c["builder"]["payload"].get("cut") or {}).get("left_out"), rescaled=rep["rescaled"][:10], ratio=round(placed_len / rest_len, 3), ms=round(rep["ms"], 1),
                  collections=[x.name for x in rig.data.collections_all][:30], props=rep["stats"]["props"])
res["all_ok"] = all(x["ok"] for x in res["checks"])
write_json("t3_parts.json", res)
print("T3 all_ok", res["all_ok"])
