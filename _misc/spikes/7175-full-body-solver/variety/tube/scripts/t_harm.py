"""Do no harm, for a plain chain: (1) a press without movement writes nothing, (2) cancel is exact (also with a pending jump / mid-fade / during polish), (3) the same drag repeated gives the same pose,
(4) keyed frames are untouched (short animation keyed first), (5) toggling pins and locks with the mouse still moves nothing. Window call pattern (tl.run_drag). usage: -- <subject> [tag=..]"""
import sys, json, math
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/scripts"))
import tl, numpy as np, bpy
from mathutils import Euler
A = sys.argv[sys.argv.index("--") + 1:]; subj = A[0]; OPT = dict(a.split("=", 1) for a in A[1:] if "=" in a)
G = tl.init(subj, solver_kw=eval(OPT.get("skw", "{}")), map_extra=eval(OPT.get("mx", "None"))); S = G["S"]; MM = G["MM"]; R = G["R"]; tag = OPT.get("tag", "base")
body = [i for i in range(S.N) if not S.is_end[i]]
TIP = S.idx[OPT["tip"]] if "tip" in OPT else (S.idx["jaw_up"] if subj == "SN" else (S.idx["A3.tip"] if subj == "C4" else G["tips"][-1])); ROOT = 0
chain = [i for i in body if i == ROOT or i == TIP or S.anc[TIP, i]]; MID = chain[len(chain) // 2]
tl.reset(); P_ = tl.pos(); ax0 = tl.unit(P_[TIP] - P_[0]); Z = np.array([0, 0, 1.0])
up = tl.unit(Z - (Z @ ax0) * ax0) if abs(ax0 @ Z) < 0.9 else np.array([1.0, 0, 0]); side = np.cross(ax0, up)
Lc = float(sum(G["SEG0"][i] for i in range(S.N) if i != 0 and (i == TIP or S.anc[TIP, i])))
out = {}; sc = bpy.context.scene
pinsets = {"none": [], "root loc": [(ROOT, "loc")], "root both": [(ROOT, "both")]}

# 1. touch
rows = []
for dj, dl in ((TIP, "tip"), (MID, "mid"), (ROOT, "root")):
    for pl, pins in pinsets.items():
        if any(p[0] == dj for p in pins): continue
        tl.reset(); Xs = tl.mesh_world(); a = tl.pos()[dj]; nk0 = R.count_keys()
        rec = tl.run_drag(dj, [("mv", a.copy(), "main")] * 6 + [("pause", 400)], pins=tl.pins_of(pins), exact=False)
        rows.append(dict(dragged=dl, pins=pl, mesh_after_mm=round(float(np.linalg.norm(tl.mesh_world() - Xs, axis=1).max() * 1e3), 5), keys_added=R.count_keys() - nk0, polish_calls=rec["frames"]["kind"].count("polish")))
        print("TOUCH", rows[-1], flush=True)
# also touch from a posed (not rest) start: curl made by a drag, then a press with no move
tl.reset(); tl.run_drag(TIP, tl.evs(tl.smooth(tl.pos()[TIP], P_[0] + Lc * (0.45 * ax0 + 0.35 * up + 0.2 * side), 40), 300), pins=tl.pins_of([(ROOT, "loc")]), exact=False)
Xs = tl.mesh_world()
for dj, dl in ((TIP, "tip"), (MID, "mid"), (ROOT, "root")):
    a = tl.pos()[dj]; rec = tl.run_drag(dj, [("mv", a.copy(), "main")] * 6 + [("pause", 400)], pins=tl.pins_of([] if dj == ROOT else [(ROOT, "loc")]), exact=False)
    rows.append(dict(dragged=dl, pins="posed start", mesh_after_mm=round(float(np.linalg.norm(tl.mesh_world() - Xs, axis=1).max() * 1e3), 5))); print("TOUCH", rows[-1], flush=True)
out["touch"] = rows
# 2. cancel
rows = []
cases = [(TIP, [(ROOT, "loc")], 0.3 * ax0 + 0.3 * up), (TIP, [], 0.3 * ax0 + 0.3 * up), (MID, [(ROOT, "loc")], 0.2 * up), (ROOT, [(TIP, "loc")], 0.15 * ax0 + 0.1 * up)]
for dj, pins, off in cases:
    for how in ("pending jump", "mid-fade", "during polish", "after long drag"):
        tl.reset(); a = tl.pos()[dj]; o = off * Lc; pj = [p[0] for p in pins]
        if how == "pending jump": ev = tl.evs(tl.smooth(a, a + o * 0.4, 10), 0) + [("mv", a + 1.6 * o, "jump")]; mid = None; prs = pins
        elif how == "mid-fade":
            ev = tl.evs(tl.smooth(a, a + o * 0.4, 10), 0) + [("pause", 40)]; fj = MID if dj != MID else TIP
            mid = {9: (lambda s, fj=fj: s.clear_pin(tl.jn(fj)))}; prs = pins + [(fj, "loc")]
        elif how == "during polish": ev = tl.evs(tl.smooth(a, a + o * 0.4, 10), 0) + [("pause", 45)]; mid = None; prs = pins
        else: ev = tl.evs(tl.smooth(a, a + o * 0.6, 80), 200); mid = None; prs = pins
        rec = tl.run_drag(dj, ev, pins=tl.pins_of(prs), mid=mid, exact=False, action_at_release="cancel")
        fr = rec["frames"]
        rows.append(dict(dragged=tl.jn(dj), pins=[tl.jn(p[0]) for p in pins], how=how, pending_last=fr["pending"][-1], last_kind=fr["kind"][-1], fading=len(getattr(rec["sess"], "fading", [])), cancel_mesh_mm=round(rec["cancel_mesh_mm"], 5)))
        print("CANCEL", rows[-1], flush=True)
out["cancel"] = rows
# 3. repeat
rows = []
for dj, pins, off in ((TIP, [(ROOT, "loc")], 0.3 * ax0 + 0.3 * up), (TIP, [], 0.3 * ax0 + 0.3 * up), (MID, [(ROOT, "loc")], 0.2 * up + 0.1 * side), (ROOT, [(TIP, "loc")], 0.15 * ax0 + 0.1 * up)):
    res = []
    for rep in range(3):
        tl.reset(); a = tl.pos()[dj]; rng = np.random.default_rng(5); ev = tl.hand_events(a, [a + off * Lc], rng, jump_p=1.0)
        rec = tl.run_drag(dj, ev, pins=tl.pins_of(pins), exact=False); res.append(tl.mesh_world())
    rows.append(dict(dragged=tl.jn(dj), pins=[tl.jn(p[0]) for p in pins], repeat2_vs_1_mm=round(float(np.linalg.norm(res[1] - res[0], axis=1).max() * 1e3), 5), repeat3_vs_1_mm=round(float(np.linalg.norm(res[2] - res[0], axis=1).max() * 1e3), 5)))
    print("REPEAT", rows[-1], flush=True)
out["repeat"] = rows
# 4. keyed frames
rows = []; items = R.plan(G["MODE"]); ctr = [it[0] for it in items]; FR = list(range(1, 41))


def build():
    rng = np.random.default_rng(7); tl.reset(); sc.frame_set(1)
    for f in (1, 11, 21, 31):
        for c in ctr:
            pb_ = R.pb[c]; e = rng.uniform(-0.25, 0.25, 3); q = Euler(e, 'XYZ').to_quaternion()
            if pb_.rotation_mode == 'QUATERNION': pb_.rotation_quaternion = q
            else: pb_.rotation_euler = q.to_euler(pb_.rotation_mode)
            rp = {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(pb_.rotation_mode, "rotation_euler")
            pb_.keyframe_insert("location", frame=f, group=c); pb_.keyframe_insert(rp, frame=f, group=c)
    R.reset_pose(None); sc.frame_set(1); R.vl.update()


def frames():
    o = {}
    for g in FR: sc.frame_set(g); o[g] = tl.mesh_world()
    return o


for f, dj, pins, off, how in [(16, TIP, [(ROOT, "loc")], 0.2 * ax0 + 0.2 * up, "tip path, polish"), (16, TIP, [(ROOT, "loc")], 0.4 * ax0 + 0.3 * up, "jump, release pending"), (11, MID, [(ROOT, "loc")], 0.15 * up, "release mid-fade")]:
    build(); A0 = frames(); sc.frame_set(f); R.vl.update(); a = tl.pos()[dj]
    if how.startswith("tip path"): rec = tl.run_drag(dj, tl.evs(tl.smooth(a, a + off * Lc, 30), 300), pins=tl.pins_of(pins), exact=False)
    elif how.startswith("jump"): rec = tl.run_drag(dj, [("mv", a + off * Lc, "jump")], pins=tl.pins_of(pins), exact=False)
    else: rec = tl.run_drag(dj, tl.evs(tl.smooth(a, a + off * Lc, 10), 0) + [("pause", 50)], pins=tl.pins_of(pins + [(TIP, "loc")]), mid={9: (lambda s: s.clear_pin(tl.jn(TIP)))}, exact=False)
    n = R.key_controls(rec["sess"].controls, f, switch_props=False); A1 = frames(); ch = {g: float(np.linalg.norm(A1[g] - A0[g], axis=1).max() * 1e3) for g in FR}
    rows.append(dict(frame=f, dragged=tl.jn(dj), how=how, pending_at_release=rec["pending_at_release"], keys=n, at_drag_frame_mm=round(ch[f], 1), keyed_frames_mm={g: round(ch[g], 5) for g in (1, 11, 21, 31) if g != f}, after_last_key_max=round(max(ch[g] for g in range(32, 41)), 5)))
    print("KEYED", rows[-1], flush=True)
out["keyed"] = rows
sc.frame_set(1); tl.reset()
# 5. toggles with the mouse still: pins loc / rot / both on mid and tip, locks (stop, rot, both) on the mid joint: nothing may move
rows = []
for dj, pins, off in ((TIP, [(ROOT, "loc")], 0.3 * ax0 + 0.25 * up), (MID, [(ROOT, "loc")], 0.15 * up)):
    for what in ("pin loc", "pin rot", "pin both", "lock stop", "lock rot", "lock both", "unpin"):
        tl.reset(); a = tl.pos()[dj]; X = a + off * Lc; tj = MID if dj != MID else TIP
        ev = tl.evs(tl.smooth(a, X, 30), 300) + [("mv", X.copy(), "still")] * 4 + [("pause", 500)]
        kk = len(tl.evs(tl.smooth(a, X, 30), 0)) + 1
        if what.startswith("pin"): fn = lambda s, tj=tj, kd=what.split()[1]: s.set_pin(tl.jn(tj), kd)
        elif what.startswith("lock"):
            st_, ro_ = {"lock stop": (True, False), "lock rot": (False, True), "lock both": (True, True)}[what]; fn = lambda s, tj=tj, st_=st_, ro_=ro_: s.set_lock(tl.jn(tj), stop=st_, rot=ro_)
        else: fn = lambda s, tj=tj: s.clear_pin(tl.jn(tj))
        pre = [(tj, "loc")] if what == "unpin" else []
        rec = tl.run_drag(dj, ev, pins=tl.pins_of(pins + pre), mid={kk: fn}, exact=False)
        fr = rec["frames"]; f_t = next((f for f in range(len(fr["kind"])) if fr["toggled"][f]), None)
        after = list(range(f_t, len(fr["kind"]))) if f_t is not None else []
        jumps = [fr["jump"][f] for f in after]
        rows.append(dict(dragged=tl.jn(dj), toggle=what + " on " + tl.jn(tj), frames_after=len(after), first_frame_mm=round(jumps[0], 3) if jumps else None, max_frame_mm=round(max(jumps, default=0), 3), total_creep_mm=round(float(sum(jumps)), 2), release_jump_mm=round(rec["release_jump_mm"], 3)))
        print("TOGGLE", rows[-1], flush=True)
out["toggle"] = rows
tl.jd(tl.V + "results/harm_%s_%s.json" % (subj, tag), dict(subject=subj, **out))
print("DONE")
