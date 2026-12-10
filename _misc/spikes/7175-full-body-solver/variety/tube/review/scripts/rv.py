"""REVIEW tests for the tube subject (own code; drag machinery = tlr.py, the tester's copy of v5_3/review/scripts/rvw.py, measuring every shown frame on the evaluated rig).
usage: rb.sh <tag> <rig> rv.py -- <subject> <test[,test]> [map=<stem in review/maps>] [sv=<json for map.solver>] [skw=<json solver kw>] [tag=..] [routes=A,B] [env=K:V;K:V]
tests: blind, long, handstart, harm, fade, snap, s01, buckle, yasym"""
import sys, os, json, math, time, copy, traceback
A = sys.argv[sys.argv.index("--") + 1:]; SUBJ = A[0]; TESTS = A[1].split(","); OPT = dict(a.split("=", 1) for a in A[2:] if "=" in a)
for kv in (OPT.get("env", "").split(";") if OPT.get("env") else []):
    k, v = kv.split(":", 1); os.environ[k] = v
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/review/scripts"))
import bpy, numpy as np
import tlr as tl
import puppet as pp
_dumps = json.dumps
json.dumps = lambda o, **k: _dumps(o, default=lambda x: float(x) if isinstance(x, np.floating) else (int(x) if isinstance(x, np.integer) else (x.tolist() if isinstance(x, np.ndarray) else str(x))), **k)  # REVIEW: float32 in prints
RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/review/")
TAG = OPT.get("tag", "x"); MAPN = OPT.get("map", SUBJ)
M = json.load(open(RV + "maps/%s.json" % MAPN)); M.setdefault("solver", {}).update(json.loads(OPT.get("sv", "{}")))
SKW = json.loads(OPT.get("skw", "{}"))
G = tl.init(SUBJ, map_override=M, solver_kw=SKW); S = G["S"]; MM = G["MM"]; R = G["R"]
RES = dict(subject=SUBJ, map=MAPN, solver_section=M.get("solver"), skw=SKW, env=OPT.get("env"), code=tl.CODE, tests={}); CAPS = {}
names = list(S.names); body = [i for i in range(S.N) if not S.is_end[i]]
if SUBJ == "SN":
    ROLE = dict(root="s01", q1="s05", mid="s09", q3="s13", neck="s16", head="head", tip="jaw_up", jtip="jaw_up.tip")
elif SUBJ == "C4":
    ROLE = dict(root="root1", tip="A3.tip", btip="B3.tip", mid="A2", bmid="B2")
else:
    tipj = G["tips"][-1]; ch = [i for i in body if i == 0 or S.anc[tipj, i]]; n_ = len(ch)
    pick = lambda f: names[ch[min(n_ - 1, max(0, int(round(f * (n_ - 1)))))]]
    ROLE = dict(root=names[0], q1=pick(0.25), mid=pick(0.5), q3=pick(0.75), tip=names[tipj])
JR = {k: S.idx[v] for k, v in ROLE.items()}
tl.reset(); P_ = tl.pos(); TIP = JR["tip"]; ROOT = JR["root"]
AX = tl.unit(P_[TIP] - P_[ROOT]); Z = np.array([0, 0, 1.0]); UP = tl.unit(Z - (Z @ AX) * AX) if abs(AX @ Z) < 0.9 else np.array([0, 1.0, 0]); SIDE = np.cross(AX, UP)
LC = float(sum(G["SEG0"][i] for i in range(S.N) if i != ROOT and (i == TIP or S.anc[TIP, i])))
print("ROLES", ROLE, "LC", LC, flush=True)


def J(r): return JR[r] if r in JR else S.idx[r]
def at(a, u, s): return lambda P, R0: R0 + LC * (a * AX + u * UP + s * SIDE)
def rel(a, u, s, r): return lambda P, R0, r=r: P[J(r)] + LC * (a * AX + u * UP + s * SIDE)
def circ(c, rad, n=12, revs=1.0): return [lambda P, R0, k=k: R0 + LC * (c[0] * AX + (c[1] + rad * math.cos(2 * math.pi * revs * (k + 1) / n)) * UP + (c[2] + rad * math.sin(2 * math.pi * revs * (k + 1) / n)) * SIDE) for k in range(n)]
def D(j, to, pins=(), mid=None, erratic=None): return dict(j=j, to=to, pins=list(pins), mid=mid, erratic=erratic)


def erratic_events(a, center, rng, n=140, amp=0.12):
    """REVIEW: an erratic hand: a random walk around `center` (steps 3-25 mm, sudden turns, speed changes, small hesitations), ending back at the walk's first point"""
    ev = [("mv", p, "main") for p in tl.segment(a, center, rng, 10.0, 1.0)]; cur = center.copy(); v = np.zeros(3)
    for k in range(n):
        v = 0.6 * v + rng.normal(size=3) * rng.uniform(3, 25) * MM; v -= (v @ AX) * AX * 0.5
        cur = cur + v; off = cur - center
        if np.linalg.norm(off) > amp * LC: cur = center + off / np.linalg.norm(off) * amp * LC
        ev.append(("mv", cur.copy() + rng.normal(size=3) * 0.5 * MM, "main"))
        if rng.random() < 0.05: ev.append(("pause", float(rng.uniform(40, 200))))
    ev += [("mv", p, "main") for p in tl.segment(cur, center, rng, 6.0, 0.5)] + [("pause", 400)]
    return ev


def run_task(tname, drags, rt, seed):
    tl.reset(); X0 = tl.mesh_world(); Pstart = tl.pos().copy(); R0 = Pstart[ROOT].copy(); out = []; pins_last = []; tgt_last = None
    for di, dg in enumerate(drags):
        rng = np.random.default_rng(seed + 10 * di + (0 if rt == "A" else 5))
        dj = J(dg["j"]); P = tl.pos(); a = P[dj]
        if dg["erratic"] is not None:
            ctr = dg["erratic"](P, R0); ev = erratic_events(a, ctr, rng); tgt_last = ctr
        else:
            wps = [f(P, R0) for f in dg["to"]]; tgt_last = wps[-1]
            bulge = 0.0 if rt == "A" else float(rng.choice([-1, 1]) * rng.uniform(0.15, 0.3))
            ev = tl.hand_events(a, wps, rng, bulge=bulge, jump_p=(0.35 if rt == "A" else 0.5))
        pins = [dict(joint=tl.jn(J(r)), kind=k) for r, k in dg["pins"]]; pj = [J(r) for r, k in dg["pins"]]; mid = None
        if dg["mid"]:
            fr_, what, rr, kd = dg["mid"]; mvk = [k for k, e in enumerate(ev) if e[0] == "mv"]; kk = mvk[int(fr_ * len(mvk))]; jj = tl.jn(J(rr)); pj.append(J(rr))
            mid = {kk: (lambda s, jj=jj, kd=kd: s.set_pin(jj, kd))} if what == "pin" else {kk: (lambda s, jj=jj: s.clear_pin(jj))}
        pins_last = [P[j].copy() for j in pj]
        rec = tl.run_drag(dj, ev, pins=pins, mid=mid, exact=True, cap_ms=250.0)
        sm = tl.summarize(rec, pj); sm["drag"] = di; sm["pins"] = [p["joint"] + ":" + p["kind"] for p in pins]
        sm["first_frame_jump_mm"] = round(float(rec["frames"]["jump"][0]) if rec["frames"]["jump"] else 0.0, 2)
        bend, tw, rv = tl.bend_twist(); sm["twist_local_max_end"] = round(float(np.abs(tw).max()), 2); sm["bend_max_end"] = round(float(bend.max()), 1)
        trp = tl.twist_report(rec["D1"]); sm["roll_per_bone_max_end"] = trp["per_bone_max"]; sm["roll_tip_end"] = trp["tip_roll"]
        out.append(sm)
        print("DRAG", tname.split()[0], rt, di, json.dumps({k: sm[k] for k in ("dragged", "pops", "pops_in_reach", "pops_out", "pop_max_mm", "pop_max_in_reach", "pop_max_deg", "slip_max_mm", "miss_release_mm", "release_jump_mm", "untouched_moved_mm", "twist_local_max_end", "roll_per_bone_max_end", "roll_tip_end", "bend_max_end", "first_frame_jump_mm")}),
              "lag", sm["lag_ms"]["p95"], "step", sm["step_ms"]["median"], sm["step_ms"]["max"], "vsx", (sm["shown_vs_exact"] or {}).get("max"), "gap", sm["rig_gap_frame_max_mm"], "unf", sm["unfollowed"], flush=True)
        if sm["pop_list"]: print("   POPS", json.dumps(sm["pop_list"][:4]), flush=True)
    CAPS["%s_%s" % (tname.split()[0], rt)] = dict(X0=X0, X1=tl.mesh_world(), P0=Pstart / MM / 1000.0, P1=tl.pos() / MM / 1000.0, target=np.asarray(tgt_last) / MM / 1000.0, **({"pins": np.array(pins_last) / MM / 1000.0} if pins_last else {}))
    return dict(task=tname, route=rt, drags=out)


# ------------------------------------------------------------------------------------------------ blind tasks (designed by the reviewer, never used to tune anything)
def t_blind():
    if SUBJ == "C4" or SUBJ == "SN": raise ValueError("blind tasks are for the plain chains (T12, C2, C1)")
    T = [
        ("U01 wave: base pinned (both), the tip zig-zags sideways, then a pin on the middle mid-drag", [D("tip", [at(0.75, 0.25, 0.3), at(0.7, -0.2, 0.35), at(0.75, 0.25, 0.42), at(0.7, -0.2, 0.48)], [("root", "both")]),
                                                                                                  D("tip", [at(0.55, 0.4, -0.2)], [("root", "both")], mid=(0.5, "pin", "mid", "loc"))]),
        ("U02 tight hook over the base, then pin the tip and push the 3/4 joint out", [D("tip", [at(0.05, 0.32, 0.08)], [("root", "loc")]), D("q3", [rel(0.15, 0.12, 0.0, "q3")], [("root", "loc"), ("tip", "loc")])]),
        ("U03 wrap: base pinned, the 3/4 joint circles a post, then the tip curls in", [D("q3", circ((0.55, 0.0, 0.0), 0.15), [("root", "both")]), D("tip", [at(0.35, 0.3, 0.25)], [("root", "both")])]),
        ("U04 curl, then both ends pinned: lift the 1/4 joint, then push the 3/4 joint down with the 1/4 joint pinned", [D("tip", [at(0.6, 0.0, 0.4)], [("root", "loc")]),
                                                                                                  D("q1", [rel(0.0, 0.15, 0.0, "q1")], [("root", "loc"), ("tip", "loc")]), D("q3", [rel(0.0, -0.12, 0.05, "q3")], [("root", "loc"), ("tip", "loc"), ("q1", "loc")])]),
        ("U05 pick up from the floor: nothing pinned tip up, then base pinned and the tip sweeps behind the base", [D("tip", [rel(-0.1, 0.5, 0.0, "tip")], []),
                                                                                                  D("tip", [at(-0.3, 0.3, 0.3), at(-0.5, 0.0, 0.4)], [("root", "loc")])]),
        ("U06 erratic hand around one point, base pinned", [D("tip", None, [("root", "loc")], erratic=lambda P, R0: R0 + LC * (0.7 * AX + 0.3 * UP))]),
        ("U07 anchor swap: tip placed, then tip pinned and the base moved, then the middle pulled with the tip pin switched off mid-drag", [D("tip", [at(0.6, 0.4, 0.0)], [("root", "loc")]),
                                                                                                  D("root", [rel(0.2, -0.1, 0.2, "root")], [("tip", "loc")]), D("mid", [rel(0.0, 0.1, -0.15, "mid")], [("root", "loc")], mid=(0.4, "unpin", "tip", "loc"))]),
        ("U08 middle pinned, the tip pulled around it, then the root pulled the other way", [D("tip", [at(0.5, 0.3, 0.3), at(0.45, -0.3, 0.3)], [("mid", "loc")]), D("root", [rel(-0.1, 0.1, -0.2, "root")], [("mid", "loc")])]),
    ]
    out = []; ONLY = OPT["only"].split("/") if "only" in OPT else None
    for ti, (tn, dr) in enumerate(T):
        if ONLY and tn.split()[0] not in ONLY: continue
        for rt in OPT.get("routes", "A,B").split(","):
            out.append(run_task(tn, dr, rt, 7000 + 100 * ti))
    RES["tests"]["blind"] = out


# ------------------------------------------------------------------------------------------------ long session: 30 drags in a row, pins added and removed, no reset
def ctl_report():
    q = []; ang = []; neg = 0
    for pb in R.ob.pose.bones:
        if pb.rotation_mode == 'QUATERNION':
            v = np.array(pb.rotation_quaternion); q.append(abs(np.linalg.norm(v) - 1)); ang.append(math.degrees(2 * math.acos(min(1.0, abs(v[0]))))); neg += int(v[0] < 0)
    return dict(quat_norm_err_max=round(max(q, default=0), 6), max_turn_deg=round(max(ang, default=0), 1), negative_w=neg, loc_max_mm=round(max(np.linalg.norm(np.array(pb.location)) for pb in R.ob.pose.bones) * 1e3, 1))


def t_long():
    tl.reset(); rng = np.random.default_rng(31); rows = []; roles = [r for r in ("tip", "q3", "mid", "q1", "root") if r in JR]
    pin_opts = [[], [("root", "loc")], [("root", "both")], [("mid", "loc")], [("root", "loc"), ("tip", "loc")], [("q1", "loc")], [("tip", "loc")]]
    for k in range(30):
        dr = roles[int(rng.integers(len(roles)))]; dj = J(dr)
        pins = [p for p in pin_opts[int(rng.integers(len(pin_opts)))] if J(p[0]) != dj]
        P = tl.pos(); pose = R.read_pose()[0]; loss = float(np.linalg.norm(np.asarray(pose.P) - P, axis=1).max() / MM)
        d = rng.normal(size=3); d /= np.linalg.norm(d); tgt = P[dj] + d * rng.uniform(0.1, 0.35) * LC
        ev = tl.hand_events(P[dj], [tgt], rng, jump_p=0.3)
        mid = None
        if rng.random() < 0.3 and pins:
            mvk = [q for q, e in enumerate(ev) if e[0] == "mv"]; kk = mvk[len(mvk) // 2]; jj = pins[0][0]; mid = {kk: (lambda s, jj=tl.jn(J(jj)): s.clear_pin(jj))}
        rec = tl.run_drag(dj, ev, pins=tl.pins_of([(J(r), kd) for r, kd in pins]), mid=mid, exact=False)
        sm = tl.summarize(rec, [J(r) for r, kd in pins])
        rows.append(dict(k=k, dragged=dr, pins=pins, unpin_mid=bool(mid), press_read_loss_mm=round(loss, 3), miss=sm["miss_release_mm"], pops_in=sm["pops_in_reach"], pop_max_in=sm["pop_max_in_reach"], pops=sm["pops"], slip=sm["slip_max_mm"], gap=sm["rig_gap_frame_max_mm"], release_jump=sm["release_jump_mm"], stretch=sm["stretch_max_mm"]))
        print("LONG", json.dumps(rows[-1]), flush=True)
    P = tl.pos(); pose = R.read_pose()[0]
    RES["tests"]["long"] = dict(rows=rows, end_read_loss_mm=round(float(np.linalg.norm(np.asarray(pose.P) - P, axis=1).max() / MM), 3), controls=ctl_report())
    print("LONGEND", json.dumps({k: v for k, v in RES["tests"]["long"].items() if k != "rows"}), flush=True)
    CAPS["long_end"] = dict(X0=G.get("X_rest", tl.mesh_world()), X1=tl.mesh_world(), P1=P / MM / 1000.0, target=P[TIP] / MM / 1000.0)


# ------------------------------------------------------------------------------------------------ a start pose made by hand with the rig's own bones
def t_handstart():
    from mathutils import Quaternion, Vector
    tl.reset(); rng = np.random.default_rng(5)
    for pb in R.ob.pose.bones:
        if pb.name in S.idx and not S.is_end[S.idx[pb.name]]:
            ax_ = rng.normal(size=3); ax_ /= np.linalg.norm(ax_); pb.rotation_mode = pb.rotation_mode
            q = Quaternion(Vector(ax_.tolist()), math.radians(rng.uniform(5, 25)))
            if pb.rotation_mode == 'QUATERNION': pb.rotation_quaternion = q
            else: pb.rotation_euler = q.to_euler(pb.rotation_mode)
    R.ob.pose.bones[ROLE["root"]].location = (0.05, -0.08, 0.03)
    R.vl.update(); Xh = tl.mesh_world(); P = tl.pos(); pose = R.read_pose()[0]; loss = float(np.linalg.norm(np.asarray(pose.P) - P, axis=1).max() / MM)
    out = dict(press_read_loss_mm=round(loss, 4))
    a = P[TIP]; rec = tl.run_drag(TIP, [("mv", a.copy(), "main")] * 6 + [("pause", 300)], pins=tl.pins_of([(ROOT, "loc")]), exact=False)
    out["touch_mesh_mm"] = round(float(np.linalg.norm(tl.mesh_world() - Xh, axis=1).max() * 1e3), 4)
    rng = np.random.default_rng(6); ev = tl.hand_events(a, [a + LC * (0.1 * AX + 0.2 * UP + 0.1 * SIDE)], rng)
    rec = tl.run_drag(TIP, ev, pins=tl.pins_of([(ROOT, "loc")]), exact=False); sm = tl.summarize(rec, [ROOT])
    out.update(target_dist_from_root_over_L=round(float(np.linalg.norm(rec["tgt"] - P[ROOT]) / LC), 3), tip_dist_after_over_L=round(float(np.linalg.norm(rec["P1"][TIP] - rec["P1"][ROOT]) / LC), 3), drag_miss=sm["miss_release_mm"], first_frame_jump=round(float(rec["frames"]["jump"][0]), 2), pops=sm["pops"], pop_max=sm["pop_max_mm"], slip=sm["slip_max_mm"], root_loc_after=[round(x, 4) for x in R.ob.pose.bones[ROLE["root"]].location])
    RES["tests"]["handstart"] = out; print("HANDSTART", json.dumps(out), flush=True)
    CAPS["handstart"] = dict(X0=Xh, X1=tl.mesh_world(), P1=tl.pos() / MM / 1000.0, target=rec["tgt"] / MM / 1000.0, pins=np.array([P[ROOT]]) / MM / 1000.0)


# ------------------------------------------------------------------------------------------------ do no harm, keys, auto key playback
def t_harm():
    sc = bpy.context.scene; out = {}
    # touch: press, no movement, release
    rows = []
    for r, pins in (("tip", [("root", "loc")]), ("mid", []), ("root", [("tip", "both")])):
        tl.reset(); Xs = tl.mesh_world(); a = tl.pos()[J(r)]; nk0 = R.count_keys()
        tl.run_drag(J(r), [("mv", a.copy(), "main")] * 8 + [("pause", 500)], pins=tl.pins_of([(J(p), k) for p, k in pins]), exact=False)
        rows.append(dict(dragged=r, mesh_mm=round(float(np.linalg.norm(tl.mesh_world() - Xs, axis=1).max() * 1e3), 5), keys=R.count_keys() - nk0))
    out["touch"] = rows
    # cancel after a long drag and in a pending jump
    rows = []
    for r, how in (("tip", "long"), ("mid", "jump"), ("tip", "fade")):
        tl.reset(); a = tl.pos()[J(r)]; Xs = tl.mesh_world(); o = LC * (0.2 * AX + 0.3 * UP); mid = None; pins = [(ROOT, "loc")]
        if how == "long": ev = tl.evs(tl.smooth(a, a + o, 80), 100)
        elif how == "jump": ev = tl.evs(tl.smooth(a, a + 0.3 * o, 8), 0) + [("mv", a + 1.5 * o, "jump")]
        else: ev = tl.evs(tl.smooth(a, a + 0.5 * o, 20), 0) + [("mv", a + 0.5 * o, "main")] * 3 + [("pause", 30)]; pins = [(ROOT, "loc"), (JR["mid"], "loc")]; mid = {21: (lambda s: s.clear_pin(ROLE["mid"]))}
        rec = tl.run_drag(J(r), ev, pins=tl.pins_of(pins), mid=mid, exact=False, action_at_release="cancel")
        rows.append(dict(dragged=r, how=how, cancel_mesh_mm=round(rec["cancel_mesh_mm"], 5), mesh_vs_start_mm=round(float(np.linalg.norm(tl.mesh_world() - Xs, axis=1).max() * 1e3), 5)))
    out["cancel"] = rows
    # keyed frames untouched: key 3 hand poses at 1, 12, 24, drag at frame 18 (auto key off), compare frames 1, 12, 24 and 30
    tl.reset(); from mathutils import Quaternion, Vector
    keyed = {}
    keyloc = OPT.get("keyloc", "0") == "1"
    for f, angd in ((1, 0.0), (12, 20.0), (24, -25.0)):
        sc.frame_set(f)
        for pb in R.ob.pose.bones:
            if pb.name in S.idx and not S.is_end[S.idx[pb.name]]:
                pb.rotation_quaternion = Quaternion(Vector((1, 0, 0)), math.radians(angd / 4)); pb.keyframe_insert("rotation_quaternion", frame=f)
                if keyloc: pb.keyframe_insert("location", frame=f)
        R.vl.update()
    loc0 = [round(x * 1e3, 3) for x in R.ob.pose.bones[ROLE["root"]].location]
    for f in (1, 12, 24, 30): sc.frame_set(f); R.vl.update(); keyed[f] = tl.mesh_world()
    sc.frame_set(18); R.vl.update(); a = tl.pos()[TIP]; rng = np.random.default_rng(3)
    tl.run_drag(TIP, tl.hand_events(a, [a + LC * (0.1 * AX + 0.25 * SIDE)], rng), pins=tl.pins_of([(ROOT, "loc")]), exact=False)
    rows = {}
    for f in (1, 12, 24, 30): sc.frame_set(f); R.vl.update(); rows[f] = round(float(np.linalg.norm(tl.mesh_world() - keyed[f], axis=1).max() * 1e3), 5)
    out["keyed_frames_after_drag_at_18_mm"] = rows; out["keyed_with_location_keys"] = keyloc; out["root_location_mm_before_after"] = [loc0, [round(x * 1e3, 3) for x in R.ob.pose.bones[ROLE["root"]].location]]
    # auto key through the kit's key path: pose + key at 1, pose + key at 20, playback
    R.clear_animation(); R.reset_pose(G["MODE"]); sc.frame_set(1); R.vl.update()
    a = tl.pos()[TIP]; rng = np.random.default_rng(4)
    rec = tl.run_drag(TIP, tl.hand_events(a, [a + LC * (-0.3 * AX + 0.35 * UP + 0.1 * SIDE)], rng), pins=tl.pins_of([(ROOT, "loc")]), exact=False)
    n1 = R.key_controls(rec["sess"].controls, 1, switch_props=False); M1 = tl.mesh_world()
    sc.frame_set(20); R.vl.update(); a = tl.pos()[TIP]
    rec2 = tl.run_drag(TIP, tl.hand_events(a, [tl.pos()[ROOT] + LC * (0.5 * AX - 0.4 * UP - 0.3 * SIDE)], rng), pins=tl.pins_of([(ROOT, "loc")]), exact=False)
    n20 = R.key_controls(rec2["sess"].controls, 20, switch_props=False); M20 = tl.mesh_world()
    pf = {}
    for f in range(1, 21):
        sc.frame_set(f); R.vl.update(); X = tl.mesh_world(); t = (f - 1) / 19.0
        pf[f] = dict(vs1=round(float(np.linalg.norm(X - M1, axis=1).max() * 1e3), 3), vs20=round(float(np.linalg.norm(X - M20, axis=1).max() * 1e3), 3), vs_blend=round(float(np.linalg.norm(X - ((1 - t) * M1 + t * M20), axis=1).max() * 1e3), 1),
                 tip_len_err_mm=round(tl.stretch_mm(tl.pos()), 3))
    out["keyplay"] = dict(keys1=n1, keys20=n20, frame1_vs_posed=pf[1]["vs1"], frame20_vs_posed=pf[20]["vs20"], inbetween_vs_blend_max=max(v["vs_blend"] for f, v in pf.items() if 1 < f < 20), stretch_max=max(v["tip_len_err_mm"] for v in pf.values()), per_frame=pf, controls=ctl_report())
    sc.frame_set(10); R.vl.update(); CAPS["keyplay_f10"] = dict(X0=M1, X1=tl.mesh_world(), P1=tl.pos() / MM / 1000.0, target=tl.pos()[TIP] / MM / 1000.0)
    sc.frame_set(1)
    RES["tests"]["harm"] = out; print("HARM", json.dumps({k: (v if k != "keyplay" else {kk: vv for kk, vv in v.items() if kk != "per_frame"}) for k, v in out.items()}), flush=True)


# ------------------------------------------------------------------------------------------------ a pin switched off with the mouse still: creep, time, and the release while it fades
def t_fade():
    rows = []
    for wait in (0, 50, 150, 300, 600, 1000):
        tl.reset(); P = tl.pos(); a = P[TIP]; tgt = P[ROOT] + LC * (0.55 * AX + 0.45 * UP + 0.15 * SIDE)
        ev = tl.evs(tl.smooth(a, tgt, 40), 300) + [("mv", tgt.copy(), "main")] + ([("pause", wait)] if wait else [])
        kk = 41                                                                       # the event index of the repeated (still) mouse point (40 is the pause)
        rec = tl.run_drag(TIP, ev, pins=tl.pins_of([(ROOT, "loc"), (JR["mid"], "loc")]), mid={kk: (lambda s: s.clear_pin(ROLE["mid"]))}, exact=False)
        fr = rec["frames"]; t_tog = next(x[0] for x in rec["tl"] if x[1] == kk)
        fidx = [f for f in range(len(fr["kind"])) if fr["t1"][f] >= t_tog]
        Pt = fr["Psol"][fidx[0] - 1] if fidx and fidx[0] > 0 else rec["P0"]
        creep = max([tl.jmm(fr["Psol"][f], Pt) for f in fidx], default=0.0); per = max([fr["jump"][f] for f in fidx], default=0.0)
        pend_end = max([fr["t1"][f] for f in fidx if fr["pending"][f]], default=t_tog) - t_tog
        rows.append(dict(wait_ms=wait, frames_after_toggle=len(fidx), creep_shown_mm=round(creep, 1), per_frame_max_mm=round(per, 1), pending_for_ms=round(pend_end, 0), release_jump_mm=round(rec["release_jump_mm"], 1), pending_at_release=rec["pending_at_release"],
                         fading_left_at_release=None, mid_moved_total_mm=round(float(np.linalg.norm(rec["P1"][JR["mid"]] - P[JR["mid"]]) / MM), 1)))
        print("FADE", json.dumps(rows[-1]), flush=True)
    # the same target with the mid pin never set (what the fade relaxes toward)
    tl.reset(); P = tl.pos(); a = P[TIP]; tgt = P[ROOT] + LC * (0.55 * AX + 0.45 * UP + 0.15 * SIDE)
    r1 = tl.run_drag(TIP, tl.evs(tl.smooth(a, tgt, 40), 300), pins=tl.pins_of([(ROOT, "loc")]), exact=False); P_free = r1["P1"].copy()
    tl.reset(); r2 = tl.run_drag(TIP, tl.evs(tl.smooth(a, tgt, 40), 300), pins=tl.pins_of([(ROOT, "loc"), (JR["mid"], "loc")]), exact=False); P_pin = r2["P1"].copy()
    RES["tests"]["fade"] = dict(rows=rows, pinned_vs_unpinned_solution_mm=round(tl.jmm(P_free, P_pin), 1), fade_rule="x0.5 per solving call down to 1e-2, then x0.85 down to 1e-4 (puppet.py:66-69): 7 + 29 = 36 calls")
    print("FADEREF", RES["tests"]["fade"]["pinned_vs_unpinned_solution_mm"], flush=True)


# ------------------------------------------------------------------------------------------------ pop near full extension (ray 0.05 deg off the axis), frame by frame
def t_snap():
    out = []
    for ang in (0.05, 5.0, 30.0):
        tl.reset(); P0 = tl.pos(); R0 = P0[ROOT]; d = math.cos(math.radians(ang)) * AX + math.sin(math.radians(ang)) * UP
        n = int(0.9 * LC / MM / 8.0); pts = [R0 + (0.6 + 0.9 * (k + 1) / n) * LC * d for k in range(n)]
        ev = tl.evs(tl.smooth(P0[TIP], R0 + 0.6 * LC * d, 30), 200) + tl.evs(pts, 400)
        rec = tl.run_drag(TIP, ev, pins=tl.pins_of([(ROOT, "loc")]), exact=False); fr = rec["frames"]; pp_ = tl.pops(fr)
        big = sorted(pp_, key=lambda p: -p["mm"])[:3]; detail = []
        for p in big:
            f = p["f"]; Pa = fr["Psol"][f - 1]; Pb = fr["Psol"][f]; ra = float(np.linalg.norm(Pa[TIP] - Pa[ROOT]) / LC); rb = float(np.linalg.norm(Pb[TIP] - Pb[ROOT]) / LC)
            mouse_r = float(np.linalg.norm(rec["tl"][fr["tk"][f]][2] - R0) / LC)
            # the bend plane before / after: the component of the middle joint's offset from the root->tip line, along UP and SIDE
            def plane(Pq):
                m = Pq[JR["mid"]] - Pq[ROOT]; ax_ = tl.unit(Pq[TIP] - Pq[ROOT]); off = m - (m @ ax_) * ax_; return [round(float(off @ UP) / MM, 1), round(float(off @ SIDE) / MM, 1)]
            detail.append(dict(frame=f, kind=fr["kind"][f], mm=p["mm"], joint=p["joint"], deg=p["deg"], mouse_step=p["mouse"], tip_r_before=round(ra, 4), tip_r_after=round(rb, 4), mouse_r=round(mouse_r, 4),
                               mid_offset_up_side_before=plane(Pa), mid_offset_up_side_after=plane(Pb), shown_pending=fr["pending"][f]))
        sm = tl.summarize(rec, [ROOT])
        out.append(dict(ray_deg=ang, pops=sm["pops"], pop_max=sm["pop_max_mm"], worst=detail)); print("SNAP", json.dumps(out[-1]), flush=True)
    RES["tests"]["snap"] = out


# ------------------------------------------------------------------------------------------------ snake S01 route A as the tester ran it (seed and path), frame by frame
def t_s01():
    if SUBJ != "SN": raise ValueError("SN only")
    out = []
    for dj_name in OPT.get("s01drag", "jaw_up").split("/"):
        tl.reset(); P = tl.pos(); R0 = P[0].copy()
        # the tester's frame for SN tasks: ax0 = jaw_up - root, up = vertical part, Lc = chain length to jaw_up (t_tasks.py)
        tipT = S.idx["jaw_up"]; ax0 = tl.unit(P[tipT] - P[0]); upT = tl.unit(Z - (Z @ ax0) * ax0); sideT = np.cross(ax0, upT)
        Lc = float(sum(G["SEG0"][i] for i in range(S.N) if i != 0 and (i == tipT or S.anc[tipT, i])))
        wps = [R0 + Lc * (0.8 * ax0 + 0.3 * sideT), R0 + Lc * (0.7 * ax0 - 0.3 * sideT), R0 + Lc * (0.8 * ax0 + 0.25 * sideT)]
        rng = np.random.default_rng(0); dj = S.idx[dj_name]
        if dj_name != "jaw_up": wps = [w + (P[dj] - P[tipT]) for w in wps]
        ev = tl.hand_events(P[dj], wps, rng, bulge=0.0, jump_p=0.35)
        rec = tl.run_drag(dj, ev, pins=tl.pins_of([(0, "loc")]), exact=True); fr = rec["frames"]; sm = tl.summarize(rec, [0])
        pp_ = sorted(tl.pops(fr), key=lambda p: -p["mm"])[:4]
        det = []
        for p in pp_:
            f = p["f"]; Wa = None
            d = np.linalg.norm(fr["Psol"][f] - fr["Psol"][f - 1], axis=1) / MM
            top = np.argsort(-d)[:4]
            det.append(dict(frame=f, kind=fr["kind"][f], mm=p["mm"], joint=p["joint"], deg=p["deg"], deg_joint=p["deg_joint"], mouse=p["mouse"], miss=p["miss"], solver_frame_moves={names[i]: round(float(d[i]), 1) for i in top},
                            vs_exact=(round(fr["vs_exact"][f], 1) if "vs_exact" in fr and np.isfinite(fr["vs_exact"][f]) else None), pending=fr["pending"][f]))
        out.append(dict(dragged=dj_name, skw=SKW, pops=sm["pops"], pops_in_reach=sm["pops_in_reach"], pop_max=sm["pop_max_mm"], pop_max_deg=sm["pop_max_deg"], miss=sm["miss_release_mm"], shown_vs_exact=sm["shown_vs_exact"], worst=det,
                        twist_local_max_end=round(float(np.abs(tl.bend_twist()[1]).max()), 1)))
        print("S01", json.dumps(out[-1]), flush=True)
    RES["tests"]["s01"] = out


# ------------------------------------------------------------------------------------------------ snake: head pinned, tail dragged toward it, B visited twice (the tester's revisit case) + solver cost of both shapes
def t_buckle():
    if SUBJ != "SN": raise ValueError("SN only")
    tipT = S.idx["jaw_up"]; tl.reset(); P = tl.pos(); ax0 = tl.unit(P[tipT] - P[0]); upT = tl.unit(Z - (Z @ ax0) * ax0); sideT = np.cross(ax0, upT)
    Lc = float(sum(G["SEG0"][i] for i in range(S.N) if i != 0 and (i == tipT or S.anc[tipT, i])))
    SOLV = G["SOLV"]; costs = []
    orig = SOLV.solve
    def wrapped(*a, **k):
        o = orig(*a, **k)
        try:
            inn = SOLV.inner(0); costs.append(float(getattr(o, "info", {}).get("cost", float("nan"))) if hasattr(o, "info") else float("nan"))
        except Exception: costs.append(float("nan"))
        return o
    out = []
    for upoff in (0.1, 0.0, -0.1):
        for detour in ("side+", "side-", "none"):
            tl.reset(); P = tl.pos(); a = P[0]; Bp = a + (0.30 * ax0 + upoff * upT) * Lc
            det = {"side+": 0.12 * sideT * Lc, "side-": -0.12 * sideT * Lc, "none": None}[detour]
            ev = tl.evs(tl.smooth(a, Bp, 30), 0) + [("pause", 400)]
            if det is not None: ev += tl.evs(tl.smooth(Bp, Bp + det, 20), 0) + tl.evs(tl.smooth(Bp + det, Bp, 20), 0) + [("pause", 400)]
            rec = tl.run_drag(0, ev, pins=tl.pins_of([(tipT, "loc")]), exact=False)
            P1 = rec["P1"]; mids = [S.idx["s%02d" % k] for k in (5, 9, 13)]
            bow = [round(float((P1[m] - P[m]) @ upT) / MM, 0) for m in mids] + [round(float((P1[m] - P[m]) @ sideT) / MM, 0) for m in mids]
            out.append(dict(B_up_offset=upoff, detour=detour, miss=round(rec["miss_release_mm"], 1), mid_up_s05_s09_s13_then_side=bow, P1=(P1 / MM).round(1).tolist()))
            print("BUCKLE", json.dumps({k: v for k, v in out[-1].items() if k != "P1"}), flush=True)
    RES["tests"]["buckle"] = out


def t_buckle2():
    """the two B shapes of the tester's case (direct, and via a side detour), then the staged solver run once more on the SAME problem (press reference, head pin, target B) started from
    each shape and cold from the reference; info['cost'] of every result. Equal costs = true ambiguity (mirror minima); different costs = the warm start kept a worse local minimum."""
    tipT = S.idx["jaw_up"]; tl.reset(); P = tl.pos(); ax0 = tl.unit(P[tipT] - P[0]); upT = tl.unit(Z - (Z @ ax0) * ax0); sideT = np.cross(ax0, upT)
    Lc = float(sum(G["SEG0"][i] for i in range(S.N) if i != 0 and (i == tipT or S.anc[tipT, i])))
    SOLV = G["SOLV"]; recs = {}
    upoff = float(OPT.get("upoff", "0.1"))
    for detour in ("none", "side+", "side-"):
        tl.reset(); P = tl.pos(); X0b = tl.mesh_world(); a = P[0]; Bp = a + (0.30 * ax0 + upoff * upT) * Lc
        ev = tl.evs(tl.smooth(a, Bp, 30), 0) + [("pause", 400)]
        if detour != "none":
            dv = (0.12 if detour == "side+" else -0.12) * sideT * Lc
            ev += tl.evs(tl.smooth(Bp, Bp + dv, 20), 0) + tl.evs(tl.smooth(Bp + dv, Bp, 20), 0) + [("pause", 400)]
        rec = tl.run_drag(0, ev, pins=tl.pins_of([(tipT, "loc")]), exact=False); s = rec["sess"]
        recs[detour] = dict(pose=s.pose.copy(), sess=s, P1=rec["P1"].copy(), tgt=np.asarray(s.last_target, float).copy(), cost=float(s.pose.info.get("cost", float("nan"))), X1=tl.mesh_world(), X0=X0b)
    out = dict(shapes_apart_mm={k: round(tl.jmm(recs["none"]["P1"], r["P1"]), 1) for k, r in recs.items()}, session_cost={k: r["cost"] for k, r in recs.items()}, resolve={})
    s0 = recs["none"]["sess"]; tgt = recs["none"]["tgt"]
    for src in list(recs) + ["cold"]:
        warm = {} if src == "cold" else {"n": 1, ("X", 0): (0, recs[src]["pose"].copy()), "F": (0, recs[src]["pose"].copy())}
        o = SOLV.solve(recs["none"]["pose"].copy() if src == "cold" else recs[src]["pose"].copy(), s0.pins, (0, tgt), ref=s0.ref, warm=warm, final=True)
        out["resolve"][src] = dict(cost=float(o.info.get("cost", float("nan"))), moved_from_start_mm=(round(tl.jmm(np.asarray(o.P), np.asarray(recs[src]["pose"].P)), 2) if src != "cold" else None),
                                   vs_none_mm=round(tl.jmm(np.asarray(o.P), np.asarray(recs["none"]["pose"].P)), 1), vs_side_mm=round(tl.jmm(np.asarray(o.P), np.asarray(recs["side+"]["pose"].P)), 1))
    # mirror test: reflect the 'none' shape through the plane (ax0, side) about the root->head line: is it the 'side+' shape?
    Pn = np.asarray(recs["none"]["pose"].P); Ps = np.asarray(recs["side+"]["pose"].P); o_ = Pn[tipT]; ln = tl.unit(Pn[0] - o_)
    def refl(X, nrm): Y = X - o_; return o_ + Y - 2 * np.outer(Y @ nrm, nrm)
    nrm_up = tl.unit(upT - (upT @ ln) * ln); nrm_side = tl.unit(sideT - (sideT @ ln) * ln)
    out["side+_vs_mirror_of_none_mm"] = dict(through_up=round(tl.jmm(refl(Pn, nrm_up), Ps), 1), through_side=round(tl.jmm(refl(Pn, nrm_side), Ps), 1))
    mids = [S.idx["s%02d" % k] for k in (5, 9, 13)]
    out["mid_offsets_up_side_mm"] = {k: [[round(float((np.asarray(r["pose"].P)[m] - P[m]) @ upT) / MM, 0), round(float((np.asarray(r["pose"].P)[m] - P[m]) @ sideT) / MM, 0)] for m in mids] for k, r in recs.items()}
    RES["tests"]["buckle2"] = out; print("BUCKLE2", json.dumps(out), flush=True)
    for k, r in recs.items(): CAPS["buckle_" + k] = dict(X0=r["X0"], X1=r["X1"], P1=r["P1"] / MM / 1000.0, target=R.to_world(r["tgt"]) / MM / 1000.0 if hasattr(R, "to_world") else r["tgt"] / MM / 1000.0, pins=np.array([P[tipT]]) / MM / 1000.0)


# ------------------------------------------------------------------------------------------------ the Y: mirrored drags of the two limbs
def t_yasym():
    import solve_puppet as SPm
    st = G["SOLV"].st; info = dict(g2=[names[j] for j in st["g2"]], g3=[names[j] for j in st["g3"]], g4=[names[j] for j in st["g4"]], trunk=sorted(names[j] for j in st["trunk_set"]), limb_chains=[[names[x] for x in c[:3]] for c in G["SOLV"].limb_chains])
    print("YSTAGES", json.dumps(info), flush=True)
    tl.reset(); P = tl.pos(); r0 = P[S.idx["root1"]]; out = []
    for limb in ("A", "B"):
        tipn = limb + "3.tip"; other = ("B" if limb == "A" else "A") + "3.tip"; dj = S.idx[tipn]
        for pins in ([("root1", "loc")], []):
            for k, (u, s_) in enumerate(((0.25, 0.3), (-0.2, 0.25), (0.35, -0.2))):
                tl.reset(); P = tl.pos(); a = P[dj]; v = a - r0; lat = tl.unit(np.array([v[0], 0, 0])) if abs(v[0]) > 1e-6 else np.array([1.0, 0, 0])
                tgt = a + 0.7 * (u * np.array([0, 0, 1.0]) + s_ * np.array([0, -1.0, 0]) + 0.15 * (-lat))       # mirrored in x between the limbs (lateral part points inward for both)
                rng = np.random.default_rng(50 + k)
                rec = tl.run_drag(dj, tl.hand_events(a, [tgt], rng, jump_p=0.0), pins=tl.pins_of([(S.idx[p], kd) for p, kd in pins]), exact=False); sm = tl.summarize(rec, [S.idx[p] for p, kd in pins])
                P1 = rec["P1"]; bend = tl.bend_twist()[0]
                row = dict(limb=limb, pins=[p for p, kd in pins], move=k, miss=sm["miss_release_mm"], root_moved=round(float(np.linalg.norm(P1[S.idx["root1"]] - P[S.idx["root1"]]) / MM), 1), other_tip_moved=round(float(np.linalg.norm(P1[S.idx[other]] - P[S.idx[other]]) / MM), 1),
                           bend_root_1_2_3=[round(float(bend[S.idx[n]]), 1) for n in ("root1", limb + "1", limb + "2", limb + "3")], pops=sm["pops"])
                out.append(row); print("YASYM", json.dumps(row), flush=True)
    RES["tests"]["yasym"] = dict(stages=info, rows=out)


T = dict(blind=t_blind, long=t_long, handstart=t_handstart, harm=t_harm, fade=t_fade, snap=t_snap, s01=t_s01, buckle=t_buckle, buckle2=t_buckle2, yasym=t_yasym)
for t in TESTS:
    t0 = time.time()
    try: T[t]()
    except Exception as e:
        traceback.print_exc(); RES.setdefault("errors", []).append("%s: %r" % (t, e))
    RES.setdefault("seconds", {})[t] = round(time.time() - t0, 1)
tl.jd(RV + "out/rv_%s_%s_%s.json" % (SUBJ, "_".join(TESTS), TAG), RES)
if CAPS: tl.save_caps(RV + "out/caps_rv_%s_%s_%s.npz" % (SUBJ, "_".join(TESTS), TAG), CAPS)
print("DONE")
