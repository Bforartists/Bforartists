import sys; sys.path.insert(0, "<work>/engines/rigcreator/review/scripts")
from rv import *
def fv(c, f):
    o = []
    for fc in R._fcurves():
        if fc.data_path == 'pose.bones["%s"].rotation_quaternion' % c: o.append((fc.array_index, round(fc.evaluate(f), 3)))
    return [v for _, v in sorted(o)]
c = "fk_arm_L.001"; zero()
q1 = Quaternion((1, 0, 0), math.radians(160)); q21 = Quaternion((1, 0, 0), math.radians(240)); log("q21 set", tuple(round(x, 3) for x in q21))
PB[c].rotation_quaternion = q1; r1 = PB[c].keyframe_insert("rotation_quaternion", frame=1, group=c)
PB[c].rotation_quaternion = q21; log("channel before insert", tuple(round(x, 3) for x in PB[c].rotation_quaternion)); PB[c].keyframe_insert("rotation_quaternion", frame=21, group=c)
log("keys after insert 1/21", fv(c, 1), fv(c, 21), "at 11", fv(c, 11))
sc.frame_set(21); R.vl.update(); log("channel at 21", tuple(round(x, 3) for x in PB[c].rotation_quaternion))
R.key_controls([c], 21, switch_props=False); log("after kit key_controls at 21", fv(c, 21), "at 11", fv(c, 11))
# direct: fcurve keyframe values
for fc in R._fcurves():
    if fc.data_path.endswith("rotation_quaternion"): log(fc.array_index, [(round(k.co[0]), round(k.co[1], 3)) for k in fc.keyframe_points])
