import sys, os, json, math
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/review/reg/scripts/rvlib"))
import numpy as np, bpy, rv
A = sys.argv[sys.argv.index("--") + 1:]; OUT, KIND = A[0], A[1]
G = rv.init(KIND, OUT); C, R, S, V60, LAY, PW = G["C"], G["R"], G["S"], G["V60"], G["LAY"], G["PW"]
import puppet_v61_live as LIVE
print("FR", bpy.context.scene.frame_start, bpy.context.scene.frame_end)
for k in C.contacts.holding(): print("CON", k["jn"], k["kind"], k["a"], k["e"], k["b"])
for it in R.plan(C.mode): print("ITEM", it[:3])
print("JOINTS", list(S.names))
print("MODE", C.mode)
kf=set()
for fc,_ in __import__("puppet_v57").all_fcurves(R.ob):
    for k in fc.keyframe_points: kf.add(round(k.co.x,1))
print("KEYS", sorted(kf))
