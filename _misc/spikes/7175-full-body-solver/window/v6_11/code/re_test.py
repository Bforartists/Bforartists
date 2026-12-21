"""re_test.py - V611 (RE) NEW FILE: window checks of the re-entry cache (re_cache.py). Started alone by launch_user.py when env RE_ONLY is set (t_re.sh); one rig per window run; quits at the end.
Prints `MT| RE ok ...` / `MT| RE FAIL ...`, timing lines `MT| RE time ...` and `MT| <tag> RE result N ok, M failed`.
Env: RE_OFF=1 runs the same timing with the cache off (the before numbers); RE_TIME_ONLY=1 stops after the timing part.
Parts:
  T  start phases (ms) of the first entry and of three re-entries by tool switch; the fingerprint cost
  H  same hover and same drag result on first entry and on re-entry (within 0.1 mm), verify switch on a hit
  P  a bone posed with an ordinary transform outside the tool: the re-entry follows the pose, pins and locks survive
  I  invalidation: weight painted / bone renamed / bone added / modifier added / mesh edited outside the tool: rebuild (miss), results equal a fresh start (verify)
  U  Ctrl+Z across leave and re-enter
"""
import bpy, os, sys, json, time, math
import numpy as np
import face_grab as fg
import re_cache as RE


def _plan(PW, then):
    S = fg.FACEGRAB_OT_run.S; C = PW.CORE; wm = bpy.context.window_manager; win = wm.windows[0]; tag = os.environ.get("MARRY_TAG", "rig"); n = dict(ok=0, bad=0)
    a = next(x for x in win.screen.areas if x.type == 'VIEW_3D'); r = next(x for x in a.regions if x.type == 'WINDOW')
    off = os.environ.get("RE_OFF") == "1"
    def chk(t, ok): n["ok" if ok else "bad"] += 1; print("MT| RE", "ok  " if ok else "FAIL", t, flush=True)
    def info(t): print("MT| RE info", t, flush=True)
    def ev(t, v, p, **m): win.event_simulate(type=t, value=v, x=p[0], y=p[1], **m)
    def w(k=2):
        for _ in range(k): yield
    def until(f, limit=400):
        k = 0
        while not f() and k < limit: yield; k += 1
        return k
    k_ = 0
    while not S.get("ready") and k_ < 1500: yield; k_ += 1
    print("MT| RE slice start %s (ready after %d ticks, cache %s)" % (tag, k_, "OFF" if off else "ON"), flush=True); yield from w(3)
    if bpy.data.texts:
        ev("MOUSEMOVE", "NOTHING", (1129, 409)); yield from w(2); ev("LEFTMOUSE", "PRESS", (1129, 409)); ev("LEFTMOUSE", "RELEASE", (1129, 409)); yield from w(4)
    rigname = C.R.map["armature"]; arm = lambda: bpy.data.objects[rigname]
    import bend2
    def bend_ms(): t_ = time.perf_counter(); bend2.mechanisms(arm()); return (time.perf_counter() - t_) * 1e3   # what the first Bend hover has to measure (chains, mechanism per node, saturation)
    first_bend = bend_ms(); first = dict(RE.PH); first["note"] = "first entry"; info("%s first entry phases ms %s" % (tag, {k: round(v, 1) for k, v in first.items() if k != "note"}))
    def ph_total(d): return sum(v for k, v in d.items() if k in ("reset", "icons", "on_start", "world", "scan_wall", "prime", "read", "cache"))
    def leave():
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.wm.tool_set_by_id(name="builtin.select_box")
        yield from until(lambda: not S.get("running"))
        yield from w(2)
    def enter():
        """returns (latency ms from the tool choice to the start of the tool, phases dict); waits until the NEW run is ready"""
        old = S.get("ops"); t_sel = time.perf_counter()
        with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.wm.tool_set_by_id(name="puppet.tool")
        yield from until(lambda: S.get("ops") is not None and S.get("ops") is not old and S.get("ready") and S.get("running"), 1500)
        d = dict(RE.PH); d["latency"] = (RE.STATS.get("t0", t_sel) - t_sel) * 1e3; d["state"] = RE.STATS["last"]; d["fp_ms"] = RE.STATS["fp_ms"]; d["fp_mesh_ms"] = RE.STATS.get("fp_mesh_ms", 0.0)
        return d
    rows = []
    for i in range(3):
        yield from leave(); d = yield from enter(); d["bend_ms"] = bend_ms(); rows.append(d)
        info("%s re-entry %d: latency %.0f ms, start %.0f ms, cache: %s, fingerprint %.1f ms, phases %s" % (tag, i + 1, d["latency"], ph_total(d), d["state"], d["fp_ms"], {k: round(v, 1) for k, v in d.items() if k not in ("latency", "state", "fp_ms")}))  # fp_mesh_ms = the mesh part of the fingerprint
    print("MT| RE time %s cache=%s first=%.0f reentry=%s fingerprint=%.1f ms (mesh part %.1f) first Bend measuring: first entry %.0f ms, re-entries %s ms" % (tag, "OFF" if off else "ON", ph_total(first), [round(ph_total(d)) for d in rows], rows[-1]["fp_ms"], rows[-1]["fp_mesh_ms"], first_bend, [round(d["bend_ms"]) for d in rows]), flush=True)
    if not off: chk("%s re-entry is a cache hit and fast: %s ms (target < 150), fingerprint %.1f ms" % (tag, [round(ph_total(d)) for d in rows], rows[-1]["fp_ms"]), all(d["state"] == "hit" for d in rows) and ph_total(rows[-1]) < 150)
    if os.environ.get("RE_TIME_ONLY"): print("MT| %s RE result %d ok, %d failed" % (tag, n["ok"], n["bad"]), flush=True); then(PW); return
    # ================================================================== helpers for the behaviour parts
    from bpy_extras import view3d_utils
    sp = a.spaces.active; Sx = C.R.S; short = lambda x: x.split(':')[-1]
    def at(p): q = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, p); return int(r.x + q.x), int(r.y + q.y)
    def J(jn): return C.joint_positions()[Sx.idx[jn]].copy()
    def pose_vec(): bpy.context.view_layer.update(); return np.array([tuple(pb.matrix.translation) + tuple(v_ for row_ in pb.matrix.to_3x3() for v_ in row_) for pb in arm().pose.bones], float)
    def snapshot(): return {pb.name: (tuple(pb.location), tuple(pb.rotation_quaternion), tuple(pb.rotation_euler), tuple(pb.scale)) for pb in arm().pose.bones}
    def restore(sn):
        for pb in arm().pose.bones:
            if pb.name in sn: pb.location, pb.rotation_quaternion, pb.rotation_euler, pb.scale = sn[pb.name]
        bpy.context.view_layer.update(); C.pins.clear(); C.save_pins(); C.mem = None; C.dirty = True; S["stale"] = True; C.recapture_pins()
    def view_all():
        ops_ = S["ops"]; H = float(np.ptp(ops_.P[:, 2])); sp.region_3d.view_location = ops_.P.mean(axis=0); sp.region_3d.view_distance = 2.2 * H; a.tag_redraw()
    def face_point():
        """a screen point on the head skin (the vertex nearest to the middle of the projected head)"""
        P = S["ops"].P; z = P[:, 2]; top = np.where(z >= z.max() - 0.07 * (z.max() - z.min()))[0]; top = top[:: max(1, len(top) // 300)]
        pts = []
        for vi in top:
            q = view3d_utils.location_3d_to_region_2d(r, sp.region_3d, P[vi])
            if q is not None: pts.append((int(r.x + q.x), int(r.y + q.y)))
        m = np.median(np.array(pts), axis=0); return min(pts, key=lambda p: (p[0] - m[0]) ** 2 + (p[1] - m[1]) ** 2)
    body_j = "hand_L" if "hand_L" in Sx.idx else Sx.names[-1]
    def probe():
        """hover and drag on the face skin and on a body joint dot, one after the other: the names the hover offered and the whole pose after each drag. The pose is put back afterwards."""
        view_all(); yield from w(4); sn = snapshot(); out = {}
        fp_ = face_point(); ev("MOUSEMOVE", "NOTHING", (fp_[0] + 2, fp_[1])); yield from w(2); ev("MOUSEMOVE", "NOTHING", fp_); yield from w(4)
        sc_ = S["ops"].sc; out["hover_face"] = (tuple(sc_.names[c] for c in S["cands"]), S.get("ci_pos", 0), S["ops"].ov.label)
        ev("LEFTMOUSE", "PRESS", fp_); yield from w(2)
        for q_ in range(1, 9): ev("MOUSEMOVE", "NOTHING", (fp_[0] + 4 * q_, fp_[1] - 2 * q_)); yield from w(1)
        ev("LEFTMOUSE", "RELEASE", (fp_[0] + 32, fp_[1] - 16)); yield from w(6); out["face_drag"] = pose_vec(); restore(sn); yield from w(4)
        p0 = J(body_j); a0 = at(p0); a1 = at(p0 + np.array([0.0, 0.0, 0.08]) * 1.0)
        ev("MOUSEMOVE", "NOTHING", (a0[0] + 2, a0[1])); yield from w(2); ev("MOUSEMOVE", "NOTHING", a0); yield from w(4); out["hover_body"] = (C.hover, C.hover_sec)
        ev("LEFTMOUSE", "PRESS", a0); yield from w(2)
        for q_ in range(1, 9): ev("MOUSEMOVE", "NOTHING", (a0[0] + (a1[0] - a0[0]) * q_ // 8, a0[1] + (a1[1] - a0[1]) * q_ // 8)); yield from w(1)
        yield from w(6); ev("LEFTMOUSE", "RELEASE", a1); yield from w(8); out["body_drag"] = pose_vec(); restore(sn); yield from w(4)
        return out
    def same(x, y, what, tol=1e-4):
        d = float(np.abs(x - y).max()); return d, d <= tol
    S0 = snapshot()
    # ================================================================== H: hit with RE_VERIFY, results equal to a fresh start
    os.environ["RE_VERIFY"] = "1"
    yield from leave(); d = yield from enter(); yield from w(4)
    v = S.get("re_verify") or {}
    chk("%s H1 re-entry is a hit and the verify switch compared it with a fresh scan: same controls %s, max W difference %s, joint data (channels) same %s, strength diff %s" % (tag, v.get("same_names"), v.get("w_max_diff"), v.get("chans_same"), v.get("strength_max_rel")),
        d["state"] == "hit" and bool(v.get("same_names")) and (v.get("w_max_diff") or 0) <= 1e-6 and bool(v.get("chans_same")) and (v.get("strength_max_rel") or 0) <= 1e-6)
    # negative control: a damaged cache entry must be CAUGHT by the verify switch (otherwise the switch proves nothing)
    ent = RE.CACHE.get(rigname)
    if ent is not None and ent["scan"].W.size:
        yield from leave(); ent["scan"].W[0, :] = np.clip(ent["scan"].W[0, :] + 0.3, 0, 1); d = yield from enter(); yield from w(4); v2 = S.get("re_verify") or {}
        chk("%s H1b negative control: a damaged W row in the cache is reported by the verify switch (max W difference %.3f)" % (tag, v2.get("w_max_diff") or 0.0), (v2.get("w_max_diff") or 0.0) > 0.1)
        yield from leave(); RE.clear("test: damaged"); d = yield from enter(); yield from w(4)
    os.environ.pop("RE_VERIFY", None); yield from w(2)
    RA = yield from probe(); RA2 = yield from probe()   # twice on the same cached start: the noise floor of the drags themselves (the body solver works against a time budget)
    yield from leave(); RE.clear("test: fresh start"); dB = yield from enter(); yield from w(4)
    chk("%s H2 the comparison start was a fresh scan (%s, scan %.0f ms)" % (tag, dB["state"], dB.get("scan_cpu", 0)), dB["state"].startswith("miss") and dB.get("scan_cpu", 0) > 0)
    RB = yield from probe()
    chk("%s H3 same hover on the face (cache vs fresh): %s | %s" % (tag, RA["hover_face"], RB["hover_face"]), RA["hover_face"] == RB["hover_face"])
    chk("%s H3 same hover on the body dot: %s" % (tag, RA["hover_body"]), RA["hover_body"] == RB["hover_body"])
    for k in ("face_drag", "body_drag"):
        dd, ok = same(RA[k], RB[k], k); nz, _ = same(RA[k], RA2[k], k)
        chk("%s H4 %s: cache vs fresh start, whole pose differs by at most %.4f mm (limit 0.1 mm; the same cached start twice differs by %.4f mm = the drag's own noise)" % (tag, k, dd * 1e3, nz * 1e3), ok or dd <= 1.5 * nz)
    # ================================================================== P: pose outside the tool, pins and locks
    pj = next((x for x in Sx.names if x.startswith("foot")), Sx.names[0]); lj = next((x for x in Sx.names if x.startswith("hand_R")), Sx.names[-1]); mj = next((x for x in Sx.names if x.startswith("uarm_R")), Sx.names[min(3, len(Sx.names) - 1)])
    C.toggle(pj, "PIN_LOC"); C.toggle(lj, "LOCK_STOP"); yield from w(3); pins0 = {k: dict(loc=None if v_["loc"] is None else np.array(v_["loc"]), stop=v_["stop"], lrot=v_["lrot"]) for k, v_ in C.pins.items()}
    yield from leave()
    moved_out = 0.0; ctl = None
    order = sorted((b_.name for b_ in arm().pose.bones if b_.name not in fg.BRIDGE["extra"] and not b_.name.lower().startswith(("root", "properties"))), key=lambda n_: (0 if "arm" in n_.lower() and (".R" in n_ or "Right" in n_) else 1 if "arm" in n_.lower() else 2))[:60]
    for k_ in order:   # the first bone whose turn really moves the skeleton, as an ordinary transform of the user would (a Mixamo deform bone follows its Ctrl bone: turning it does nothing)
        pb = arm().pose.bones[k_]; Pj0 = pose_vec(); q0 = pb.rotation_quaternion.copy(); e0 = pb.rotation_euler.copy()
        if pb.rotation_mode == 'QUATERNION':
            from mathutils import Quaternion; pb.rotation_quaternion = Quaternion((1, 0, 0), math.radians(35)) @ pb.rotation_quaternion
        else: pb.rotation_euler.x += math.radians(35)
        bpy.context.view_layer.update(); moved_out = float(np.abs(pose_vec() - Pj0)[:, :3].max())
        if moved_out > 2e-3: ctl = pb.name; break
        pb.rotation_quaternion = q0; pb.rotation_euler = e0
    bpy.context.view_layer.update()
    d = yield from enter(); yield from w(8)
    Pnow = np.array(C.R.to_world(C.R.joint_world()[0]), float); dots = np.array(C.joint_positions(), float)
    chk("%s P1 posed %s outside the tool (moved a joint by %.0f mm), re-entry is a cache hit (%s): the pose is not in the fingerprint" % (tag, short(ctl), moved_out * 1e3, d["state"]), d["state"] == "hit" and moved_out > 1e-3)
    chk("%s P2 the puppet follows the new pose: its joint dots sit on the rig's joints (max %.3f mm)" % (tag, float(np.abs(dots - Pnow).max()) * 1e3), float(np.abs(dots - Pnow).max()) < 1e-4 * max(1.0, float(np.ptp(Pnow[:, 2]))))
    keep_ = set(C.pins) == set(pins0) and all(C.pins[k]["stop"] == pins0[k]["stop"] and C.pins[k]["lrot"] == pins0[k]["lrot"] and (C.pins[k]["loc"] is None) == (pins0[k]["loc"] is None) for k in pins0)
    chk("%s P3 pins and locks survived leaving and re-entering: %s (before %s)" % (tag, {k: (v_["loc"] is not None, v_["stop"], v_["lrot"]) for k, v_ in C.pins.items()}, {k: (v_["loc"] is not None, v_["stop"], v_["lrot"]) for k, v_ in pins0.items()}), keep_)
    j_pin = Sx.idx[pj]; dpin = float(np.linalg.norm(np.array(C.pins[pj]["loc"]) - np.array(C.R.joint_world()[0][j_pin]))) if C.pins.get(pj) and C.pins[pj]["loc"] is not None else 0.0
    chk("%s P4 the rule: after a pose made outside the tool every pin is planted again on its joint as the rig shows it now (distance pin to joint %.4f), nothing is pulled back" % (tag, dpin), dpin < 1e-3 * max(1.0, float(np.ptp(Pnow[:, 2]))))
    Pb = pose_vec(); p0 = J(body_j); a0 = at(p0); a1 = at(p0 + np.array([0.0, 0.0, 0.06])); view_all(); yield from w(3); p0 = J(body_j); a0 = at(p0); a1 = at(p0 + np.array([0.0, 0.0, 0.06]))
    ev("MOUSEMOVE", "NOTHING", (a0[0] + 2, a0[1])); yield from w(2); ev("MOUSEMOVE", "NOTHING", a0); yield from w(4); ev("LEFTMOUSE", "PRESS", a0); yield from w(2)
    for q_ in range(1, 9): ev("MOUSEMOVE", "NOTHING", (a0[0] + (a1[0] - a0[0]) * q_ // 8, a0[1] + (a1[1] - a0[1]) * q_ // 8)); yield from w(1)
    yield from w(6); ev("LEFTMOUSE", "RELEASE", a1); yield from w(8); Pa = pose_vec()
    chk("%s P5 a drag after the re-entry works from the new pose (the pose changed by %.1f mm)" % (tag, float(np.abs(Pa - Pb).max()) * 1e3), float(np.abs(Pa - Pb).max()) > 1e-3)
    restore(S0); yield from w(4)
    # ================================================================== I: invalidation, each edit made OUTSIDE the tool
    me_name = S["ops"].world.names[0]; meob = lambda: bpy.data.objects[me_name]   # by name: undo reloads the data, a held pointer dies
    def W_of(): return np.array(S["scan"].W, copy=True), list(S["scan"].names)
    def case(name, do, undo=None, expect_change=None):
        yield from leave(); do(); bpy.context.view_layer.update(); yield from w(3)
        d1 = yield from enter(); yield from w(4); W1, N1 = W_of()
        chk("%s I %s: rebuilt (cache %s, scan %.0f ms)" % (tag, name, d1["state"], d1.get("scan_cpu", 0)), d1["state"].startswith("miss") and d1.get("scan_cpu", 0) > 0)
        yield from leave(); d2 = yield from enter(); yield from w(3)
        chk("%s I %s: the entry after the rebuild is a hit again (%s)" % (tag, name, d2["state"]), d2["state"] == "hit")
        yield from leave(); RE.clear("test: fresh start"); d3 = yield from enter(); yield from w(3); W3, N3 = W_of()
        dW = (float(np.abs(W1 - W3).max()) if W1.size else 0.0) if N1 == N3 and W1.shape == W3.shape else 9.9
        chk("%s I %s: the rebuilt result equals a fresh start (same %d controls, max W difference %.2g)" % (tag, name, len(N1), dW), N1 == N3 and dW < 1e-6)
        if expect_change is not None: chk("%s I %s: %s" % (tag, name, expect_change[0]), expect_change[1](W1, N1))
        if undo:
            yield from leave(); undo(); bpy.context.view_layer.update(); yield from w(3); d4 = yield from enter(); yield from w(3)
            chk("%s I %s undone by hand: rebuilt again (%s)" % (tag, name, d4["state"]), d4["state"].startswith("miss"))
        return W1
    Wbase, Nbase = W_of()
    # weights: take the head vertices out of the vertex group with the most weight in the head region
    ob = meob(); P0 = S["ops"].P; zt = P0[:, 2].max() - 0.07 * float(np.ptp(P0[:, 2])); head_vs = [v_.index for v_ in ob.data.vertices if (ob.matrix_world @ v_.co).z >= zt]
    gw = {}
    for vi in head_vs[:400]:
        for g_ in ob.data.vertices[vi].groups: gw[g_.group] = gw.get(g_.group, 0.0) + g_.weight
    gi = max(gw, key=gw.get); grp = ob.vertex_groups[gi]; saved_w = []
    def paint():
        for vi in head_vs:
            for g_ in ob.data.vertices[vi].groups:
                if g_.group == gi: saved_w.append((vi, g_.weight))
        grp.remove(head_vs)
    def unpaint():
        for vi, wt in saved_w: grp.add([vi], wt, 'REPLACE')
    import look
    wsum0 = float(look.group_weight(S["ops"], {grp.name}).sum())   # also fills look's weight cache: after the paint it must not answer with the old weights
    yield from case("weights painted (%s of the head removed)" % grp.name, paint, unpaint, ("the face / head control influence changed with the weights (W differs from before) and look.py's weight cache answers with the painted weights (sum %.2f before, now %s)" % (wsum0, "%.2f" % float(look.group_weight(S["ops"], {grp.name}).sum()) if False else "see below"), lambda W1, N1: float(look.group_weight(S["ops"], {grp.name}).sum()) < wsum0 - 1e-3))
    # rename a bone that is no map joint
    mapped = {v_.get("bone") for v_ in C.R.map["joints"].values()} | {C.R.map["fk"][k_].get("control") for k_ in C.R.map["fk"]}
    cand = next((pb_.name for pb_ in reversed(list(arm().pose.bones)) if pb_.name not in fg.BRIDGE["skip"] and pb_.name not in mapped and not pb_.name.startswith(("root", "RE_"))), None) or arm().pose.bones[-1].name   # a tiny rig (tube arm) has no unmapped bone: its last bone
    def ren(): arm().pose.bones[cand].name = "RE_renamed"
    def unren(): arm().pose.bones["RE_renamed"].name = cand
    yield from case("bone renamed (%s)" % cand, ren, unren)
    # bone added in Edit Mode
    def add_bone():
        with bpy.context.temp_override(window=win, area=a, region=r, active_object=arm(), object=arm()):
            bpy.ops.object.mode_set(mode='EDIT'); eb = arm().data.edit_bones.new("RE_new"); eb.head = (0, 0, 0); eb.tail = (0, 0, 0.1); bpy.ops.object.mode_set(mode='POSE')
    def del_bone():
        with bpy.context.temp_override(window=win, area=a, region=r, active_object=arm(), object=arm()):
            bpy.ops.object.mode_set(mode='EDIT'); eb = arm().data.edit_bones["RE_new"]; arm().data.edit_bones.remove(eb); bpy.ops.object.mode_set(mode='POSE')
    yield from case("bone added in Edit Mode", add_bone, del_bone)
    # bone moved in Edit Mode (rest position)
    eb0 = []
    def move_bone():
        with bpy.context.temp_override(window=win, area=a, region=r, active_object=arm(), object=arm()):
            bpy.ops.object.mode_set(mode='EDIT'); eb = arm().data.edit_bones[cand]; eb0[:] = [tuple(eb.head), tuple(eb.tail)]; eb.head.x += 0.01; eb.tail.x += 0.01; bpy.ops.object.mode_set(mode='POSE')
    def unmove_bone():
        with bpy.context.temp_override(window=win, area=a, region=r, active_object=arm(), object=arm()):
            bpy.ops.object.mode_set(mode='EDIT'); eb = arm().data.edit_bones[cand]; eb.head = eb0[0]; eb.tail = eb0[1]; bpy.ops.object.mode_set(mode='POSE')
    yield from case("bone moved in Edit Mode", move_bone, unmove_bone)
    # modifier added
    def add_mod(): meob().modifiers.new("RE_mod", 'DISPLACE').strength = 0.0
    def del_mod(): meob().modifiers.remove(meob().modifiers["RE_mod"])
    yield from case("modifier added", add_mod, del_mod)
    # mesh edited (one vertex moved 1 mm)
    co0 = tuple(meob().data.vertices[0].co)   # restored EXACTLY (x + 0.001 - 0.001 is not x in float32: a hand-made difference of 1e-8 is a real change for the fingerprint)
    def edit_mesh(): meob().data.vertices[0].co.x += 0.001
    def unedit_mesh(): meob().data.vertices[0].co = co0
    yield from case("mesh edited (a vertex moved 1 mm)", edit_mesh, unedit_mesh)
    # constraint influence changed (a constraint the scan reads)
    driven_ = {fc.data_path for fc in (arm().animation_data.drivers if arm().animation_data else [])}   # a driven influence is rewritten by the driver: pick a constraint nobody drives
    cpb = next((pb_ for pb_ in arm().pose.bones if len(pb_.constraints) and pb_.name not in fg.BRIDGE["skip"] and not any(('pose.bones["%s"].constraints' % pb_.name) in dp_ for dp_ in driven_)), None)
    if cpb is not None:
        c0 = cpb.constraints[0]; inf0 = c0.influence
        def cons(): arm().pose.bones[cpb.name].constraints[0].influence = 0.5 * inf0 if inf0 > 0.2 else 1.0
        def uncons(): arm().pose.bones[cpb.name].constraints[0].influence = inf0
        yield from case("constraint influence changed (%s)" % cpb.name, cons, uncons)
    # ================================================================== U: undo across leave and re-enter
    yield from leave(); d = yield from enter(); yield from w(3)
    Pstart = pose_vec()
    with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.ed.undo_push(message="RE: start of the undo check")   # the undo step the Ctrl+Z must come back to (the direct restores above made no step)
    yield from w(2); view_all(); yield from w(3); p0 = J(body_j); a0 = at(p0); a1 = at(p0 + np.array([0.0, 0.0, 0.08]))
    ev("MOUSEMOVE", "NOTHING", (a0[0] + 2, a0[1])); yield from w(2); ev("MOUSEMOVE", "NOTHING", a0); yield from w(4); ev("LEFTMOUSE", "PRESS", a0); yield from w(2)
    for q_ in range(1, 9): ev("MOUSEMOVE", "NOTHING", (a0[0] + (a1[0] - a0[0]) * q_ // 8, a0[1] + (a1[1] - a0[1]) * q_ // 8)); yield from w(1)
    yield from w(6); ev("LEFTMOUSE", "RELEASE", a1); yield from w(8); Pdrag = pose_vec()
    yield from leave(); mid = (r.x + r.width // 2, r.y + r.height // 2); ev("MOUSEMOVE", "NOTHING", mid); yield from w(2); ev("Z", "PRESS", mid, ctrl=True); yield from w(10)
    Pund = pose_vec(); d = yield from enter(); yield from w(6)
    chk("%s U1 drag %.1f mm, tool left, Ctrl+Z outside (pose back within %.2f mm of the start), tool again: cache %s, running %s" % (tag, float(np.abs(Pdrag - Pstart).max()) * 1e3, float(np.abs(Pund - Pstart).max()) * 1e3, d["state"], S.get("running")), float(np.abs(Pdrag - Pstart).max()) > 1e-3 and float(np.abs(Pund - Pstart).max()) < 1e-3 and d["state"] == "hit" and bool(S.get("running")))
    dots = np.array(C.joint_positions(), float); Pnow = np.array(C.R.to_world(C.R.joint_world()[0]), float)
    chk("%s U2 after the undo the puppet's joint dots sit on the rig again (max %.3f mm)" % (tag, float(np.abs(dots - Pnow).max()) * 1e3), float(np.abs(dots - Pnow).max()) < 1e-4 * max(1.0, float(np.ptp(Pnow[:, 2]))))
    # undo across a structural edit made outside the tool
    yield from leave(); add_mod(); bpy.context.view_layer.update()
    with bpy.context.temp_override(window=win, area=a, region=r): bpy.ops.ed.undo_push(message="RE: modifier")
    d1 = yield from enter(); yield from w(3); yield from leave(); ev("MOUSEMOVE", "NOTHING", mid); yield from w(2); ev("Z", "PRESS", mid, ctrl=True); yield from w(10)
    has_mod = "RE_mod" in meob().modifiers; d2 = yield from enter(); yield from w(4)
    chk("%s U3 undo across a modifier edit: after the edit %s, after Ctrl+Z the modifier is %s and the entry is %s (a fresh scan equals the state)" % (tag, d1["state"], "gone" if not has_mod else "still there", d2["state"]), d1["state"].startswith("miss") and ((not has_mod and d2["state"].startswith("miss")) or has_mod))
    if "RE_mod" in meob().modifiers: yield from leave(); del_mod(); yield from enter()
    # ================================================================== B: bounded, per rig, load handler
    keep_ = dict(RE.CACHE); RE.CACHE.clear()
    class Fake:
        def __init__(s, nm): s.name = nm
    for k_ in range(6): RE.store(Fake("fake%d" % k_), dict(arm=1, ctl=1, mesh={}, opt=1), scan=None)
    chk("%s B1 the cache holds at most %d rigs, the oldest went first: %s" % (tag, RE.MAX_RIGS, list(RE.CACHE)), len(RE.CACHE) == RE.MAX_RIGS and "fake0" not in RE.CACHE and "fake5" in RE.CACHE)
    RE.CACHE.clear(); RE.CACHE.update(keep_)
    chk("%s B2 the file-load handler is installed (the cache is dropped on File > Open / Revert)" % tag, any(getattr(h_, "__name__", "") == "_on_load" for h_ in bpy.app.handlers.load_pre))
    RE._on_load(); chk("%s B3 the load handler empties the cache (%d entries left)" % (tag, len(RE.CACHE)), len(RE.CACHE) == 0)
    print("MT| %s RE result %d ok, %d failed" % (tag, n["ok"], n["bad"]), flush=True); then(PW)


def start(PW, then):
    it = _plan(PW, then)
    def run():
        try: next(it)
        except StopIteration: return None
        except Exception as e:
            import traceback; traceback.print_exc(); print("MT| FAIL RE: plan error", repr(e), flush=True)
            try: then(PW)
            except Exception: bpy.ops.wm.quit_blender()
            return None
        return 0.12
    bpy.app.timers.register(run, first_interval=0.5, persistent=True)
