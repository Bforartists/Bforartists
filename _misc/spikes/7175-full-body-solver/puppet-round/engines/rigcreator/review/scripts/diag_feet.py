"""rot_feet_L / cont_feet_L.002 moved up: why does the hips drag stop (miss 56.8 mm)? Foot limits opened in a map variant."""
import sys; sys.path.insert(0, "<work>/engines/rigcreator/review/scripts")
from rv import *
import copy
def variant(tw):
    m = copy.deepcopy(R.map); tw(m); p = RV + "/tmp/map_diagf.json"; json.dump(m, open(p, "w")); return pp.Rig(p, RV + "/tmp")
def open_feet(m):
    for s in "LR": m["joints"]["foot_" + s]["box_rad"] = [[-3.0] * 3, [3.0] * 3]; m["joints"]["foot_" + s].pop("rule", None)
def open_rule(m):
    for s in "LR": m["joints"]["foot_" + s]["rule"]["range_deg"] = [-89, 89]
for c in ("rot_feet_L", "cont_feet_L.002"):
    for lab, tw in (("tester", lambda m: None), ("ankle rule -89..89", open_rule), ("feet opened, no rule", open_feet)):
        Rv = variant(tw); slv = Rv.make_solver(); zero(); mov(c, UP * 0.05 * H / R.K)
        pose = Rv.read_pose()[0]; j = Rv.role("hips"); disp = -Rv.up * 0.05 * Rv.height
        jf = Rv.S.idx["foot_L"]; P0, D0 = Rv.joint_world()
        sess = pp.DragSession(Rv, slv, "keep").press(pose.copy(), j); t0 = pose.P[j].copy()
        for k in np.linspace(0, 1, 21)[1:]: sess.move(t0 + disp * k)
        log("%-16s %-22s skeleton miss %.2f mm; foot_L pitch at press vs rest %.1f deg" % (c, lab, float(np.linalg.norm(sess.pose.P[j] - (pose.P[j] + disp)) * 1e3), float(pp.rot_angle_deg(D0[jf], np.eye(3)))))
