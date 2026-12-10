import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/p60")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/scenes"))
import h60, json, numpy as np, bpy, time
import tentacle_wall as TW
import puppet_v60 as V60
G = h60.init("tube", sys.argv[sys.argv.index("--")+1]); E = G["E"]; C = G["C"]; R=G["R"]; V60.set_force("LAYER")
sc=h60.sc(); sc.frame_end=60
# build only frames 1..15 of the scene
h60.autokey(True); import tentacle_wall as TW
TW.add_wall(); 
POS=[p for p in TW.POSES if p[0]<=15]
x=0
for f,rx,drag in POS:
    h60.at(f)
    if f==1: h60.key_all(1)
    if drag:
        jn,d=drag
        if isinstance(d,str): d=TW.PLANT-h60.Pw()[h60.jidx(jn)]
        h60.drag(jn,d)
    if f==15: C.toggle("t12.tip","PIN_LOC")
print("layer keys", __import__("puppet_v60_layer").n_keys(C), "blend", R.ob.animation_data.action_blend_type, [t.name for t in R.ob.animation_data.nla_tracks])
h60.at(10); h60.move_ctrl("t05",(0,0.0,0.05)); 
# raw drag without keying at frame 12 (inside no contact?) use frame 16 inside contact
h60.at(16)
j=h60.jidx("t08"); d=C.begin_drag(j); p0=R.to_world(d.pose0.P[j])
for k in range(1,11): d.move(p0+np.array([0,0.0,0.05])*k/10)
h60.rest(d); d.finish(False, 16); C.end_drag()
Pb=h60.Pw().copy()
R.key_controls(d.controls,16,key_type='EXTREME',switch_props=False)
h60.at(16); Pa=h60.Pw().copy()
print("visible before key vs after key (mm):", float(np.linalg.norm(Pb-Pa,axis=1).max()*1e3))
# with the layer muted what does the raw key give
tr=R.ob.animation_data.nla_tracks[0]; tr.mute=True; R.vl.update(); h60.at(16); Pr=h60.Pw().copy(); print("raw vs visible", float(np.linalg.norm(Pr-Pa,axis=1).max()*1e3)); 
