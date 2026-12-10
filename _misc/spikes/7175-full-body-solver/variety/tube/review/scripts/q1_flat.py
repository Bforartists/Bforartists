"""REVIEW q1: flat chain. (a) the automatic map as the kit / window makes it (plain5.auto_map, up = +Z) on a chain lying flat: does the first press crash, where?
(b) the tester's map (frame.up along the chain). (c) with PUPPET_CODE = review/code_patch/kit (height guard, VAR lines) the Z-up map: same drags, compare with (b).
Also: the window's view framing (window_setup.frame_view math) for both frames: which world direction is 'up' on the screen.
usage: rb.sh <tag> <subject> q1_flat.py -- <subject> <label>"""
import sys, os, json, math, traceback, time
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/review/scripts"))
import bpy, numpy as np
import tlr as tl, plain5
A = sys.argv[sys.argv.index("--") + 1:]; subj = A[0]; label = A[1]
OUT = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/review/out/")
res = dict(subject=subj, label=label, code=tl.CODE)
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
mz = plain5.auto_map(arm, meshes, subj)            # exactly what the window's "-Map auto" builds
mt = json.load(open((__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/review/maps/%s.json") % subj))


def view(up, fwd, yaw_deg=28.0, pitch_deg=6.0):      # window_setup.frame_view, the rotation part only
    up = np.asarray(up, float); up = up / np.linalg.norm(up); fwd = np.asarray(fwd, float); fwd = fwd - (fwd @ up) * up; fwd /= np.linalg.norm(fwd); lat = np.cross(up, fwd)
    y = math.radians(yaw_deg); p = math.radians(pitch_deg)
    d = fwd * math.cos(y) + lat * math.sin(y); d = d * math.cos(p) + up * math.sin(p); d = d / np.linalg.norm(d)
    scr_up = up - (up @ d) * d; scr_up /= np.linalg.norm(scr_up)
    return dict(view_from=np.round(d, 3).tolist(), screen_up=np.round(scr_up, 3).tolist(), world_Z_on_screen_deg_from_up=round(math.degrees(math.acos(max(-1, min(1, scr_up @ np.array([0, 0, 1.0]))))), 1))


def drags(tag):
    """three drags from rest: tip to 0.5 L at 90 deg (root pinned), tip sideways 0.4 L (nothing pinned), middle up 0.15 L (root + tip pinned)"""
    S = tl.G["S"]; MM = tl.G["MM"]; out = []
    tip = tl.G["tips"][-1] if subj != "SN" else S.idx["jaw_up"]
    tl.reset(); P = tl.pos(); ax = tl.unit(P[tip] - P[0]); Z = np.array([0, 0, 1.0]); up = tl.unit(Z - (Z @ ax) * ax); side = np.cross(ax, up)
    L = float(np.linalg.norm(P[tip] - P[0])); chain = [i for i in range(S.N) if i == 0 or S.anc[tip, i]]; mid = chain[len(chain) // 2]
    cases = [("tip_0.5L_90_rootpin", tip, lambda P: P[0] + 0.5 * L * up, [(0, "loc")]),
             ("tip_side_free", tip, lambda P: P[tip] + 0.4 * L * side - 0.1 * L * ax, []),
             ("mid_up_root_tip_pinned", mid, lambda P: P[mid] + 0.15 * L * up, [(0, "loc"), (tip, "loc")])]
    for name, dj, tg, pins in cases:
        tl.reset(); P = tl.pos(); rng = np.random.default_rng(7)
        ev = tl.hand_events(P[dj], [tg(P)], rng, jump_p=0.0)
        try:
            rec = tl.run_drag(dj, ev, pins=tl.pins_of(pins), exact=False)
            sm = tl.summarize(rec, [p[0] for p in pins])
            out.append(dict(case=name, miss=sm["miss_release_mm"], pops=sm["pops"], pop_max=sm["pop_max_mm"], slip=sm["slip_max_mm"], step_ms_med=sm["step_ms"]["median"], P1=(rec["P1"] / MM).round(2).tolist(), steps=sm["steps"]))
        except Exception:
            out.append(dict(case=name, error=traceback.format_exc()[-1500:]))
        print(tag, json.dumps({k: v for k, v in out[-1].items() if k != "P1"}), flush=True)
    return out


MAPS = (("auto_zup", mz), ("tester_frame", mt)) if len(A) < 3 else ((A[2], json.load(open((__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/review/maps/%s.json") % A[2]))),)  # REVIEW: optional third argument = one map stem
for tag, m in MAPS:
    r = dict(frame=m["frame"], view=view(m["frame"]["up"], m["frame"]["forward"]))
    try:
        t0 = time.time(); G = tl.init(subj, map_override=m); R = G["R"]
        r.update(height=R.height, scale=R.scale, K=R.K, tol_mm=G["SOLV"].tol * 1e3, pin_tol_mm=G["SOLV"].pin_tol * 1e3, stages={k: [R.S.names[j] for j in v] if isinstance(v, list) else str(v) for k, v in G["SOLV"].st.items()})
        print(tag, "height", R.height, "tol", G["SOLV"].tol, "pin_tol", G["SOLV"].pin_tol, flush=True)
        r["drags"] = drags(tag)
    except Exception:
        r["error"] = traceback.format_exc()[-2000:]; print(tag, "ERROR", r["error"], flush=True)
    res[tag] = r
json.dump(res, open(OUT + "q1_%s_%s.json" % (subj, label), "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
print("DONE")
