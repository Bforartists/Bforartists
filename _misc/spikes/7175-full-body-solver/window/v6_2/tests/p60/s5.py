import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_2/tests/p60")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_2/scenes"))
import h60, numpy as np, bpy
import tentacle_wall as TW, puppet_v60 as V60
G = h60.init("tube", sys.argv[sys.argv.index("--")+1]); E=G["E"]; C=G["C"]; R=G["R"]
V60.set_force("KEYS"); 
orig=V60.after_action; log=[]
def wrap(core, frame, what="drag", **kw):
    h60.at(frame); P0=h60.Pw().copy(); r=orig(core, frame, what, **kw); h60.at(frame); P1=h60.Pw().copy(); h60.at(frame); log.append((frame,what,round(float(np.linalg.norm(P1-P0,axis=1).max()*1e3),3))); return r
V60.after_action=wrap
P40={}
def snap40(tag): h60.at(40); P40[tag]=h60.Pw().copy()
orig2=wrap
def wrap2(core, frame, what="drag", **kw):
    r=orig2(core, frame, what, **kw); snap40("after %s@%d"%(what,frame)); return r
V60.after_action=wrap2
TW.build(G, method="KEYS"); print("LOG", log)
ks=list(P40); print("P40 steps", [(k, round(float(np.linalg.norm(P40[k]-P40[ks[0]],axis=1).max()*1e3),2)) for k in ks])
pre40=[]
V60.after_action=orig
# final pose at 40 now vs P40 after drag@40
h60.at(40); Pn=h60.Pw().copy(); print("FINAL vs after drag@40", float(np.linalg.norm(Pn-P40["after drag@40"],axis=1).max()*1e3))
print("at40 via eval_series", float(np.linalg.norm(h60.eval_series([40])[40]-P40["after drag@40"],axis=1).max()*1e3))
res={}
for src in (1,20,39,41,55,60):
    h60.at(src); h60.at(40); res[src]=h60.Pw().copy()
print("HIST", {k: round(float(np.linalg.norm(v-res[1],axis=1).max()*1e3),3) for k,v in res.items()})
print("blend", R.ob.animation_data.action_blend_type, [ (c.name,c.type) for p in R.pb for c in p.constraints][:5])
print("CONSEC", [(ks[i+1], round(float(np.linalg.norm(P40[ks[i+1]]-P40[ks[i]],axis=1).max()*1e3),2)) for i in range(len(ks)-1)])
