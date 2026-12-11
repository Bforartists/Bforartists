# SPDX-License-Identifier: GPL-2.0-or-later
"""Review R-SCULPT: the `sculpt` hands-on subject as the launcher leaves it (the 3k booleaned arm selected and active, limb radius 0.3, kit on), then
what TRY_ME step 3 asks: drag the Arm over the 198k arm; then over the 3k arm. Measures the window's redraw gaps and search times while the cursor
moves along and across the dense arm (first hover included), the time from release to built, and leaves screenshots of both builds from the front and
the side, unposed and posed. -- <backend> <tag>"""
import sys, os, time, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import rv_boot as RV
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
from mathutils import Vector
from bfa_rigging import drop

BIG = "Mirrored skin modifier mesh.001__0.001"      # 198k vertices, one shell
SMALL = "Mirrored skin modifier mesh__0.001"        # 3k vertices, 7 shells (hand and fingers boolean-ed on)
perf = time.perf_counter


def launcher_state():
    """the six lines of tests/launch_user.py for the subject `sculpt`"""
    wm = bpy.context.window_manager
    body = bpy.data.objects[SMALL]
    wm.bfa_rig_max_radius = 0.3
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    patched = os.environ.get("RV_PATCHED") == "1"
    L.OUT["launcher_state"] = "review patch (nothing selected, both arms framed)" if patched else "as tests/launch_user.py (3k arm selected)"
    if patched:
        for o in (bpy.data.objects[BIG], body):
            o.select_set(True)
    else:
        bpy.context.view_layer.objects.active = body
        body.select_set(True)
    wm.bfa_rig_kit = True
    w, a = L.area3d()
    a.spaces.active.show_region_asset_shelf = True
    with L.override():
        bpy.ops.view3d.view_axis(type='FRONT')
        bpy.ops.view3d.view_selected()
    if patched:
        for o in bpy.context.view_layer.objects:
            o.select_set(False)


def st_summary():
    st = L.state(); t = st.get("tube") or {}
    return dict(kind=st.get("kind"), target=L.target_of(st), reason=st.get("reason"), length=round(t.get("length", 0.0), 3), proxy=t.get("proxy"))


def screen_axis(obj):
    seeds = L.arm_seeds(obj, fracs=(0.08, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9))
    return seeds, [L.view_to_window(s) for s in seeds]


def move_path(pts, dt=0.025, label="path"):
    t0 = perf()
    for p in pts:
        L.send('MOUSEMOVE', 'NOTHING', *p)
        RV.mark(label)
        yield L.sleep(dt)
    L.CUR[0] = tuple(pts[-1])
    return t0


def test():
    wm = bpy.context.window_manager
    big, small = bpy.data.objects[BIG], bpy.data.objects[SMALL]
    launcher_state()
    yield L.sleep(1.5)
    L.screenshot("00_launcher_view")
    L.OUT["launcher_view_big_on_screen"] = [L.view_to_window(big.matrix_world @ Vector(c)) is not None for c in big.bound_box].count(True)
    # the artist zooms out to see both arms (the launcher frames only the selected one); the selection stays as the launcher left it
    yield from L.frame_on([big, small], 'FRONT', height_px=420, centre_px=(500, 410))
    L.screenshot("01_both_visible_3k_selected")
    sb, pb_ = screen_axis(big)
    ss, ps_ = screen_axis(small)
    L.OUT["px_big"], L.OUT["px_small"] = pb_, ps_
    # 1. TRY_ME step 3: drag the Arm over the 198k arm (the launcher's selection is still on)
    yield from L.drag_part("arm", pb_[3])
    yield L.sleep(1.0)
    s1 = st_summary()
    L.OUT["drag_onto_198k_with_launcher_selection"] = s1
    L.OUT["allowed_at_start"] = drop.INVOKES[-1].get("allowed") if drop.INVOKES else None
    L.screenshot("02_over_198k_launcher_selection")
    L.check("TRY_ME step 3 as launched: the 198k arm can be a target", s1["target"] == BIG and s1["kind"] == "ok", **s1)
    # Esc and start again with nothing selected (what an artist would do after reading the status bar)
    L.send('ESC', 'PRESS', *L.CUR[0]); yield L.sleep(0.2); L.send('ESC', 'RELEASE', *L.CUR[0]); yield L.sleep(0.3)
    L.send('LEFTMOUSE', 'RELEASE', *L.CUR[0]); yield L.sleep(0.5)
    L.OUT["after_esc_objects"] = sorted(o.name for o in bpy.data.objects if o.type == 'ARMATURE')
    L.deselect_all()
    yield L.sleep(0.3)
    # 2. first hover of the 198k arm, then along and across it, then off it and back (B=3k)
    drop._caches.clear(); drop._highlights.clear(); drop._hl_batches.clear()
    t_drag = perf()
    yield from L.drag_part("arm", ps_[4])           # start over the small arm so the first hover of the big one is a move, not the drag start
    yield L.sleep(0.8)
    n_c0 = len(drop.CACHE_LOG)
    t_first = perf()
    yield from move_path([L.lerp(ps_[4], pb_[4], k / 10) for k in range(1, 11)], label="to_big_first")
    t_on = perf()
    yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful") and L.target_of() == BIG, 5.0)
    t_found = perf()
    yield L.sleep(0.3)
    meas_frames = [f for f in RV.frames_between(t_first, t_found + 0.5) if f[1] == "measuring"]
    L.OUT["first_hover"] = dict(found_after_s=round(t_found - t_on, 3), measuring_frames_drawn=len(meas_frames), state=st_summary(),
                                gaps=RV.gap_stats(t_first, t_found + 0.1), searches=[(round(s[1], 1), s[2], s[3]) for s in RV.searches_between(t_first, t_found + 0.1)],
                                caches=[(n, v, round(ms, 1), pi and {k: (round(x, 1) if isinstance(x, float) else x) for k, x in pi.items() if k in ("verts", "ms", "ms_remesh", "ms_snap")}) for n, v, ms, pi in drop.CACHE_LOG[n_c0:]])
    L.screenshot("03_first_hover_198k")
    # along the arm (end to end and back), 30 ms per move
    along = [L.lerp(pb_[0], pb_[-1], k / 40) for k in range(41)]
    t_a = perf()
    yield from move_path(along + along[::-1], dt=0.03, label="along")
    t_a1 = perf()
    L.OUT["along"] = dict(gaps=RV.gap_stats(t_a, t_a1), n_search=len(RV.searches_between(t_a, t_a1)),
                          search_ms_max=round(max([s[1] for s in RV.searches_between(t_a, t_a1)] or [0]), 1),
                          kinds=sorted(set((s[2], s[3]) for s in RV.searches_between(t_a, t_a1)), key=str))
    L.screenshot("04_along_198k")
    # across the arm at three points, 120 px either side of the axis, perpendicular on screen
    across = []
    for k in (2, 4, 6):
        c = pb_[k]
        d = (pb_[k + 1][0] - pb_[k - 1][0], pb_[k + 1][1] - pb_[k - 1][1])
        n = math.hypot(*d) or 1.0
        perp = (-d[1] / n, d[0] / n)
        across += [(c[0] + perp[0] * 120 * math.sin(j / 20 * 2 * math.pi), c[1] + perp[1] * 120 * math.sin(j / 20 * 2 * math.pi)) for j in range(21)]
    t_x = perf()
    yield from move_path(across, dt=0.03, label="across")
    t_x1 = perf()
    sx = RV.searches_between(t_x, t_x1)
    L.OUT["across"] = dict(gaps=RV.gap_stats(t_x, t_x1), n_search=len(sx), search_ms=sorted(round(s[1], 1) for s in sx)[-8:],
                           kinds=sorted(set((s[2], s[3]) for s in sx), key=str))
    # fast switches: big, small, big, small (one move each, 60 ms apart), sample the frames
    t_s = perf()
    seq = []
    for j, (p, nm) in enumerate([(pb_[4], BIG), (ps_[4], SMALL), (pb_[5], BIG), (ps_[5], SMALL), (pb_[4], BIG)]):
        L.send('MOUSEMOVE', 'NOTHING', *p); RV.mark("switch"); ts = perf()
        yield L.sleep(0.06)
        f = RV.first_frame_with(ts, lambda fr, nm=nm: fr[2] == nm)
        seq.append(dict(to=nm[-12:], first_frame_ms=None if f is None else round((f[0] - ts) * 1000, 1)))
    L.CUR[0] = tuple(pb_[4])
    yield L.sleep(0.8)
    L.OUT["switches"] = dict(seq=seq, gaps=RV.gap_stats(t_s, perf()), final=st_summary())
    # release on the big arm
    yield from L.mv(pb_[4], steps=3)
    yield L.until(lambda: L.state().get("kind") == "ok" and L.target_of() == BIG, 3.0)
    t_rel = perf()
    L.send('LEFTMOUSE', 'RELEASE', *L.CUR[0])
    yield L.until(lambda: bool(drop.LAST_BUILT) and drop.LAST_BUILT.get("mesh") == BIG, 40.0)
    L.OUT["release_big_s"] = round(perf() - t_rel, 3)
    L.OUT["gaps_release"] = RV.gap_stats(t_rel, perf())
    yield L.sleep(0.8)
    rig_big = drop.LAST_BUILT.get("armature")
    L.check("198k arm built after the release", rig_big is not None, seconds=L.OUT["release_big_s"])
    L.screenshot("05_after_release_198k")
    # 3. the 3k booleaned arm (nothing selected now except the new rig)
    yield from L.drag_part("arm", ps_[2])
    yield L.sleep(1.0)
    s3 = st_summary()
    L.OUT["drag_onto_3k"] = s3
    L.screenshot("06_over_3k")
    L.send('LEFTMOUSE', 'RELEASE', *L.CUR[0])
    yield L.until(lambda: drop.LAST_BUILT.get("mesh") == SMALL, 20.0)
    yield L.sleep(0.8)
    rig_small = drop.LAST_BUILT.get("armature")
    L.check("3k arm built", rig_small is not None and drop.LAST_BUILT.get("mesh") == SMALL, **s3)
    # leftovers of the proxy and the binds
    L.OUT["leftovers"] = dict(objects=[o.name for o in bpy.data.objects], orphan_meshes=[m.name for m in bpy.data.meshes if m.users == 0],
                              orphan_armatures=[a.name for a in bpy.data.armatures if a.users == 0])
    # 4. two views of the built bones, then posed
    for o in bpy.data.objects:
        o.select_set(False)
    rigs = [bpy.data.objects[n] for n in (rig_big, rig_small) if n]
    for r in rigs:
        r.show_in_front = True
    L.OUT["joints"] = {r.name: {b.name: [round(c, 3) for c in (r.matrix_world @ b.head_local)] for b in r.data.bones if b.name.startswith("DEF-")} for r in rigs}
    for r, mesh, other, nm in zip(rigs, (big, small), (small, big), ("198k", "3k")):
        # each arm alone, front and side, unposed then with the IK hand moved toward the shoulder and forward
        other.hide_set(True)
        orig = [o for o in rigs if o is not r][0]
        orig.hide_set(True)
        yield from L.frame_on([mesh], 'FRONT', height_px=520, centre_px=(520, 400))
        L.screenshot("07_%s_built_front" % nm)
        yield from L.frame_on([mesh], 'RIGHT', height_px=520, centre_px=(520, 400))
        L.screenshot("08_%s_built_side" % nm)
        bpy.context.view_layer.objects.active = r
        bpy.ops.object.mode_set(mode='POSE')
        p = r.pose.bones.get("ik_hand.L")
        if p is not None:
            sh = r.matrix_world @ r.data.bones["DEF-upper_arm.L"].head_local
            hd = r.matrix_world @ p.bone.head_local
            mv = (sh - hd) * 0.35 + Vector((0, -0.3, 0)) * (hd - sh).length
            p.location = Vector(p.location) + (p.matrix.to_3x3().inverted() @ r.matrix_world.to_3x3().inverted() @ mv)
        bpy.ops.object.mode_set(mode='OBJECT')
        bpy.context.view_layer.update()
        yield L.sleep(0.6)
        yield from L.frame_on([mesh], 'FRONT', height_px=520, centre_px=(520, 400))
        L.screenshot("09_%s_posed_front" % nm)
        yield from L.frame_on([mesh], 'RIGHT', height_px=520, centre_px=(520, 400))
        L.screenshot("10_%s_posed_side" % nm)
        other.hide_set(False); orig.hide_set(False)
    # the proxy after the mesh was posed: drag over the posed 198k arm again (its pose changed the evaluated mesh: the fingerprint must catch it)
    for o in bpy.data.objects:
        o.select_set(False)
    yield from L.frame_on([big, small], 'FRONT', height_px=420, centre_px=(500, 410))
    n_c = len(drop.CACHE_LOG)
    sb2 = L.arm_seeds(big, fracs=(0.3,))
    ev_pt = sb2[0]
    yield from L.drag_part("arm", L.view_to_window(ev_pt))
    yield L.sleep(1.2)
    st = L.state()
    L.OUT["posed_redrag"] = dict(summary=st_summary(), attach=st.get("attach"), caches=[(n, v) for n, v, _ms, _pi in drop.CACHE_LOG[n_c:]])
    L.screenshot("11_redrag_posed_198k")
    L.send('ESC', 'PRESS', *L.CUR[0]); yield L.sleep(0.2); L.send('ESC', 'RELEASE', *L.CUR[0]); yield L.sleep(0.2)
    L.send('LEFTMOUSE', 'RELEASE', *L.CUR[0]); yield L.sleep(0.4)
    out = os.path.join(os.path.dirname(L.W), "tmp", "r_sculpt_%s.blend" % L.BACKEND)
    bpy.ops.wm.save_as_mainfile(filepath=out, compress=True, copy=True)
    L.check("no draw handler left", not drop._session_handles)


L.run(test, limit=190.0)
