"""VAR: facts about the ARP light rig that the write-back meets (written controls, constraints, drivers, limits, locks, overridden controls after a drag). headless, reads only."""
import sys, os, json
CODE = os.environ.get("PUPPET_CODE").replace("\\", "/")
for p_ in (CODE + "/solver", CODE, (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/arp/scripts")): sys.path.insert(0, p_)
import bpy, numpy as np
import puppet as pp
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; MP = A[1]
R = pp.Rig(MP, os.environ.get("TEMP")); ob = R.ob; out = {}
plan = R.plan("fk"); out["plan_fk"] = [(it[0], it[1]) if len(it) > 1 else it[0] for it in plan]
wr = sorted(set(it[0] for it in plan)); out["written_controls"] = wr
rows = []
for c in wr:
    pb = ob.pose.bones[c]
    rows.append(dict(control=c, rotation_mode=pb.rotation_mode, lock_rot=list(pb.lock_rotation), lock_loc=list(pb.lock_location),
                     constraints=[(k.type, k.name, round(k.influence, 2), k.mute) for k in pb.constraints], use_local_location=bool(R.bones[c].use_local_location), inherit_rot=bool(R.bones[c].use_inherit_rotation),
                     ik_limits=dict(x=[pb.use_ik_limit_x, round(pb.ik_min_x, 3), round(pb.ik_max_x, 3)], y=[pb.use_ik_limit_y, round(pb.ik_min_y, 3), round(pb.ik_max_y, 3)], z=[pb.use_ik_limit_z, round(pb.ik_min_z, 3), round(pb.ik_max_z, 3)]),
                     replace=R.replace_info(c)))
out["controls"] = rows
ad = ob.animation_data; drv = list(ad.drivers) if ad else []
out["n_drivers"] = len(drv); out["driver_paths"] = {}
for f in drv:
    k = f.data_path.split(".")[-1] if "constraints" in f.data_path else f.data_path.split(".")[-1]
    out["driver_paths"][k] = out["driver_paths"].get(k, 0) + 1
wrset = set(wr)
dd = []
for f in drv:
    import re
    m = re.match(r'pose\.bones\["([^"]+)"\]', f.data_path)
    b = m.group(1) if m else None
    vars_ = [(v.name, v.type, [(t.id.name if t.id else None, t.data_path or t.bone_target) for t in v.targets]) for v in f.driver.variables]
    dd.append(dict(path=f.data_path, expr=f.driver.expression, bone=b, vars=vars_[:3]))
out["drivers_on_written_controls"] = [d for d in dd if d["bone"] in wrset][:40]
out["drivers_sample"] = dd[:6]
out["drivers_on_constraint_influence"] = sum(1 for d in dd if ".influence" in d["path"])
out["scene_frame"] = bpy.context.scene.frame_current
out["shape_key_drivers"] = [m.name for m in bpy.data.meshes if m.shape_keys and m.shape_keys.animation_data and m.shape_keys.animation_data.drivers]
out["stored_switch"] = {ln: (lm["switch"]["bone"], lm["switch"]["prop"], float(ob.pose.bones[lm["switch"]["bone"]][lm["switch"]["prop"]])) for ln, lm in R.limbs.items()}
out["bone_collections_visible"] = {c.name: c.is_visible for c in ob.data.collections_all}
# after a drag: overridden / unfollowed
import scen5 as SC
B = SC.Subject("arp", R.S, R.fwd, R.up); SOLV = R.make_solver("puppet"); MM = R.K * 1e-3
R.clear_animation(); R.reset_pose("fk"); R.vl.update()
pose = R.read_pose()[0]; dj = B.j("RightHandTip"); P0, D0 = R.joint_world()
sess = pp.DragSession(R, SOLV, "fk", pinned=[]).press(pose.copy(), dj, pin_specs=[dict(joint=B.n("RightFoot"), kind="both"), dict(joint=B.n("LeftFoot"), kind="both")], locks=[], authored=False)
a = P0[dj]; FW = B.FWD; UPv = B.UP
for k in range(1, 41): sess.step(a + (0.25 * FW + 0.2 * UPv) * k / 40.0 * 1.0)
rel = sess.release()
out["after_hand_drag"] = dict(overridden=rel.get("overridden"), unfollowed=rel.get("unfollowed"), rounds_hist={str(r): sess.rounds.count(r) for r in sorted(set(sess.rounds))}, gaps_max=max(sess.gaps), changed=sorted(sess.R.changed) if hasattr(sess.R, "changed") else None)
json.dump(out, open(OUT, "w"), indent=1, default=str)
print("DONE")
