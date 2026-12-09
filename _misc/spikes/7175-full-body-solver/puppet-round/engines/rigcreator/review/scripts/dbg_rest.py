"""Add-on on, IK map through the wrapper's subclass: why does a zero-length drag from the rest starts move the rig 0.444 mm?"""
import sys, os; sys.path.insert(0, "<work>/engines/rigcreator/review/scripts")
os.environ["RV_MAP"] = "<work>/engines/rigcreator/review/rig/map_ik.json"
from rv import *
from rcswitch import RigG
Rg = RigG(MAP, RV + "/tmp"); slv = Rg.make_solver()
for mode in ("fk", "ik", "fk"):
    Rg.clear_animation(); Rg.reset_pose(None); Rg.set_mode(mode); sc.frame_set(1); Rg.vl.update()
    D0 = rt.def_points(Rg); Rg.vl.update(); D1 = rt.def_points(Rg); sc.frame_set(1); D2 = rt.def_points(Rg)
    Rg.vl.update(); bpy.context.evaluated_depsgraph_get().update(); D3 = rt.def_points(Rg)
    pose = Rg.read_pose()[0]; g = Rg.role("hips")
    sess = pp.DragSession(Rg, slv, "keep").press(pose.copy(), g); sess.move(pose.P[g].copy()); sess.write_step(); sess.release()
    D4 = rt.def_points(Rg)
    log("mode %s group %s: second update %.4f, frame_set %.4f, depsgraph update %.4f, after zero drag %.4f mm (vs D0), %.4f (vs D3)" % (mode, group_vals(), rt.maxd(D0, D1), rt.maxd(D0, D2), rt.maxd(D0, D3), rt.maxd(D0, D4), rt.maxd(D3, D4)))
# which deform bones moved, and which written control channels changed at all
Rg.clear_animation(); Rg.reset_pose(None); Rg.set_mode("fk"); sc.frame_set(1); Rg.vl.update()
names = [p.name for p in PB if ob.data.bones[p.name].use_deform]
D0 = rt.def_points(Rg); B0 = {p.name: Matrix(p.matrix_basis) for p in PB}
pose = Rg.read_pose()[0]; g = Rg.role("hips")
sess = pp.DragSession(Rg, slv, "keep").press(pose.copy(), g); sess.move(pose.P[g].copy()); sess.write_step(); sess.release()
D4 = rt.def_points(Rg); d = np.linalg.norm(D4 - D0, axis=1).reshape(-1, 2).max(1) * 1e3
idx = np.argsort(-d)[:6]; log("moved deform bones:", [(names[i], round(float(d[i]), 3)) for i in idx])
ch = []
for p in PB:
    l_, r_ = rt.basis_change(B0[p.name], Matrix(p.matrix_basis))
    if l_ > 1e-6 or r_ > 1e-6: ch.append((p.name, l_, r_))
log("channels changed:", ch[:10])
for c, *_ in ch[:3]:
    log(c, tuple(PB[c].rotation_quaternion), tuple(PB[c].location))
