# SPDX-License-Identifier: GPL-2.0-or-later
"""T1 (#7324): the contract of the three shipped parts reproduces the old finder constants, and the armature builder at identity (the joints where they were made) rebuilds the part
exactly: bones, rolls, constraints, drivers, properties, collections, shapes, description."""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import bfa_rigging
from bfa_rigging import drop, limb, tube, contract as C, refit, build as B
from mathutils import Vector

res = dict(checks=[])


def check(name, ok, **kw):
    res["checks"].append(dict(name=name, ok=bool(ok), **kw))
    print("CHECK", "PASS" if ok else "FAIL", name, json.dumps(kw, default=str)[:300])


# ---- 1. the contract of the shipped parts gives back the old finder data and joint lists
OLD_FINDERS = {k: dict(v) for k, v in limb.FINDERS.items()}
OLD_SPECS = {k: dict(v) for k, v in tube.SPECS.items()}
ASSET = os.path.join(W, "bfa_rigging", "parts.blend")
for part in ("Part Arm", "Part Leg", "Part Spine"):
    d = drop.read_definition_from_file(ASSET, part)
    c = d["contract"]
    check("contract version/builder %s" % part, c["version"] == C.VERSION and c["builder"]["kind"] == "recipe" and d["builder"] == "recipe", kind=c["kind"], variants=[v["id"] for v in c["variants"]])
    for v in c["variants"]:
        vid = v["id"]
        fs_new, fs_old = limb.FINDERS[vid], OLD_FINDERS[vid]
        keys = set(fs_old) | set(fs_new)

        def same(x, y):
            if isinstance(x, (tuple, list)) and isinstance(y, (tuple, list)):
                return len(x) == len(y) and all(same(p, q) for p, q in zip(x, y))
            if isinstance(x, (int, float)) and isinstance(y, (int, float)):
                return abs(x - y) < 1e-9
            return x == y
        diff = {k: (fs_old.get(k), fs_new.get(k)) for k in keys if k not in ("use", "preset") and not same(fs_old.get(k), fs_new.get(k))}
        check("finder of %s equals the old constants" % vid, not diff, diff=diff)
        if vid in OLD_SPECS:
            sp_old, sp_new = OLD_SPECS[vid], tube.SPECS[vid]
            check("tube spec of %s: landmarks and elbows" % vid, sp_old["landmarks"] == sp_new["landmarks"] and sp_old["elbows"] == sp_new["elbows"], old=sp_old["landmarks"], new=sp_new["landmarks"])
    check("plug of %s" % part, d["plug"] == {"Part Arm": "limb_root,digit_root", "Part Leg": "leg_root", "Part Spine": ""}[part], plug=d["plug"])

# ---- 2. the armature builder at identity
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "test_part_arm.blend"))
src = bpy.data.objects["Arm FKIK"]
c = C.read(src)
errs, warns = C.validate(c, src.data)
check("validate the made arm contract", not errs, errors=errs, warnings=warns)
v = c["variants"][0]
rest = refit.joint_rest_positions(src, v)
lm = {k: src.matrix_world @ p for k, p in rest.items()}
n_before = len(src.data.bones)
rep = refit.build_armature_part(c, v["id"], src, lm, armature=None, side="L", name="Identity Rig", frame=None)
rig = bpy.data.objects[rep["armature"]]
check("new armature built", rig is not src and len(rig.data.bones) == n_before + 0, bones=len(rig.data.bones), expected=n_before)
worst_pos, worst_roll = 0.0, 0.0
for b in src.data.bones:
    nb = rig.data.bones[rep["name_map"][b.name]]
    worst_pos = max(worst_pos, (Vector(b.head_local) - Vector(nb.head_local)).length, (Vector(b.tail_local) - Vector(nb.tail_local)).length)
    za, zb = b.matrix_local.to_3x3().col[2], nb.matrix_local.to_3x3().col[2]
    worst_roll = max(worst_roll, math.degrees(Vector(za).angle(Vector(zb), 0.0)))
check("bones at identity: head/tail error (mm)", worst_pos * 1000 < 0.05, worst_mm=round(worst_pos * 1000, 6))
check("bones at identity: roll error (deg)", worst_roll < 0.05, worst_deg=round(worst_roll, 5))
ncs = sum(len(p.constraints) for p in src.pose.bones)
ncr = sum(len(p.constraints) for p in rig.pose.bones)
check("constraints copied", ncs == ncr, src=ncs, rig=ncr)
check("drivers copied", len(rig.animation_data.drivers) == len(src.animation_data.drivers), src=len(src.animation_data.drivers), rig=len(rig.animation_data.drivers))
check("custom property with limits", abs(rig.pose.bones["ik_hand.L"]["ik"] - 1.0) < 1e-9 and rig.pose.bones["fk_upper.L"]["note"] == "hand made", ui=rig.pose.bones["ik_hand.L"].id_properties_ui("ik").as_dict())
check("custom shapes and scale", rig.pose.bones["ik_hand.L"].custom_shape is not None and tuple(round(x, 4) for x in rig.pose.bones["ik_hand.L"].custom_shape_scale_xyz) == (0.2, 0.2, 0.2))
check("bone collections", sorted(x.name for x in rig.data.collections_all if "bfa_rigging_builder" not in x) == sorted(x.name for x in src.data.collections_all if "bfa_rig_kind" not in x), rig=[x.name for x in rig.data.collections_all])
check("colours", rig.pose.bones["ik_hand.L"].color.palette == 'THEME01' and rig.pose.bones["fk_upper.L"].color.palette == 'THEME03')
check("IK settings", rig.pose.bones["ik_fore.L"].use_ik_limit_x and abs(rig.pose.bones["ik_fore.L"].ik_max_x - math.radians(160)) < 1e-6 and rig.pose.bones["ik_fore.L"].lock_ik_y)
ik = rig.pose.bones["ik_fore.L"].constraints["IK"]
check("IK target and pole point at the new rig", ik.target == rig and ik.pole_target == rig and ik.subtarget == "ik_hand.L" and ik.pole_subtarget == "pole.L")
check("pole angle fitted: rest error < 1 mm", all(f["rest_error_mm"] < 1.0 for f in rep["fits"]) and rep["fits"], fits=rep["fits"])
pc = rig.data.collections_all[rep["part_collection"]]
check("description tags written", pc.get("bfa_rig_kind") == "arm" and pc.get("bfa_rig_side") == "L" and len([b for b in rig.data.bones if "bfa_rig_part" in b]) == 5, coll=pc.get("bfa_rig_kind"))
check("kit rig tag and part data for Adjust", rig.data.get("bfa_rigging_kit") == 1 and "bfa_rigging_fit" in pc and pc.get("bfa_rigging_builder") == "armature")
res["identity"] = dict(worst_mm=worst_pos * 1000, worst_roll_deg=worst_roll, report={k: v_ for k, v_ in rep.items() if k in ("fits", "stats", "rescaled", "frames", "ms")})
res["all_ok"] = all(x["ok"] for x in res["checks"])
write_json("t1_contract_refit.json", res)
print("T1 all_ok", res["all_ok"])
