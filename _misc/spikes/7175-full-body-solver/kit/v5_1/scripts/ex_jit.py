import sys, os, json, time
W=(__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_1")
CODE=os.environ.get("PUPPET_CODE", W+"/code")
sys.path[:0]=[W+"/scripts", CODE+"/solver", CODE]
import bpy, numpy as np
import puppet as pp, scen5 as SC
from skel_gen import rot_angle_deg
R=pp.Rig(CODE+"/maps/rigify__biped_light.json", os.environ["TEMP"]); S=R.S; B=SC.Subject("rigify",S,R.fwd,R.up)
sol=R.make_solver("puppet")
R.clear_animation(); R.reset_pose("fk"); R.vl.update()
pose0=R.read_pose()[0]; dj=B.j("RightHandTip"); a=pose0.P[dj].copy(); b=a+0.9*B.FWD+0.3*B.UP
def lin(pts,n):
    out=[]
    for x,y in zip(pts[:-1],pts[1:]):
        for t in np.linspace(0,1,n+1)[1:]: out.append(x+t*(y-x))
    return out
path=lin([a,b,a],200)
sess=pp.DragSession(R,sol,"fk",pinned=[]).press(pose0.copy(),dj,pin_specs=[dict(joint=B.n("Hips"),kind="both")],authored=False)
Pp=sess.pose.P.copy(); Wp=sess.pose.W.copy()
for k,t in enumerate(path):
    sess.move(t); P=sess.pose.P; Wn=sess.pose.W
    if 276<=k<=296:
        jm=np.linalg.norm(P-Pp,axis=1); jm[dj]=0; ja=[rot_angle_deg(Wn[i],Wp[i]) for i in range(S.N)]
        L=sol.last; print(k,"jump %.1f (%s) %.1f deg (%s)"%(jm.max()*1e3,S.names[int(jm.argmax())],max(ja),S.names[int(np.argmax(ja))]),"r",[round(x,1) for x in L["shortfall"]],"c",[round(x,2) for x in L["participation"]],"it",L["iters"],"rej",L["rejected"])
    Pp=P.copy(); Wp=Wn.copy()
