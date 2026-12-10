"""v5.7 review (regression fork): copy of v5_6_window/review/scripts/wt6.py, harness r_r5.py. v5.6 review: copy of the v5.5 review q4_wtasks.py with a new blind set V (six drags, designed for the v5.6 review, never run by the builder): set=V.
Window-pattern task runner (reviewer's own): the tasks T01-T17 of the v5.2/v5.3 reviews (targets copied from v5_3/review/scripts/rvw.py tasks()) or the reviewer's blind set W1-W7,
driven through the WINDOW edition's Core (begin_drag / Drag.move / settle / polish / finish) with the window's clock pattern of rvw.py: mouse events every 16.7 ms on a real clock,
step at once if more than 4 ms passed since the last call, else the 8 ms timer; when the mouse is still for 30 ms: settle while pending, else polish while not tight. Release = finish().
Pins are placed with Core.toggle from the rig (as the animator does: P / O over the joint), several drags in a row per task (no reset between the drags of one task).
Per shown frame (after every call): the evaluated rig. Measures: pin slip (rig vs pin place), first-frame jump, pops (rvw.py rule), miss at release (rig vs mouse target in the rig frame),
unfollowed moves (kit's per-move list, d.sess.unfollowed), press-read loss, step ms.
bforartists -b <copy> --python q4_wtasks.py -- <code dir> <plain|rigify> <out dir> <tag> [set=T|W] [routes=A,B] [only=T01,T02]"""
import sys; sys.dont_write_bytecode = True  # v5.7 review: Blender ignores PYTHONDONTWRITEBYTECODE; no .pyc next to the code under review
import sys, os, json, math, time, bisect
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
W2 = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_2/scripts")
if W2 not in sys.path: sys.path.append(W2)
import numpy as np, bpy
import r_r5 as r5  # v5.7 review: the v5.6 review harness, copied
A = sys.argv[sys.argv.index("--") + 1:]
CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]; OPT = dict(a.split("=", 1) for a in A[4:] if "=" in a)
G = r5.init(CODE, KIND, OUT); C, R, S, PW = G["C"], G["R"], G["S"], G["PW"]
import scen5 as SC
B = SC.Subject(KIND, S, R.fwd, R.up); FWD, UP, RIGHT, LEFT = B.FWD, B.UP, B.RIGHT, B.LEFT
K = R.K; MM = K * 1e-3; MODE = OPT.get("mode", "fk")
EV_MS, TICK_MS, QUIET_MS, COAL_MS = 16.7, 8.0, 30.0, 4.0
V55 = hasattr(C, "check_pins")


def unit(v): v = np.asarray(v, float); return v / np.linalg.norm(v)
def minjerk(n): t = np.linspace(0, 1, n + 1)[1:]; return 10 * t ** 3 - 15 * t ** 4 + 6 * t ** 5
def perp_basis(d):
    d = unit(d); a = UP if abs(d @ UP) < 0.9 else FWD; e1 = unit(np.cross(d, a)); e2 = np.cross(d, e1); return e1, e2
def segment(a, b, rng, vpk, noise_mm, bulge=0.0):
    a = np.asarray(a, float); b = np.asarray(b, float); D = float(np.linalg.norm(b - a)) / MM
    if D < 1e-6: return []
    n = max(2, int(math.ceil(1.875 * D / vpk))); s = minjerk(n); e1, e2 = perp_basis(b - a); c = (a + b) / 2 + bulge * D * MM * e1
    pts = ((1 - s) ** 2)[:, None] * a + (2 * s * (1 - s))[:, None] * c + (s ** 2)[:, None] * b
    w = np.cumsum(rng.normal(size=(n, 2)), 0); w -= np.linspace(0, 1, n)[:, None] * w[-1]; w /= max(np.abs(w).max(), 1e-9)
    env = np.sin(np.pi * s)[:, None]; pts = pts + env * noise_mm * MM * (w[:, :1] * e1 + w[:, 1:] * e2); pts += rng.normal(size=pts.shape) * 0.25 * MM * env; pts[-1] = b
    return [p.copy() for p in pts]
def hand_events(a, waypoints, rng, bulge=0.0, jump_p=0.35, overshoot=True, hold_ms=300):
    ev = []; cur = np.asarray(a, float)
    for wi, b in enumerate(waypoints):
        b = np.asarray(b, float); D = float(np.linalg.norm(b - cur)) / MM; last = wi == len(waypoints) - 1; vpk = rng.uniform(8.0, 15.0)
        if D < 1.0: continue
        dirv = unit(b - cur)
        if last and overshoot:
            o = float(np.clip(rng.uniform(0.05, 0.12) * D, 6.0, 40.0)); e1, e2 = perp_basis(dirv); bo = b + (o * dirv + 0.3 * o * (rng.uniform(-1, 1) * e1 + rng.uniform(-1, 1) * e2)) * MM
            ev += [("mv", p, "main") for p in segment(cur, bo, rng, vpk, rng.uniform(0.8, 2.0), bulge)] + [("pause", 120)]
            ev += [("mv", p, "correct") for p in segment(bo, b + rng.normal(size=3) * 0.6 * MM, rng, rng.uniform(2.0, 4.0), 0.3)] + [("mv", b.copy(), "correct")] + [("pause", hold_ms)]
        else: ev += [("mv", p, "main") for p in segment(cur, b, rng, vpk, rng.uniform(0.8, 2.0), bulge)]
        cur = b
    if rng.random() < jump_p:
        idx = [k for k, e in enumerate(ev) if e[0] == "mv" and e[2] == "main"]
        if len(idx) > 12:
            k0 = idx[int(rng.uniform(0.15, 0.6) * len(idx))]; Jm = rng.uniform(60.0, 150.0); p0 = ev[k0][1]; k1 = k0 + 1
            while k1 < len(ev) and ev[k1][0] == "mv" and ev[k1][2] == "main" and float(np.linalg.norm(ev[k1][1] - p0)) / MM < Jm: k1 += 1
            if k1 < len(ev) and ev[k1][0] == "mv" and ev[k1][2] == "main" and k1 - k0 > 1: ev = ev[:k0 + 1] + [("mv", ev[k1][1], "jump")] + ev[k1 + 1:]
    return ev


def pinlist(lst):
    """[(joint name, kind loc|both)] from the review's short specs (footL = foot both + toe base + toe tip loc; handL = hand both + hand tip loc)"""
    out = []
    for s, k in lst:
        if s in ("footL", "footR"):
            sd = "Left" if s == "footL" else "Right"; out += [(B.n(sd + "Foot"), "both"), (B.n(sd + "ToeBase"), "loc"), (B.n(sd + "ToeTip"), "loc")]
        elif s in ("handL", "handR"):
            sd = "Left" if s == "handL" else "Right"; out += [(B.n(sd + "Hand"), "both"), (B.n(sd + "HandTip"), "loc")]
        else: out.append((B.n(s), k))
    return out


def set_pins(pl, locks):
    C.pins = {}
    if hasattr(C, "save_pins"): C.save_pins()
    for jn, k in pl:
        if S.is_end[S.idx[jn]] and k == "both": k = "loc"
        C.toggle(jn, "PIN_LOC")
        if k == "both": C.toggle(jn, "PIN_ROT")
    for lk in locks:
        if lk.get("stop") and lk.get("rot"): C.toggle(lk["joint"], "LOCK_JOINT")
        elif lk.get("stop"): C.toggle(lk["joint"], "LOCK_STOP")
        elif lk.get("rot"): C.toggle(lk["joint"], "LOCK_ROT")


def pin_places():
    """{joint index: place (puppet units, rig frame)} of the location pins (v5.3 stores the solver-frame place: that is what v5.3 holds)"""
    return {S.idx[jn]: np.array(st["loc"], float) for jn, st in C.pins.items() if st["loc"] is not None}


def run_drag(dname, events, pl, locks=(), mid=None):
    dj = B.j(dname); set_pins(pl, list(locks))
    if OPT.get("clearmem") == "1": C.mem = None     # the press reads the rig (as after Ctrl+Z, a hand edit, a frame change or going back to the tool), not the remembered solver pose of the last drag
    R.rebind(); P0, D0 = R.joint_world()
    t_press = time.perf_counter(); d = C.begin_drag(dj); press_ms = (time.perf_counter() - t_press) * 1e3
    offP = getattr(d, "offP", np.zeros_like(P0)); off_dj = offP[dj]
    loss = float(np.linalg.norm(d.pose0.P - P0, axis=1).max() / MM)
    tl = []; t = 0.0
    for k, e in enumerate(events):
        if e[0] == "mv": tl.append((t, k, np.asarray(e[1], float), e[2])); t += EV_MS
        elif e[0] == "pause": t += float(e[1])
    t_release = t; ev_t = [x[0] for x in tl]
    fr = dict(kind=[], ms=[], jump=[], jumpj=[], djmove=[], mouse=[], miss=[], slip=[], pending=[], t0=[])
    st = dict(clock=0.0, last_end=-1e9, last_start=-1e9, last_mouse=-1e9, mpend=False, latest=None, latest_k=-1, solved_k=-1, prev_t=P0[dj].copy())
    Pprev = [P0]; pins0 = pin_places()

    def record(kind, ms, t0c):
        P, D = R.joint_world(); dd = np.linalg.norm(P - Pprev[0], axis=1) / MM; dm = float(dd[dj]); dd[dj] = 0.0
        tgt = st["latest"]
        fr["kind"].append(kind); fr["ms"].append(ms); fr["t0"].append(t0c); fr["jump"].append(float(dd.max())); fr["jumpj"].append(S.names[int(np.argmax(dd))]); fr["djmove"].append(dm)
        fr["mouse"].append(float(np.linalg.norm(tgt - st["prev_t"]) / MM) if kind == "step" else 0.0); fr["miss"].append(float(np.linalg.norm(P[dj] - tgt) / MM))
        pp_ = pin_places(); fr["slip"].append(max([float(np.linalg.norm(P[j] - pp_[j]) / MM) for j in pp_ if j != dj], default=0.0))
        fr["pending"].append(bool(d.pending))
        if kind == "step": st["prev_t"] = tgt.copy()
        Pprev[0] = P

    def call(kind):
        t0c = st["clock"]; t0 = time.perf_counter()
        if kind == "step": d.move(R.to_world(st["latest"] + off_dj))     # the mouse target in the solver frame: rig target + the dragged joint's press offset (what invoke() does: plane through pose0.P[j], mouse delta)
        elif kind == "settle": d.settle()
        else: d.polish()
        ms = (time.perf_counter() - t0) * 1e3; st["clock"] += ms; st["last_start"] = t0c; st["last_end"] = st["clock"]
        if kind == "step": st["last_mouse"] = t0c; st["solved_k"] = st["latest_k"]; st["mpend"] = False
        record(kind, ms, t0c)

    i = 0; n = len(tl); next_tick = TICK_MS
    while True:
        te = tl[i][0] if i < n else None
        if te is not None and te <= next_tick:
            st["clock"] = max(st["clock"], te)
            if mid and tl[i][1] in mid: mid[tl[i][1]](d)
            st["latest"] = tl[i][2]; st["latest_k"] = i; st["mpend"] = True; i += 1
            if st["clock"] - st["last_end"] > COAL_MS: call("step")
        else:
            if te is None and next_tick > t_release: break
            st["clock"] = max(st["clock"], next_tick); next_tick = st["clock"] + TICK_MS
            if st["mpend"]: call("step")
            elif st["clock"] - st["last_start"] >= QUIET_MS:
                if d.pending: call("settle")
                elif not d.is_tight and st["clock"] - st["last_mouse"] >= QUIET_MS: call("polish")
    if st["mpend"] or st["solved_k"] != st["latest_k"]: call("step")
    t0 = time.perf_counter(); res = d.finish(False, bpy.context.scene.frame_current); rel_ms = (time.perf_counter() - t0) * 1e3; C.end_drag()
    P1, D1 = R.joint_world(); pp_ = pin_places()
    slip_rel = max([float(np.linalg.norm(P1[j] - pp_[j]) / MM) for j in pp_ if j != dj], default=0.0)
    slip_vs_press = max([float(np.linalg.norm(P1[j] - P0[j]) / MM) for j in pins0 if j != dj], default=0.0)
    pops = []
    for k in range(len(fr["kind"])):
        j = fr["jump"][k]
        if fr["kind"][k] != "step": m = fr["djmove"][k]; bad = j > max(5 * m, 3.0)
        else: m = fr["mouse"][k]; bad = (m <= 50 and j > max(5 * m, 3.0))
        if bad: pops.append(dict(f=k, kind=fr["kind"][k], mm=round(j, 1), joint=fr["jumpj"][k], miss=round(fr["miss"][k], 1)))
    steps = [fr["ms"][k] for k in range(len(fr["kind"])) if fr["kind"][k] == "step"]
    return dict(dragged=dname, events=len(tl), steps=len(steps), press_read_loss_mm=round(loss, 2), press_ms=round(press_ms, 1),
                first_frame_jump_mm=round(fr["jump"][0], 2) if fr["jump"] else 0.0, jump_max_mm=round(max(fr["jump"], default=0), 1),
                pops=len(pops), pops_in_reach=sum(1 for p in pops if p["miss"] < 10), pop_max_mm=max([p["mm"] for p in pops], default=0.0), pop_list=pops[:6],
                slip_max_mm=round(max(fr["slip"], default=0.0), 2), slip_release_mm=round(slip_rel, 2), pinned_moved_vs_press_mm=round(slip_vs_press, 2),
                miss_release_mm=round(float(np.linalg.norm(P1[dj] - st["latest"]) / MM), 2), unfollowed_moves=len(getattr(d.sess, "unfollowed", []) or []),
                unfollowed_release=(res or {}).get("unfollowed"), step_ms=[round(float(x), 2) for x in steps], release_ms=round(rel_ms, 1), settle_calls=sum(1 for x in fr["kind"] if x == "settle"), polish_calls=sum(1 for x in fr["kind"] if x == "polish"))


def geo():
    p = B.p; sh = p("RightArm"); tip = p("RightHandTip"); L = float(np.linalg.norm(tip - sh)); el = p("RightForeArm"); fl = float(np.linalg.norm(tip - el))
    floor = min(float(p(s) @ UP) for s in ("LeftToeTip", "RightToeTip", "LeftFoot", "RightFoot"))
    return p, sh, tip, L, el, fl, floor


def tasks_T():
    p, sh, tip, L, el, fl, floor = geo(); m = MM * 1000.0; F, U, Rt, Lt = FWD, UP, RIGHT, LEFT; feet = [("footL", "both"), ("footR", "both")]
    def onfloor(x, h=0.04): x = np.asarray(x, float); return x + (floor + h * m - float(x @ U)) * U
    el_up = el + (0.15 * U + 0.12 * F + 0.05 * Rt) * m; NK = dict(joint=B.n("Neck"), stop=True, rot=True)
    return [
        ("T01", [dict(j="RightHandTip", to=[sh + 0.92 * L * unit(U + 0.15 * Rt)], pins=[("Hips", "both")]), dict(j="RightHandTip", to=[sh + 0.9 * L * unit(F + 0.2 * U)], pins=[("Hips", "both")]), dict(j="RightHandTip", to=[tip + 0.12 * F * m + 0.05 * U * m], pins=[("Hips", "both")])]),
        ("T02", [dict(j="RightHandTip", to=[sh + F * (L + 0.12 * m) + 0.08 * U * m], pins=[("Hips", "both"), ("Head", "both")]), dict(j="RightHandTip", to=[sh + F * (L + 0.30 * m)], pins=[("Hips", "both"), ("Head", "both")]), dict(j="RightHandTip", to=[sh + 0.8 * L * F], pins=[("Hips", "both"), ("Head", "both")])]),
        ("T03", [dict(j="Hips", to=[p("Hips") + 0.10 * Rt * m], pins=feet + [("handL", "both"), ("handR", "both")]), dict(j="Hips", to=[p("Hips") + (0.05 * Rt - 0.12 * U) * m], pins=feet + [("handL", "both"), ("handR", "both")]), dict(j="Hips", to=[p("Hips") + (0.08 * F - 0.10 * U) * m], pins=feet + [("handL", "both"), ("handR", "both")])]),
        ("T04", [dict(j="Hips", to=[p("Hips") + (0.05 * U + 0.08 * F) * m], pins=[("RightToeBase", "loc"), ("RightToeTip", "loc"), ("footL", "both")]), dict(j="Hips", to=[p("Hips") + (0.08 * U + 0.15 * F) * m], pins=[("RightToeBase", "loc"), ("RightToeTip", "loc"), ("footL", "both")])]),
        ("T05", [dict(j="LeftFoot", to=[p("LeftFoot") + (0.35 * F + 0.15 * U) * m], pins=[("footR", "both")]), dict(j="LeftFoot", to=[p("LeftFoot") + 0.35 * F * m], pins=[("footR", "both")]), dict(j="Hips", to=[p("Hips") + (0.18 * F - 0.06 * U) * m], pins=feet)]),
        ("T06", [dict(j="LeftHandTip", to=[p("RightLeg") + 0.12 * F * m], pins=feet), dict(j="LeftHandTip", to=[p("RightLeg") + (0.08 * F - 0.06 * U) * m], pins=feet)]),
        ("T07", [dict(j="Hips", to=[p("Hips") + (-0.35 * U + 0.05 * F) * m], pins=feet), dict(j="RightHandTip", to=[onfloor(p("RightFoot") + (0.30 * F + 0.05 * Rt) * m)], pins=feet), dict(j="RightHandTip", to=[onfloor(p("RightFoot") + (0.45 * F + 0.10 * Rt) * m)], pins=feet)]),
        ("T08", [dict(j="RightHandTip", to=[sh + 0.85 * L * unit(F), sh + 0.85 * L * unit(F + U), sh + 0.85 * L * unit(U + Rt), sh + 0.85 * L * unit(Rt - 0.4 * U)], pins=feet + [("RightArm", "loc")])]),
        ("T09", [dict(j="RightForeArm", to=[el_up], pins=feet), dict(j="RightHandTip", to=[el_up + 0.9 * fl * unit(F + 0.2 * Rt)], pins=feet + [("RightForeArm", "loc")]), dict(j="RightHandTip", to=[el_up + 0.9 * fl * unit(U + 0.3 * Rt)], pins=feet + [("RightForeArm", "loc")]), dict(j="RightHandTip", to=[el_up + 0.9 * fl * unit(0.4 * F - Rt)], pins=feet + [("RightForeArm", "loc")])]),
        ("T10", [dict(j="Hips", to=[p("Hips") + 0.12 * Rt * m, p("Hips") - 0.10 * Rt * m], pins=feet, locks=[NK]), dict(j="Hips", to=[p("Hips") + (-0.10 * U + 0.03 * F) * m], pins=feet, locks=[NK])]),
        ("T11", [dict(j="Spine2", to=[p("Spine2") + (-0.15 * F - 0.05 * U) * m], pins=feet), dict(j="Spine2", to=[p("Spine2") + (-0.10 * F + 0.10 * Rt) * m], pins=feet), dict(j="Spine2", to=[p("Spine2") + (0.20 * F - 0.05 * U) * m], pins=feet)]),
        ("T12", [dict(j="HeadTop", to=[p("HeadTop") + (0.10 * F - 0.12 * U) * m], pins=feet + [("Hips", "both")]), dict(j="HeadTop", to=[p("HeadTop") + (0.10 * F - 0.12 * U + 0.08 * Rt) * m], pins=feet + [("Hips", "both")])]),
        ("T13", [dict(j="RightHandTip", to=[tip + (0.35 * F + 0.10 * U) * m], pins=feet, mid=(0.5, "pin", "Hips")), dict(j="RightHandTip", to=[tip + (0.20 * F + 0.50 * U) * m], pins=feet + [("Hips", "both")], mid=(0.4, "pin", "LeftHand")), dict(j="RightHandTip", to=[tip + (0.30 * F + 0.20 * U) * m], pins=feet + [("Hips", "both"), ("handL", "both")])]),
        ("T14", [dict(j="LeftLeg", to=[p("LeftLeg") + (0.30 * U + 0.20 * F) * m], pins=[("footR", "both")]), dict(j="LeftFoot", to=[p("LeftFoot") + (0.30 * F + 0.25 * U) * m], pins=[("footR", "both")])]),
        ("T15", [dict(j="RightForeArm", to=[el + (0.20 * U + 0.10 * Rt) * m], pins=feet), dict(j="RightForeArm", to=[el + (0.15 * U + 0.15 * F + 0.05 * Rt) * m], pins=feet), dict(j="RightForeArm", to=[el + (0.05 * F) * m], pins=feet)]),
        ("T16", [dict(j="Hips", to=[p("Hips") + 0.30 * Rt * m], pins=[("handL", "both")]), dict(j="Hips", to=[p("Hips") + (0.30 * Rt - 0.10 * U) * m], pins=[("handL", "both")])]),
        ("T17", [dict(j="RightHandTip", to=[sh + F * (L + 0.25 * m) + 0.10 * U * m], pins=feet + [("Hips", "both")], mid=(0.7, "unpin", "Hips"))]),
    ]


def tasks_W():
    """reviewer's blind set for this review (never run by the builder or used for any tuning)"""
    p, sh, tip, L, el, fl, floor = geo(); m = MM * 1000.0; F, U, Rt, Lt = FWD, UP, RIGHT, LEFT; feet = [("footL", "both"), ("footR", "both")]
    def onfloor(x, h=0.04): x = np.asarray(x, float); return x + (floor + h * m - float(x @ U)) * U
    return [
        ("W1 hand to the other hip", [dict(j="RightHandTip", to=[p("LeftUpLeg") + 0.12 * F * m], pins=feet), dict(j="RightHandTip", to=[p("LeftUpLeg") + (0.10 * F + 0.10 * U) * m], pins=feet)]),
        ("W2 kneel on the left knee", [dict(j="LeftLeg", to=[p("LeftLeg") + (-0.30 * U + 0.10 * F) * m], pins=[("footR", "both"), ("Hips", "loc")]), dict(j="Hips", to=[p("Hips") - 0.25 * U * m], pins=[("footR", "both"), ("LeftLeg", "loc")])]),
        ("W3 look back over the shoulder", [dict(j="HeadTop", to=[p("HeadTop") + (0.12 * Rt - 0.10 * F) * m, p("HeadTop") + (0.10 * Rt - 0.12 * F + 0.04 * U) * m], pins=feet + [("Hips", "both")])]),
        ("W4 hands on a table, hips back", [dict(j="Hips", to=[p("Hips") + (-0.20 * F - 0.10 * U) * m], pins=feet + [("handL", "both"), ("handR", "both")]), dict(j="Hips", to=[p("Hips") + (-0.10 * F - 0.05 * U + 0.08 * Rt) * m], pins=feet + [("handL", "both"), ("handR", "both")])]),
        ("W5 kick back", [dict(j="RightFoot", to=[p("RightFoot") + (-0.35 * F + 0.30 * U) * m], pins=[("footL", "both")]), dict(j="RightFoot", to=[p("RightFoot") + (-0.15 * F + 0.10 * U) * m], pins=[("footL", "both")])]),
        ("W6 hand to the floor at the side", [dict(j="LeftHandTip", to=[onfloor(p("LeftFoot") + (0.40 * Lt + 0.10 * F) * m)], pins=feet)]),
        ("W7 shoulder shrug and drop", [dict(j="RightArm", to=[p("RightArm") + 0.06 * U * m], pins=[("Hips", "both")]), dict(j="RightArm", to=[p("RightArm") - 0.05 * U * m + 0.04 * F * m], pins=[("Hips", "both")])]),
    ]


def tasks_V():
    """v5.6 reviewer's blind set: six single drags"""
    p, sh, tip, L, el, fl, floor = geo(); m = MM * 1000.0; F, U, Rt, Lt = FWD, UP, RIGHT, LEFT; feet = [("footL", "both"), ("footR", "both")]
    def onfloor(x, h=0.03): x = np.asarray(x, float); return x + (floor + h * m - float(x @ U)) * U
    return [
        ("V1 reach a high shelf on the left", [dict(j="RightHandTip", to=[p("HeadTop") + (0.20 * U + 0.25 * Lt + 0.10 * F) * m], pins=feet)]),
        ("V2 lean on the right hip", [dict(j="Hips", to=[p("Hips") + (0.12 * Rt - 0.06 * U) * m], pins=feet + [("handL", "both")])]),
        ("V3 step forward with the left foot", [dict(j="LeftFoot", to=[p("LeftFoot") + (0.18 * F + 0.12 * U) * m, onfloor(p("LeftFoot") + 0.32 * F * m)], pins=[("footR", "both"), ("Hips", "loc")])]),
        ("V4 nod down", [dict(j="HeadTop", to=[p("HeadTop") + (-0.10 * U + 0.09 * F) * m], pins=feet + [("Hips", "both")])]),
        ("V5 elbow out, hand pinned", [dict(j="RightForeArm", to=[el + (0.14 * Rt + 0.08 * U) * m], pins=feet + [("handR", "both")])]),
        ("V6 point the right toe", [dict(j="RightToeTip", to=[p("RightToeTip") + (0.10 * F - 0.02 * U) * m], pins=[("footL", "both"), ("Hips", "both")])]),
    ]


TASKS = tasks_V() if OPT.get("set") == "V" else (tasks_W() if OPT.get("set", "T") == "W" else tasks_T())
only = OPT.get("only"); routes = OPT.get("routes", "A,B").split(",")
rows = []; T0 = time.time()
for ti, (name, drags) in enumerate(TASKS):
    if only and not any(name.startswith(x) for x in only.split(",")): continue
    for rt in routes:
        r5.reset(MODE); out = []
        for di, dg in enumerate(drags):
            rng = np.random.default_rng(1000 * ti + 10 * di + (0 if rt == "A" else 5))
            R.rebind(); a = R.joint_world()[0][B.j(dg["j"])]
            bulge = 0.0 if rt == "A" else float(rng.choice([-1, 1]) * rng.uniform(0.15, 0.3))
            ev = hand_events(a, dg["to"], rng, bulge=bulge, jump_p=(0.35 if rt == "A" else 0.5))
            mid = None
            if dg.get("mid"):
                fr_, what, js = dg["mid"]; mvk = [k for k, e in enumerate(ev) if e[0] == "mv"]; kk = mvk[int(fr_ * len(mvk))]
                jn_ = B.n(js)
                if what == "pin": mid = {kk: (lambda d, jn_=jn_: (d.apply(jn_, "PIN_LOC"), d.apply(jn_, "PIN_ROT")))}
                else: mid = {kk: (lambda d, jn_=jn_: d.apply(jn_, "CLEAR_JOINT"))}
            rec = run_drag(dg["j"], ev, pinlist(dg.get("pins", [])), dg.get("locks", []), mid)
            rec.update(task=name, route=rt, drag=di); out.append(rec)
            print("DRAG", name.split()[0], rt, di, json.dumps({k: v for k, v in rec.items() if k not in ("step_ms", "pop_list")}, default=str), flush=True)
        rows.append(dict(task=name, route=rt, drags=out))
allr = [d for r in rows for d in r["drags"]]; st = [x for d in allr for x in d["step_ms"]]
summ = dict(code=CODE, kind=KIND, map=G["MAP"], set=OPT.get("set", "T"), drags=len(allr), unfollowed_moves_total=sum(d["unfollowed_moves"] for d in allr), drags_with_unfollowed=sum(1 for d in allr if d["unfollowed_moves"]),
            pops=sum(d["pops"] for d in allr), pops_in_reach=sum(d["pops_in_reach"] for d in allr), pop_max_mm=max([d["pop_max_mm"] for d in allr] or [0]),
            slip_max_mm=max([d["slip_max_mm"] for d in allr] or [0]), slip_release_max_mm=max([d["slip_release_mm"] for d in allr] or [0]), press_loss_max_mm=max([d["press_read_loss_mm"] for d in allr] or [0]),
            miss_release_median_mm=float(np.median([d["miss_release_mm"] for d in allr])), first_frame_jump_max_mm=max([d["first_frame_jump_mm"] for d in allr] or [0]),
            step_ms=dict(median=float(np.median(st)), p95=float(np.percentile(st, 95)), max=float(max(st)), n=len(st)), seconds=round(time.time() - T0, 1))
print("SUMMARY", json.dumps(summ), flush=True)
r5.dumpj("wt_%s_%s.json" % (KIND, TAG), dict(summary=summ, rows=rows))
bpy.ops.wm.quit_blender()
