"""Touch (press and release, no movement) from the review's own starts. Static starts: every grab. Keyed starts: 6 grabs at key and between-key frames,
all frames 1..37 compared with the animation before, and with a baseline where the same controls are keyed at the same frame by hand (no tool)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvlib import *
import starts as ST

args = sys.argv[sys.argv.index("--") + 1:]
part = args[0] if args else "all"
rows = []

def worst_channels(B0, B1):
    wl = (0.0, None); wr = (0.0, None)
    for n in B0:
        r_, l_ = basis_rot_change_deg(B0[n], B1[n])
        if l_ > wl[0]: wl = (l_, n)
        if r_ > wr[0]: wr = (r_, n)
    return wl, wr

if part in ("all", "static"):
    for name in ST.STATIC:
        ST.apply_static(name); s0 = snap(); M0 = mesh(); B0 = basis_all(); pr0 = props(); cl = clamp_deg()
        w = dict(mesh=(0.0, None), loc=(0.0, None, None), rot=(0.0, None, None), prop=(0.0, None))
        for g in GRABS:
            restore(s0); touch(g)
            dm = mm(M0, mesh()); (l_, ln), (r_, rn) = worst_channels(B0, basis_all()); pr1 = props()
            dp = max([abs(pr1[k] - pr0[k]) for k in pr0] or [0.0])
            if dm > w["mesh"][0]: w["mesh"] = (dm, S.names[g])
            if l_ > w["loc"][0]: w["loc"] = (l_, ln, S.names[g])
            if r_ > w["rot"][0]: w["rot"] = (r_, rn, S.names[g])
            if dp > w["prop"][0]: w["prop"] = (dp, S.names[g])
        restore(s0)
        row = dict(kind="static", start=name, clamp_deg=cl[0], clamp_joint=cl[1], worst_mesh_mm=w["mesh"][0], worst_mesh_grab=w["mesh"][1],
                   worst_channel_loc_mm=w["loc"][0], loc_control=w["loc"][1], worst_channel_turn_deg=w["rot"][0], turn_control=w["rot"][1], turn_grab=w["rot"][2], worst_prop_change=w["prop"][0])
        rows.append(row); log("STATIC %-18s clamp %6.1f deg (%s) | mesh %.4f mm (%s) | channel loc %.4f mm (%s) turn %.4f deg (%s, grab %s) | prop %.4f" % (
            name, cl[0], cl[1], w["mesh"][0], w["mesh"][1], w["loc"][0], w["loc"][1], w["rot"][0], w["rot"][1], w["rot"][2], w["prop"][0]))

KG = [J["hips"], J["spine3"], J["hand_L"], J["hand_R"], J["foot_L"], J["head"]]

def sweep(ctr):
    out = {}
    for f in ST.FRAMES:
        sc.frame_set(f); out[f] = (mesh(), {c: np.array(PB[c].matrix_basis) for c in ctr})
    return out

def cmp(a, b):
    d = {f: mm(a[f][0], b[f][0]) for f in ST.FRAMES}; fw = max(d, key=d.get)
    return d[fw], fw, d

def steps(x, ctr):
    """largest mesh step between neighbouring frames (mm) and largest control turn between neighbouring frames (deg)"""
    ms = 0.0; rs = (0.0, None, None)
    for f0, f1 in zip(ST.FRAMES[:-1], ST.FRAMES[1:]):
        ms = max(ms, mm(x[f0][0], x[f1][0]))
        for c in ctr:
            r_ = basis_rot_change_deg(x[f0][1][c], x[f1][1][c])[0]
            if r_ > rs[0]: rs = (r_, c, f0)
    return ms, rs

if part in ("all", "keyed"):
    ctr = sorted(set(it[0] for it in R.plan("keep")) | {"head", "shoulder.L", "torso", "upper_arm_fk.L", "forearm_fk.L", "hand_ik.R", "foot_ik.L", "spine_fk.001"})
    for name in ST.KEYED:
        tfs = ST.apply_keyed(name)
        for f in tfs:
            ST.apply_keyed(name); A = sweep(ctr)
            # baseline: the same controls keyed at f by hand, no tool
            sc.frame_set(f); cs = [it[0] for it in R.plan("keep")]
            for c in cs: ST._key(c, f)
            Bk = sweep(ctr); base_d, base_f, _ = cmp(A, Bk)
            msA, rsA = steps(A, ctr)
            worst = None
            for g in KG:
                ST.apply_keyed(name); sc.frame_set(f); s0 = snap()
                cl = clamp_deg()
                touch(g, key=True)
                T = sweep(ctr)
                d_orig, f_orig, byf = cmp(A, T); d_base, f_base, _ = cmp(Bk, T); msT, rsT = steps(T, ctr)
                r = dict(grab=S.names[g], vs_before_mm=d_orig, vs_before_frame=f_orig, vs_hand_keyed_mm=d_base, vs_hand_keyed_frame=f_base, at_touch_frame_mm=byf[f],
                         mesh_step_before_mm=msA, mesh_step_after_mm=msT, turn_step_before_deg=rsA[0], turn_step_after_deg=rsT[0], turn_step_control=rsT[1], turn_step_frame=rsT[2], clamp_deg=cl[0])
                if worst is None or r["vs_hand_keyed_mm"] > worst["vs_hand_keyed_mm"]: worst = r
            row = dict(kind="keyed", start=name, frame=f, frame_is_key=f in ST.KF, hand_keyed_vs_before_mm=base_d, **worst)
            rows.append(row)
            log("KEYED %-15s f%-2d (key %s) clamp %.1f | worst grab %-7s: vs hand-keyed baseline %.3f mm (frame %s), vs before %.3f mm, at touch frame %.4f mm | mesh step %.1f -> %.1f mm | turn step %.1f -> %.1f deg (%s f%s) | baseline itself vs before %.3f mm" % (
                name, f, f in ST.KF, worst["clamp_deg"], worst["grab"], worst["vs_hand_keyed_mm"], worst["vs_hand_keyed_frame"], worst["vs_before_mm"], worst["at_touch_frame_mm"],
                worst["mesh_step_before_mm"], worst["mesh_step_after_mm"], worst["turn_step_before_deg"], worst["turn_step_after_deg"], worst["turn_step_control"], worst["turn_step_frame"], base_d))

dump("touch_%s_%s.json" % (part, VERD), dict(rows=rows))
