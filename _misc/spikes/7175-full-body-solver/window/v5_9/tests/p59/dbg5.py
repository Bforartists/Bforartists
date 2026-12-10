import sys; sys.path.insert(0,(__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v5_9/tests/p59")); sys.path.insert(0,(__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v5_9/scenes"))
import h59, numpy as np, bpy
import tentacle_wall as TW
G=h59.init("tube","x"); E=G["E"]; R=G["R"]; V57=G["V57"]
orig=E.refresh_now; state={}
def curvevals(f):
    out={}
    for fc,_ in V57.all_fcurves(R.ob):
        if fc.data_path.startswith("pose.bones[") and "contact" not in fc.data_path: out[(fc.data_path,fc.array_index)]=fc.evaluate(f)
    return out
def wrapped(*a,**k):
    f0=bpy.context.scene.frame_current
    before=curvevals(38); r=orig(*a,**k); after=curvevals(38)
    if f0==55:
        d=[(k,round(after[k]-before[k],5)) for k in after if abs(after[k]-before[k])>1e-6]
        print("DIFF38", d[:20], len(d))
        for fc,_ in V57.all_fcurves(R.ob):
            if (fc.data_path,fc.array_index) in [x[0] for x in d[:2]]:
                print("CURVE", fc.data_path, fc.array_index, [(round(k.co.x),round(k.co.y,4),k.type[:3]) for k in fc.keyframe_points])
    return r
E.refresh_now=wrapped
od=h59.drag
def wd(*a,**k):
    f0=bpy.context.scene.frame_current; b=curvevals(38); r=od(*a,**k); af=curvevals(38)
    if f0==55:
        d=[(kk,round(af.get(kk,0)-b.get(kk,0),5)) for kk in af if abs(af.get(kk,0)-b.get(kk,0))>1e-6]; print("DRAGDIFF38", d[:12], len(d))
        for fc,_ in V57.all_fcurves(R.ob):
            if (fc.data_path,fc.array_index) in [x[0] for x in d[:3]]: print("CURVE", fc.data_path, fc.array_index, [(round(k.co.x),round(k.co.y,4),k.type[:3]) for k in fc.keyframe_points])
    return r
h59.drag=wd
TW.build(G)
