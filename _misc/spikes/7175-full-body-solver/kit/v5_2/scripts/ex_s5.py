import sys, os, json, time
W=(__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_1")
CODE=os.environ.get("PUPPET_CODE", W+"/code")
sys.path[:0]=[W+"/scripts", CODE+"/solver", CODE]
import bpy, numpy as np
import puppet as pp, scen5 as SC, plain5
arm=[o for o in bpy.data.objects if o.type=='ARMATURE'][0]; meshes=[o.name for o in bpy.data.objects if o.type=='MESH']
m=plain5.auto_map(arm,meshes); mp=os.environ["TEMP"]+"/m.json"; json.dump(m,open(mp,"w"))
R=pp.Rig(mp, os.environ["TEMP"]); S=R.S; B=SC.Subject("plain",S,R.fwd,R.up)
sol=R.make_solver("puppet")
pose0=R.read_pose()[0]; dj=B.j("Spine2"); a=pose0.P[dj].copy(); tgt=a-0.10*B.UP
four=["handL","handR","footL","footR"]; orient=["LeftHand","RightHand","LeftFoot","RightFoot"]
specs={}
for pid in four:
    for sn in SC.PARTS[pid]:
        if B.j(sn)==dj: continue
        kind="both" if (SC.ORIENT_J.get(pid)==sn and sn in orient) else "loc"
        if specs.get(sn)!="both": specs[sn]=kind
sess=pp.DragSession(R,sol,"fk",pinned=[]).press(pose0.copy(),dj,pin_specs=[dict(joint=B.n(sn),kind=k) for sn,k in specs.items()],authored=False)
t=np.linspace(0,1,40); sm=t*t*(3-2*t)
for k in range(40):
    sess.move(a+sm[k]*(tgt-a)); L=sol.last
    if not L: continue
    pe=max(np.linalg.norm((sess.pose.P[pn[0]]-pn[1])) for pn in sess.pins)*1e3
    if k%3==0 or k>34: print(k,"miss %.1f pin %.2f"%(np.linalg.norm(sess.pose.P[dj]-(a+sm[k]*(tgt-a)))*1e3,pe),"r",[round(x,1) for x in L["shortfall"]],"rX",[round(x,1) for x in L["shortfall_X"]],"c",[round(x,2) for x in L["participation"]],"it",L["iters"],"rej",L["rejected"])
