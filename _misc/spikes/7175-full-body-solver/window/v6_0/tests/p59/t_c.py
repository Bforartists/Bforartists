"""v5.9 (f, g and the method comparison): the biped scenes and the tentacle, one script. Usage: -- <out> <kind plain|rigify|tube> [method=AUTO|KEYS|HOLDER|RIG_IK] [start=fk|ik] [tag=..]
Scenes: plain / rigify (walk-like: hips keyed moving, left foot contact 1-12, right foot 10-22 overlapping, hand on a wall 5-18; rigify: one foot contact while the hips move), tube (tentacle wall). Raw output <out>/tc_<tag>.json"""
import sys; sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/p59")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/scenes"))
import h59, json, math, time, numpy as np, bpy
from h59 import G, at, mm
A_ = sys.argv[sys.argv.index("--") + 1:]; OUT = A_[0]; KIND = A_[1]; OPT = dict(x.split("=", 1) for x in A_[2:] if "=" in x)
METHOD = OPT.get("method", "AUTO"); START = OPT.get("start", "fk"); TAG = OPT.get("tag", "%s_%s" % (KIND, METHOD))
G.update(h59.init(KIND, OUT)); C, R, S, E, V57, V59, PW = G["C"], G["R"], G["S"], G["E"], G["V57"], G["V59"], G["PW"]
if OPT.get("chain"): V57.chain_count = lambda core, jn, tip, _n=int(OPT["chain"]): _n
V59.set_force(METHOD); V59.PIN_ROOT = OPT.get("pinroot", "loc") != "0"; V59.PIN_ROOT_ROT = OPT.get("pinroot", "loc") == "1"; RES = dict(kind=KIND, method=METHOD, tag=TAG)
def log(*a): print("TC", *a, flush=True)
if KIND == "plain": J = dict(foot_L="mixamorig:LeftFoot", foot_R="mixamorig:RightFoot", hand_R="mixamorig:RightHand"); CT = dict(body="mixamorig:Hips", shin_L="mixamorig:LeftLeg", shin_R="mixamorig:RightLeg", uarm_R="mixamorig:RightArm", thigh_L="mixamorig:LeftUpLeg")
elif KIND == "rigify": J = dict(foot_L="foot_L", foot_R="foot_R", hand_R="hand_R"); CT = dict(body="torso", shin_L="shin_fk.L", shin_R="shin_fk.R", uarm_R="upper_arm_fk.R", thigh_L="thigh_fk.L")
else: J = dict(tip="t12.tip"); CT = dict(body="t01", mid="t06")
sc = h59.sc(); sc.frame_start = 1; h59.autokey(True)
if KIND == "rigify" and START == "ik":
    R.set_mode("ik"); R.vl.update()
ob = R.ob
def fwd(d): return np.array(R.fwd, float) * d
def key_body(f, dx):
    at(f); h59.move_ctrl(CT["body"], fwd(dx) if KIND != "tube" else (dx, 0, 0)); h59.key_bone(CT["body"], f)
def press(jn, f, what="PIN_LOC"): at(f); return C.toggle(jn, what)
SPEC = {}   # contact name -> (joint, a, b)
t_build = time.time()
if KIND == "tube":
    import tentacle_wall as TW; TW.build(G, log=lambda *a: None); SPEC = {"tip": (J["tip"], 15, 40)}; FRAMES = list(range(1, 61)); EDIT = ("t06", 28, "tip"); NFR = 60
else:
    FRAMES = list(range(1, 33)); NFR = 32; sc.frame_end = 32
    at(1); h59.move_ctrl(CT['body'], -np.array(R.up, float) * 0.10)   # a slightly bent stance: with the legs straight the hips could not move forward over a planted foot
    for f in (1, 12, 22, 32): at(f); h59.key_all(f)
    at(1); P1 = h59.Pw()
    if KIND == "plain":
        press(J["foot_L"], 1); E.refresh_now()
        at(5); wall = h59.Pw()[h59.jidx(J["hand_R"])] + fwd(0.35) * 0 + np.array(R.lat, float) * 0.0 + fwd(0.0)
        # the hand goes to a wall in front of the character at chest height: drag, pin, hold
        target = h59.Pw()[h59.jidx(J["hand_R"])] + fwd(0.28) + np.array(R.up, float) * 0.12
        h59.drag_to(J["hand_R"], target); press(J["hand_R"], 5); E.refresh_now()
    else:
        press(J["foot_L"], 1); E.refresh_now()
    key_body(10, 0.10); press(J["foot_R"], 10); E.refresh_now()
    key_body(12, 0.14); press(J["foot_L"], 12); E.refresh_now()
    if KIND == "plain": key_body(18, 0.22); press(J["hand_R"], 18); E.refresh_now()
    key_body(22, 0.30); press(J["foot_R"], 22); E.refresh_now(); key_body(32, 0.40); E.refresh_now()
    SPEC = {"L foot": (J["foot_L"], 1, 12), "R foot": (J["foot_R"], 10, 22)}
    if KIND == "plain": SPEC["R hand"] = (J["hand_R"], 5, 18)
    EDIT = (CT["shin_L"], 6, "L foot")
RES["build_s"] = round(time.time() - t_build, 1); cl = E.list(); RES["contacts"] = [(c["jn"], c["kind"], c["a"], c["b"], c["method"]) for c in cl]; log("contacts", RES["contacts"])
def plant_of(jn):
    if jn in globals().get('PLANTS', {}) and not [c for c in E.list() if c['jn'] == jn]: return PLANTS[jn]
    c = [c for c in E.list() if c["jn"] == jn][0]; return (E.plants.get(c.key()) or E.plant_of(c))["loc"]
def dist(jn, f, sub=0.0):
    sc.frame_set(f, subframe=sub); R.rebind(); R.vl.update(); return mm(R.to_world(R.joint_world()[0][h59.jidx(jn)]), R.to_world(plant_of(jn)))
def metrics(tagp):
    out = {}; P = h59.series(FRAMES); mv = h59.movement(P)
    for nm, (jn, a, b) in SPEC.items():
        j = h59.jidx(jn); d = {f: dist(jn, f) for f in range(a, b + 1)}
        sub = {f: max(dist(jn, f, s) for s in (0.25, 0.5, 0.75)) for f in range(a, b)}
        out[nm] = dict(hold_max_mm=round(max(d.values()), 3), hold_mean_mm=round(float(np.mean(list(d.values()))), 3), subframe_max_mm=round(max(sub.values()), 3), subframe_mean_mm=round(float(np.mean(list(sub.values()))), 3),
                       step_around_start=[round(float(mv[f][j]), 1) for f in range(max(a - 2, 2), a + 3) if f in mv], step_around_end=[round(float(mv[f][j]), 1) for f in range(b - 1, min(b + 7, NFR)) if f in mv])
    out["largest_jump_all_joints_mm"] = round(max(float(v.max()) for v in mv.values()), 1)
    # jitter: second difference of the local rotation angles of the controls near the contacts
    A = h59.bone_angles(FRAMES); ctr = list(A[FRAMES[0]]); sd = []
    for c in ctr:
        q = np.array([A[f][c] for f in FRAMES]); d = np.einsum('ij,ij->i', q[1:], q[:-1]); ang = 2 * np.degrees(np.arccos(np.clip(np.abs(d), 0, 1))); sd.append(float(np.abs(np.diff(ang)).max()))
    out["jitter_max_second_diff_deg"] = round(max(sd), 3); out["jitter_mean_second_diff_deg"] = round(float(np.mean(sd)), 3); out["counts"] = h59.counts(); return out, P
r0 = E.refresh_now(force_all=True, budget_ms=30.0); RES["rebuild_ms"] = round(r0["ms"], 1); RES["rebuild_frames"] = r0.get("solved"); RES["rebuild_report"] = {k: v for k, v in (r0.get("report") or {}).items() if k in ("solve_ms_mean", "keys", "controls", "miss")}; RES["rebuild_slices_ms"] = [round(x, 1) for x in r0.get("slices", [])]
RES["methods_now"] = [(c["jn"], c["method"]) for c in E.list()]; PLANTS = {jn: plant_of(jn).copy() for jn in [v[0] for v in SPEC.values()]}
RES["metrics"], P_after = metrics("after"); log("metrics", json.dumps(RES["metrics"])[:1500])
RES["playback_identical_mm"] = round(h59.playback_check(FRAMES), 5)
# without any contact (the animation as keyed) for the "before" numbers
saved = [dict(c) for c in E.list()]
for c in saved: V59.delete_contact(C, c)
E.dirty_hint = True; E.refresh_now(budget_ms=30.0); RES["before"], P_before = metrics("before")
for c in saved: V59.key_contact(C, c["jn"], c["kind"], c["a"], True); V59.key_contact(C, c["jn"], c["kind"], c["b"], False) if c["b"] is not None else None
E.refresh_now(budget_ms=30.0)
# direction A: rotate a mid bone by 25 deg inside the first contact and key it (tool not used)
ctrl, fe, nm = EDIT; jn, a, b = SPEC[nm]; h59.autokey(False); at(fe); h59.rot_ctrl(ctrl, (0, 1, 0), 25.0); h59.key_bone(ctrl, fe)
t = time.perf_counter(); rA = E.refresh_now(budget_ms=30.0); RES["dirA"] = dict(refresh_ms=round(rA["ms"], 1), solved=rA.get("solved"), max_slice_ms=round(max(rA.get("slices") or [0]), 1), hold_max_mm=round(max(dist(jn, f) for f in range(a, b + 1)), 3), msgs=list(C.contact_msgs)[:3], playback_identical_mm=round(h59.playback_check(FRAMES), 5))
# direction B: a tool drag of the contact's neighbour joint in the middle of the contact
h59.autokey(True); fm = (a + b) // 2; at(fm)
jb = {"plain": "mixamorig:LeftLeg", "rigify": "shin_L", "tube": "t07"}[KIND]; h59.drag(jb, (0.0, 0.03 if KIND != "tube" else 0.12, 0.0)); rB = E.refresh_now(budget_ms=30.0)
RES["dirB"] = dict(refresh_ms=round(rB["ms"], 1), solved=rB.get("solved"), max_slice_ms=round(max(rB.get("slices") or [0]), 1), hold_max_mm=round(max(dist(jn, f) for f in range(a, b + 1)), 3), playback_identical_mm=round(h59.playback_check(FRAMES), 5))
# cost: solve ms per frame and a 200-frame contact (tentacle only: stretch the last key and the contact)
RES["solve_ms_per_frame"] = round(float(E.last_report.get("solve_ms_mean", 0.0)), 2) if E.last_report else None
RES["final_counts"] = h59.counts(); t_ = time.perf_counter(); E.scan(); RES["scan_ms"] = round((time.perf_counter() - t_) * 1e3, 1); RES["n_fcurves"] = len(E.curves())
h59.dump("tc_%s.json" % TAG, RES); log("DONE", TAG)
