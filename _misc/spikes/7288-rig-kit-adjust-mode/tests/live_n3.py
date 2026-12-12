# SPDX-License-Identifier: GPL-2.0-or-later
"""N3 (round 4): the 198k-vertex sculpt. A drag from the arm tile onto the dense mesh: the state while the proxy is built ("measuring"), the proxy and cache times,
search times while the cursor moves along the arm, the white highlight, the release (time until the rig exists), joints and deform heads inside the mesh.
-- <backend> <tag>"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import bpy
from mathutils import Vector
from bfa_rigging import drop
from m2_common import inside, inside_union

NAME = "Mirrored skin modifier mesh.001__0.001"


def test():
    wm = bpy.context.window_manager
    yield from L.dismiss_splash()
    wm.bfa_rig_kit = True
    wm.bfa_rig_max_radius = 0.3
    yield L.sleep(1.0)
    big = bpy.data.objects[NAME]
    L.deselect_all()
    seeds = L.arm_seeds(big)
    yield from L.frame_on([big], 'FRONT', height_px=330, centre_px=(500, 400))
    pts = [L.view_to_window(s) for s in seeds]
    inside_vp = [p for p in pts if p and 150 < p[0] < 850 and 170 < p[1] < 650]
    L.OUT["seed_px"] = pts
    L.check("at least 4 seed points inside the viewport", len(inside_vp) >= 4, n=len(inside_vp))
    box = L.box_of([big], pad=-10)
    p_ready = L.screenshot("00_ready")
    lum0 = L.mean_lum(p_ready, box)
    n_cache0 = len(drop.CACHE_LOG)
    t_down = time.perf_counter()
    # press the tile and drag to the first seed; the first hover of the 198k mesh builds its proxy: sample the preview state for a second
    seen = []
    p0 = L.tile_pos("arm")
    from live_lib import send, sleep
    n0 = len(drop.INVOKES)
    send('MOUSEMOVE', 'NOTHING', p0[0] + 3, p0[1] + 3); yield sleep(0.25)
    send('MOUSEMOVE', 'NOTHING', *p0); yield sleep(0.4)
    send('LEFTMOUSE', 'PRESS', *p0); yield sleep(0.3)
    i = 0
    while len(drop.INVOKES) == n0 and i < 40:
        i += 1
        send('MOUSEMOVE', 'NOTHING', p0[0] + i * 6, p0[1] + i * 12); yield sleep(0.1)
    q0 = (p0[0] + i * 6, p0[1] + i * 12)
    first = inside_vp[0]
    drop.MEASURE_DELAY_S = 0.8                      # keep "measuring..." up long enough for a screenshot (normally it lasts one timer tick plus the build)
    shot = None
    for k in range(1, 11):
        send('MOUSEMOVE', 'NOTHING', *L.lerp(q0, first, k / 10))
        for _ in range(5):
            yield sleep(0.01)
            st = L.state()
            seen.append((round(time.perf_counter() - t_down, 2), st.get("kind"), st.get("target")))
            if st.get("kind") == "measuring" and shot is None:
                yield sleep(0.25)
                shot = L.screenshot("00b_measuring")
    L.CUR[0] = tuple(first)
    t_end = time.perf_counter() + 1.5
    while time.perf_counter() < t_end:
        st = L.state()
        seen.append((round(time.perf_counter() - t_down, 2), st.get("kind"), st.get("target")))
        yield sleep(0.02)
    drop.MEASURE_DELAY_S = 0.0
    kinds = []
    for _t, k, tg in seen:
        if not kinds or kinds[-1] != (k, tg):
            kinds.append((k, tg))
    L.OUT["state_sequence_after_first_hover"] = kinds
    L.check("the state went through 'measuring' on the dense mesh", any(k == "measuring" for k, _ in kinds), kinds=kinds)
    L.check("then the limb was found on the dense mesh", L.state().get("kind") == "ok" and L.target_of() == NAME, kind=L.state().get("kind"), reason=L.state().get("reason"))
    new_caches = [(n, v, round(ms, 1), pi and {k: (round(x, 1) if isinstance(x, float) else x) for k, x in pi.items() if k in ("verts", "ms", "ms_remesh", "ms_snap", "voxel", "method")}) for n, v, ms, pi in drop.CACHE_LOG[n_cache0:]]
    L.OUT["caches_built"] = new_caches
    p_first = L.screenshot("01_first_hover")
    # along the arm: search time per position (the patch of the first find is reused while the cursor stays on it)
    rows = []
    for k, p in enumerate(inside_vp[1:], start=1):
        yield from L.mv(p, steps=5, dt=0.04)
        yield L.until(lambda: L.state().get("kind") in ("ok", "doubtful") and L.target_of() == NAME, 3.0)
        yield L.sleep(0.15)
        st = L.state(); t = st.get("tube") or {}
        rows.append(dict(i=k, kind=st.get("kind"), search_ms=round(t.get("ms", 0.0), 1), patch=t.get("patch_verts"), proxy=t.get("proxy"), length=round(t.get("length", 0.0), 2), reason=st.get("reason")))
    L.OUT["along_arm"] = rows
    L.check("every position along the arm gives a limb", all(r["kind"] == "ok" for r in rows), rows=len(rows))
    L.check("search times stay under 50 ms", all(r["search_ms"] < 50.0 for r in rows), max_ms=max(r["search_ms"] for r in rows) if rows else None)
    p_mid = L.screenshot("02_mid_drag")
    L.OUT["lum_gain_box"] = round(L.mean_lum(p_mid, box) - lum0, 2)
    L.check("the dense mesh is highlighted white (brightness in its box up)", L.mean_lum(p_mid, box) - lum0 > 2.0, gain=round(L.mean_lum(p_mid, box) - lum0, 2))
    g0, g1 = L.green_count(p_ready), L.green_count(p_mid)
    L.check("the green patch is on the mesh", g1 - g0 > 200, green_ready=g0, green_mid=g1)
    # release: the time until the rig exists
    t_rel = time.perf_counter()
    L.send('LEFTMOUSE', 'RELEASE', *L.CUR[0])
    yield L.until(lambda: bool(drop.LAST_BUILT) and drop.LAST_BUILT.get("armature") in bpy.data.objects, 30.0)
    t_built = time.perf_counter() - t_rel
    L.OUT["release_to_built_s"] = round(t_built, 2)
    yield L.sleep(1.0)
    L.screenshot("03_after_release")
    L.check("the release built an armature on the 198k mesh in under 3 s", bool(drop.LAST_BUILT) and t_built < 3.0, seconds=round(t_built, 2))
    rig = bpy.data.objects.get(drop.LAST_BUILT.get("armature", ""))
    if rig is not None:
        dg = bpy.context.evaluated_depsgraph_get()
        ins = {n: inside_union(dg, big, rig.matrix_world @ rig.data.bones[n].head_local) for n in drop.LAST_BUILT["deform_bones"][:3]}
        L.OUT["deform_heads_inside"] = ins
        L.check("the first deform bones start inside the mesh", all(ins.values()), inside=ins)
        names = {g.index: g.name for g in big.vertex_groups}
        L.OUT["bones"] = len(rig.data.bones)
    L.check("no draw handler left", not drop._session_handles)


L.run(test)
