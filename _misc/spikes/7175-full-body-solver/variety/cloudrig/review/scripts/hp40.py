"""a trunk twist made by hand beyond the map's limit (CHST-Spine / FK-Spine 40 deg about its own axis), then an ordinary hand drag: does the press clamp the pose, does the rig jump?"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import drg as G
import numpy as np
from mathutils import Quaternion
R = G.R
for deg in (20, 40, 55):
    R.clear_animation(); R.reset_pose(None); R.vl.update()
    c = "CHST-Spine" if float(R.pb["Properties"]["Spine_ik"]) > 0.5 else "FK-Spine"; pb = R.pb[c]
    q = Quaternion((0, 1, 0), math.radians(deg))
    if pb.rotation_mode == 'QUATERNION': pb.rotation_quaternion = q
    else: pb.rotation_euler = q.to_euler(pb.rotation_mode)
    R.vl.update(); X0 = G.mesh_world(); P0 = R.joint_world()[0]; pr = R.read_pose()[0]
    rb = float(np.linalg.norm(pr.P - P0, axis=1).max()) / G.MM
    a = G.pt("hand_end_R"); ev = G.hand_events(a, [a + 0.15 * G.FWD * G.K + 0.05 * G.UP * G.K], np.random.default_rng(3))
    # first step only, to see the jump at the first move
    sess = G.pp.DragSession(R, G.SOLV, "keep").press(pr.copy(), G.IJ["hand_end_R"], pin_specs=[dict(joint="hips", kind="both")], authored=False)
    first = [e for e in ev if e[0] == "mv"][0][1]; sess.step(R.to_world(first)); X1 = G.mesh_world()
    jump = float(np.linalg.norm(X1 - X0, axis=1).max() * 1e3); sess.release(); R.clear_base()
    R.reset_pose(None); pb.rotation_quaternion = q if pb.rotation_mode == 'QUATERNION' else pb.rotation_quaternion
    if pb.rotation_mode != 'QUATERNION': pb.rotation_euler = q.to_euler(pb.rotation_mode)
    R.vl.update()
    r, s2 = G.run_drag("hand_end_R", ev, pins=G.HB)
    print("HP40", c, deg, json.dumps(dict(press_readback_mm=round(rb, 1), first_step_mesh_jump_mm=round(jump, 1), chest_twist_read=round(G.twist_deg(pr.L[G.IJ["spine2"]], G.IJ["spine2"]), 1), miss=r["miss_mm"], gap=r["gap_max_mm"], slip=r["slip_max_mm"], unf=r["unfollowed"][:2])), flush=True)
