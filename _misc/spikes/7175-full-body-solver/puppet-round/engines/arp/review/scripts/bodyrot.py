"""Where does the body control's own rotation go after a zero-length drag? Static pose (no keys): c_root_master.x turned, then a touch.
Prints the basis rotation of every control the tool writes, before and after."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
from rv import np, bpy, log, pp, math
import rigtools as rt

C = rv.Ctx(); R = C.R; ob = C.ob
rows = []
for mode, deg in (("fk", 35.0), ("ik", 35.0), ("fk", 175.0)):
    C.reset(mode); C.rot("c_root_master.x", 2, deg); C.update()
    ctr = rt.written_controls(R); B0 = {c: rt.matrix_basis(R, c) for c in ctr}; M0 = C.mesh_pts()
    e0 = {c: [round(math.degrees(x), 1) for x in ob.pose.bones[c].rotation_euler] for c in ctr if ob.pose.bones[c].rotation_mode != 'QUATERNION'}
    pose = C.read(); s = pp.DragSession(R, C.SLV, "keep").press(pose.copy(), R.role("hand")); s.move(pose.P[R.role("hand")].copy()); s.write_step(); s.release()
    e1 = {c: [round(math.degrees(x), 1) for x in ob.pose.bones[c].rotation_euler] for c in ctr if ob.pose.bones[c].rotation_mode != 'QUATERNION'}
    ch = {c: rt.basis_change(B0[c], rt.matrix_basis(R, c)) for c in ctr}
    moved = {c: (round(v[0], 3), round(v[1], 2)) for c, v in ch.items() if v[0] > 0.01 or v[1] > 0.01}
    mesh = float(np.linalg.norm(C.mesh_pts() - M0, axis=1).max() * 1e3)
    rows.append(dict(mode=mode, deg=deg, mesh_mm=mesh, controls_changed=moved, euler_before={c: e0[c] for c in moved if c in e0}, euler_after={c: e1[c] for c in moved if c in e1}))
    log("BODYROT %s c_root_master Z %g: mesh %.4f mm; controls whose basis changed (mm, deg): %s" % (mode, deg, mesh, moved))
    log("   euler before %s" % {c: e0[c] for c in moved if c in e0}); log("   euler after  %s" % {c: e1[c] for c in moved if c in e1})
rv.dump("bodyrot.json", dict(rows=rows))
log("DONE")
