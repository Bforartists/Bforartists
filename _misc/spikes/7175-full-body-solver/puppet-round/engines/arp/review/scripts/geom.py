"""Joint bones of the split segments: where they are, and how much of a twist each one carries (own posing).
Also the hips / spine1 positions (zero-length segment)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv
from rv import np, bpy, log, math

C = rv.Ctx(); R = C.R; ob = C.ob; b = ob.data.bones
names = ["root.x", "spine_01.x", "spine_02.x", "thigh_twist.l", "thigh_stretch.l", "leg_twist.l", "leg_stretch.l", "foot.l", "c_thigh_b.l",
         "c_arm_twist_offset.l", "arm_stretch.l", "forearm_twist.l", "forearm_stretch.l", "hand.l", "shoulder.l"]
geo = {}
for n in names:
    if n not in b: log("missing", n); continue
    bb = b[n]; geo[n] = dict(head=[round(x, 4) for x in bb.head_local], tail=[round(x, 4) for x in bb.tail_local], length_mm=round(bb.length * 1e3, 1), deform=bb.use_deform,
                             parent=bb.parent.name if bb.parent else None, vgroup=n in C.mesh.vertex_groups)
    log("GEO %-22s head %s tail %s len %6.1f deform %s parent %s vgroup %s" % (n, geo[n]["head"], geo[n]["tail"], geo[n]["length_mm"], bb.use_deform, geo[n]["parent"], geo[n]["vgroup"]))


def twist_of(n, R0):
    """rotation of bone n since R0 split into twist about its own rest axis and swing (deg)"""
    R1 = C.bone_rot(n); Rd = R1 @ R0.T
    from mathutils import Matrix, Vector, Quaternion
    q = Matrix(Rd.tolist()).to_quaternion(); a = Vector((R0[:, 1]).tolist()).normalized()
    proj = a * Vector(q[1:]).dot(a); tw = Quaternion((q[0], proj.x, proj.y, proj.z))
    if tw.magnitude < 1e-12: return 0.0, math.degrees(q.angle)
    tw.normalize(); sw = q @ tw.inverted(); t = math.degrees(tw.angle); t = min(t, 360 - t); s = math.degrees(sw.angle); s = min(s, 360 - s)
    sign = 1.0 if Vector(tw[1:]).dot(a) >= 0 else -1.0
    return round(sign * t, 2), round(s, 2)


tests = [("c_arm_fk.l Y 30 (fk)", "fk", lambda: C.rot("c_arm_fk.l", 1, 30)), ("c_arm_fk.l X 40 then Y 30 (fk)", "fk", lambda: (C.rot("c_arm_fk.l", 0, 40), C.rot("c_arm_fk.l", 1, 30))),
         ("c_hand_ik.l turned Y 30 (ik)", "ik", lambda: C.rot("c_hand_ik.l", 1, 30)), ("c_arms_pole.l moved 0.1 m back (ik)", "ik", lambda: C.move_world("c_arms_pole.l", -R.fwd * 0.1)),
         ("arm_twist 0.5 (fk)", "fk", lambda: C.prop("c_shoulder.l", "arm_twist", 0.5)),
         ("c_thigh_fk.l Y 30 (fk)", "fk", lambda: C.rot("c_thigh_fk.l", 1, 30)), ("c_foot_ik.l turned Y 30 (ik)", "ik", lambda: C.rot("c_foot_ik.l", 1, 30)),
         ("c_foot_ik.l turned Z 30 (ik)", "ik", lambda: C.rot("c_foot_ik.l", 2, 30)), ("c_leg_pole.l moved 0.1 m sideways (ik)", "ik", lambda: C.move_world("c_leg_pole.l", R.lat * 0.1)),
         ("c_thigh_b.l Y 25 (fk)", "fk", lambda: C.rot("c_thigh_b.l", 1, 25)), ("c_thigh_b.l X 25 (fk)", "fk", lambda: C.rot("c_thigh_b.l", 0, 25)), ("c_thigh_b.l X 25 (ik)", "ik", lambda: C.rot("c_thigh_b.l", 0, 25)),
         ("thigh_twist 0.5 (fk)", "fk", lambda: C.prop("c_thigh_b.l", "thigh_twist", 0.5))]
chk = ["c_arm_twist_offset.l", "arm_stretch.l", "forearm_twist.l", "forearm_stretch.l", "thigh_twist.l", "thigh_stretch.l", "leg_twist.l", "leg_stretch.l", "foot.l", "c_thigh_b.l"]
rows = []
for label, mode, fn in tests:
    props = C.snap_props(); C.reset(mode); R0 = {n: C.bone_rot(n) for n in chk}; fn(); C.update()
    r = {n: twist_of(n, R0[n]) for n in chk}
    u = R.read_pose(clamp=False)[0]; c_ = R.read_pose(clamp=True)[0]; dd = np.degrees(np.linalg.norm(u.rv - c_.rv, axis=1)); kk = int(dd.argmax())
    rows.append(dict(test=label, twist_swing=r, clamp_deg=float(dd[kk]), clamp_joint=R.S.names[kk]))
    log("TW %-38s " % label + " ".join("%s %s/%s" % (n.split(".")[0], *r[n]) for n in chk) + " | read clamp %.1f at %s" % (dd[kk], R.S.names[kk]))
    C.restore_props(props)
C.reset("fk")
# hips / spine1
h = np.array(b["root.x"].head_local); s1 = np.array(b["spine_01.x"].head_local)
log("hips-spine1 distance %.4f mm" % (np.linalg.norm(h - s1) * 1e3))
rv.dump("geom.json", dict(bones=geo, twist=rows, hips_spine1_mm=float(np.linalg.norm(h - s1) * 1e3)))
log("DONE")
