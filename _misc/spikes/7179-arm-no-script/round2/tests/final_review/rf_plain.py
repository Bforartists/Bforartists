# #7179 final check: replay a saved result in a program without the operators and compare.
from pickle import load
import bpy
name, ref = load(open(bpy.data.filepath + ".pk", "rb"))
r = bpy.data.objects[name]; w = 0
for x, d in ref.items():
    bpy.context.scene.frame_set(int(x), subframe=x - int(x))
    for n, (h, t, q) in d.items():
        p = r.pose.bones[n]
        w = max(w, *(abs(a - b) * 1000 for a, b in zip((*p.head, *p.tail), (*h, *t))))
print("RFPLAIN", bpy.data.filepath[-40:], bpy.app.version_string, "mm %.4f" % w, "ops", hasattr(bpy.types, "BFA_RIG_OT_switch_ikfk"), "autorun", bpy.app.autoexec_fail)
