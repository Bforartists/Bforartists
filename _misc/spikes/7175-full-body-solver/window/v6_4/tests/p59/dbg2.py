import sys; sys.path.insert(0,(__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_4/tests/p59")); sys.path.insert(0,(__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_4/scenes"))
import h59, numpy as np, bpy
import tentacle_wall as TW
G=h59.init("tube","x"); E=G["E"]; R=G["R"]
steps=TW.build(G)
c=E.list()[0]; pl=E.plants[c.key()]["loc"]; jt=h59.jidx("t12.tip")
def d(): 
    out={}
    for f in range(15,41): h59.at(f); out[f]=round(h59.mm(R.to_world(R.joint_world()[0][jt]),R.to_world(pl)),2)
    return out
print("incremental", d())
cv1=h59.cache_values(); cnt1=h59.counts()
r=E.refresh_now(force_all=True); cv2=h59.cache_values()
print("force_all", d(), cnt1, h59.counts())
ks=set(cv1)^set(cv2); print("curves only in one:", sorted(ks)[:10], len(ks))
diffs=[]
for k in set(cv1)&set(cv2):
    fs=set(cv1[k])^set(cv2[k])
    if fs: diffs.append((k,sorted(fs)[:5]))
    for f in set(cv1[k])&set(cv2[k]):
        if abs(cv1[k][f]-cv2[k][f])>1e-4: diffs.append((k,f,cv1[k][f]-cv2[k][f]))
print(len(diffs), diffs[:15])
