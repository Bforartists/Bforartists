"""(clamps) read clamp per joint for the review starts. (props) touch after Rigify's own follow and parent properties are changed by hand."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvlib import *
import starts as ST
from t_family_starts import FAM
from starts import rotw, locw, UP, LAT, FWD

out = {}
for name in ("clean_fk", "A_fk_mixed", "B_ik_mixed", "D_scaled_fk", "F_ik_turn_crouch"):
    ST.apply_static(name)
    u = R.read_pose(clamp=False)[0]; c = R.read_pose(clamp=True)[0]
    d = np.degrees(np.linalg.norm(u.rv - c.rv, axis=1))
    out[name] = {S.names[i]: round(float(d[i]), 1) for i in np.argsort(-d)[:6] if d[i] > 0.5}
    log("CLAMPS %-18s %s" % (name, out[name]))

rows = []
def p1(): mode_all("ik"); PB["torso"]["neck_follow"] = 1.0; PB["torso"]["head_follow"] = 1.0; rotw("torso", UP, 30)
def p2(): mode_all("fk"); PB["torso"]["torso_parent"] = 0; locw("torso", (0, -0.05, -0.05))
def p3(): mode_all("ik"); PB["upper_arm_parent.L"]["IK_parent"] = 0; PB["thigh_parent.L"]["IK_Stretch"] = 0.0; locw("hand_ik.L", (0, -0.1, 0.1)); locw("torso", (0, 0, -0.1))
def p4(): mode_all("fk"); PB["upper_arm_parent.L"]["FK_limb_follow"] = 1.0; rotw("torso", UP, 40); rotw("upper_arm_fk.L", FWD, 30)
for nm, fn in (("follow_props_ik", p1), ("torso_parent_0", p2), ("ik_parent_stretch_off", p3), ("fk_limb_follow", p4)):
    R.clear_animation(); zero(); sc.frame_set(1); fn(); R.vl.update(); s0 = snap(); M0 = mesh(); w = (0.0, None)
    for g in GRABS:
        restore(s0); touch(g); d = mm(M0, mesh())
        if d > w[0]: w = (d, S.names[g])
    restore(s0)
    rows.append(dict(start=nm, touch_mesh_mm=w[0], grab=w[1])); log("PROPS %-24s touch mesh %.4f mm (%s)" % (nm, w[0], w[1]))
dump("misc_%s.json" % VERD, dict(clamps=out, props=rows))
