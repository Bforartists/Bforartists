"""records every pose bone head / tail in world space for frames 1-60 with bpy only: plain Blender playback of a scene file. With `tool` the add-on is registered first (the tentacle wall file with all its handlers). -- <out> <name> [tool]"""
import sys, json, os; A = sys.argv[sys.argv.index("--") + 1:]; OUT, NAME = A[0], A[1]
import bpy, numpy as np
if "tool" in A:
    sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v5_9/tests/p59")); import h59
    G = h59.init("tube", OUT)
ob = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; sc = bpy.context.scene; res = {}
for f in range(1, 61):
    sc.frame_set(f); M = np.array(ob.matrix_world); res[f] = [list((M @ np.append(np.array(p.head), 1))[:3]) + list((M @ np.append(np.array(p.tail), 1))[:3]) for p in ob.pose.bones]
keys = [k for k in ob.keys()]; print("PROPS", keys)
if "tool" in A:
    E = G["E"]; sc_ = E.scan(); print("SCAN_CLEAN_AFTER_LOAD", sc_["clean"], "contacts", [(c["jn"], c["a"], c["b"]) for c in E.list()])
json.dump(res, open(os.path.join(OUT, "bones_%s.json" % NAME), "w"))
