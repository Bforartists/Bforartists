import sys; sys.path.insert(0,(__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_4/tests/p59"))
import h59, numpy as np, bpy
G=h59.init("rigify","x"); R=G["R"]; S=G["S"]
print("names", S.names[:30])
for f in (1,):
    h59.at(f); P=h59.Pw()
    for n in ("hips","spine1","thigh_L","shin_L","foot_L","toe_L"): print(n, np.round(P[S.idx[n]],3))
h59.move_ctrl("torso",(0,0,-0.1)); h59.at(1); P2=h59.Pw(); print("after torso move", np.round(P2[S.idx["hips"]],3), "foot", np.round(P2[S.idx["foot_L"]],3))
print([p.name for p in R.pb if p.name.startswith("torso") or "hips" in p.name][:10], R.pb["torso"].location)
