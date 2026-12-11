"""V58 item 1: mode switches in the middle of a skin drag (grab <-> twist <-> trackball), mouse still: one-frame jump and settled jump of the largest joint. -- <code> <plain|rigify> <out dir> <tag>"""
import sys, os, json, math, time
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/v57"))
import numpy as np, bpy
import v57h as H
from r5 import G
import r5
A = sys.argv[sys.argv.index("--") + 1:]; KIND, OUT, TAG = A[1], A[2], A[3]
H.init(KIND, OUT, register=True)
C, R, S, J, PW, V57 = G["C"], G["R"], G["S"], G["J"], G["PW"], G["V57"]
PW.puppet_tool_now = lambda: True; PW._push_later = lambda msg: None
vd = H.view_dir(); lat = np.cross(R.up, R.fwd); out = dict(kind=KIND, cases={})
def fresh(pins):
    r5.reset("fk"); C.pins = {}; C.tracks = {}; C.mem = None
    for k in pins: C.toggle(J[k], "PIN_LOC")
for secname in ("chest",):
  for pins in (["hips"], ["foot_L", "foot_R"]):
    for a, b in (("auto", "twist"), ("auto", "trackball"), ("twist", "auto"), ("trackball", "auto"), ("twist", "trackball"), ("trackball", "twist")):
        fresh(pins); Jc = S.idx[J["chest"]]; pt = H.section_point(Jc, vd)
        hit = H.pick_at(pt, vd); plan = V57.plan_surface(S, r5.rigP_world(), Jc, hit["hit"], a, grab_ok=True)
        d = C.begin_drag(plan["dj"], surf=dict(J=Jc, hit=hit["hit"], view=vd, plan=plan, mode=a)); off = R.to_world(d.offP[Jc]); P0r = np.asarray(hit["hit"], float)
        Pose_a = None; n = 14; delta = lat * 0.10
        for k in range(1, n + 1):
            t = k / n; t = t * t * (3 - 2 * t); d.surface_move(P0r + delta * t + off, a)
        r5.rest(d); Pa = r5.rigP_world(); Psol_a = d.sess.pose.P.copy(); T = P0r + delta + off
        d.surface_move(T, b); Psol_b = d.sess.pose.P.copy(); print(TAG, 'SOLVER jump mm', round(float(np.linalg.norm(Psol_b-Psol_a,axis=1).max()/R.K*1e3 if hasattr(R,'K') else 0),4), flush=True); P1 = r5.rigP_world(); j1 = float(np.linalg.norm(P1 - Pa, axis=1).max() * 1e3)
        r5.rest(d); P2 = r5.rigP_world(); dj_ = np.linalg.norm(P1 - Pa, axis=1) * 1e3; print(TAG, 'DBG', a, b, [(S.names[i], round(float(dj_[i]), 3)) for i in np.argsort(-dj_)[:4]], 'sess pose vs pose_before', flush=True); j2 = float(np.linalg.norm(P2 - Pa, axis=1).max() * 1e3)
        # and keep going in the new mode: 6 more moves
        fr = [P2]
        for k in range(1, 7):
            d.surface_move(T + lat * 0.01 * k, b); fr.append(r5.rigP_world())
        r5.rest(d); d.finish(False, 1); C.end_drag()
        steps = np.linalg.norm(np.diff(np.array(fr), axis=0), axis=2) * 1e3
        key = "%s | %s>%s" % ("+".join(pins), a, b); out["cases"][key] = dict(jump_first_frame_mm=round(j1, 3), jump_settled_mm=round(j2, 3), continue_max_step_mm=round(float(steps.max()), 2))
        print(TAG, key, json.dumps(out["cases"][key]), flush=True)
json.dump(out, open(os.path.join(OUT, "t1_switch_%s.json" % TAG), "w"), indent=1)
