"""picture captures: run drg scenarios and save the evaluated rig mesh at the start and after every drag, the solver joints, the target and the pins.
bforartists -b <blend> --python capx.py -- <map> <out.npz> <scen,scen> [tag=..]"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import drg as G
import numpy as np
import bpy
R, S, IJ = G.R, G.S, G.IJ
D = {}
me = G.mesh_objs[0].evaluated_get(bpy.context.evaluated_depsgraph_get()).data; me.calc_loop_triangles()
D["FACES"] = np.array([t.vertices[:] for t in me.loop_triangles], np.int32); D["parent"] = np.array(S.parent); D["names"] = np.array(S.names)
for sc in G.SCEN:
    R.clear_animation(); R.reset_pose(None); R.vl.update()
    if sc == "HP": G.handmade()
    D[sc + "|X0"] = G.mesh_world().astype(np.float32); D[sc + "|P0"] = R.joint_world()[0]
    for di, (dn, wp, pins) in enumerate(G.scen(sc)):
        rng = np.random.default_rng(100 * G.SCEN.index(sc) + di + 1); a = G.pt(dn); tg = wp()
        ev = G.hand_events(a, tg, rng, bulge=float(rng.choice([-1, 1]) * rng.uniform(0.1, 0.25)))
        r, sess = G.run_drag(dn, ev, pins=pins)
        k = "%s_%d" % (sc, di)
        D[k + "|X1"] = G.mesh_world().astype(np.float32); D[k + "|P1"] = np.asarray(sess.pose.P) / G.K; D[k + "|Prig"] = R.joint_world()[0] / G.K
        D[k + "|target"] = np.asarray(tg[-1]) / G.K; D[k + "|pins"] = np.array([IJ[p] for p, _ in pins] + [IJ["foot_L"], IJ["foot_R"]])
        D[k + "|info"] = np.array(json.dumps({q: r[q] for q in ("miss_mm", "gap_max_mm", "readback_mm", "slip_max_mm")}))
        print("CAP", k, D[k + "|info"], flush=True)
np.savez_compressed(G.OUT, **D)
