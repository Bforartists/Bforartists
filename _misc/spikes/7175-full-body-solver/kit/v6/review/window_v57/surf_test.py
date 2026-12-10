"""surface drag of the chest section: stop-gap (v5.7 code) vs grab prototype. Usage: -- <plain|rigify> <out json>"""
import sys, os, json, math
HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.environ["WCODE"]; sys.path.insert(0, CODE)
import numpy as np, bpy
import puppet as pp, puppet_window as PW, puppet_v57 as V57
from skel_gen import rot_angle_deg
KIND, OUT = sys.argv[sys.argv.index("--") + 1:][:2]; TMP = os.environ["TEMP"]
if KIND == "plain":
    import automap
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
    m = automap.auto_map(arm, meshes, "biped") if automap.auto_map.__code__.co_argcount >= 3 else automap.auto_map(arm, meshes)
    MAP = os.path.join(TMP, "plain_map.json"); json.dump(m, open(MAP, "w"), indent=1); J = dict(hips="mixamorig:Hips", chest="mixamorig:Spine2", hand_R="mixamorig:RightHand")
else:
    MAP = os.path.join(CODE, "maps", "rigify__biped_light__readorg.json"); J = dict(hips="hips", chest="spine3", hand_R="hand_R")
C = PW.CORE; C.setup(MAP, TMP, mode="keep", solver="PUPPET"); R = C.R; S = R.S
if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
C.init_snap = C.snap_all(); res = dict(kind=KIND, code=CODE)
def run(label, mode, dist):
    C.restore_all(C.init_snap); C.mem = None; C.pins = {}; R.clear_animation(); R.rebind()
    pose = C.get_pose()[0]; C.toggle(J["hips"], "PIN_LOC", pose)
    Jj = S.idx[J["chest"]]; P = C.joint_positions(); R.rebind(); P0, D0 = R.joint_world(); Wj0 = D0[Jj].copy(); hand0 = R.to_world(P0[S.idx[J["hand_R"]]]) if False else None
    Jpos = np.array(P[Jj]); hit = Jpos + R.fwd * 0.12
    plan = V57.plan_surface(S, P, Jj, hit, mode); view = -R.fwd
    surf = dict(J=Jj, hit=hit, view=view, plan=plan); d = C.begin_drag(plan["dj"], surf=surf)
    off = R.to_world(d.offP[Jj]); n = 20; kind = d.surf.kind
    for k in range(1, n + 1):
        t = k / n; t = t * t * (3 - 2 * t); d.surface_move(hit + off + R.lat * dist * t, mode)
    for _ in range(300):
        if not d.pending: break
        d.settle()
    for _ in range(100):
        if d.is_tight or d.pending: break
        d.polish()
    sw = d.sess.dragged_world() if hasattr(d.sess, "dragged_world") else None
    r = d.finish(False, bpy.context.scene.frame_current); C.end_drag()
    R.rebind(); P1, D1 = R.joint_world()
    res[label] = dict(kind=kind, chest_turn_deg=float(rot_angle_deg(Wj0, D1[Jj])), hips_moved_mm=float(np.linalg.norm(P1[S.idx[J["hips"]]] - P0[S.idx[J["hips"]]]) / R.K * 1e3) if False else float(np.linalg.norm(R.to_world(P1[S.idx[J["hips"]]] - P0[S.idx[J["hips"]]])) * 1e3),
        unfollowed=len(r.get("unfollowed", [])) if r else None, controls_written=r.get("controls_written") if r else None, grab_point_final_vs_target_mm=None if sw is None else float(np.linalg.norm(np.array(sw) - (hit + off + R.lat * dist)) * 1e3), n_moves=d.n_moves)
for dist in (0.12, -0.12, 0.0):
    run("auto_%+.2f" % dist, "auto", dist)
run("twist_+0.12", "twist", 0.12); run("trackball_+0.12", "trackball", 0.12)
json.dump(res, open(OUT, "w"), indent=1, default=str); print(json.dumps(res, indent=1, default=str))
