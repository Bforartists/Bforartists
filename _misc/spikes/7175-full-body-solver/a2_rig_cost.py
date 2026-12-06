"""Phase A3/A4: cost of one pose update of the generated Rigify rig, without and with a skinned stand-in mesh.
Headless numbers: no drawing, no GPU. Run: bforartists.exe -b --factory-startup rig.blend --python a2_rig_cost.py
"""
import bpy, sys, os, time, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(bpy.data.filepath)))
from common import save_result, stats
from meshgen import build_mesh
rig = bpy.data.objects["rig"]; vl = bpy.context.view_layer
pb = rig.pose.bones
bpy.context.view_layer.objects.active = rig
pb["upper_arm_parent.R"]["IK_FK"] = 1.0   # not used for the IK test below (we reset)
pb["upper_arm_parent.R"]["IK_FK"] = 0.0
def timed(fn, n=300):
    ts = []
    for k in range(n):
        fn(k)
        t0 = time.perf_counter(); vl.update(); ts.append((time.perf_counter() - t0) * 1e3)
    return stats(ts)
tests = {}
def t_none(k): pass
def t_torso(k): pb["torso"].location = (0.001 * math.sin(k * .3), 0, 0)
def t_hand_ik(k): pb["hand_ik.R"].location = (0.001 * math.sin(k * .3), 0, 0)
def t_fk_arm(k): pb["upper_arm_fk.R"].rotation_quaternion = (1, 0.002 * math.sin(k * .3), 0, 0)
def t_fk_many(k):
    for n in ("upper_arm_fk.R", "forearm_fk.R", "hand_fk.R", "upper_arm_fk.L", "forearm_fk.L", "hand_fk.L", "thigh_fk.R", "shin_fk.R", "foot_fk.R", "thigh_fk.L", "shin_fk.L", "foot_fk.L", "hips", "chest", "neck", "head"):
        pb[n].rotation_quaternion = (1, 0.002 * math.sin(k * .3), 0, 0)
    pb["torso"].location = (0.001 * math.sin(k * .3), 0, 0)
def reset():
    for p in pb: 
        p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0)
vl.update()
res = {}
for nm, f, ik in (("no_change", t_none, 0.0), ("torso_move", t_torso, 0.0), ("hand_ik_R_move_IK_mode", t_hand_ik, 0.0), ("upper_arm_fk_R_rot_FK_mode", t_fk_arm, 1.0), ("17_controls_FK_mode", t_fk_many, 1.0)):
    reset()
    for s in ("L", "R"):
        pb["upper_arm_parent." + s]["IK_FK"] = ik; pb["thigh_parent." + s]["IK_FK"] = ik
    vl.update()
    res[nm] = timed(f); print(nm, res[nm], flush=True)
save_result("A_rig_update_ms_no_mesh", res)
# with mesh
reset()
for s in ("L", "R"):
    pb["upper_arm_parent." + s]["IK_FK"] = 1.0; pb["thigh_parent." + s]["IK_FK"] = 1.0
vl.update()
mres = {}
for nv in (20000, 100000, 500000):
    t0 = time.perf_counter()
    ob, v, f, nb = build_mesh(rig, nv)
    build_s = time.perf_counter() - t0
    vl.update()
    def touch():
        dg = bpy.context.evaluated_depsgraph_get()
        me = ob.evaluated_get(dg).data
        return me.vertices[0].co[0], len(me.vertices)
    out = {}
    for nm, f_ in (("torso_move", t_torso), ("17_controls_FK_mode", t_fk_many)):
        reset(); vl.update()
        ts = []; ts_read = []
        for k in range(100 if nv >= 500000 else 200):
            f_(k)
            t0 = time.perf_counter(); touch(); ts.append((time.perf_counter() - t0) * 1e3)
        out[nm] = stats(ts)
    # check the mesh really deforms
    reset(); vl.update(); dg = bpy.context.evaluated_depsgraph_get(); c0 = np.empty(3 * min(v, 1000), np.float32); ob.evaluated_get(dg).data.vertices.foreach_get("co", np.empty(0)) if False else None
    pb["upper_arm_fk.R"].rotation_quaternion = (0.9, 0.4, 0, 0); pb["upper_arm_fk.R"].rotation_quaternion.normalize()
    dg = bpy.context.evaluated_depsgraph_get(); me = ob.evaluated_get(dg).data
    a = np.empty(v * 3, np.float32); me.vertices.foreach_get("co", a)
    base = np.array([x.co[:] for x in ob.data.vertices[:1]]) if False else None
    b0 = np.empty(v * 3, np.float32); ob.data.vertices.foreach_get("co", b0)
    out["deform_check_max_vertex_shift_m"] = float(np.abs(a - b0).max())
    # extra: with a full read of positions into numpy
    reset(); vl.update(); ts = []
    for k in range(50 if nv >= 500000 else 100):
        t_fk_many(k)
        t0 = time.perf_counter(); dg = bpy.context.evaluated_depsgraph_get(); me = ob.evaluated_get(dg).data; me.vertices.foreach_get("co", a); ts.append((time.perf_counter() - t0) * 1e3)
    out["17_controls_FK_mode_plus_foreach_get_co"] = stats(ts)
    out.update(verts=v, faces=f, deform_bones=nb, build_seconds=build_s)
    mres[str(nv)] = out; print(nv, out, flush=True)
    bpy.data.objects.remove(ob); 
save_result("A_rig_update_ms_with_mesh", mres)
