"""picture capture: chest twisted 40 deg by hand (CHST-Spine / FK-Spine about its own axis), then one hand drag 150 mm forward, hips pinned. Same npz layout as capx.py (scenario H40)."""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import drg as G
import numpy as np
import bpy
from mathutils import Quaternion
R, S, IJ = G.R, G.S, G.IJ
D = {}
me = G.mesh_objs[0].evaluated_get(bpy.context.evaluated_depsgraph_get()).data; me.calc_loop_triangles()
D["FACES"] = np.array([t.vertices[:] for t in me.loop_triangles], np.int32); D["parent"] = np.array(S.parent); D["names"] = np.array(S.names)
R.clear_animation(); R.reset_pose(None); R.vl.update()
c = "CHST-Spine" if float(R.pb["Properties"]["Spine_ik"]) > 0.5 else "FK-Spine"; pb = R.pb[c]; q = Quaternion((0, 1, 0), math.radians(40))
if pb.rotation_mode == 'QUATERNION': pb.rotation_quaternion = q
else: pb.rotation_euler = q.to_euler(pb.rotation_mode)
R.vl.update(); D["H40|X0"] = G.mesh_world().astype(np.float32)
a = G.pt("hand_end_R"); tg = a + (0.15 * G.FWD + 0.05 * G.UP) * G.K
r, sess = G.run_drag("hand_end_R", G.hand_events(a, [tg], np.random.default_rng(3)), pins=G.HB)
k = "H40_0"; D[k + "|X1"] = G.mesh_world().astype(np.float32); D[k + "|P1"] = np.asarray(sess.pose.P) / G.K; D[k + "|Prig"] = R.joint_world()[0] / G.K; D[k + "|target"] = tg / G.K
D[k + "|pins"] = np.array([IJ["hips"], IJ["foot_L"], IJ["foot_R"]]); D[k + "|info"] = np.array(json.dumps({q_: r[q_] for q_ in ("miss_mm", "gap_max_mm", "readback_mm", "slip_max_mm")}))
print("CAP", D[k + "|info"]); np.savez_compressed(G.OUT, **D)
