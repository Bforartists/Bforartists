"""Review test 5: bone structures a user meets that the tester did not build. Built in memory from the tester's subject files (never saved).
usage: <C1.blend> -- nd      non-deform parent above the root bone, and a non-deform helper bone between fore and hand (hand unconnected under it)
       <C1.blend> -- off     hand bone disconnected, head 50 mm off the forearm's tail
       <A.blend>  -- tworoot a second deform bone with no parent (a prop bone) next to the left hand"""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/plain-chains/review/scripts"))
from variants import *
K_ = args()[0]
arm = arm_ob(); set_active(arm); bpy.ops.object.mode_set(mode='EDIT'); eb = arm.data.edit_bones
if K_ == "nd":
    mt = eb.new("mount"); mt.head = (-0.15, 0, 1.4); mt.tail = (0, 0, 1.4); mt.use_deform = False
    eb["upper"].parent = mt; eb["upper"].use_connect = False
    hp = eb.new("helper"); hp.head = (0.58, 0, 1.4); hp.tail = (0.58, 0.06, 1.46); hp.use_deform = False; hp.parent = eb["fore"]
    eb["hand"].use_connect = False; eb["hand"].parent = hp
elif K_ == "off":
    eb["hand"].use_connect = False; eb["hand"].head = (0.58, 0.05, 1.4); eb["hand"].tail = (0.70, 0.05, 1.4)
elif K_ == "tworoot":
    pr = eb.new("Prop"); pr.head = (0.90, -0.10, 1.30); pr.tail = (0.90, -0.10, 1.55); pr.use_deform = True
bpy.ops.object.mode_set(mode='OBJECT'); upd()
for p in arm.pose.bones: p.rotation_mode = 'QUATERNION'
out = dict(kind=K_)
try:
    R, m = build("struct_" + K_)
except Exception as ex:
    out["build_error"] = repr(ex); print("STRUCT", K_, "BUILD ERROR", repr(ex)); dump(RV + "out/s5_struct_%s.json" % K_, out); raise SystemExit
S = R.S; ix = S.idx; pb = R.ob.pose.bones
out["joints"] = S.names; out["roots_in_map"] = [n for n, e in m["joints"].items() if not e["parent"]]
print("STRUCT", K_, "joints", S.names, "map roots", out["roots_in_map"], "plain_root", m.get("plain_root"))
if K_ in ("nd", "off"):
    R.map["pins"]["parts"]["base"] = ["upper"]; pinned = ["base"]; dj = ix["hand.tip"]
    targets = [(0.3, -0.4, 1.6), (0.1, -0.3, 1.2), (-0.3, -0.4, 1.5)]
    def user():
        if K_ == "nd": r_key(pb["mount"], 2, 30); pb["mount"].location = (0.0, 0.1, 0.0); r_key(pb["helper"], 0, 25); r_key(pb["fore"], 2, 40)
        else: r_key(pb["fore"], 2, 40); g_key(R, "hand", (0, 0, 0.03))
    users = [("rest", lambda: None), ("user pose" + (" (mount turned 30 and moved 100 mm, helper turned 25, elbow 40)" if K_ == "nd" else " (elbow 40, hand moved 30 mm with G)"), user)]
else:
    for k, v in FEET.items(): R.map["pins"]["parts"][k] = list(v)
    R.map["pins"]["orient"] = list(FEET_ORIENT); pinned = ["footL", "footR"]; dj = ix[AJ("LeftHand") + ".tip"]
    targets = [(0.0, -0.13, 1.65), (0.4, -0.35, 1.2), (-0.2, -0.12, 1.42)]
    def user(): r_key(pb[AJ("LeftArm")], 2, -50); r_key(pb["Prop"], 0, 40)
    users = [("rest", lambda: None), ("user pose (arm down 50, prop turned 40)", user)]
solver = R.make_solver()
out["rows"] = []
for ul, uf in users:
    zero_pose(R); uf(); upd(); sn = snap(R); mesh0 = MESH(); worst = 0.0
    try:
        for j in range(S.N):
            restore(R, sn); touch(R, solver, j, pinned); worst = max(worst, mm(MESH(), mesh0))
        terr = None
    except Exception as ex: terr = repr(ex)
    misses = []
    for t in targets:
        restore(R, sn)
        try:
            r = drag(R, solver, dj, np.array(t), pinned); misses.append(dict(target=t, rig_miss_mm=r["miss"], puppet_miss_mm=r["puppet_miss"], puppet_vs_rig_mm=r["puppet_vs_rig"]))
        except Exception as ex: misses.append(dict(target=t, error=repr(ex)))
    row = dict(start=ul, touch_worst_mesh_mm=worst, touch_error=terr, drags=misses)
    if K_ == "tworoot":
        restore(R, sn); P0 = J(R)[ix["Prop"]].copy(); r = drag(R, solver, dj, np.array(targets[1]), pinned); row["prop_moved_by_hand_drag_mm"] = float(np.linalg.norm(J(R)[ix["Prop"]] - P0) * 1e3)
        restore(R, sn); r = drag(R, solver, ix["Prop.tip"], J(R)[ix["Prop.tip"]] + np.array([0, -0.1, 0.05]), []); row["drag_prop_tip"] = dict(rig_miss_mm=r["miss"], puppet_miss_mm=r["puppet_miss"], body_moved_mm=mm(r["J1"][:ix["Prop"]], r["J0"][:ix["Prop"]]))
    out["rows"].append(row)
    print("STRUCT", K_, ul, "| touch worst %.3f mm %s | drags" % (worst, terr or ""), [(round(x.get("rig_miss_mm", -1), 2), round(x.get("puppet_vs_rig_mm", -1), 4)) if "error" not in x else x["error"] for x in misses],
          {k: v for k, v in row.items() if k in ("prop_moved_by_hand_drag_mm", "drag_prop_tip")})
dump(RV + "out/s5_struct_%s.json" % K_, out)
