"""T31 (v4 section C): the edit ghost is drawn on top; the hover is fast (dwell 0.04 s, prefetch +-8 frames, previous ghost held); onion skins stay while a KEYED
subject is moved without a new key and hide only for an unkeyed change or a moved dependency. -- <biped|rigify|cube>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import gfx, json
from motion_view import mv_draw as D, mv_theme as TH2, mv_runtime as R
kind = args()[0]
chk = Check("T31 hover ghost v4: " + kind)
res = {}
if kind == "cube":
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    bpy.ops.mesh.primitive_cube_add(); cube = bpy.context.object; cube.name = "Cube"
    bpy.ops.mesh.primitive_uv_sphere_add(location=(4, 0, 0)); dep = bpy.context.object; dep.name = "Dep"
    sc = bpy.context.scene; sc.frame_start, sc.frame_end = 1, 30
    for f, x in ((1, 0.0), (15, 2.0), (30, -1.0)):
        cube.location = (x, 0, 0); cube.keyframe_insert("location", frame=f)
    sc.frame_set(15)
    for o_ in bpy.data.objects: o_.select_set(o_ is cube)
    bpy.context.view_layer.objects.active = cube
    sc, pg = boot_free(cube)
    pg.ghost_on = True; pg.ghost_mode = 'EVERY'; pg.ghost_step = 5; pg.ghost_before = pg.ghost_after = 2
    drawn = []
    real = D.GhostLayer._draw_set
    D.GhostLayer._draw_set = lambda self, rt, scene, cfg, name, a_, fr, w: (drawn.append((name, round(w, 2))), None)[1]
    def look():
        RT.refmemo.clear(); RT.refresh_targets(bpy.context); settle(); RT.fades.active(); drawn.clear()
        off = gfx.Offscreen(64, 64); v = gfx.look_at((6, -6, 4), (0, 0, 1)); p = gfx.persp(0.9, 1.0)
        with off.frame(v, p): RT.drawer.ghosts.draw(RT, bpy.context.scene, RT.cfg, 64, 64)
        return sorted({d[0] for d in drawn if d[1] > 0.01})
    time.sleep(0.5); names = look()
    chk("baseline: the keyed cube has onion skins (%s)" % names, names == ["Cube"], names)
    upd = types.SimpleNamespace(is_updated_geometry=False, is_updated_transform=True)
    def moving(ob_name):
        # what the depsgraph handler does for a transform: ask moved() (stale = unkeyed channel or a dependency changed), only then hide
        RT.dirty_flag = True; RT.last_update = time.time()
        if RT.moved("Cube", upd): RT.moving["Cube"] = time.time()
        drawn.clear()
        off = gfx.Offscreen(64, 64); v = gfx.look_at((6, -6, 4), (0, 0, 1)); p = gfx.persp(0.9, 1.0)
        with off.frame(v, p): RT.drawer.ghosts.draw(RT, sc, RT.cfg, 64, 64)
        return sorted({d[0] for d in drawn if d[1] > 0.01})
    # (1) move the KEYED channel (location) without inserting a key: the skins stay (the old snapshot of the unkeyed rest is still right)
    RT.moved("Cube", upd)                                  # the baseline of the dependency signatures
    cube.location = (0.5, 0.3, 0.2)
    n1 = moving("Cube")
    chk("G on a keyed object, no key inserted: its onion skins stay drawn during the transform (%s)" % n1, n1 == ["Cube"], n1)
    RT.dirty_flag = False; RT.moving.clear(); sc.frame_set(15)
    # (2) change an UNKEYED channel: hidden
    cube.location = (2.0, 0, 0); sc.frame_set(15); look()
    cube.scale = (2.0, 2.0, 2.0)
    n2 = moving("Cube")
    chk("scale (not keyed) changed: the skins are hidden during the transform (%s)" % n2, n2 == [], n2)
    RT.dirty_flag = False; RT.moving.clear(); RT.cache.scan_changes(); look()
    # (3) a dependency moved: parent the cube to Dep? use a constraint target
    cube.scale = (1, 1, 1); RT.cache.scan_changes(); look()
    con = cube.constraints.new('COPY_ROTATION'); con.target = dep
    RT.cache.scan_changes(); settle(); look()
    RT.moved("Cube", upd); RT.moving.clear(); RT.dirty_flag = False; RT.cache.scan_changes(); look()
    dep.rotation_euler = (0, 0, 1.0); bpy.context.view_layer.update()
    n3 = moving("Dep")
    chk("a dependency (constraint target) moved: the cube's skins are hidden (%s)" % n3, n3 == [], n3)
    D.GhostLayer._draw_set = real
    RT.dirty_flag = False; RT.cache.finish(); pg.enabled = False; MV.unregister()
    chk.done("t31_checks_" + kind); sys.exit(0)

B = BONES[kind]
sc, arm, pg, RT, a = boot(kind, [(ARM[kind], B["free"], 'HEAD')])
sp = RT.specs[0]; ob = bpy.data.objects[sp.owner]
pg.edit_ghost = 'ACTIVE'; pg.ghost_on = True; pg.ghost_follow_edit = True
settle(); build_items()
pd = RT.drawer.paths.items[sp.key]["pd"]
dots = [int(i) for i in np.nonzero(pd.have)[0]]
def hit_i(i): return E.Hit(sp, E.KEY if pd.iskey[i] else E.FRAME, i, int(pd.frames[i]))
# ---- constants
chk("dwell %.2f s, fade in %.2f s, fade out %.2f s" % (TH.HOVER_DWELL, TH.GHOST_FADE_IN, TH.GHOST_FADE_OUT), TH.HOVER_DWELL == 0.04 and TH.GHOST_FADE_IN == 0.05 and TH.GHOST_FADE_OUT == 0.08)
# ---- prefetch window
mc = next(iter(RT.cache.meshes.values()))
RT.cache.want_mesh = set(); RT.set_hover(None); RT.refresh_targets(bpy.context)
base_want = set(RT.cache.want_mesh)
i0 = dots[len(dots) // 2]; f0 = int(pd.frames[i0])
RT.set_hover(hit_i(i0)); RT.refresh_targets(bpy.context)
want = RT.cache.want_mesh
lo, hi = max(RT.cache.window[0], f0 - 8), min(RT.cache.window[1], f0 + 8)
chk("hovering frame %d: the cache is asked for frames %d..%d (8 each side)" % (f0, lo, hi), set(range(lo, hi + 1)) <= want, sorted(want))
chk("... and the fill order starts at the hovered frame (playhead = %s)" % RT.prefetch_center, RT.prefetch_center == f0, RT.prefetch_center)
RT.set_hover(None); RT.refresh_targets(bpy.context)
chk("mouse left: the window is dropped again (wanted %d frames, before the hover %d)" % (len(RT.cache.want_mesh), len(base_want)), len(RT.cache.want_mesh) <= len(base_want) + len(RT.edit_ghost_frames) and RT.prefetch_center is None, (len(RT.cache.want_mesh), len(base_want)))
# ---- cold settle -> ghost time and the sweep at 20 dots/s, real clock
RT.fades.clock = time.perf_counter; RT.eg = type(RT.eg)(RT.fades); RT.fades.clear()
for m in RT.cache.meshes.values(): m.pos.clear(); m.valid.clear(); m.ver.clear()
def ghost_ready(f):
    return any(x[1] == f and x[2] > 0.01 for x in RT.eg.items()) and mc.valid.get(f, False)
def settle_time(i, limit=3.0):
    f = int(pd.frames[i]); RT.set_hover(hit_i(i)); t0 = time.perf_counter()
    while time.perf_counter() - t0 < limit:
        RT.tick(bpy.context)
        if ghost_ready(f): return (time.perf_counter() - t0) * 1e3
        time.sleep(0.002)
    return None
cold = settle_time(dots[len(dots) // 3])
chk("settle -> ghost drawable, cold (no mesh frame filled yet): %s ms" % ("%.0f" % cold if cold else None), cold is not None and cold < 1500, cold)
RT.set_hover(None)
t_pref = []
base = len(dots) // 3
for n in range(1, 6):
    RT.set_hover(None); time.sleep(0.01)
    t = settle_time(dots[min(len(dots) - 1, base + n)]); t_pref.append(t)
chk("settle -> ghost drawable on the next dots along the path (prefetched): %s ms" % ", ".join("%.0f" % t if t else "none" for t in t_pref), all(t is not None for t in t_pref) and max(t_pref) < 400, t_pref)
res["cold_ms"] = cold; res["prefetched_ms"] = t_pref
# sweep at 20 dots/s
for _ in range(40):
    RT.tick(bpy.context); time.sleep(0.01)
created = [0]; real_poll = RT.eg.poll
def counting_poll(*a_, **k_):
    r = real_poll(*a_, **k_); created[0] += 1 if r else 0; return r
RT.eg.poll = counting_poll
peak_total = peak_full = 0; shown = set(); t_start = time.perf_counter(); N = 40
for n in range(N):
    RT.set_hover(hit_i(dots[(base + n) % len(dots)]))
    t_dot = time.perf_counter()
    while time.perf_counter() - t_dot < 0.05:
        RT.tick(bpy.context)
        its = RT.eg.items(); peak_total = max(peak_total, len([x for x in its if x[2] > 0.01]))
        peak_full = max(peak_full, len([x for x in its if x[2] > 0.99]))
        for x in its:
            if x[2] > 0.1 and mc.valid.get(x[1], False): shown.add(x[1])
        time.sleep(0.004)
dt = time.perf_counter() - t_start
RT.eg.poll = real_poll
chk("sweep of %d dots at 20 dots/s: %d ghosts created (%.1f/s), %d distinct frames shown clearly (%.1f/s), never more than 1 full + 1 fading (peak %d alive, %d full)" % (N, created[0], created[0] / dt, len(shown), len(shown) / dt, peak_total, peak_full), peak_total <= 2 and peak_full <= 1 and created[0] >= N * 0.6, (created[0], peak_total, peak_full))
res["sweep"] = dict(created_per_s=created[0] / dt, shown_per_s=len(shown) / dt, peak_total=peak_total, peak_full=peak_full)
RT.set_hover(None)
# ---- hold the previous ghost when the new mesh frame is not ready
RT.fades.clock = lambda: 900.0; RT.eg = type(RT.eg)(RT.fades)
frA, frB = int(pd.frames[dots[5]]), int(pd.frames[dots[6]])
calls = []
real_part = D.GhostLayer._edit_part_bone
def spy(self, rt, sp_, f, rgba, cfg):
    r = real_part(self, rt, sp_, f, rgba, cfg); calls.append((f, r)); return r
D.GhostLayer._edit_part_bone = spy
gl = RT.drawer.ghosts
RT.eg.items = lambda drag_point=None: [(sp.key, frA, 1.0)]
off = gfx.Offscreen(64, 64); v = gfx.look_at((4, -4, 2), (0, 0, 1)); p = gfx.persp(0.9, 1.0)
RT.cache.want_mesh |= {frA, frB}; settle()
with off.frame(v, p): gl.draw_edit_ghost(RT, sc, RT.cfg)
RT.eg.items = lambda drag_point=None: [(sp.key, frB, 1.0)]
saved = (mc.pos.pop(frB, None), mc.valid.pop(frB, None)); calls.clear()
with off.frame(v, p): gl.draw_edit_ghost(RT, sc, RT.cfg)
chk("mesh of the new frame %d not ready: the previous ghost (frame %d) is drawn instead, in both passes (reset pass and colour pass; calls %s)" % (frB, frA, calls),
    len(calls) == 2 and all(c == (frA, True) for c in calls), calls)
# REVIEW6 rule: the hold ends after at most HOLD_MAX_S (0.5 s) and when the hover leaves the path
chk("the hold is limited to at most 0.5 s (HOLD_MAX_S = %s)" % D.GhostLayer.HOLD_MAX_S, 0 < D.GhostLayer.HOLD_MAX_S <= 0.5)
time.sleep(0.3)
calls.clear()
with off.frame(v, p): gl.draw_edit_ghost(RT, sc, RT.cfg)
chk("0.3 s later the frame is still not ready: the previous ghost (frame %d) is still held (calls %s)" % (frA, calls), len(calls) == 2 and all(c == (frA, True) for c in calls), calls)
time.sleep(D.GhostLayer.HOLD_MAX_S)
calls.clear()
with off.frame(v, p): gl.draw_edit_ghost(RT, sc, RT.cfg)
chk("after the hold time the ghost of frame %d is no longer drawn in place of frame %d: the frame asked for is tried (calls %s)" % (frA, frB, calls), len(calls) == 2 and all(c == (frB, False) for c in calls), calls)
# leaving the path: the held ghost is dropped, a later visit of the same dot does not bring the old frame back
RT.eg.items = lambda drag_point=None: [(sp.key, frA, 1.0)]
with off.frame(v, p): gl.draw_edit_ghost(RT, sc, RT.cfg)                    # frame A is ready again: it is the one held
RT.eg.items = lambda drag_point=None: [(sp.key, frB, 1.0)]
calls.clear()
with off.frame(v, p): gl.draw_edit_ghost(RT, sc, RT.cfg)
held_ok = len(calls) == 2 and all(c == (frA, True) for c in calls)
RT.eg.items = lambda drag_point=None: []
with off.frame(v, p): gl.draw_edit_ghost(RT, sc, RT.cfg)                    # the hover left the path
RT.eg.items = lambda drag_point=None: [(sp.key, frB, 1.0)]
calls.clear()
with off.frame(v, p): gl.draw_edit_ghost(RT, sc, RT.cfg)
chk("on leave the hold ends: (A held at first: %s) after leaving and coming back the frame asked for is tried, frame %d is not drawn for it (calls %s)" % (held_ok, frA, calls),
    held_ok and len(calls) == 2 and all(c == (frB, False) for c in calls), calls)
D.GhostLayer._edit_part_bone = real_part
# ---- C1: the ghost is on top of the onion skins (offscreen picture, measured against the old behaviour)
RT.fades.clock = time.perf_counter; RT.eg = type(RT.eg)(RT.fades); RT.fades.clear()
pg.ghost_on = True; pg.ghost_style = getattr(pg, "ghost_style", 'MESH'); pg.ghost_before = pg.ghost_after = 3; pg.ghost_mode = 'EVERY'; pg.ghost_step = 1
sc.frame_set(1)
fE = spec_keys(sp)[3]; iE = int(np.nonzero(pd.frames == fE)[0][0])
E.set_selection(RT, {sp.key: {fE}})
RT.set_hover(hit_i(iE)); time.sleep(TH.HOVER_DWELL + 0.05)
for _ in range(60): RT.tick(bpy.context); time.sleep(0.01)
settle(); build_items()
W2, H2 = 960, 540
off2 = gfx.Offscreen(W2, H2)
if kind == "biped": eye2, tgt2 = (4.2, -0.7, 1.3), (0.0, -0.7, 0.95)
else:
    base_p = np.array(arm.matrix_world.translation); eye2, tgt2 = tuple(base_p + (3.4, 0.0, 1.2)), tuple(base_p + (0, 0, 0.95))
view2 = gfx.look_at(eye2, tgt2); proj2 = gfx.persp(0.7, W2 / H2)
def render():
    D.ERR["text"] = None; RT.drawer.paths.items.clear()
    with off2.frame(view2, proj2):
        RT.drawer.view_cb(_force=True); return off2.read()
def yellow(img):
    im = np.asarray(img, np.float32)
    if im.max() > 1.5: im = im / 255.0
    r, g, b = im[..., 0], im[..., 1], im[..., 2]
    return (r > 1.25 * b) & (g > 1.1 * b) & (r > 0.35)
img_on = render()
pg.ghost_on = False
img_only = render()
pg.ghost_on = True
m_only = yellow(img_only)
fr_on = float(yellow(img_on)[m_only].mean()) if m_only.any() else 0.0
chk("ghost alone covers %d px; with onion skins in front the share of that silhouette in the ghost's own colour is %.2f (>= 0.85)" % (int(m_only.sum()), fr_on), m_only.sum() > 200 and fr_on >= 0.85, (int(m_only.sum()), fr_on))
# REVIEW6: v4 cleared the whole depth buffer for this; now only the depth under the ghost's own silhouette is reset. Measured the way the review's d1_depth.py does:
# colour and depth after the callback with and without the edit ghost; outside the ghost's silhouette the depth must be exactly the same as without the ghost
real_items = RT.eg.items
def occluder(depth_ndc):
    sh = D.gpu.shader.from_builtin('UNIFORM_COLOR')
    from gpu_extras.batch import batch_for_shader
    from mathutils import Matrix
    b_ = batch_for_shader(sh, 'TRIS', {"pos": [(-1, -1, depth_ndc), (1, -1, depth_ndc), (1, 1, depth_ndc), (-1, -1, depth_ndc), (1, 1, depth_ndc), (-1, 1, depth_ndc)]})
    D.gpu.matrix.push(); D.gpu.matrix.push_projection()
    D.gpu.matrix.load_identity(); D.gpu.matrix.load_projection_matrix(Matrix.Identity(4))
    D.gpu.state.depth_test_set('ALWAYS'); D.gpu.state.depth_mask_set(True)
    sh.bind(); sh.uniform_float("color", (0.3, 0.3, 0.32, 1.0)); b_.draw(sh)
    D.gpu.state.depth_test_set('NONE')
    D.gpu.matrix.pop(); D.gpu.matrix.pop_projection()
def render_cd(edit_ghost, occ):
    RT.eg.items = real_items if edit_ghost else (lambda *a_, **k_: [])
    D.ERR["text"] = None; RT.drawer.paths.items.clear()
    try:
        with off2.frame(view2, proj2):
            if occ: occluder(-0.4)                                  # NDC z -0.4 = depth 0.3, nearer than the character
            RT.drawer.view_cb(_force=True)
            fb = D.gpu.state.active_framebuffer_get()
            col = np.array(fb.read_color(0, 0, W2, H2, 4, 0, 'UBYTE'), np.uint8).reshape(H2, W2, 4)
            dep = np.array(fb.read_depth(0, 0, W2, H2), np.float32).reshape(H2, W2)
    finally:
        RT.eg.items = real_items
    return col, dep
def grow(m, n=4):    # the silhouette plus a 4 px rim: at the rim the ghost's coverage can round to the same colour while its depth was written (measured: all depth changes lie within 4 px of the colour change)
    g = m.copy()
    for dy in range(-n, n + 1):
        for dx in range(-n, n + 1): g |= np.roll(np.roll(m, dy, 0), dx, 1)
    return g
dres = {}
for label, occ in (("scene with onion skins", False), ("nearer occluder", True)):
    c_g, d_g = render_cd(True, occ); c_n, d_n = render_cd(False, occ)
    sil = grow(np.any(c_g != c_n, axis=2))
    outside = ~sil
    same = float(np.mean(d_g[outside] == d_n[outside])); inside_changed = int(np.sum(d_g[sil] != d_n[sil]))
    dres[label] = dict(silhouette_px=int(sil.sum()), outside_equal=same, inside_depth_changed=inside_changed)
    chk("depth outside the edit ghost's silhouette is unchanged (%s): %d px silhouette, %.4f of the %d px outside identical to the render without the ghost, %d px under the ghost changed" % (label, int(sil.sum()), same, int(outside.sum()), inside_changed),
        sil.sum() > 200 and same >= 0.9999, dres[label])   # not == 1.0: a few px where a path marker (drawn after the ghost) hides the ghost's colour at the rim have the ghost's depth; a full depth clear would give about 0.0
    if occ:
        kept = float(np.mean(np.abs(d_g[outside] - 0.3) < 1e-3))
        chk("... and with the occluder at depth 0.3 the depth outside the silhouette is still 0.3 (%.4f; a full depth clear would make it 1.0)" % kept, kept >= 0.999, kept)
res["ghost_on_top"] = dict(on_top=fr_on, depth=dres)
gfx.save_png(os.path.join(V1, "pictures", "offscreen_ghost_on_top_%s.png" % kind), img_on)
json.dump(res, open(os.path.join(V1, "tests", "out", "t31_%s.json" % kind), "w"), default=str, indent=1)
RT.cache.finish(); pg.enabled = False; MV.unregister()
chk.done("t31_checks_" + kind)
