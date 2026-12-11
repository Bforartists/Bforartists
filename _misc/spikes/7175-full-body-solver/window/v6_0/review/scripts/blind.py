"""REVIEW v6.0 blind scenes (plain biped or Rigify, Layer method, puppet-mode workflow with Auto key): -- <plain|rigify> <out> <scenario> [tag=..]
scenarios: row (two contacts in a row on one foot), overlap (two feet overlapping), first (contact from frame 1, open at the last frame), root (hips joint pinned),
rot (rotation contact with O on a hand), unpin (contact 34-42, unpin at 42 = the off-key frame, pose, scrub)"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv, json, math, time, numpy as np, bpy
A = sys.argv[sys.argv.index("--") + 1:]; KIND, OUT, SCN = A[0], A[1], A[2]; OPT = dict(a.split("=", 1) for a in A[3:] if "=" in a); TAG = OPT.get("tag", "")
G = rv.init(KIND, OUT); C, R, S, E, V60, LAY = G["C"], G["R"], G["S"], G["E"], G["V60"], G["LAY"]
RES = dict(kind=KIND, scenario=SCN, code=rv.CODE, mech=OPT.get("mech", "LAYER"))
sc = rv.sc()
if OPT.get("mech"): V60.set_mechanism(OPT["mech"])
if True: sc.frame_start = 1; sc.frame_end = 50 if SCN == "unpin" else 40
up = np.array(R.up, float); fwd = np.array(R.fwd, float); lat = np.cross(up, fwd)
def J(suffix):
    names = {"hips": ("Hips", "hips", "torso", "spine"), "chest": ("Spine2", "chest", "spine.003", "Spine1"), "head": ("Head", "head"), "lhand": ("LeftHand", "hand.L", "hand_L"), "rhand": ("RightHand", "hand.R", "hand_R"),
             "lfoot": ("LeftFoot", "foot.L", "foot_L"), "rfoot": ("RightFoot", "foot.R", "foot_R")}[suffix]
    for n in names:
        for s in S.names:
            if s.split(":")[-1] == n or s == n: return s
    for n in names:
        for s in S.names:
            if n.lower() in s.lower() and not s.endswith(".tip"): return s
    raise KeyError(suffix)
JN = {k: J(k) for k in ("hips", "chest", "head", "lhand", "rhand", "lfoot", "rfoot")}; RES["joints"] = JN
rv.autokey(True)
LOG = []; KEYPOSES = {}


def key_frames():
    ks = set()
    for (dp, i), d in rv.adump().items():
        if dp.startswith("pose.bones") and '["contact' not in dp and '["lock_' not in dp: ks |= set(d)
    return sorted(ks)


def seen(): return {f: (rv.at(f) or rv.Pw()) for f in key_frames()}


def act(label, fn, frame):
    """one animator action at a frame; key poses on other frames before / after; the acted frame's pose right after the action vs after the write-down"""
    b = seen(); rv.at(frame); t = time.perf_counter(); out = fn(); dt = time.perf_counter() - t
    a = seen(); ch = {f: round(float(np.linalg.norm(a[f] - b[f], axis=1).max()) * 1e3, 2) for f in b if f in a and abs(f - frame) > 1e-6}
    rep = C.contact_report or {}
    LOG.append(dict(label=label, frame=frame, s=round(dt, 2), other_key_poses_worst_mm=max(ch.values() or [0]), at=max(ch, key=ch.get) if ch else None, scope=rep.get("scope"), out=str(out)[:80]))
    C.contact_report = None
    return out


def pose(frame, joint, delta): return act("pose %s" % joint.split(":")[-1], lambda: rv.drag(joint, delta)[1], frame)


def sw(frame, joint, what="PIN_LOC"): return act("%s %s" % (what, joint.split(":")[-1]), lambda: rv.toggle(joint, what)[0], frame)


H = R.height_world
for f in (1, sc.frame_end): rv.at(f); rv.key_all(f)
if SCN == "row":
    pose(1, JN["hips"], -up * 0.05 * H); sw(3, JN["lfoot"]); pose(6, JN["hips"], fwd * 0.04 * H); sw(9, JN["lfoot"]); pose(10, JN["lfoot"], (fwd + up) * 0.05 * H)
    sw(12, JN["lfoot"]); pose(15, JN["hips"], fwd * 0.05 * H); sw(18, JN["lfoot"]); pose(22, JN["chest"], fwd * 0.03 * H)
elif SCN == "overlap":
    sw(1, JN["lfoot"]); pose(5, JN["hips"], fwd * 0.04 * H); sw(8, JN["rfoot"]); pose(11, JN["hips"], fwd * 0.04 * H); sw(14, JN["lfoot"]); pose(17, JN["lfoot"], (fwd * 0.5 + up) * 0.05 * H)
    pose(19, JN["hips"], fwd * 0.04 * H); sw(22, JN["rfoot"]); pose(26, JN["chest"], lat * 0.03 * H)
elif SCN == "first":
    sw(1, JN["lfoot"]); pose(7, JN["hips"], fwd * 0.05 * H); pose(13, JN["rhand"], (fwd + up) * 0.06 * H); sw(20, JN["rhand"]); pose(31, JN["hips"], -fwd * 0.04 * H); pose(40, JN["chest"], lat * 0.03 * H)
elif SCN == "root":
    sw(5, JN["hips"]); pose(9, JN["chest"], fwd * 0.05 * H); pose(12, JN["lhand"], up * 0.08 * H); sw(15, JN["hips"]); pose(20, JN["hips"], fwd * 0.05 * H)
elif SCN == "rot":
    sw(6, JN["lhand"], "PIN_ROT"); pose(9, JN["chest"], lat * 0.04 * H); pose(13, JN["hips"], fwd * 0.04 * H); sw(16, JN["lhand"], "PIN_ROT"); pose(20, JN["chest"], -lat * 0.03 * H)
elif SCN == "unpin":
    pose(30, JN["hips"], fwd * 0.03 * H); sw(34, JN["lfoot"]); pose(38, JN["hips"], fwd * 0.04 * H); sw(42 if sc.frame_end >= 42 else 39, JN["lfoot"])
    sc.frame_end = 50; rv.at(42); rv.key_all(42) if False else None
    # the user's exact case: contact 34-42 (off key at 42), at 42 'unpin' again, pose, scrub back and forth
    c0 = [(c["a"], c["b"]) for c in E.holding()]; RES["unpin_before"] = c0
    RES["unpin_before"] = [(c["a"], c["b"]) for c in E.holding()]; rv.at(42); RES["press_at_42"] = rv.toggle(JN["lfoot"])[0]; RES["unpin_after_press"] = [(c["a"], c["b"]) for c in E.holding()]
    pose(42, JN["lfoot"], (fwd + up) * 0.05 * H); RES["unpin_after_pose"] = [(c["a"], c["b"]) for c in E.holding()]
    P = {}
    for f in [36, 41, 42, 43, 48, 42, 36, 42]: rv.at(f); C.check_pins("frame"); P.setdefault(f, []).append(rv.Pw()[rv.jidx(JN["lfoot"])].copy())
    RES["scrub_same_frame_spread_mm"] = {f: round(max(rv.mm(v[0], x) for x in v), 3) for f, v in P.items()}
    RES["pins_at_43"] = (rv.at(43) or True) and sorted(C.pins)
RES["log"] = LOG
cons = E.holding(); RES["contacts"] = [(c["jn"].split(":")[-1], c["kind"], c["a"], c["b"], c["e"]) for c in cons]
# ---- holds
FR = list(range(1, sc.frame_end + 1)); hold = {}
for c in cons:
    k = "%s %s %d-%s" % (c["jn"].split(":")[-1], c["kind"], c["a"], c["b"])
    if c["kind"] == "loc": hold[k] = dict(whole=rv.joint_hold(c, list(range(c["a"], c["e"] + 1))), quarter=rv.joint_hold(c, rv.held_frames(c)))
    else:
        j = rv.jidx(c["jn"]); rv.at(c["a"]); D0 = R.joint_world()[1][j].copy(); w = 0.0
        for f in rv.held_frames(c):
            rv.at(f); D = R.joint_world()[1][j]; w = max(w, math.degrees(math.acos(max(-1, min(1, (np.trace(D0.T @ D) - 1) / 2)))))
        hold[k] = dict(deg=round(w, 3))
RES["holds"] = hold
# ---- pops: the visible step of every joint into the first held frame and into the off frame, against the median step of the frames around
V = rv.series(FR)
def steps(f): return np.linalg.norm(V[f] - V[f - 1], axis=1) * 1e3
pops = {}
for c in cons:
    for nm, f in (("in", c["a"]), ("out", c["b"])):
        if f is None or f - 1 not in V or f not in V: continue
        around = [float(steps(g).max()) for g in range(max(2, f - 3), min(FR[-1], f + 3) + 1) if g != f and g - 1 in V]
        pops["%s %s %s@%d" % (c["jn"].split(":")[-1], c["kind"], nm, f)] = dict(step=round(float(steps(f).max()), 1), median_around=round(float(np.median(around)), 1) if around else None)
RES["pops"] = pops
# ---- the layer outside its contacts, the animator's action
tr = LAY.layer_parts(C)[0]
if tr is not None:
    tr.mute = True; R.vl.update(); Vr = rv.series(FR); tr.mute = False; R.vl.update()
    held = {f for c in cons for f in range(c["a"], (c["b"] or 10 ** 6))}
    RES["layer_effect_outside_contacts_mm"] = max([round(float(np.linalg.norm(V[f] - Vr[f], axis=1).max()) * 1e3, 1) for f in FR if f not in held] or [0])
    RES["layer_effect_at_key_frames_mm"] = {f: round(float(np.linalg.norm(V[int(f)] - Vr[int(f)], axis=1).max()) * 1e3, 1) for f in key_frames() if int(f) in V}
RES["counts"] = rv.count_types(); RES["layer"] = rv.layer_state()
d0 = rv.adump(); l0 = rv.ldump(); t = time.perf_counter(); V60.rebuild_all(C); RES["rebuild_s"] = round(time.perf_counter() - t, 2); d1 = rv.adump(); l1 = rv.ldump()
RES["repeat_changes"] = dict(animator=len(rv.adiff(d0, d1)), layer=rv.ldiff(l0, l1))
V2 = rv.series(FR); RES["repeat_visible_change_mm"] = round(max(float(np.linalg.norm(V2[f] - V[f], axis=1).max()) for f in FR) * 1e3, 3)
# ---- remove every contact
sn = seen(); d_pre = rv.adump()
while E.holding(): V60.delete_contact(C, E.holding()[0])
for c in E.read(): V60.delete_contact(C, c)
d_post = rv.adump(); rows = rv.adiff(d_pre, d_post)
RES["removal"] = dict(layer=rv.layer_state(), animator_rows=len(rows), non_contact_rows=[r for r in rows if '["contact' not in r[1] and '["lock_' not in r[1]][:6],
                      key_poses_vs_seen_mm={f: round(float(np.linalg.norm((rv.at(f) or rv.Pw()) - sn[f], axis=1).max()) * 1e3, 1) for f in sn})
rv.dumpj("blind_%s_%s%s.json" % (KIND, SCN, TAG), RES); rv.log("BLIND DONE", json.dumps(RES, default=str)[:5000])
