# #7179 final check: limb controls keyed on DIFFERENT frames, an eased segment cut by the switch back to FK. No helper key
# of the old curve may stay after F. Prints the upper control's keys after F and its distance from the ideal.
import os, sys
sys.path.insert(0, os.environ["RF_HERE"])
from rf_lib import *
FILE = bpy.data.filepath; O.register()
r = start(FILE); g = rig_guess.guess(r)
for side, kind in (("right", "arm"), ("left", "leg")):
    r = start(FILE); g = rig_guess.guess(r)
    l = next((l for l in g["limbs"] if l["status"] == "guessed" and l["side"] == side and l["kind"] == kind), None)
    if not l: continue
    rig_guess.write_description(r, g); animate(r, l)
    up_ = r.pose.bones[l["fk_controls"][0]]; path = up_.path_from_id() + "." + rp(up_)
    for i in range(4 if rp(up_) != "rotation_euler" else 3):
        fc = O.find_curve(r, (path, i)); O.remove_key(fc, 29)
        for k in fc.keyframe_points: print("   ", i, k.co.x, k.interpolation) if i == 0 else None
    r.data.bones.active = r.data.bones[l["ik_control"]]
    bpy.context.scene.tool_settings.use_keyframe_insert_auto = True
    fr(11); switch('IK'); fr(23); res = switch('FK')
    ks = [k.co.x for k in O.find_curve(r, (path, 1)).keyframe_points if k.co.x > 23]
    f = film(r, [x / 2 for x in range(46, 89)])
    steps = [(x, round(gap(f[x], f[x + .5])[0], 1)) for x in sorted(f) if x + .5 in f]
    print("RFSTAG", os.path.basename(FILE), side, kind, res, "upper control keys after F:", ks, "| step mm 27..31", [s for s in steps if 27.5 <= s[0] <= 30])
