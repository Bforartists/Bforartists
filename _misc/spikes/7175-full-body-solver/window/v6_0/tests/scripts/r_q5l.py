"""v5.7 review (regression fork): copy of v6_0_window/review/scripts/q5l.py with a SURFACE DRAG block (emulated mouse ray, the window's surface drag path) and r_ov.py. Was: v5.6 review: copy of the v5.5 review q5_launch.py, plus: a whole-object move (outside the tool) must re-plant the root pin at the next press; the overlay (ov.run, stand-ins) on this rig.
Q5: a variety launch.json, headless, on a COPY of its blend, the way launch_user.py calls window_setup.prepare (map, armature, label, notes, fk_start, default_pins):
blend + map load, prepare passes, default pins (also forced on, to test Core.apply_default_pins), notes in the sidebar box (all lines, 38 chars) and the overlay (first 6 + pointer),
one drag of the joint farthest from the root (root pinned), Ctrl+Z exact. Paths relative to the launch file are resolved like launch_user_window.ps1 does.
bforartists -b <copy of the blend> --python q5_launch.py -- <code dir> <launch.json> <out dir> <name>"""
import sys; sys.dont_write_bytecode = True  # v5.7 review: Blender ignores PYTHONDONTWRITEBYTECODE; no .pyc next to the code under review
import sys, os, json, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
A = sys.argv[sys.argv.index("--") + 1:]
CODE, LJ, OUT, NAME = A[0], A[1], A[2], A[3]
sys.path.insert(0, CODE); os.makedirs(OUT, exist_ok=True); TMP = os.environ.get("TEMP", OUT)

import math, time


def surface_block(PW, C, R, S, which="trunk"):
    """v5.7 review: one surface drag of a mid-body section (root pinned), 12 smooth mouse moves, 80 mm sideways in the view plane, then Ctrl+Z"""
    import puppet_v57 as V57
    out = {}
    try:
        R.rebind(); C.dirty = True; sk = C.skin; sk.refresh(force=True)
        fwd = np.asarray(R.fwd, float); up = np.asarray(R.up, float); lat = np.cross(up, fwd); lat /= np.linalg.norm(lat)
        Pw = np.asarray(C.joint_positions(), float).copy(); cen = Pw.mean(0)
        cnt = np.zeros(S.N)
        for it in sk.items: am = it["Wj"].argmax(1); mx = it["Wj"].max(1); cnt += np.bincount(am[mx > 0.05], minlength=S.N)[:S.N]
        def sub(j):
            n_ = 0; st_ = [j]
            while st_:
                x = st_.pop(); kids = [c for c in range(S.N) if S.parent[c] == x]; n_ += len(kids); st_ += kids
            return n_
        cands = [j for j in range(1, S.N) if V57.main_child(S, j) is not None and cnt[j] >= 15 and (which != "trunk" or sub(j) >= 0.25 * S.N)]
        cands.sort(key=lambda j: float(np.linalg.norm(Pw[j] - cen)))
        out["section_vertex_counts_top"] = {S.names[j]: int(cnt[j]) for j in cands[:5]}
        def vdir(yaw, pitch=6.0):
            y = math.radians(yaw); p = math.radians(pitch); d = fwd * math.cos(y) + lat * math.sin(y); d = d * math.cos(p) + up * math.sin(p); return -d / np.linalg.norm(d)
        chosen = None
        for J in cands[:4]:
            for yaw in (28.0, 90.0, -90.0, 150.0):
                vd = vdir(yaw); m_ = V57.main_child(S, J); a = Pw[J]; b = Pw[m_]; L = b - a; ll = float(L @ L); pts = []
                for it in sk.items:
                    w = it["Wj"][:, J]; msk = (w > 0.2) & (it["Wj"].argmax(1) == J)
                    if not msk.any(): continue
                    X = it["world"][msk]; N = it["nrm"][msk]; face = N @ (-vd); t = ((X - a) @ L) / ll; sc = face - 3.0 * np.abs(t - 0.4)
                    for k in np.argsort(-sc)[:40]: pts.append(X[k] + N[k] * 0.003)
                for p in pts:
                    h = C.skin_ray(p - vd * 4.0, vd)
                    if h is not None and h["joint"] == J: chosen = (J, yaw, vd, h); break
                if chosen: break
            if chosen: break
        if not chosen: out["error"] = "no visible skin point of a mid-body section"; return out
        J, yaw, vd, h = chosen
        # the plane of the drag is perpendicular to the view: sideways = lat projected on it
        side = lat - (lat @ vd) * vd; side /= np.linalg.norm(side)
        plan = V57.plan_surface(S, Pw, J, h["hit"], "auto"); jd = plan["dj"]
        pins0 = {k: (None if v["loc"] is None else np.array(v["loc"])) for k, v in C.pins.items()}
        R.rebind(); P_before = R.to_world(R.joint_world()[0]).copy()
        bpy.ops.ed.undo_push(message="before surface drag")
        d = C.begin_drag(jd, surf=dict(J=J, hit=h["hit"], view=vd, plan=plan)); off = R.to_world(d.offP[J])
        ms = []; ang = []
        r0_, _ = d.surface_move(np.asarray(h["hit"], float) + off, "auto"); R.rebind(); P_zero = R.to_world(R.joint_world()[0]).copy()   # a move with no mouse travel: must not move anything
        zero_mm = float(np.linalg.norm(P_zero - P_before, axis=1).max() * 1e3); zero_j = S.names[int(np.linalg.norm(P_zero - P_before, axis=1).argmax())]; frames = [P_zero]
        for k in range(1, 13):
            t = k / 12; t = t * t * (3 - 2 * t); T = np.asarray(h["hit"], float) + side * 0.08 * t + off
            t0 = time.perf_counter(); r_, _ = d.surface_move(T, "auto"); ms.append((time.perf_counter() - t0) * 1e3); ang.append(r_["angle_deg"])
            R.rebind(); frames.append(R.to_world(R.joint_world()[0]).copy())
        n = 0
        while d.pending and n < 400: d.settle(); n += 1
        m = 0
        while not d.is_tight and not d.pending and m < 300: d.polish(); m += 1
        R.rebind(); frames.append(R.to_world(R.joint_world()[0]).copy()); Dw0 = None
        fr = d.finish(False, bpy.context.scene.frame_current); C.end_drag(); bpy.ops.ed.undo_push(message="surface drag")
        R.rebind(); P_after = R.to_world(R.joint_world()[0]).copy()
        F = np.array(frames); st = np.linalg.norm(np.diff(F, axis=0), axis=2) * 1e3
        pops = 0
        for k in range(1, st.shape[0] - 1):
            for j in range(S.N):
                nb = max(st[k - 1, j], st[k + 1, j], 3.0)
                if st[k, j] > 15.0 and st[k, j] > 3.0 * nb: pops += 1; out.setdefault("pop_list", []).append(dict(move=k, joint=S.names[j], step_mm=round(float(st[k, j]), 1), before=round(float(st[k - 1, j]), 1), after=round(float(st[k + 1, j]), 1)))
        root = 0
        out.update(which=which, pins=sorted(C.pins), section=S.names[J], view_yaw_deg=yaw, kind=d.surf.kind, dragged_joint=S.names[jd], lever=S.names[d.surf.Cj] if d.surf.Cj is not None else None,
                   angle_reached_deg=round(ang[-1], 2), zero_travel_move_max_mm=round(zero_mm, 3), zero_travel_worst_joint=zero_j, first_mouse_travel_mm=round(80.0 * (3 * (1/12) ** 2 - 2 * (1/12) ** 3), 3), first_frame_max_mm=round(float(st[0].max()), 3), first_frame_worst_joint=S.names[int(st[0].argmax())],
                   first_frame_top3={S.names[j]: round(float(st[0][j]), 3) for j in np.argsort(-st[0])[:3]}, root_pin_slip_max_mm=round(float(np.linalg.norm(F[:, root] - P_before[root], axis=1).max() * 1e3), 3),
                   root_pinned=S.names[0] in C.pins, section_joint_moved_mm=round(float(np.linalg.norm(P_after[J] - P_before[J]) * 1e3), 2), max_joint_moved_mm=round(float(np.linalg.norm(P_after - P_before, axis=1).max() * 1e3), 1),
                   pops=pops, max_step_per_move_mm=[round(float(x), 1) for x in st.max(1)], angle_per_move_deg=[round(a_, 1) for a_ in ang], step_ms_median=round(float(np.median(ms)), 2), step_ms_max=round(max(ms), 2), unfollowed=(fr or {}).get("unfollowed"))
        bpy.ops.ed.undo(); R.rebind(); P_u = R.to_world(R.joint_world()[0])
        # comparison: the old joint drag of the section's main child along the same mouse path (what v5.6 would do with a press on that dot)
        try:
            mc = V57.main_child(S, J); bpy.ops.ed.undo_push(message="before joint cmp"); R.rebind(); Pb = R.to_world(R.joint_world()[0]).copy()
            d2 = C.begin_drag(mc); t2 = R.to_world(d2.pose0.P[mc]); fr2 = [Pb]
            for k in range(1, 13):
                t = k / 12; t = t * t * (3 - 2 * t); d2.move(t2 + side * 0.08 * t); R.rebind(); fr2.append(R.to_world(R.joint_world()[0]).copy())
            d2.cancel(); C.end_drag(); F2 = np.array(fr2); st2 = np.linalg.norm(np.diff(F2, axis=0), axis=2) * 1e3; pops2 = 0
            for k in range(1, st2.shape[0] - 1):
                for j in range(S.N):
                    nb = max(st2[k - 1, j], st2[k + 1, j], 3.0)
                    if st2[k, j] > 15.0 and st2[k, j] > 3.0 * nb: pops2 += 1
            out["joint_drag_cmp"] = dict(joint=S.names[mc], pops=pops2, max_step_per_move_mm=[round(float(x), 1) for x in st2.max(1)], root_slip_mm=round(float(np.linalg.norm(F2[:, 0] - Pb[0], axis=1).max() * 1e3), 3), max_joint_moved_mm=round(float(np.linalg.norm(F2[-1] - Pb, axis=1).max() * 1e3), 1))
        except Exception: out["joint_drag_cmp"] = dict(error=traceback.format_exc()[-600:])
        R.rebind(); P_u = R.to_world(R.joint_world()[0])
        pins1 = {k: (None if v["loc"] is None else np.array(v["loc"])) for k, v in C.pins.items()}
        out["undo"] = dict(pose_back_mm=round(float(np.linalg.norm(P_u - P_before, axis=1).max() * 1e3), 4), pins_same=set(pins0) == set(pins1) and all((pins0[k] is None and pins1[k] is None) or (pins0[k] is not None and pins1[k] is not None and float(np.abs(pins0[k] - pins1[k]).max()) < 1e-9) for k in pins0))
    except Exception:
        out["error"] = traceback.format_exc()[-1500:]
    return out

res = dict(name=NAME, launch=LJ, code=CODE)
try:
    L = json.load(open(LJ, encoding="utf-8")); base = os.path.dirname(os.path.abspath(LJ))
    for k in ("blend", "map"):
        v = L.get(k)
        if v and v != "auto" and not os.path.isabs(v): L[k] = os.path.join(base, v)
    res.update(keys=sorted(L), map=L.get("map"), armature=L.get("armature"), fk_start=L.get("fk_start", False), default_pins_key=L.get("default_pins", None))
    notes = L.get("notes", "") or ""; res["notes_chars"] = len(notes)
    import puppet_window as PW
    side = PW._wrap(notes, 38); over = PW._wrap(notes, 110)
    res["sidebar_lines"] = len(side); res["sidebar_chars_shown"] = sum(len(x) for x in side); res["sidebar_longest_line"] = max([len(x) for x in side] or [0]); res["sidebar_words_lost"] = len(notes.split()) - sum(len(x.split()) for x in side)
    res["overlay_lines_total"] = len(over); res["overlay_lines_shown"] = min(len(over), 6) + (1 if len(over) > 6 else 0)
    m = json.load(open(L["map"])) if L.get("map") not in (None, "", "auto") else None
    if m is not None: res["map_pins_default"] = (m.get("pins") or {}).get("default"); res["map_pins_parts"] = {k: v for k, v in ((m.get("pins") or {}).get("parts") or {}).items() if k in ((m.get("pins") or {}).get("default") or [])}
    res["armatures"] = [o.name for o in bpy.data.objects if o.type == 'ARMATURE']; res["libraries"] = [l.filepath for l in bpy.data.libraries]
    import window_setup as WS
    try:
        info = WS.prepare("custom", TMP, mode="keep", map_path=L.get("map"), armature=L.get("armature") or None, label=L.get("label", ""), notes=notes, first_fk="fk" if L.get("fk_start") else False, default_pins=bool(L.get("default_pins")))
        res["prepare"] = "ok (window_setup.prepare)"; res["prepare_info"] = info
    except Exception:
        res["prepare_tb"] = traceback.format_exc()[-700:]
        # headless has no 3D view: run the same steps prepare() runs except the view ones
        m2 = json.load(open(L["map"])); mp = L["map"]
        if L.get("armature") and m2.get("armature") != L["armature"]: m2["armature"] = L["armature"]; mp = os.path.join(TMP, "custom_map.json"); json.dump(m2, open(mp, "w"))
        arm = bpy.data.objects[m2["armature"]]; bpy.context.view_layer.objects.active = arm
        if arm.mode != 'POSE': bpy.ops.object.mode_set(mode='POSE')
        info = PW.register(mp, TMP, mode="keep", solver="PUPPET"); C = PW.CORE; C.label = L.get("label", ""); C.notes = notes
        if L.get("fk_start"): C.R.reset_pose("fk"); C.R.vl.update()
        C.init_snap = C.snap_all()
        if L.get("default_pins"): info["default_pins"] = C.apply_default_pins()
        bpy.ops.ed.undo_push(message="Puppet ready"); res["prepare"] = "ok (headless equivalent of prepare: no 3D view in -b)"; res["prepare_info"] = info
    C = PW.CORE; R = C.R; S = R.S
    res["joints"] = int(S.N); res["pins_at_start"] = sorted(C.pins); res["mode"] = R.ob.mode
    # default pins forced on (what "default_pins": true in the launch file gives)
    if not C.pins and (m or {}).get("pins", {}).get("default"):
        got = C.apply_default_pins(); res["default_pins_forced"] = got
        P = R.joint_world()[0]; res["default_pins_vs_rig_mm"] = max(float(np.linalg.norm(np.asarray(C.pins[jn]["loc"]) - P[S.idx[jn]]) / R.K * 1e3) for jn in got)
        C.pins = {}; C.save_pins()
    bpy.ops.ed.undo_push(message="ready")
    P = R.joint_world()[0]; far = int(np.argmax(np.linalg.norm(P - P[0], axis=1)))
    C.toggle(S.names[0], "PIN_LOC"); bpy.ops.ed.undo_push(message="pin root")
    p0 = R.to_world(P[far]).copy(); d = C.begin_drag(far); t0 = R.to_world(d.pose0.P[far]); dirv = R.up if abs(float(np.dot(R.up, (P[far] - P[0]) / max(np.linalg.norm(P[far] - P[0]), 1e-9)))) < 0.8 else R.fwd
    per = []
    for k in range(1, 13):
        d.move(t0 + dirv * 0.08 * k / 12); per.append(float(np.linalg.norm(R.to_world(R.joint_world()[0][far]) - p0) * 1e3))
    while d.pending: d.settle()
    fr = d.finish(False, bpy.context.scene.frame_current); C.end_drag(); bpy.ops.ed.undo_push(message="drag")
    R.rebind(); P1 = R.to_world(R.joint_world()[0])
    res["drag"] = dict(joint=S.names[far], direction="up" if dirv is R.up else "fwd", moved_mm=float(np.linalg.norm(P1[far] - p0) * 1e3), per_move_mm=[round(x, 1) for x in per], root_pinned_moved_mm=float(np.linalg.norm(P1[0] - R.to_world(P[0])) * 1e3), unfollowed=fr.get("unfollowed"))
    bpy.ops.ed.undo(); R.rebind(); P2 = R.to_world(R.joint_world()[0])
    res["undo"] = dict(pose_back_mm=float(np.linalg.norm(P2 - R.to_world(P), axis=1).max() * 1e3), pins_after_undo=sorted(C.pins))
    C.check_pins("after undo"); res["check_after_undo"] = dict(C.last_check)
    res["surface"] = surface_block(PW, C, R, S, "trunk"); res["surface_limb"] = surface_block(PW, C, R, S, "limb")
    R.ob.location = tuple(np.array(R.ob.location) + np.array([0.1, 0.0, 0.0])); R.ob.update_tag(); R.vl.update(); bpy.ops.ed.undo_push(message="object moved")
    d = C.begin_drag(far); res["check_after_object_move"] = dict(C.last_check); R.rebind(); Pq = R.joint_world()[0]
    res["root_pin_vs_joint_after_press_mm"] = float(np.linalg.norm(np.asarray(C.pins[S.names[0]]["loc"]) - Pq[0]) / R.K * 1e3) if S.names[0] in C.pins else None
    Pb = R.to_world(R.joint_world()[0]); d.move(R.to_world(d.pose0.P[far]) + R.up * 0.02); R.rebind(); Pc = R.to_world(R.joint_world()[0])
    res["first_frame_root_mm"] = float(np.linalg.norm(Pc[0] - Pb[0]) * 1e3); d.cancel(); C.end_drag()
    import r_ov; res["overlay"] = r_ov.run(PW, R, NAME)
except Exception:
    res["error"] = traceback.format_exc()[-1500:]
json.dump(res, open(os.path.join(OUT, "launch_%s.json" % NAME), "w"), indent=1, default=str)
print(json.dumps(res, indent=1, default=str)[:4000])
bpy.ops.wm.quit_blender()
