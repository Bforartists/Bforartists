import sys; sys.path.insert(0,(__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_2/tests/p59")); sys.path.insert(0,(__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_2/scenes"))
import h59, numpy as np, bpy
import tentacle_wall as TW
G=h59.init("tube","x"); E=G["E"]; R=G["R"]; V57=G["V57"]; sc=h59.sc()
TW.build(G); c=E.list()[0]; pl=E.plants[c.key()]["loc"]; jt=h59.jidx("t12.tip")
def sub():
    out=[]
    for f in range(15,40):
        for s in (0.25,0.5,0.75):
            sc.frame_set(f,subframe=s); R.rebind(); R.vl.update(); out.append(h59.mm(R.to_world(R.joint_world()[0][jt]),R.to_world(pl)))
    return round(max(out),3), round(float(np.mean(out)),3)
print("BEZIER", sub())
for fc,_ in V57.all_fcurves(R.ob):
    for k in fc.keyframe_points:
        if k.type=='GENERATED': k.interpolation='LINEAR'
    fc.update()
print("LINEAR", sub())
for fc,_ in V57.all_fcurves(R.ob):
    fc.auto_smoothing='NONE'
    for k in fc.keyframe_points:
        if k.type=='GENERATED': k.interpolation='BEZIER'
    fc.update()
print("BEZIER auto_smoothing NONE", sub())
