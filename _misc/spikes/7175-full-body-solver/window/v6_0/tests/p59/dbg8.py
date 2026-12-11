import sys; sys.path.insert(0,(__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/p59")); sys.path.insert(0,(__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/scenes"))
import h59, numpy as np, bpy
import tentacle_wall as TW
G=h59.init("tube","x"); E=G["E"]; R=G["R"]; sc=h59.sc()
TW.build(G); print("after build", E.last_report.get("half_keys"), E.last_report.get("probes"), h59.counts())
c=E.list()[0]; pl=E.plants[c.key()]["loc"]; jt=h59.jidx("t12.tip")
def sub():
    out=[]
    for f in range(15,40):
        for s in (0.25,0.5,0.75):
            sc.frame_set(f,subframe=s); R.rebind(); R.vl.update(); out.append(h59.mm(R.to_world(R.joint_world()[0][jt]),R.to_world(pl)))
    return round(max(out),3), round(float(np.mean(out)),3)
print("sub1", sub())
r=E.refresh_now(force_all=True, budget_ms=30.0); print("after force_all", E.last_report.get("half_keys"), E.last_report.get("probes"), h59.counts(), sub())
