"""Q1 (fix A): starts outside the map's limits made by hand with the rig's own controls (the v5.4 review's three, plus blind ones: leg kicked past its limit, wrist bent past,
spine bent past, IK legs moved/stretched, chest twisted 20/40/55 deg by hand), then: touch, small drag, large drag, feet pinned + hips down, five pins + chest drag, hand forward.
Per mouse move: rig joints and the mesh. Out-of-limit pose left alone: the posed controls' channels and the violation before / after.
bforartists -b <copy> --python q1_fixA.py -- <code dir> <plain|rigify> <out dir> <tag>"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
import r5
A = sys.argv[sys.argv.index("--") + 1:]
CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]
G = r5.init(CODE, KIND, OUT); C, R, S, J, CT = G["C"], G["R"], G["S"], G["J"], G["CT"]
rot, move, jw = r5.rot, r5.move, (lambda k: r5.rigP_world()[S.idx[J[k]]])


def pick_sign(ctrl, axis, deg):
    best = None
    for sgn in (1, -1):
        r5.reset(MODE[0]); rot(ctrl, axis, sgn * deg); v = r5.viol_now()[0]
        if best is None or v > best[0]: best = (v, sgn)
    return best[1]

MODE = ["fk"]
def st_rest(): r5.reset(MODE[0])
def st_arm_back(): s = pick_sign(CT["uarm_R"], R.lat, 115.0); r5.reset(MODE[0]); rot(CT["uarm_R"], R.lat, s * 115.0)
def st_head80(): r5.reset(MODE[0]); rot(CT["neck"], R.up, 30.0); rot(CT["head"], R.up, 80.0)
def st_crouch():
    r5.reset(MODE[0]); k0 = jw("knee_L") @ R.fwd; rot(CT["thigh_L"], R.lat, 30.0); th = 1 if jw("knee_L") @ R.fwd > k0 else -1
    r5.reset(MODE[0]); move(CT["body"], -R.up * 0.42)
    for sd in ("L", "R"): rot(CT["thigh_" + sd], R.lat, th * 125.0)
    for sd in ("L", "R"): rot(CT["shin_" + sd], R.lat, -th * 160.0)
def st_kick():   # blind: left leg kicked forward-up past its limit
    r5.reset(MODE[0]); k0 = jw("knee_L") @ R.fwd; rot(CT["thigh_L"], R.lat, 30.0); th = 1 if jw("knee_L") @ R.fwd > k0 else -1
    r5.reset(MODE[0]); rot(CT["thigh_L"], R.lat, th * 135.0)
def st_wrist():  # blind: left wrist bent 100 deg (box 69 deg)
    s = pick_sign(CT["hand_L"], R.fwd, 100.0); r5.reset(MODE[0]); rot(CT["hand_L"], R.fwd, s * 100.0)
def st_bend():   # blind: spine bent forward past the limits
    r5.reset(MODE[0])
    if KIND == "rigify": rot(CT["spine_fk2"], R.lat, 40.0); rot(CT["chest_fk"], R.lat, 40.0)
    else: rot(CT["spine1"], R.lat, 40.0); rot(CT["chest"], R.lat, 40.0)
def twist(deg, ctl):
    def f(): r5.reset(MODE[0]); rot(CT[ctl], R.up, deg)
    return f
def st_ik():     # blind (Rigify): IK legs, left foot moved forward-up and turned, right foot pulled down (stretched leg)
    r5.reset("ik"); move(CT["footik_L"], R.fwd * 0.20 + R.up * 0.15); rot(CT["footik_L"], R.lat, 60.0); move(CT["footik_R"], -R.up * 0.15)

STARTS = [("rest", st_rest, "fk"), ("arm_far_back", st_arm_back, "fk"), ("head_turned_80", st_head80, "fk"), ("deep_crouch", st_crouch, "fk"),
          ("blind_kick_past_limit", st_kick, "fk"), ("blind_wrist_100", st_wrist, "fk"), ("blind_spine_bent_80", st_bend, "fk"),
          ("blind_chest_twist_20", twist(20.0, "chest"), "fk"), ("blind_chest_twist_40", twist(40.0, "chest"), "fk"), ("blind_chest_twist_55", twist(55.0, "chest"), "fk")]
if KIND == "rigify": STARTS += [("blind_chestfk_twist_40", twist(40.0, "chest_fk"), "fk"), ("blind_ik_legs", st_ik, "ik"), ("blind_ik_rest", st_rest, "ik")]
ONLY = os.environ.get("ONLY")
if ONLY: STARTS = [s for s in STARTS if any(s[0].startswith(x) for x in ONLY.split(","))]

CASES = [("touch", "hand_L", None, 0.0, []), ("small 10 mm hand_L up", "hand_L", "up", 0.010, []), ("large 200 mm hand_L up", "hand_L", "up", 0.20, []),
         ("feet pinned, hips 100 mm down", "hips", "down", 0.10, ["foot_L", "foot_R"]), ("5 pins, chest 80 mm fwd", "chest", "fwd", 0.08, ["hand_L", "hand_R", "foot_L", "foot_R", "head"]),
         ("hand_R 150 mm fwd", "hand_R", "fwd", 0.15, []), ("feet pinned, hand_R 150 mm fwd", "hand_R", "fwd", 0.15, ["foot_L", "foot_R"])]
anc = getattr(S, "anc", None)
out = dict(kind=KIND, code=CODE, map=G["MAP"], starts={})
for sname, fn, mode in STARTS:
    MODE[0] = mode; fn(); R.rebind(); v0, vj, varr = r5.viol_now()
    P_rig = r5.rigP_world(); pc = R.read_pose(clamp=True)[0]
    srow = dict(viol_deg=v0, viol_joint=vj, viol_joints={S.names[i]: round(float(varr[i]), 1) for i in range(S.N) if varr[i] > 0.5}, press_read_loss_mm=float(np.linalg.norm(R.to_world(pc.P) - P_rig, axis=1).max() * 1e3), cases={})
    snap = C.snap_all(); posed = [k for k in ("uarm_R", "thigh_L", "thigh_R", "shin_L", "shin_R", "head", "neck", "hand_L", "chest", "chest_fk", "spine_fk2", "spine1", "footik_L", "footik_R") if k in CT]
    for cname, jk, dname, dist, pins in CASES:
        C.restore_all(snap); C.mem = None; C.pins = {}; C.dirty = True; R.rebind()
        if hasattr(C, "save_pins"): C.save_pins()
        for p in pins: C.toggle(J[p], "PIN_LOC")
        pin_place = {p: R.to_world(C.pins[J[p]]["loc"]).copy() for p in pins}
        ch0 = r5.channels(); P0 = r5.rigP_world(); posed0 = {k: np.array(R.channel_value(CT[k]), float) for k in posed}
        tot = r5.vec(dname, dist) if dname else np.zeros(3)
        o = r5.drag(J[jk], tot, n=12 if dist > 0 else 2, mesh=(dist >= 0.08))
        ch1 = r5.channels(); P1 = r5.rigP_world(); jd = S.idx[J[jk]]
        others = [i for i in range(S.N) if i != jd and not (anc is not None and (anc[i, jd] or anc[jd, i]))]
        fs = o["first_step_mm"]; mv = np.linalg.norm(P1 - P0, axis=1) * 1e3; steps = o["steps"]
        posed_changed = {k: float(np.abs(np.array(R.channel_value(CT[k]), float) - posed0[k]).max()) for k in posed}
        r = dict(dragged_moved_mm=float(mv[jd]), commanded_mm=dist * 1e3, dragged_per_frame=[round(float(x), 1) for x in steps[:, jd]], miss_vs_target_mm=float(np.linalg.norm(P1[jd] - o["target_rig_world"]) * 1e3),
                 first_frame_max_mm=float(fs.max()), first_frame_joint=S.names[int(fs.argmax())], first_frame_unrelated_mm=float(fs[others].max()) if others else 0.0,
                 max_frame_unrelated_mm=float(steps[:, others].max()) if others else 0.0, mesh_first_mm=(o["mesh_jump_mm"][0] if o["mesh_jump_mm"] else None), mesh_max_frame_mm=(max(o["mesh_jump_mm"]) if o["mesh_jump_mm"] else None),
                 channels_changed_abs=float(np.abs(ch1 - ch0).max()), posed_controls_changed={k: round(v, 4) for k, v in posed_changed.items() if v > 1e-4},
                 viol_after_deg=r5.viol_now()[0], unfollowed_moves=o["unfollowed_moves"], red_line_joints=len((o["result"] or {}).get("unfollowed") or []), red_line=(o["result"] or {}).get("unfollowed"), fk_vs_rig_at_press_mm=o["fk_vs_rig_at_press_mm"])
        if pins:
            r["pinned_first_frame_mm"] = {p: round(float(fs[S.idx[J[p]]]), 2) for p in pins}
            r["pinned_max_frame_mm"] = {p: round(float(steps[:, S.idx[J[p]]].max()), 2) for p in pins}
            r["pinned_end_vs_pin_mm"] = {p: round(float(np.linalg.norm(P1[S.idx[J[p]]] - pin_place[p]) * 1e3), 2) for p in pins}
        srow["cases"][cname] = r
    out["starts"][sname] = srow
    print(TAG, sname, json.dumps({k: (round(v, 2) if isinstance(v, float) else v) for k, v in srow.items() if k != "cases"}), flush=True)
    for cn, r in srow["cases"].items(): print("   ", cn, json.dumps(r5.r2({k: v for k, v in r.items() if k != "dragged_per_frame"})), flush=True)
r5.dumpj("q1_%s_%s.json" % (KIND, TAG), out)
bpy.ops.wm.quit_blender()
