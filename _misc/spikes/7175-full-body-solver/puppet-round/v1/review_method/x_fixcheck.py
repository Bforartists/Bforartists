"""Review: check fix_puppet.RigFix on rigify__biped_light.
1. Same numbers as the frozen Rig where the fix does not apply (FK and IK, three poses).
2. IK stretch report.
3. Synthetic Child Of case (in memory only): hand_ik.R is unparented and follows torso through a Child Of constraint,
   the way the Mixamo control rig hangs its IK hands, feet and poles. Frozen writer vs fixed writer.
args: <out json>"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import bpy
import rv
from rv import pp
import fix_puppet as fx

OUT = sys.argv[sys.argv.index("--") + 1:][0]
TMP = os.path.join(HERE, "tmp")
res = dict(same=[], childof=[])

def run(Rcls, cases, label):
    R = Rcls(rv.MAP, TMP); slv = R.make_solver(); out = []
    for name, size, mode in cases:
        R.reset_pose(mode); sc = pp.scenario(R, name, size)
        pose, pins, _, _ = pp.solve_drag(R, slv, sc)
        R.reset_pose(mode); f = R.fit(pose, mode)
        d, a = R.shift(pose)
        out.append(dict(case="%s %.2f %s" % (name, size, mode), joint_max_mm=float(d.max() * 1e3), hand_R_mm=float(d[R.S.idx["hand_R"]] * 1e3),
                        worst=R.S.names[int(np.argmax(d))], updates=f["updates"], settled=f["settled"]))
    return R, out

cases = [("reach", 1.0, "fk"), ("reach", 1.0, "ik"), ("crouch", 1.0, "fk"), ("crouch", 1.0, "ik"), ("knee", 1.0, "ik")]
_, a = run(pp.Rig, cases, "frozen"); RF, b = run(fx.RigFix, cases, "fixed")
for x, y in zip(a, b):
    res["same"].append(dict(case=x["case"], frozen_mm=x["joint_max_mm"], fixed_mm=y["joint_max_mm"]))
    print("SAME %-18s frozen %.4f mm  fixed %.4f mm" % (x["case"], x["joint_max_mm"], y["joint_max_mm"]), flush=True)
res["ik_stretch_report"] = RF.ik_stretch_report()
for r in res["ik_stretch_report"]: print("IKSTRETCH", r, flush=True)

# synthetic Child Of
ob = bpy.data.objects[json.load(open(rv.MAP))["armature"]]
vl = bpy.context.view_layer; vl.objects.active = ob
for o in bpy.context.selected_objects: o.select_set(False)
ob.select_set(True)
with bpy.context.temp_override(active_object=ob, object=ob):
    bpy.ops.object.mode_set(mode='EDIT')
    ob.data.edit_bones["hand_ik.R"].parent = None
    bpy.ops.object.mode_set(mode='OBJECT')
pb = ob.pose.bones["hand_ik.R"]
for p in ob.pose.bones:
    p.location = (0, 0, 0); p.rotation_quaternion = (1, 0, 0, 0); p.rotation_euler = (0, 0, 0); p.scale = (1, 1, 1)
vl.update()
c = pb.constraints.new('CHILD_OF'); c.target = ob; c.subtarget = "torso"
from mathutils import Matrix
c.inverse_matrix = ob.pose.bones["torso"].matrix.inverted()
vl.update()
cases2 = [("crouch", 1.0, "ik"), ("reach", 1.0, "ik"), ("twist", 1.0, "ik")]
_, a = run(pp.Rig, cases2, "frozen"); RF2, b = run(fx.RigFix, cases2, "fixed")
print("constrained parentless written controls found by RigFix:", RF2.cons_parentless, flush=True)
for x, y in zip(a, b):
    res["childof"].append(dict(case=x["case"], frozen_hand_R_mm=x["hand_R_mm"], fixed_hand_R_mm=y["hand_R_mm"], frozen_max=x["joint_max_mm"], fixed_max=y["joint_max_mm"], fixed_updates=y["updates"], fixed_settled=y["settled"]))
    print("CHILDOF %-16s hand_R: frozen %.1f mm  fixed %.2f mm (max joint %.1f / %.1f; fixed updates %d settled %s)" % (x["case"], x["hand_R_mm"], y["hand_R_mm"], x["joint_max_mm"], y["joint_max_mm"], y["updates"], y["settled"]), flush=True)
rv.dump(OUT, res)
