# #7179 final check: is skipping the follow-up correction on an unevenly scaled armature right on guessed rigs too?
import os, sys
sys.path.insert(0, os.environ["RF_HERE"])
from rf_lib import *
FILE = bpy.data.filepath; O.register(); real = O.even_object; g = rig_guess.guess(start(FILE))
for label, sc, rot in (("plain", (1, 1, 1), 0), ("turned and scaled evenly", (1.7, 1.7, 1.7), .8), ("scaled unevenly", (1, 1, 1.3), 0), ("scaled unevenly, wide", (1.25, 1, 1), 0)):
    for corr in ("as built", "correction always"):
        O.even_object = real if corr == "as built" else (lambda rig: True)
        out = []
        for F, mode in ((11, 'IK'), (23, 'FK')):
            r = start(FILE); l = next(x for x in g["limbs"] if x["status"] == "guessed" and x["side"] == "right"); r.scale = sc; r.rotation_euler.z = rot
            rig_guess.write_description(r, g); animate(r, l); r.data.bones.active = r.data.bones[l["ik_control"]]; bpy.context.scene.tool_settings.use_keyframe_insert_auto = True
            fr(11); s = snap(r); switch('IK'); q = snap(r)
            if mode == 'FK': fr(23); s = snap(r); switch('FK'); q = snap(r)
            out.append("%s %.2f mm %.1f deg (told %.2f)" % ((mode,) + gap(s, q) + (O.LAST.get("residual_mm", -1),)))
        print("RFSCALE", os.path.basename(FILE), label, "|", corr, "|", out)
