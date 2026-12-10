import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/p60")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/scenes"))
import h60, json, numpy as np, bpy
import tentacle_wall as TW, puppet_v60 as V60, puppet_v60_build as B, puppet_v60_layer as LAY
G = h60.init("tube", sys.argv[sys.argv.index("--")+1]); E = G["E"]; C = G["C"]; R=G["R"]
TW.POSES=[p for p in TW.POSES if p[0]<=22]; TW.build(G, method="LAYER")
ctx=B.make_ctx(C, 22, E.holding(), E.holding(), []); E.compute_plants(force=False)
tr=LAY.layer_parts(C)[0]
for t in (18.0, 20.0):
    tr.mute=True; r1=B.solve_at(ctx,t); r2=B.solve_at(ctx,t)
    print(t,"solve determinism mm", float(np.linalg.norm(r1["P"]-r2["P"],axis=1).max()/R.K*1e3))
    tr.mute=False; B.set_time(ctx,t); R.vl.update(); P,_=R.joint_world(); print(" visible vs solve", float(np.linalg.norm(P-r1["P"],axis=1).max()/R.K*1e3))
    # per bone channel mismatch: set controls to the solved snapshot, compare joints
    R.restore(r1["snap"]); R.vl.update(); P3,_=R.joint_world(); print(" restore solved snap vs solve P", float(np.linalg.norm(P3-r1["P"],axis=1).max()/R.K*1e3))
    B.set_time(ctx,t); R.vl.update(); rows=[]
    for c in ctx.controls:
        for slot in (0,1 if R.pb[c].rotation_mode=='QUATERNION' else 2,4):
            a=np.asarray(R.snapshot([c])[c][slot],float); b=np.asarray(r1["snap"][c][slot],float)
            if slot==1: a=a/np.linalg.norm(a); b=b/np.linalg.norm(b); b=b if a@b>=0 else -b
            rows.append((float(np.abs(a-b).max()),c,slot))
    print(" top channel diffs", sorted(rows,reverse=True)[:4], R.pb['t05'].rotation_mode)
    tr.mute=True
from mathutils import Quaternion
t=18.0; c='t04'
cb=LAY.cb_of(C); off=Quaternion([ [fc for fc in cb.fcurves if fc.data_path=='pose.bones["%s"].rotation_quaternion'%c and fc.array_index==i][0].evaluate(t) for i in range(4)])
tr.mute=True; B.set_time(ctx,t); R.vl.update(); U=Quaternion(R.pb[c].rotation_quaternion)
tr.mute=False; B.set_time(ctx,t); R.vl.update(); V=Quaternion(R.pb[c].rotation_quaternion)
def n(q): q=q.copy(); q.normalize(); return q
print("U",tuple(U),"off",tuple(off),"V",tuple(V))
for nm,q in (("off@U",n(off@U)),("U@off",n(U@off)),("off@Uhat",n(off)@n(U))):
    print(nm, round((q-V).magnitude,6), round((q.rotation_difference(V)).angle*57.3,4))
# in this run: does the visible pose use un-normalised?
tr.mute=True; r1=B.solve_at(ctx,t); T=Quaternion(r1["snap"][c][1]); base=Quaternion(r1["base"][c][1])
print("T",tuple(T),"base(U at solve)",tuple(base),"U now",tuple(U))
print("angle T vs V deg", n(T).rotation_difference(V).angle*57.3, " expected off=U^-1 T:", tuple(n(U.inverted()@T)))
print("off in layer", tuple(off))
def d(q): 
    q=n(q); 
    if q.dot(n(V))<0: q.negate()
    return round((q-n(V)).magnitude,7)
print("cands: n(U)@n(off)",d(n(U)@n(off)),"n(off)@n(U)",d(n(off)@n(U)),"off@U",d(off@U),"U@off",d(U@off),"Uinv@... T",d(T),"V vs T", d(T))
print("|U|",U.magnitude,"|off|",off.magnitude,"|V|",V.magnitude,"|T|",T.magnitude)
st=LAY.layer_parts(C)[1]; print("STRIP", st.frame_start, st.frame_end, st.action_frame_start, st.action_frame_end, st.scale, st.repeat, st.blend_type, st.extrapolation, st.influence, st.use_animated_influence, st.mute, st.action_slot.name_display if st.action_slot else None, LAY.layer_parts(C)[0].mute)
print("nfc", len(list(cb.fcurves)))
ad=R.ob.animation_data; print("use_nla",ad.use_nla,"blend",ad.action_blend_type,"infl",ad.action_influence,"tracks",[(t.name,t.mute,t.is_solo,len(t.strips)) for t in ad.nla_tracks], "slot", ad.action_slot.name_display if ad.action_slot else None)
for m in (True,False):
    tr.mute=m; B.set_time(ctx,18.0); R.vl.update(); print("mute",m, tuple(R.pb['t04'].rotation_quaternion))
print("--- try variants")
def vis(): 
    tr.mute=False; B.set_time(ctx,18.0); R.vl.update(); return np.array(R.pb['t04'].rotation_quaternion)
tr.mute=True; B.set_time(ctx,18.0); R.vl.update(); U0=np.array(R.pb['t04'].rotation_quaternion)
print("base delta", np.abs(vis()-U0).max())
st.use_animated_influence=True; print("animinfl delta", np.abs(vis()-U0).max(), st.influence)
st.use_animated_influence=False; st.blend_type='REPLACE'; print("replace delta", np.abs(vis()-U0).max())
st.blend_type='COMBINE'; ad.action_blend_type='REPLACE'; print("active replace delta", np.abs(vis()-U0).max(), tuple(vis())); ad.action_blend_type='COMBINE'
print("T", r1["snap"]["t04"][1], "off", tuple(off))
