import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/p60")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/scenes"))
import h60, json, numpy as np, bpy, time
import tentacle_wall as TW
G = h60.init("tube", sys.argv[sys.argv.index("--")+1]); E = G["E"]; C = G["C"]; R=G["R"]
h60.autokey(True); h60.at(15); print(C.toggle("t12.tip","PIN_LOC")); h60.at(40); print(C.toggle("t12.tip","PIN_LOC"))
for fc,_ in G["V57"].all_fcurves(R.ob):
    if "contact" in fc.data_path: print(fc.data_path, [(k.co.x,k.co.y,k.interpolation) for k in fc.keyframe_points])
print([ (c["a"],c["b"],c["e"]) for c in E.read()])
st=E.load(); print(json.dumps(st)[:600])
import puppet_v60_ik as IK
c=E.read()[0]; print(IK.chain_bones(E,c,[]))
