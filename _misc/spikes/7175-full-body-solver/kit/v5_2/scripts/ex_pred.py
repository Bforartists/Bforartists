import sys, os, json, time
W=(__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_1")
CODE=os.environ.get("PUPPET_CODE", W+"/code")
sys.path[:0]=[W+"/scripts", CODE+"/solver", CODE]
import bpy, numpy as np
import puppet as pp, scen5 as SC
R=pp.Rig(CODE+"/maps/rigify__biped_light.json", os.environ["TEMP"]); S=R.S; B=SC.Subject("rigify",S,R.fwd,R.up)
sol=R.make_solver("puppet")
R.clear_animation(); R.reset_pose("fk"); R.vl.update()
pose0=R.read_pose()[0]; dj=B.j("RightHandTip"); a=pose0.P[dj].copy()
tgt=a+0.212*B.RIGHT+0.212*B.UP+0.3*B.FWD
sess=pp.DragSession(R,sol,"fk",pinned=[]).press(pose0.copy(),dj,authored=False)
t=np.linspace(0,1,120); sm=t*t*(3-2*t)
rec={}
orig=R.predicted
def wrap(name, M_t, st):
    out=orig(name, M_t, st)
    if R.has_cons[name] and name not in M_t and name not in rec: rec[name]=out.copy()
    return out
R.predicted=wrap
for k in range(61):
    sess.move(a+sm[k]*(tgt-a)); 
    if k<60: sess.write_step()
rec.clear(); R.write(sess.pose, sess.items, sess.corr)    # one write: predictions recorded
R.update(); 
for n in R.pb.keys() if False else rec:
    M=np.array(R.pb[n].matrix); P=rec[n]
    print("PRED %-26s err loc %.3f mm  rot %.4f deg  | cons %s" % (n, np.linalg.norm(M[:3,3]-P[:3,3])*1e3, np.degrees(np.arccos(np.clip((np.trace(M[:3,:3]/np.linalg.norm(M[:3,:3],axis=0)@(P[:3,:3]/np.linalg.norm(P[:3,:3],axis=0)).T)-1)/2,-1,1))), [(k.type,round(k.influence,2)) for k in R.pb[n].constraints]))
