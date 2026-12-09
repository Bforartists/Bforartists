"""Live check on the opened sky rig: rotate / move a control, evaluate, report which meshes (and how far) move. Everything restored; nothing saved."""
import bpy, sys, json, math
sys.path.insert(0, "D:/bfa_spikes_work/7171-measure/per_rig/sky/code")
import rigload, numpy as np
rigload.open_rig("sky")
rig = rigload.find_armature(None)
meshes = [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)]
print("meshes bound", len(meshes))
dg = bpy.context.evaluated_depsgraph_get()
def positions():
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); out = {}
    for o in meshes:
        e = o.evaluated_get(dg); me = e.to_mesh()
        a = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", a); out[o.name] = a.reshape(-1, 3).copy() if True else None
        e.to_mesh_clear()
    return out
def moved(base, cur, thr=1e-4):
    r = {}
    for k in base:
        d = np.linalg.norm(cur[k] - base[k], axis=1); n = int((d > thr).sum())
        if n: r[k] = (n, round(float(d.max()), 3))
    return r
pb = rig.pose.bones
def setprop(bone, key, v):
    pb[bone][key] = v; rig.update_tag()
def test(label, ctrl, kind="rot", axis=0, amt=0.3, props=()):
    old = [(b, k, pb[b][k]) for b, k, v in props]
    for b, k, v in props: setprop(b, k, v)
    base = positions()
    p = pb[ctrl]
    if kind == "rot":
        sv = tuple(p.rotation_euler); e = list(sv); e[axis] += amt; p.rotation_euler = e
    else:
        sv = tuple(p.location); l = list(sv); l[axis] += amt; p.location = l
    cur = positions()
    if kind == "rot": p.rotation_euler = sv
    else: p.location = sv
    for b, k, v in old: setprop(b, k, v)
    r = moved(base, cur)
    print("TEST %-62s -> %d meshes move: %s" % (label, len(r), json.dumps(r)[:900]))
    return r
res = {}
# truth question for hips joint
for c in ("torso", "torso_assistant", "hips", "spine1", "master"):
    res["rotX %s default" % c] = test("rotX 0.3 %s (file default switches)" % c, c)
res["hips w/ hinge 0"] = test("rotX 0.3 hips with hips.hinge=0", "hips", props=[("hips", "hinge", 0.0)])
res["torso w/ hinge 0"] = test("rotX 0.3 torso with hips.hinge=0", "torso", props=[("hips", "hinge", 0.0)])
# legs: FK dead in default, live after flipping IK
res["FK_thigh.L default"] = test("rotX 0.3 FK_thigh.L (legs IK on, default)", "FK_thigh.L")
res["FK_thigh.L IK=0"] = test("rotX 0.3 FK_thigh.L with IK_foot.L IK=0", "FK_thigh.L", props=[("IK_foot.L", "IK", 0.0)])
res["IK_foot.L loc default"] = test("locY 0.1 IK_foot.L (default)", "IK_foot.L", kind="loc", axis=1, amt=0.1)
res["IK_foot.L loc IK=0"] = test("locY 0.1 IK_foot.L with its IK=0", "IK_foot.L", kind="loc", axis=1, amt=0.1, props=[("IK_foot.L", "IK", 0.0)])
res["FK_thigh.L rot with other foot IK=0"] = test("rotX 0.3 FK_thigh.L with only IK_foot.R IK=0", "FK_thigh.L", props=[("IK_foot.R", "IK", 0.0)])
# arms: FK live in default
res["FK_upperarm.L default"] = test("rotX 0.3 FK_upperarm.L (arms FK, default)", "FK_upperarm.L")
res["FK_upperarm.L IK=1"] = test("rotX 0.3 FK_upperarm.L with IK_hand.L IK=1", "FK_upperarm.L", props=[("IK_hand.L", "IK", 1.0)])
res["IK_hand.L loc default"] = test("locZ 0.1 IK_hand.L (default)", "IK_hand.L", kind="loc", axis=2, amt=0.1)
res["IK_hand.L loc IK=1"] = test("locZ 0.1 IK_hand.L with IK_hand.L IK=1", "IK_hand.L", kind="loc", axis=2, amt=0.1, props=[("IK_hand.L", "IK", 1.0)])
# neck, head, spine controls vs helpers
for c in ("neck", "head", "head_master", "chest", "spine2", "shoulder.L", "toes.L"):
    res["rot %s" % c] = test("rotX 0.3 %s default" % c, c)
json.dump(res, open("D:/bfa_spikes_work/7171-measure/per_rig/sky/results/live_check.json", "w"), indent=1)
print("LIVE DONE")
