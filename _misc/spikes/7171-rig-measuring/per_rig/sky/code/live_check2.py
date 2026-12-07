"""Live check 2 (extra joints, torso vs torso_assistant vertex-by-vertex, body translation) on the opened sky rig: rotate / move a control, evaluate, report which meshes (and how far) move. Everything restored; nothing saved."""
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

def apply(ctrl, kind, axis, amt):
    p = pb[ctrl]
    if kind == "rot":
        sv = tuple(p.rotation_euler); e = list(sv); e[axis] += amt; p.rotation_euler = e
    else:
        sv = tuple(p.location); l = list(sv); l[axis] += amt; p.location = l
    cur = positions()
    if kind == "rot": p.rotation_euler = sv
    else: p.location = sv
    return cur
base = positions()
def same(a, b): return max(float(np.abs(a[k] - b[k]).max()) for k in a)
t1 = apply("torso", "rot", 0, 0.3); t2 = apply("torso_assistant", "rot", 0, 0.3)
print("TEST torso vs torso_assistant rotX 0.3: max vertex difference over all meshes = %.2e (m)" % same(t1, t2))
t1 = apply("torso", "loc", 1, 0.1); t2 = apply("torso_assistant", "loc", 1, 0.1); t3 = apply("master", "loc", 1, 0.1)
print("TEST torso vs torso_assistant locY 0.1: max vertex diff %.2e ; torso vs master: %.2e" % (same(t1, t2), same(t1, t3)))
print("TEST torso locY 0.1 moves:", json.dumps(moved(base, t1))[:500])
print("TEST master locY 0.1 moves:", json.dumps(moved(base, t3))[:300])
print("TEST torso_assistant locY 0.1 moves:", json.dumps(moved(base, t2))[:300])
h1 = apply("hips", "loc", 1, 0.1)
print("TEST hips locY 0.1 moves:", json.dumps(moved(base, h1))[:500])
# extra joints
test("FK_forearm.L rotZ 0.3 (arms FK)", "FK_forearm.L", axis=2)
test("FK_forearm.L rotX 0.3 (locked axis, expect nothing)", "FK_forearm.L", axis=0)
test("FK_hand.L rotX 0.3", "FK_hand.L", axis=0)
test("FK_shin.L rotX 0.3 with IK_foot.L IK=0", "FK_shin.L", props=[("IK_foot.L", "IK", 0.0)])
test("FK_foot.L rotX 0.3 with IK_foot.L IK=0", "FK_foot.L", props=[("IK_foot.L", "IK", 0.0)])
test("FK_thigh.R rotX 0.3 with IK_foot.R IK=0", "FK_thigh.R", props=[("IK_foot.R", "IK", 0.0)])
test("spine1 rotX 0.3 with arms IK (state-1 like)", "spine1", props=[("IK_hand.L", "IK", 1.0), ("IK_hand.R", "IK", 1.0)])
test("hips rotX 0.3 with IK_foot.L,R IK=0 (legs FK)", "hips", props=[("IK_foot.L", "IK", 0.0), ("IK_foot.R", "IK", 0.0)])
test("torso rotX 0.3 with IK_foot.L,R IK=0 (legs FK)", "torso", props=[("IK_foot.L", "IK", 0.0), ("IK_foot.R", "IK", 0.0)])
test("knee_pole.L locX 0.05 default", "knee_pole.L", kind="loc", axis=0, amt=0.05)
test("elbow_pole.L locX 0.05 default (arms FK)", "elbow_pole.L", kind="loc", axis=0, amt=0.05)
test("elbow_pole.L locX 0.05 with IK_hand.L IK=1", "elbow_pole.L", kind="loc", axis=0, amt=0.05, props=[("IK_hand.L", "IK", 1.0)])
print("LIVE2 DONE")
