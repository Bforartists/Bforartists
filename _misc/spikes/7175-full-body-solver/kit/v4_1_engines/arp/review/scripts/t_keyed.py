"""Keyed starts made with the rig's own controls (keys at 1, 11, 21, 31, 41), real and tiny drags with auto key, at a key (21) and between keys (16).
Every frame 1..41 is compared with the animation before the drag, and with two baselines made without the tool:
  keyonly : the same controls keyed at the drag frame with their values unchanged (what keying alone does to the curves)
  ref     : the same controls set to the tool's final pose at the drag frame, written continuous with the curve by this review's own rule, then keyed
tool_vs_ref is the damage measure: the tool's keys against a careful hand key of the same pose.
usage: run.sh <ver> <tag> t_keyed.py <case> [<case>...]   (case 'all' = every case)"""
import os, sys, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvlib import *
from t_keyed_build import *

ANIMSET = sorted(set(WRITTEN) | {BODY} | set(POLES) | set(IKT))


def curve_value(c, frame):
    """the rotation the curves give at frame (None if the control has no full rotation curve)"""
    p = PB[c]; rp = {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(p.rotation_mode, "rotation_euler")
    n = 4 if rp != "rotation_euler" else 3; dp = 'pose.bones["%s"].%s' % (c, rp)
    fc = {f.array_index: f for f in fcurves() if f.data_path == dp}
    cur = list(getattr(p, rp))
    for i in range(n):
        if i in fc: cur[i] = fc[i].evaluate(frame)
    return cur


def set_continuous(c, B, frame):
    """this review's own rule: the basis B written as the representation nearest to what the curve has at this frame"""
    p = PB[c]; loc, q, s = Matrix(B.tolist()).decompose(); cur = curve_value(c, frame)
    p.location = loc
    if p.rotation_mode == 'QUATERNION':
        cq = Quaternion(cur)
        if q.dot(cq) < 0: q.negate()
        p.rotation_quaternion = q * cq.magnitude
    elif p.rotation_mode == 'AXIS_ANGLE':
        ax, ang = q.to_axis_angle()
        if ax.dot(Vector(cur[1:])) < 0: ax = -ax; ang = -ang
        ang += 2 * math.pi * round((cur[0] - ang) / (2 * math.pi)); p.rotation_axis_angle = (ang, *ax)
    else:
        e = q.to_euler(p.rotation_mode, Euler(cur, p.rotation_mode)); e = list(e)
        for i in range(3): e[i] += 2 * math.pi * round((cur[i] - e[i]) / (2 * math.pi))
        p.rotation_euler = e


def steps(sw, names):
    ms = 0.0; rs = 0.0; rn = None
    for u, v in zip(sw[:-1], sw[1:]):
        ms = max(ms, mm(u["mesh"], v["mesh"]))
        for n in names:
            d = rot_deg(u["M"][n], v["M"][n])
            if d > rs: rs, rn = d, n
    return ms, rs, rn


def frames_diff(a, b): return [(x["f"], round(mm(x["mesh"], y["mesh"]), 3)) for x, y in zip(a, b)]


DR = [("hand", None, 21), ("hand", None, 16), ("hips", None, 16), ("hips", None, 21), ("hand", 0.001, 16), ("hand", 0.0001, 16), ("hand", 0.0001, 21), ("hips", 0.001, 16), ("hand", 0.0, 16)]
cases = ARGS if ARGS and ARGS[0] != "all" else ["euler_fk", "euler_fk_lin", "euler_fk_const", "euler_ik", "quat", "quat_lin", "axis", "axis_lin", "partial", "combo", "nla"]
rows = []
for case in cases:
    try:
        build(case); before = sweep(FR, ANIMSET); dig0 = anim_digest(); nk0 = sum(len(v) for v in dig0.values())
        animated = sorted(set(k[0].split('"')[1] for k in dig0))
        sb = steps(before, ANIMSET)
    except Exception:
        traceback.print_exc(); rows.append(dict(case=case, error=traceback.format_exc())); continue
    for dname, size, f in DR:
        try:
            build(case); sc.frame_set(f); upd()
            raw0 = {n: raw(PB[n]) for n in CTRLS}; M0 = {n: np.array(PB[n].matrix_basis) for n in CTRLS}
            r = drag_measure(dname, size_m=size, key=True)
            raw1 = {n: raw(PB[n]) for n in CTRLS}; M1 = {n: np.array(PB[n].matrix_basis) for n in CTRLS}
            rep = []            # raw rotation numbers that changed much more than the real turn (a different way to write the same rotation)
            for n in CTRLS:
                d = raw_delta(raw0[n], raw1[n]); t = rot_deg(M0[n], M1[n])
                big = max(d["eul_deg"], d["aa_ang_deg"], d["quat"] * 114.6)
                if big > t + 5.0: rep.append((n, raw0[n]["mode"], round(big, 2), round(t, 3)))
            dig1 = anim_digest(); nk1 = sum(len(v) for v in dig1.values())
            new_curves = [k for k in dig1 if k not in dig0]
            keyed_ctl = sorted(set(k[0].split('"')[1] for k, v in dig1.items() if any(abs(q[0][0] - f) < 1e-6 for q in v) and (k not in dig0 or dig0[k] != v)))
            after = sweep(FR, ANIMSET)
            # baselines without the tool
            build(case); sc.frame_set(f); upd()
            for c in keyed_ctl: key_ctl(c, f)
            keyonly = sweep(FR, ANIMSET)
            build(case); sc.frame_set(f); upd()
            for c in sorted(keyed_ctl, key=lambda n: R.depth.get(n, 0)): set_continuous(c, M1[c], f)
            for c in keyed_ctl: key_ctl(c, f)
            ref = sweep(FR, ANIMSET)
            sa = steps(after, ANIMSET); sr = steps(ref, ANIMSET)
            tvr = frames_diff(after, ref); kob = frames_diff(keyonly, before); tvb = frames_diff(after, before)
            okf = [x for x in tvb if x[0] in KF and x[0] != f]
            # per frame, animated controls: largest turn against before at the other key frames (must be 0: their keys are untouched)
            ak = 0.0
            for a, b in zip(before, after):
                if a["f"] in KF and a["f"] != f:
                    for n in ANIMSET:
                        if n in animated: ak = max(ak, rot_deg(a["M"][n], b["M"][n]))
            r.pop("final_P", None)
            r.update(case=case, frame=f, size_mm=(None if size is None else size * 1e3), keys_before=nk0, keys_after=nk1, n_new_curves=len(new_curves),
                     n_keyed_controls=len(keyed_ctl), keyed_controls=keyed_ctl, rep_jumps=rep,
                     tool_vs_ref_mm=max(x[1] for x in tvr), tool_vs_ref_per_frame=tvr, keyonly_vs_before_mm=max(x[1] for x in kob), keyonly_per_frame=kob,
                     tool_vs_before_per_frame=tvb, other_keyframes_mesh_mm=max([x[1] for x in okf] or [0.0]), animated_ctl_turn_at_other_keys_deg=ak,
                     step_before=dict(mesh_mm=sb[0], turn_deg=sb[1], ctl=sb[2]), step_after=dict(mesh_mm=sa[0], turn_deg=sa[1], ctl=sa[2]),
                     step_ref=dict(mesh_mm=sr[0], turn_deg=sr[1], ctl=sr[2]))
            rows.append(r)
            log("%-14s %-5s %6s f%2d | mesh@f %7.2f | tool-ref %8.3f | keyonly %7.3f | otherkeys %7.2f animturn %6.3f | step mesh %6.1f/%6.1f/%6.1f turn %5.1f/%5.1f/%5.1f %s | keys %d->%d ctl %d rep %d | miss %6.2f pin %5.2f clamp %5.1f" % (
                case, dname, "-" if size is None else "%.1f" % (size * 1e3), f, r["mesh_mm"], r["tool_vs_ref_mm"], r["keyonly_vs_before_mm"], r["other_keyframes_mesh_mm"], ak,
                sb[0], sa[0], sr[0], sb[1], sa[1], sr[1], sa[2], nk0, nk1, len(keyed_ctl), len(rep), r["miss_mm"], r["pinned_moved_mm"], r["clamp_deg"]))
        except Exception:
            traceback.print_exc(); rows.append(dict(case=case, drag=dname, frame=f, size=size, error=traceback.format_exc()))
dump("keyed_%s.json" % TAG, dict(rows=rows))
log("done", len(rows))
