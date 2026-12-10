import sys; sys.path.insert(0,(__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v5_9/tests/p59")); sys.path.insert(0,(__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v5_9/scenes"))
import h59, numpy as np, bpy
import tentacle_wall as TW
G=h59.init("tube","x"); E=G["E"]; R=G["R"]; jt=h59.jidx("t12.tip")
orig=E.refresh_now
def wrapped(*a,**k):
    r=orig(*a,**k)
    cs=E.list()
    if cs:
        c=cs[0]; pl=E.plants.get(c.key())
        if pl:
            f0=bpy.context.scene.frame_current; out={}
            for f in range(c["a"], c["eb"]+c["ease"]+1): h59.at(f); out[f]=round(h59.mm(R.to_world(R.joint_world()[0][jt]),R.to_world(pl["loc"])),2)
            h59.at(f0); print("AFTER", f0, "solved", r.get("solved"), {k:v for k,v in out.items() if v>0.3 and k<=c["eb"]}, flush=True)
    return r
E.refresh_now=wrapped
TW.build(G)
