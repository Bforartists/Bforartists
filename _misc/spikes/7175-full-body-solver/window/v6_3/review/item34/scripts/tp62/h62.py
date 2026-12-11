"""V62 test helpers (shared by the p62 scripts): the review harness (review/scripts/rv.py) + the scene opener of p61 + the measures of the explicit-edit rule.
Everything is headless and goes through the same functions the window calls (tool_sync = the 0.2 s timer, frame_set = the frame_change_post handler, Core.toggle, Drag, key_bone / key_all = Blender's own keyframe_insert as Auto key / the I key do)."""
import sys, os, json, math, time, random
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/review/item34/scripts")); sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/review/item34/scripts/tp61"))
import numpy as np, bpy, rv, scn61
import puppet_v61_live as LIVE, puppet_v62_edit as EDIT
from mathutils import Matrix, Vector

A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
RES = []; FAIL = []; G = {}


def open_scene(kind, out):
    G.update(scn61.open_scene(kind, out)); G["kind"] = kind
    G["C"].contacts  # noqa
    return G


def C(): return G["C"]


def R(): return G["R"]


def tick(n=1):
    for _ in range(n): G["PW"].tool_sync()


def check(name, ok, info=""):
    RES.append(dict(test=name, ok=bool(ok), info=str(info)[:400])); rv.log("CHK", "OK  " if ok else "FAIL", name, str(info)[:400])
    if not ok: FAIL.append(name)


def info(name, val): RES.append(dict(test=name, ok=True, info=str(val)[:400])); rv.log("INFO", name, str(val)[:400])


def tail(ctrl): return np.array(rv.arm().matrix_world @ R().pb[ctrl].tail)


def cons(): return C().contacts.holding()


def contact_err(f):
    """worst distance (mm) of a held joint from its plant on frame f, from the pose as shown now"""
    w = 0.0; P = rv.Pw()
    for c in cons():
        if c["kind"] == "loc" and c["a"] <= f <= c["e"]:
            pl = C().contacts.plants.get(c.key())
            if pl is not None: w = max(w, float(np.linalg.norm(P[rv.jidx(c["jn"])] - R().to_world(pl["loc"])) * 1e3))
    return round(w, 4)


def pose_at(f):
    rv.at(f); tick(0); return rv.Pw().copy()


def raw_at(f):
    """the animator's own keys at f: the live solve off, what it wrote over given back; then on again"""
    LIVE.S["on"] = False; LIVE.undo_writes(C()); rv.at(f); P = rv.Pw().copy(); LIVE.S["on"] = True; rv.at(f); return P


def dmax(a, b): return round(float(np.linalg.norm(a - b, axis=1).max() * 1e3), 4)


def edit_key(ctrl, f, deg, axis=(1, 0, 0), how="autokey"):
    """what the animator does in normal mode: go to frame f (the 0.2 s timer sees the frame), rotate the bone, key (Auto key: that bone's channels; I key: every control). Returns a dict of what was seen before / right after"""
    rv.leave(); rv.at(f); tick(2); P_seen = rv.Pw().copy(); ch_seen = R().channel_value(ctrl).copy()
    if how == "move": rv.move_ctrl(ctrl, np.array(R().up, float) * deg * 1e-3)   # V62: deg = millimetres up (a body control)
    else: rv.rot_ctrl(ctrl, axis, deg)
    P_rot = rv.Pw().copy(); ch_rot = R().channel_value(ctrl).copy(); tail_rot = tail(ctrl)
    if how in ("autokey", "move"): rv.key_bone(ctrl, f)
    elif how == "whole": rv.key_all(f)
    else: raise ValueError(how)
    R().vl.update()
    return dict(P_seen=P_seen, P_rot=P_rot, ch_rot=ch_rot, ch_seen=ch_seen, tail_rot=tail_rot)


def after_key(ctrl, f, st):
    """two timer ticks later: what is shown, against what the animator made"""
    tick(2); P = rv.Pw().copy(); ch = R().channel_value(ctrl)
    return dict(ctrl_value_diff=float(np.abs(ch - st["ch_rot"]).max()), tail_springback_mm=round(float(np.linalg.norm(tail(ctrl) - st["tail_rot"]) * 1e3), 3), all_joints_vs_rotated_mm=dmax(P, st["P_rot"]),
                contact_err_mm=contact_err(f), explicit_active=(ctrl, float(f)) in EDIT.X["active"], breaks=dict(LIVE.S["breaks"]), line=LIVE.overlay_line(C())[0], P=P)


FR = lambda: [x / 4 for x in range(int(bpy.context.scene.frame_start * 4), int(bpy.context.scene.frame_end * 4) + 1)]


def scrub_poses(order):
    out = {}
    for f in order: rv.at(f); tick(0); out[f] = rv.Pw().copy()
    return out


def repeat_diff(frames=None):
    """every quarter frame visited forward in puppet mode, backward in normal mode, in random order in puppet mode: the largest difference between two visits of the same frame (mm)"""
    fr = frames or FR(); rs = random.Random(5); rv.enter(); tick(2); A1 = scrub_poses(fr); rv.leave(); tick(2); A2 = scrub_poses(list(reversed(fr))); rv.enter(); tick(2); order = rs.sample(fr, len(fr)); A3 = scrub_poses(order)
    rv.leave(); tick(2)
    w = max(max(dmax(A1[f], A2[f]), dmax(A1[f], A3[f])) for f in fr)
    return w, A1


def action_rows_changed(A0):
    """rows of the animator's action that differ from the dump A0 (value / removed; added rows are listed apart)"""
    rows = rv.adiff(A0, rv.adump()); return [r for r in rows if r[0] in ("VALUE", "REMOVED")], [r for r in rows if r[0] == "ADDED"]


def series_around(f, span=3.0, step=0.25, live=True):
    ts = [f - span + k * step for k in range(int(2 * span / step) + 1)]
    return ts, [(pose_at(t) if live else raw_at(t)) for t in ts]


def jerk(series):
    """largest second difference (mm) of the joints over a series of poses: a pop shows up as a large value, a smooth ramp as a small one"""
    return round(max(float(np.linalg.norm(series[i + 1] - 2 * series[i] + series[i - 1], axis=1).max() * 1e3) for i in range(1, len(series) - 1)), 3)


def steps_around(f, before=None, span=3.0, step=0.25):
    """the pops around frame f: the largest step and the largest second difference (mm) between consecutive samples in [f - span, f + span], on whole frames, half frames and quarter frames:
    with the live solve (after the edit), with the live solve before the edit (`before`: its series), and with the live solve off (the animator's keys alone, after the edit)"""
    ts, live = series_around(f, span, step, True); _, raw = series_around(f, span, step, False); out = {}
    for name, k in (("whole", 4), ("half", 2), ("quarter", 1)):
        L = live[::k]; Rw = raw[::k]; row = dict(jerk_live=jerk(L), jerk_raw=jerk(Rw), max_step_live=max(dmax(L[i], L[i + 1]) for i in range(len(L) - 1)), max_step_raw=max(dmax(Rw[i], Rw[i + 1]) for i in range(len(Rw) - 1)))
        if before is not None: Bf = before[::k]; row["jerk_before_edit"] = jerk(Bf); row["max_step_before_edit"] = max(dmax(Bf[i], Bf[i + 1]) for i in range(len(Bf) - 1))
        out[name] = row
    return out


def finish(name, extra=None):
    out = A[0] if A else "."
    json.dump(dict(name=name, results=RES, failed=FAIL, extra=extra or {}), open(os.path.join(out, "result_%s.json" % name), "w"), indent=1, default=str)
    rv.log("SUMMARY", name, "checks", len(RES), "failed", len(FAIL), FAIL)
