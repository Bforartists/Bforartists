# #7179 final check: merging switches, a later switch key of the animator, and repeated round trips, on a guessed rig.
import os, sys
sys.path.insert(0, os.environ["RF_HERE"])
from rf_lib import *
FILE = bpy.data.filepath; O.register(); S = [x / 2 for x in range(2, 100)]
g0 = rig_guess.guess(start(FILE))
def new():
    r = start(FILE); l = next(x for x in g0["limbs"] if x["status"] == "guessed" and x["side"] == "right" and x["kind"] in ("arm", "leg"))
    rig_guess.write_description(r, g0); animate(r, l); r.data.bones.active = r.data.bones[l["ik_control"]]; bpy.context.scene.tool_settings.use_keyframe_insert_auto = True
    return r, l, film(r, S)
def say(n, r, a, b, prev, F, whole=44):
    print("RFM", os.path.basename(FILE), n, "| before F", gaps(prev, b, lambda x: x <= F - 1), "F", gaps(prev, b, lambda x: x == F), "| original from %d" % whole, gaps(a, b, lambda x: x >= whole), "keys", sum(map(len, curves(r).values())))
r, l, a = new(); fr(11); switch('IK'); fr(33); switch('FK'); p = film(r, S); fr(21); res = switch('FK'); b = film(r, S); say("merge FK at 21 into FK at 33: %s end %s" % (res, O.LAST.get("end")), r, a, b, p, 21)
print("    from 33 on, against before the merge", gaps(p, b, lambda x: x >= 33))
r, l, a = new(); sb = r.pose.bones[l["switch_bone"]]; path = '["%s"]' % l["switch_prop"]
for f in (3, 40): sb.keyframe_insert(path, frame=f)
a = film(r, S); fr(14); res = switch('IK'); b = film(r, S); say("own FK key at 40, IK at 14: %s end %s" % (res, O.LAST.get("end")), r, a, b, a, 14, 40)
fr(24); p = b; res = switch('FK'); b = film(r, S); say("and FK at 24: %s end %s" % (res, O.LAST.get("end")), r, a, b, p, 24, 40)
r, l, a = new(); p = a
for i, F in enumerate(range(5, 41, 3)): fr(F); res = switch('IK' if i % 2 == 0 else 'FK'); b = film(r, S); w = gaps(p, b, lambda x: x <= F - 1); p = b
say("twelve switches, 5 to 38: last %s" % res, r, a, b, b, 38)
