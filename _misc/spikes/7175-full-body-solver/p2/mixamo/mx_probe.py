import bpy, sys, os, json
sys.path.insert(0, r"C:\3D_Stuff\bfa_spikes\7175-full-body-solver\p2")
import rigio
rigio.RIGS["mixamo"] = dict(path=r"D:\LIBRARY\RIGS\Mixamo\xbot.fbx", kind="fbx")
print(rigio.open_rig("mixamo"))
for o in bpy.data.objects:
    print("OBJ", o.name, o.type, tuple(round(x,5) for x in o.scale), tuple(round(x,3) for x in o.rotation_euler), o.parent.name if o.parent else None, o.hide_viewport, o.hide_get())
rig = rigio.find_armature()
import numpy as np
Mw = np.array(rig.matrix_world); print("Mw", Mw.round(4))
bs = rig.data.bones
print(len(bs), sum(b.use_deform for b in bs))
for b in bs: print(b.name, b.parent.name if b.parent else None, [round(x,2) for x in b.head_local], b.use_deform)
