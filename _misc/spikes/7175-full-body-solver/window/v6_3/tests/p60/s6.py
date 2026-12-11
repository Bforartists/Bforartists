import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/tests/p60")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/scenes"))
import h60, numpy as np, bpy, json
import tentacle_wall as TW, puppet_v60 as V60, puppet_v60_layer as LAY
G = h60.init("tube", sys.argv[sys.argv.index("--")+1]); E=G["E"]; C=G["C"]; R=G["R"]; V57=G["V57"]
TW.build(G, method="LAYER")
def lk(): 
    cb=LAY.cb_of(C); xs=sorted({round(k.co.x,1) for fc in cb.fcurves for k in fc.keyframe_points}); return xs[0],xs[-1],len(xs)
print("L0",lk())
for fc,_ in V57.all_fcurves(R.ob):
    for k in fc.keyframe_points:
        if 15-1e-6<=k.co.x<=40+1e-6: k.co.x+=6; k.handle_left.x+=6; k.handle_right.x+=6
    fc.update()
st=E.load(); print("rec", {k:(v.get("a"),v.get("e"),v.get("old_a")) for k,v in st["rec"].items()}, "sig", list(st.get("layer",{}).get("sig",{})))
print("dirty", [ (c["a"],c["b"]) for c in LAY.dirty_contacts(C)])
V60.reenter(C); print("L1",lk()); st=E.load(); print("rec", {k:(v.get("a"),v.get("e"),v.get("old_a"),v.get("old_e")) for k,v in st["rec"].items()}); print(E.last_report.get("scope"), E.last_report.get("methods",{}).get("LAYER",{}).get("protected"))
c=E.read()[0]; pl=E.plants[c.key()]["loc"]; sc=h60.sc(); jt=h60.jidx("t12.tip")
def d(f): sc.frame_set(f); R.rebind(); R.vl.update(); return round(h60.mm(R.to_world(R.joint_world()[0][jt]), R.to_world(pl)),2)
print("HOLD", [(f,d(f)) for f in (20,21,22,43,44,45,46)])
r=E.last_report["methods"]["LAYER"]; print("REP", {k:v for k,v in r.items() if k!="worst_samples"})
