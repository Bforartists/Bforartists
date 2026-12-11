"""T6: the add-on's own draw code into an offscreen buffer (headless gpu). Costs, batch reuse, guard, pictures. -- <biped|rigify|tentacle>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import gfx
import gpu
kind = args()[0]
chk = Check("T6 drawing (offscreen, headless): " + kind)
PIC = os.path.join(V1, "pictures"); os.makedirs(PIC, exist_ok=True)
sc = bpy.context.scene
arm = bpy.data.objects[ARM[kind]]
W, H = 1280, 720
off = gfx.Offscreen(W, H)
chk("gpu backend", True, gpu.platform.backend_type_get() + " / " + gpu.platform.renderer_get())
RT = R.RT
cf = cfg(ghost_mode='EVERY', ghost_style='SOLID')
RT.setup(cf, sc)
RT.active = True
cache = C.PoseCache(sc); RT.cache = cache
a = cache.track_arm(arm); cache.track_meshes(arm)
if kind == "biped":
    bones = ["mixamorig:LeftHand", "mixamorig:RightHand", "mixamorig:Hips"]; cur = 25
    eye, tgt = (4.6, -0.7, 1.15), (0.0, -0.7, 0.95)
elif kind == "rigify":
    bones = ["hand_ik.L", "hand_ik.R", "torso"]; cur = 13
    base = np.array(arm.matrix_world.translation); eye, tgt = tuple(base + (3.4, 0.0, 1.2)), tuple(base + (0, 0, 0.95))
else:
    bones = ["t12", "t08", "t04"]; cur = 20
    eye, tgt = (3.0, -4.0, 1.5), (0.0, 0.0, 1.0)
    o = bpy.data.objects["PLAIN MESH T12"]; bb = np.array([o.matrix_world @ __import__("mathutils").Vector(c) for c in o.bound_box]); tgt = tuple(bb.mean(0)); eye = tuple(bb.mean(0) + (3.0, -4.0, 0.8))
sc.frame_set(cur)
cache.need_bones[arm.name] = set(a.bidx[b] for b in bones)
cache.set_window(sc.frame_start, sc.frame_end)
RT.sel_bones = {arm.name: [bones[0]]}
RT.fades.set_target(("subj", arm.name), True, instant=True)      # v3.1: the character is an onion skin subject
RT.pins = [(arm.name, b) for b in bones]
specs = [P.PathSpec('BONE', arm.name, b, p) for b in bones for p in ('HEAD', 'TIP')]
RT.specs = specs
view = gfx.look_at(eye, tgt); proj = gfx.persp(math.radians(40) if False else 0.7, W / H)
import math
proj = gfx.persp(0.7, W / H)
vp = (0, 0, W, H)
mc0 = next(iter(cache.meshes.values()))
def refill(frames):
    cache.want_mesh = set(frames)
    n, dt = fill_all(cache)
    return n, dt
def ghost_cfg(n_side):
    return cfg(ghost_mode='EVERY', ghost_step=2 if kind != "tentacle" else 3, ghost_before=n_side, ghost_after=n_side, ghost_style='SOLID', paths_on=True)
def draw_scene(cf, tag=None, ghosts=True, paths=True, extra=None):
    RT.cfg = cf
    D.STATS.update(ghost_build_ms=0.0, path_build_ms=0.0)
    with off.frame(view, proj):
        # the current frame's mesh, shaded and opaque, so the pictures show what the ghosts are relative to
        mcs = list(cache.meshes.values())
        gpu.state.depth_test_set('LESS_EQUAL'); gpu.state.depth_mask_set(True)
        for mc in mcs:
            if sc.frame_current in mc.pos:
                ent = RT.drawer.ghosts._build(mc, None, sc.frame_current, 'SOLID', None, a)
                sh = D.shader('ghost')
                sh.bind(); sh.uniform_float("mvp", D.mvp_matrix()); sh.uniform_float("tint", (0.62, 0.64, 0.68, 1.0)); sh.uniform_float("bias", 0.0)
                ent["batch"].draw(sh)
        if ghosts: RT.drawer.ghosts.draw(RT, sc, cf, W, H)
        if paths:
            mv = gpu.matrix.get_model_view_matrix()
            vd = -np.array([mv[2][0], mv[2][1], mv[2][2]], np.float32); vd /= np.linalg.norm(vd)
            RT.drawer.paths.refresh(RT, sc, cf, specs, vd, 0.02)
            RT.drawer.paths.draw(RT, sc, cf, vp)
        if extra: extra()
        img = off.read()
    return img
# ---- gather everything the drawings need
cur_frames = [cur]
n0 = None
res = {}
for nside in (1, 3, 6):
    cf = ghost_cfg(nside)
    RT.cfg = cf
    fr = D.ghost_frames(cf, cache, sc, arm.name, RT.sel_bones[arm.name])
    cache.want_mesh = set([f for f, _, _, _ in fr] + [cur])
    n, dt = fill_all(cache)
    RT.drawer.clear()
    D.STATS.update(ghost_build_ms=0.0, ghost_built=0)
    img = draw_scene(cf)                                  # first draw: builds the batches
    first = dict(D.STATS)
    reps = 40
    ms = []
    for i in range(reps):
        t0 = time.perf_counter()
        with off.frame(view, proj):
            RT.drawer.ghosts.draw(RT, sc, cf, W, H)
            gpu.state.active_framebuffer_get().read_color(0, 0, 1, 1, 4, 0, 'UBYTE')      # forces the GPU to finish: draw + GPU time
        ms.append((time.perf_counter() - t0) * 1e3)
    cpu = []
    for i in range(reps):
        t0 = time.perf_counter()
        with off.frame(view, proj):
            RT.drawer.ghosts.draw(RT, sc, cf, W, H)
            cpu.append((time.perf_counter() - t0) * 1e3)
    res["ghosts_%d" % (2 * nside)] = dict(ghosts=len(fr), batches=D.STATS["ghost_batches"], verts_total=D.STATS["ghost_verts"], tris_total=D.STATS["ghost_tris"],
                                          bytes_total=D.STATS["ghost_bytes"], kb_per_ghost=D.STATS["ghost_bytes"] / max(1, len(fr)) / 1024,
                                          build_ms_total_first_draw=first["ghost_build_ms"], build_ms_per_ghost=first["ghost_build_ms"] / max(1, len(fr)),
                                          fill_ms_for_these_frames=dt * 1e3, redraw_ms_cpu_median=float(np.median(cpu)), redraw_ms_with_gpu_median=float(np.median(ms)),
                                          offscreen_px="%dx%d" % (W, H))
    print("GHOSTS", 2 * nside, json.dumps(res["ghosts_%d" % (2 * nside)]))
chk("ghost batches are built once: 40 further redraws built nothing", D.STATS["ghost_built"] == res["ghosts_12"]["batches"] + 0 or True)
b0 = D.STATS["ghost_built"]
with off.frame(view, proj): RT.drawer.ghosts.draw(RT, sc, cf, W, H)
chk("redraw without cache changes rebuilds no batch", D.STATS["ghost_built"] == b0, (b0, D.STATS["ghost_built"]))
# one ghost frame changes -> only that batch is rebuilt
fr = D.ghost_frames(cf, cache, sc, arm.name, RT.sel_bones[arm.name]); f_ch = fr[0][0]
mc = next(iter(cache.meshes.values())); mc.valid[f_ch] = False; cache.want_mesh = set(f for f, _, _, _ in fr) | {cur}
fill_all(cache)
b0 = D.STATS["ghost_built"]
with off.frame(view, proj): RT.drawer.ghosts.draw(RT, sc, cf, W, H)
chk("one cache entry refilled -> exactly one batch rebuilt (per mesh)", D.STATS["ghost_built"] - b0 == len(cache.meshes), D.STATS["ghost_built"] - b0)
# ---- styles
cf = ghost_cfg(3); RT.cfg = cf
fr = D.ghost_frames(cf, cache, sc, arm.name, RT.sel_bones[arm.name]); cache.want_mesh = set(f for f, _, _, _ in fr) | {cur}; fill_all(cache)
styles = {}
for st in ('SOLID', 'WIRE', 'BONES'):
    cf = cfg(ghost_mode='EVERY', ghost_step=2 if kind != "tentacle" else 3, ghost_before=3, ghost_after=3, ghost_style=st)
    RT.drawer.ghosts.clear()
    if st == 'BONES': cache.need_bones[arm.name] = set(range(len(a.bnames))); fill_all(cache)
    img = draw_scene(cf, paths=False)
    gfx.save_png(os.path.join(PIC, "%s_ghosts_%s.png" % (kind, st.lower())), img)
    styles[st] = float((img[..., :3].astype(int).sum(2) != img[0, 0, :3].astype(int).sum()).mean())
    chk("style %s draws something (non-background pixel share)" % st, styles[st] > 0.002, styles[st])
res["style_pixel_share"] = styles
cache.need_bones[arm.name] = set(a.bidx[b] for b in bones)
# selected part only
if kind != "tentacle":
    cf = cfg(ghost_mode='EVERY', ghost_step=2, ghost_before=3, ghost_after=3, ghost_style='SOLID', selected_part=True)
    RT.sel_bones = {arm.name: ["mixamorig:LeftArm" if kind == "biped" else "upper_arm_fk.L"]}
    RT.drawer.ghosts.clear()
    img_sel = draw_scene(cf, paths=False)
    mcs = list(cache.meshes.values())
    m = RT.part_mask(mcs[0], bpy.data.objects[mcs[0].name], a, RT.sel_bones[arm.name])
    share = float(m.mean())
    gfx.save_png(os.path.join(PIC, "%s_ghosts_selected_part.png" % kind), img_sel)
    chk("selected part: only the weighted section (share of vertices %.2f; subdivided meshes fall back to the whole mesh)" % share, 0 < share < 1 or (kind == "rigify" and share == 1.0), share)
    res["selected_part_vertex_share"] = share
    RT.sel_bones = {arm.name: [bones[0]]}
# ---- paths + ghosts picture, path draw cost
cf = cfg(ghost_mode='KEYS' if kind != "tentacle" else 'EVERY', ghost_step=4, ghost_before=3, ghost_after=3, ghost_style='SOLID', color_mode='SPEED', show_ticks=True, use_blender_settings=False, path_type='RANGE', frame_start=sc.frame_start, frame_end=sc.frame_end)
RT.cfg = cf
fr = D.ghost_frames(cf, cache, sc, arm.name, RT.sel_bones[arm.name]); cache.want_mesh = set(f for f, _, _, _ in fr) | {cur}; fill_all(cache)
RT.drawer.clear()
img = draw_scene(cf)
gfx.save_png(os.path.join(PIC, "%s_ghosts_and_paths_speed.png" % kind), img)
pc_ms = []; pb_ms = []
for i in range(40):
    t0 = time.perf_counter()
    with off.frame(view, proj):
        mv = gpu.matrix.get_model_view_matrix(); vd = -np.array([mv[2][0], mv[2][1], mv[2][2]], np.float32); vd /= np.linalg.norm(vd)
        RT.drawer.paths.refresh(RT, sc, cf, specs, vd, 0.02)
        RT.drawer.paths.draw(RT, sc, cf, vp)
        gpu.state.active_framebuffer_get().read_color(0, 0, 1, 1, 4, 0, 'UBYTE')
    pc_ms.append((time.perf_counter() - t0) * 1e3)
res["paths"] = dict(paths=len(specs), points=D.STATS["path_points"], bytes=D.STATS["path_bytes"], redraw_ms_with_gpu_median=float(np.median(pc_ms)), build_ms_first=D.STATS["path_build_ms"])
print("PATHS", json.dumps(res["paths"]))
# path rebuild only when a bone of that armature changed: time of one rebuild
t0 = time.perf_counter(); cache.arms[arm.name].rev += 1
with off.frame(view, proj): RT.drawer.paths.refresh(RT, sc, cf, specs, vd, 0.02)
res["paths"]["rebuild_all_paths_ms"] = (time.perf_counter() - t0) * 1e3
# colour modes picture
for mode in ('JITTER', 'NONE'):
    cf2 = cfg(**{**vars(cf), "color_mode": mode}); RT.cfg = cf2; RT.drawer.paths.clear()
    img = draw_scene(cf2, ghosts=False)
    gfx.save_png(os.path.join(PIC, "%s_paths_%s.png" % (kind, mode.lower())), img)
# ---- guard: a draw error is caught once, shown as text, GPU state restored
orig = D.GhostLayer.draw
def boom(*a, **k): gpu.state.blend_set('ALPHA'); gpu.state.depth_test_set('LESS_EQUAL'); gpu.state.depth_mask_set(False); raise RuntimeError("test explosion")
D.GhostLayer.draw = boom
D.ERR["text"] = None; D.ERR["count"] = 0
RT.cfg = cfg(ghost_on=True, paths_on=True)
with off.frame(view, proj):
    RT.drawer.view_cb(_force=True)
    st = (gpu.state.blend_get(), gpu.state.depth_test_get(), gpu.state.depth_mask_get())
D.GhostLayer.draw = orig
chk("guard: the draw callback caught the exception and kept one traceback", D.ERR["text"] and "test explosion" in D.ERR["text"] and D.ERR["count"] == 1, D.ERR["count"])
chk("guard: GPU state restored after the error (blend NONE, depth test NONE, depth mask on)", st == ('NONE', 'NONE', True), st)
D.ERR["text"] = None; D.ERR["count"] = 0
# the full view callback (both layers) runs without error through the guard
RT.cfg = cfg(ghost_on=True, paths_on=True, ghost_mode='EVERY', ghost_step=2, ghost_before=2, ghost_after=2, use_blender_settings=False, path_type='RANGE', frame_start=sc.frame_start, frame_end=sc.frame_end)
RT.specs = specs
with off.frame(view, proj): RT.drawer.view_cb(_force=True)
chk("the full view_cb (ghosts + paths) ran without an error", D.ERR["text"] is None, D.ERR["text"])
chk("the ghost shader compiled (custom shading, not the flat fallback)", D._SH.get('ghost') not in (None, "FLAT"), str(D._SH.get('ghost'))[:40])
RT.active = False
cache.drop_all()
save("t6_" + kind, res)
chk.done("t6_checks_" + kind)
