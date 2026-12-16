# SPDX-License-Identifier: GPL-2.0-or-later
"""Review H3: the cut Rigify leg's rest offset. Builds "Leg Rigify L" on the light biped's left leg (the builder's T3 landmarks), poses at rest, and finds the bones whose OWN
constraints move them off their rest (parent motion removed), lists those constraints and measures, for each, the rest relation between owner and target in the source and in
the built rig (orientation difference, distance, aim). Also: what the constraints that point at bones outside the cut become. Headless. -- [variant]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
import math
from bfa_rigging import contract as C, refit

bpy.ops.wm.open_mainfile(filepath=wblend("mesh__biped_light.blend"))
mesh = next(o for o in bpy.data.objects if o.type == 'MESH')


def load(blendf, objname):
    with bpy.data.libraries.load(wblend(blendf), link=False) as (src, dst):
        dst.objects = [objname]
    return dst.objects[0]


src = load("test_part_leg_rigify.blend", "Leg Rigify L")
c = C.read(src)
v = c["variants"][0]
R0 = json.load(open(wblend("ref_light.json")))
lmk = {"hip": R0["L"]["hip"], "knee": R0["L"]["knee"], "ankle": [0.096, -0.006, 0.085], "toe_tip": [0.098, -0.19, 0.02]}
lm = {k: Vector(mesh.matrix_world @ Vector(p)) for k, p in lmk.items()}


def mdelta(a, b):
    """(mm between translations, degrees between rotations) of two 4x4 matrices"""
    d = (a.translation - b.translation).length * 1000
    qa, qb = a.to_quaternion(), b.to_quaternion()
    ang = math.degrees(qa.rotation_difference(qb).angle)
    ang = min(ang, 360 - ang)
    return d, ang


def rest_analysis(rig):
    rig.update_tag(); bpy.context.view_layer.update()
    out = {}
    for pb in rig.pose.bones:
        b = rig.data.bones[pb.name]
        tot = mdelta(pb.matrix, b.matrix_local)
        tail = (pb.tail - b.tail_local).length * 1000
        if pb.parent is not None:
            pl = pb.parent.matrix.inverted() @ pb.matrix
            rl = b.parent.matrix_local.inverted() @ b.matrix_local
            own = mdelta(pl, rl)
            # what the parent motion alone would give: parent pose @ rest local
        else:
            own = tot
        out[pb.name] = dict(total_mm=round(tot[0], 3), total_deg=round(tot[1], 3), tail_mm=round(tail, 3), own_mm=round(own[0], 3), own_deg=round(own[1], 3), deform=b.use_deform,
                            parent=pb.parent.name if pb.parent else "", cons=[(cc.type, cc.name, getattr(cc, "subtarget", ""), getattr(cc, "owner_space", ""), getattr(cc, "target_space", ""),
                                                                               round(cc.influence, 3), cc.mute, cc.is_valid) for cc in pb.constraints])
    return out


def relation(rig, owner, con):
    """the rest relation a constraint relies on, in armature space: orientation difference owner vs target (deg), head distance (mm), aim of owner Y at the target point (deg)"""
    bones = rig.data.bones
    sub = getattr(con, "subtarget", "")
    if con.type == 'IK':
        sub = con.subtarget
    if sub not in bones or owner not in bones:
        return None
    o, t = bones[owner], bones[sub]
    ht = getattr(con, "head_tail", 0.0)
    tp = Vector(t.head_local).lerp(Vector(t.tail_local), ht)
    rot = math.degrees(o.matrix_local.to_quaternion().rotation_difference(t.matrix_local.to_quaternion()).angle)
    aimv = tp - Vector(o.head_local)
    aim = math.degrees(Vector(o.matrix_local.col[1][:3]).angle(aimv, 0.0)) if aimv.length > 1e-9 else 0.0
    out = dict(rot_deg=round(min(rot, 360 - rot), 4), head_to_target_mm=round((tp - Vector(o.head_local)).length * 1000, 3),
               tail_to_target_mm=round((tp - Vector(o.tail_local)).length * 1000, 3), aim_deg=round(aim, 4))
    if con.type == 'IK':
        out["target_head_to_owner_tail_mm"] = round((Vector(t.head_local) - Vector(o.tail_local)).length * 1000, 3)
    return out


def build(name, lm_, **kw):
    rep = refit.build_armature_part(c, v["id"], src, lm_, side="L", name=name, frame=Matrix.Identity(4), **kw)
    return bpy.data.objects[rep["armature"]], rep


res = {}
rig, rep = build("Leg Rig", lm)
A = rest_analysis(rig)
defs = [n for n, d in A.items() if d["deform"]]
res["placed"] = dict(worst_deform_mm=max(max(A[n]["total_mm"], A[n]["tail_mm"]) for n in defs), worst_deform=max(defs, key=lambda n: max(A[n]["total_mm"], A[n]["tail_mm"])),
                     worst_any_mm=max(max(d["total_mm"], d["tail_mm"]) for d in A.values()), worst_deform_deg=max(A[n]["total_deg"] for n in defs),
                     worst_deform_deg_bone=max(defs, key=lambda n: A[n]["total_deg"]), deform_bones=len(defs),
                     deform_over_1mm=sum(1 for n in defs if max(A[n]["total_mm"], A[n]["tail_mm"]) > 1.0),
                     worst_nondeform_ctl_mm={n: max(d["total_mm"], d["tail_mm"]) for n, d in A.items() if not d["deform"] and not n.startswith(("MCH", "ORG", "VIS")) and max(d["total_mm"], d["tail_mm"]) > 0.5})
# the same leg built into an armature that already has bones named root and torso (as a Rigify target rig would): what the outside references bind to
tgt_arm = bpy.data.armatures.new("Target With Root")
tgt = bpy.data.objects.new("Target With Root", tgt_arm)
bpy.context.scene.collection.objects.link(tgt)
bpy.context.view_layer.objects.active = tgt
bpy.ops.object.mode_set(mode='EDIT')
for bn, h, t in (("root", (0, 0, 0), (0, 0.3, 0)), ("torso", (0, 0.1, 1.0), (0, 0.1, 1.2))):
    e = tgt_arm.edit_bones.new(bn)
    e.head, e.tail = h, t
bpy.ops.object.mode_set(mode='OBJECT')
rig_t, rep_t = build("Leg Into Root", lm, armature=tgt)
bound = []
for pb in rig_t.pose.bones:
    for cc in pb.constraints:
        tg = [getattr(cc, "subtarget", "")] + ([t.subtarget for t in cc.targets] if cc.type == 'ARMATURE' else [])
        if any(x in ("root", "torso") for x in tg):
            bound.append(dict(owner=pb.name, con=cc.name, type=cc.type, targets=[x for x in tg if x], is_valid=cc.is_valid))
res["into_rig_with_root"] = bound
# the bones whose own constraints move them (relative to their parent)
own = {n: d for n, d in A.items() if d["own_mm"] > 0.05 or d["own_deg"] > 0.05}
res["own_movers"] = own
# relation of every constraint of those bones, source vs built
nm = rep["name_map"]
inv = {b: a for a, b in nm.items()}
rel = []
for n, d in own.items():
    sname = inv.get(n, n)
    for con_b, con_s in zip(rig.pose.bones[n].constraints, src.pose.bones[sname].constraints):
        rs = relation(src, sname, con_s)
        rb = relation(rig, n, con_b)
        rel.append(dict(owner=n, con=con_b.name, type=con_b.type, space=(getattr(con_b, "owner_space", ""), getattr(con_b, "target_space", "")), target=getattr(con_b, "subtarget", ""),
                        source=rs, built=rb, use_offset=getattr(con_b, "use_offset", None), mix=getattr(con_b, "mix_mode", None)))
res["relations"] = rel
# the identity build (own joints): the cut alone
rest_j = refit.joint_rest_positions(src, v)
rig_i, rep_i = build("Leg Identity", {k: Vector(p) for k, p in rest_j.items()})
A_id = rest_analysis(rig_i)
res["identity"] = dict(worst_deform_mm=max(max(A_id[n]["total_mm"], A_id[n]["tail_mm"]) for n in A_id if A_id[n]["deform"]))
# a uniform scale of the rest joints (shape unchanged): does a similarity transform keep the rest?
cen = rest_j["hip"]
rig_s, rep_s = build("Leg Scaled", {k: Matrix.Translation((0.5, 0, 0)) @ (cen + (Vector(p) - cen) * 0.9) for k, p in rest_j.items()})
As = rest_analysis(rig_s)
res["uniform_scale_0_9"] = dict(worst_deform_mm=max(max(As[n]["total_mm"], As[n]["tail_mm"]) for n in As if As[n]["deform"]))
# external references: what the constraints that point outside the cut became
ext = []
for pb in rig.pose.bones:
    for cc in pb.constraints:
        st = getattr(cc, "subtarget", "")
        if st and st not in rig.data.bones:
            ext.append(dict(owner=pb.name, con=cc.name, type=cc.type, subtarget=st, is_valid=cc.is_valid, mute=cc.mute, influence=cc.influence))
        if cc.type == 'ARMATURE':
            for t in cc.targets:
                if t.subtarget and t.subtarget not in rig.data.bones:
                    ext.append(dict(owner=pb.name, con=cc.name, type=cc.type, subtarget=t.subtarget, is_valid=cc.is_valid))
res["external_constraints"] = ext
dext = []
for fc in (rig.animation_data.drivers if rig.animation_data else []):
    for var in fc.driver.variables:
        for t in var.targets:
            import re
            m = re.search(r'pose\.bones\["([^"]+)"\]', t.data_path or "")
            bn = (m.group(1) if m else "") or t.bone_target
            if bn and bn not in rig.data.bones:
                dext.append(dict(path=fc.data_path, var=var.name, bone=bn, valid=fc.driver.is_valid))
res["external_drivers"] = dext
res["driver_valid"] = dict(valid=sum(1 for fc in rig.animation_data.drivers if fc.driver.is_valid), total=len(rig.animation_data.drivers))
res["report_external_refs"] = rep["stats"]["external_refs"]
write_json(os.environ.get("H3OUT", "h3_leg.json"), res)
print("PLACED", json.dumps(res["placed"]))
print("IDENTITY", res["identity"], "SCALED", res["uniform_scale_0_9"])
for n, d in sorted(own.items(), key=lambda kv: -kv[1]["own_mm"]):
    print("OWN", n, d["own_mm"], d["own_deg"], d["total_mm"], d["cons"])
for r in rel:
    print("REL", r["owner"], r["type"], r["space"], r["target"], "src", r["source"], "built", r["built"])
print("EXT", ext)
print("DEXT", dext[:10], len(dext), res["driver_valid"])
