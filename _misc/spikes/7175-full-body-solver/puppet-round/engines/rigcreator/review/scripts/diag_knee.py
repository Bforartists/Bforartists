"""Is a straight (or back-bent, then clamped straight) knee the cause of the hips drag that does not move? Both knee controls turned by a small angle
from rest (negative = back-bent on this rig if the miss says so), then a hips drag. Rig and skeleton miss, the puppet's knee angle as read."""
import sys; sys.path.insert(0, "<work>/engines/rigcreator/review/scripts")
from rv import *

out = []


def knee_deg():
    pose = R.read_pose()[0]; pu = R.read_pose(clamp=False)[0]; r = {}
    for s in "LR":
        j = S.idx["shin_" + s]; r[s] = (round(float(np.degrees(np.linalg.norm(pose.rv[j]))), 2), round(float(np.degrees(np.linalg.norm(pu.rv[j]))), 2))
    return r


for a in (-10.0, -5.0, -2.0, -0.5, 0.0, 0.5, 2.0, 5.0, 10.0):
    zero()
    for s in "LR": rot("fk_leg_%s.002" % s, "X", a)
    k = knee_deg(); d = drag("hips")
    row = dict(knee_turn_deg=a, knee_read_clamped_unclamped=k, miss_mm=d["miss_mm"], skel_miss_mm=d["skel_miss_mm"], pins_mm=d["pin_max_mm"])
    out.append(row); log("knee control X %+5.1f deg: puppet knee (clamped, unclamped) %s | hips drag miss %6.2f skeleton %6.2f pins %.3f" % (a, k, d["miss_mm"], d["skel_miss_mm"], d["pin_max_mm"]))
for c in ("rot_feet_L", "cont_feet_L.002"):
    zero(); mov(c, UP * 0.05 * H / R.K); k = knee_deg(); d = drag("hips")
    log("%s moved 0.05 H up: knee %s | hips miss %.2f skeleton %.2f" % (c, k, d["miss_mm"], d["skel_miss_mm"]))
    out.append(dict(start=c + " moved up", knee=k, miss_mm=d["miss_mm"], skel_miss_mm=d["skel_miss_mm"]))
dump("diag_knee.json", out)
