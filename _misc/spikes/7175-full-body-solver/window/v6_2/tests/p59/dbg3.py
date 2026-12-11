import sys; sys.path.insert(0,(__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_2/tests/p59")); sys.path.insert(0,(__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_2/scenes"))
import h59, numpy as np, bpy
import tentacle_wall as TW
G=h59.init("tube","x"); E=G["E"]; R=G["R"]
steps=TW.build(G)
c=E.list()[0]; pl=E.plants[c.key()]["loc"]; jt=h59.jidx("t12.tip")
def d():
    out={}
    for f in range(15,41): h59.at(f); out[f]=round(h59.mm(R.to_world(R.joint_world()[0][jt]),R.to_world(pl)),2)
    return {k:v for k,v in out.items() if v>0.3}
print("build", d())
for f0 in (1,40,28):
    h59.at(f0); E.refresh_now(force_all=True); print("force_all from frame",f0, d(), E.last_report.get("keys"))
