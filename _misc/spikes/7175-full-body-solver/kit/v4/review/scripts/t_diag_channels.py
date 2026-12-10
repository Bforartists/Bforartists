"""Channel values before and after one touch: quaternion length between keys, axis-angle value at a key past 180 deg."""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvlib import *
import starts as ST
out = []
for name, f, cs in (("K_quat_spin", 21, ("torso", "hand_ik.R")), ("K_axis_angle", 17, ("upper_arm_fk.L", "forearm_fk.L")), ("K_axis_angle", 21, ("upper_arm_fk.L",))):
    ST.apply_keyed(name); sc.frame_set(f)
    before = {c: (list(PB[c].rotation_quaternion), float(PB[c].rotation_quaternion.magnitude), [round(math.degrees(PB[c].rotation_axis_angle[0]), 3)] + list(PB[c].rotation_axis_angle)[1:]) for c in cs}
    touch(J["hips"], key=True)
    after = {c: (list(PB[c].rotation_quaternion), float(PB[c].rotation_quaternion.magnitude), [round(math.degrees(PB[c].rotation_axis_angle[0]), 3)] + list(PB[c].rotation_axis_angle)[1:]) for c in cs}
    for c in cs:
        log("CHAN %-13s f%d %-15s quat |q| %.4f -> %.4f | axis-angle %s -> %s" % (name, f, c, before[c][1], after[c][1], [round(x, 3) for x in before[c][2]], [round(x, 3) for x in after[c][2]]))
        out.append(dict(start=name, frame=f, control=c, quat_len_before=before[c][1], quat_len_after=after[c][1], axis_angle_before=before[c][2], axis_angle_after=after[c][2]))
dump("diag_channels_%s.json" % VERD, dict(rows=out))
