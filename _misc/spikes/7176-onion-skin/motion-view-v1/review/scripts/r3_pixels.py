"""R3 A+B: ghost pixels against expectation (place, colour, alpha fall-off, depth test, depth bias), GPU state after the callback,
shared view_dir between regions, ortho tick length. bforartists -b --factory-startup --python r3_pixels.py"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcommon import *
sys.path.insert(0, os.path.join(V1, "tests"))
import gfx
import gpu
from gpu_extras.batch import batch_for_shader
import scene_dep

rep = Rep("r3_pixels")
clear_scene()
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, 40
arm = scene_dep.make_armature("Arm1", [("b", (0, 0, 0), (0, 0, 1), None, False)])
pb = arm.pose.bones["b"]
KEYS = {1: 0.0, 4: 1.0, 7: 2.0, 11: 3.0, 21: 5.0, 25: 6.0, 29: 7.0}
for f, x in KEYS.items():
    pb.location = (x, 0, 0)
    pb.keyframe_insert("location", frame=f)
for fc in C.iter_fcurves(arm):
    for k in fc.keyframe_points:
        k.interpolation = 'LINEAR'
    fc.update()
skin = skinned_grid("Box", arm, [("b", 0.0, 1.0)], res=6, size=0.25)
CUR = 15
sc.frame_set(CUR)
bpy.context.view_layer.objects.active = arm

RT = R.RT
cf = cfg(ghost_mode='KEYS', ghost_before=3, ghost_after=3, ghost_style='SOLID', paths_on=False)
RT.setup(cf, sc)
RT.active = True
cache = C.PoseCache(sc)
RT.cache = cache
a = cache.track_arm(arm)
cache.track_meshes(arm)
cache.need_bones[arm.name] = {0}
cache.set_window(1, 40)
fr = D.ghost_frames(cf, cache, sc, arm.name, ())
cache.want_mesh = set(f for f, _, _, _ in fr) | {CUR}
fill_all(cache)
mc = cache.meshes["Box"]
rep("ghost frames (frame, side, rank, n)", fr)

W, H = 1280, 720
off = gfx.Offscreen(W, H)
BG = np.array([0.23, 0.23, 0.25])


def ortho(hw, hh, n, f):
    return Matrix(((1 / hw, 0, 0, 0), (0, 1 / hh, 0, 0), (0, 0, -2 / (f - n), -(f + n) / (f - n)), (0, 0, 0, 1)))


view = gfx.look_at((3.5, -10, 0.5), (3.5, 0, 0.5))
proj = ortho(4.6, 4.6 * H / W, 0.01, 100)
PM = np.array(proj) @ np.array(view)


def to_px(p):
    q = np.concatenate([p, np.ones((len(p), 1))], 1) @ PM.T
    return np.stack([(q[:, 0] / q[:, 3] * 0.5 + 0.5) * W, (q[:, 1] / q[:, 3] * 0.5 + 0.5) * H], 1)


def draw_real(frame, tint=(0.62, 0.64, 0.68, 1.0)):
    ent = RT.drawer.ghosts._build(mc, None, frame, 'SOLID', None, a)
    sh = D.shader('ghost')
    gpu.state.depth_test_set('LESS_EQUAL'); gpu.state.depth_mask_set(True)
    sh.bind(); sh.uniform_float("mvp", D.mvp_matrix()); sh.uniform_float("tint", tint); sh.uniform_float("bias", 0.0)
    ent["batch"].draw(sh)


def quad(x0, x1, z0, z1, y, col=(0.5, 0.5, 0.5, 1.0)):
    sh = D.shader('flat')
    b = batch_for_shader(sh, 'TRIS', {"pos": [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z0), (x1, y, z1), (x0, y, z1)]})
    gpu.state.depth_test_set('LESS_EQUAL'); gpu.state.depth_mask_set(True)
    sh.bind(); sh.uniform_float("color", col); b.draw(sh)


def render(cfgx, pre=None, real=True, v=view, p=proj):
    RT.cfg = cfgx
    with off.frame(v, p, bg=(0.23, 0.23, 0.25, 1.0)):
        if pre:
            pre()
        if real:
            draw_real(CUR)
        RT.drawer.ghosts.draw(RT, sc, cfgx, W, H)
        img = off.read()
    return img


img = render(cf)
rep("ghost shader compiled (not the flat fallback)", D._SH.get('ghost') not in (None, "FLAT"), str(D._SH.get('ghost'))[:60] + " " + str(D.ERR.get("shader")))
gfx.save_png(os.path.join(PIC, "r3_ghosts_known_places.png"), img)
rgb = img[..., :3].astype(float) / 255.0
nonbg = np.abs(rgb - BG[None, None]).sum(2) > 0.02
res = []
for f, side, rank, n in fr:
    pp = to_px(mc.pos[f])
    x0, x1 = pp[:, 0].min(), pp[:, 0].max()
    y0, y1 = pp[:, 1].min(), pp[:, 1].max()
    # pixel region of this ghost: columns between its projected x range (ghosts do not overlap in x here)
    cols = slice(int(x0) + 2, int(x1) - 1)
    rows = slice(int(H - y1) + 2, int(H - y0) - 1)              # image rows count from the top
    m = nonbg[:, int(x0) - 3:int(x1) + 4]
    ys, xs = np.nonzero(m)
    px_box = (xs.min() + int(x0) - 3, xs.max() + int(x0) - 3, H - ys.max(), H - ys.min()) if len(xs) else None
    sub = rgb[rows, cols].reshape(-1, 3)
    # out - bg = u*c - v*bg  (u = alpha*shade, v = alpha), per pixel least squares
    col = np.array(cf.col_before if side < 0 else cf.col_after)
    Am = np.stack([col, -BG], 1)
    sol, *_ = np.linalg.lstsq(Am, (sub - BG[None]).T, rcond=None)
    alpha = float(np.median(sol[1])); shade = float(np.median(sol[0] / np.maximum(sol[1], 1e-6)))
    exp = D.ghost_color(cf, side, rank, n)[3]
    hue_ok = (np.median(sub[:, 2]) > np.median(sub[:, 0])) if side < 0 else (np.median(sub[:, 0]) > np.median(sub[:, 2]))
    res.append(dict(frame=f, side=side, expected_alpha=round(exp, 4), measured_alpha=round(alpha, 4), shade=round(shade, 3),
                    proj_box_px=[round(x0, 1), round(x1, 1), round(y0, 1), round(y1, 1)], pixel_box_px=px_box, hue_ok=bool(hue_ok)))
rep("ghosts: projected vertex box vs pixel box, colour side, alpha measured vs ghost_color()", res)
# depth test: an opaque wall in front of the frame-7 ghost (x=2), a wall behind the frame-25 ghost (x=6)
def walls():
    quad(1.6, 2.4, -0.2, 1.2, -1.0, (0.4, 0.4, 0.4, 1.0))       # in front (camera at y=-10)
    quad(5.6, 6.4, -0.2, 1.2, +1.0, (0.4, 0.4, 0.4, 1.0))       # behind
img2 = render(cf, pre=walls)
gfx.save_png(os.path.join(PIC, "r3_ghosts_depth_walls.png"), img2)
def region_col(img_, xw):
    pp = to_px(np.array([[xw, 0, 0.5]]))[0]
    x, y = int(pp[0]), int(H - pp[1])
    return (img_[y - 3:y + 4, x - 3:x + 4, :3].reshape(-1, 3).astype(float) / 255).mean(0)
c_front = region_col(img2, 2.0); c_back = region_col(img2, 6.0)
rep("depth: ghost behind an opaque wall is hidden (pixel == wall grey 0.4)", dict(rgb=c_front.round(3).tolist(), hidden=bool(np.abs(c_front - 0.4).max() < 0.02)))
rep("depth: ghost in front of a wall is visible (pixel != wall grey)", dict(rgb=c_back.round(3).tolist(), visible=bool(np.abs(c_back - 0.4).max() > 0.05)))

# depth bias 0.0006 in clip space: how far IN FRONT of an opaque surface a ghost may be and still be hidden by it
def bias_threshold(dist, near, far, persp=True):
    vw = gfx.look_at((6.0, -dist, 0.5), (6.0, 0, 0.5))
    pj = gfx.persp(0.7, W / H, near, far) if persp else ortho(4.6, 4.6 * H / W, near, far)
    out = []
    for delta in (0.005, 0.02, 0.05, 0.1, 0.2, 0.4, 0.8, 1.6, 3.2):
        # wall behind the frame-25 ghost (ghost x=6, mesh spans y -0.25..0.25): front face of ghost at y=-0.25; wall at -0.25+delta
        def pre(d=delta):
            quad(5.0, 7.0, -1.0, 2.0, -0.25 + d, (0.4, 0.4, 0.4, 1.0))
        im = render(cf, pre=pre, real=False, v=vw, p=pj)
        PMl = np.array(pj) @ np.array(vw)
        q = PMl @ np.array([6.0, 0, 0.5, 1.0]); x = int((q[0] / q[3] * 0.5 + 0.5) * W); y = int(H - (q[1] / q[3] * 0.5 + 0.5) * H)
        c = im[y - 2:y + 3, x - 2:x + 3, :3].reshape(-1, 3).astype(float).mean(0) / 255
        out.append((delta, bool(np.abs(c - 0.4).max() > 0.03)))
    vis = [d for d, v in out if v]
    return dict(dist=dist, near=near, far=far, persp=persp, ghost_visible_when_wall_is_this_far_behind_its_front=out, min_gap_visible_m=min(vis) if vis else None)
bt = [bias_threshold(5, 0.01, 1000), bias_threshold(10, 0.01, 1000), bias_threshold(5, 0.1, 1000), bias_threshold(20, 0.01, 1000),
      bias_threshold(5, -1000, 1000, persp=False)]
rep("depth bias: smallest gap (m) between a ghost surface and an opaque surface BEHIND it for the ghost to show (expected ~0)", bt)

# GPU state after the full callback with a non-default pre-state
RT.cfg = cfg(ghost_mode='KEYS', ghost_before=3, ghost_after=3, ghost_style='SOLID', paths_on=True, use_blender_settings=False, path_type='RANGE', frame_start=1, frame_end=40)
RT.specs = [P.PathSpec('BONE', arm.name, "b", 'HEAD'), P.PathSpec('BONE', arm.name, "b", 'TIP')]
cache.need_bones[arm.name] = {0}
with off.frame(view, proj):
    gpu.state.blend_set('ADDITIVE'); gpu.state.depth_test_set('LESS'); gpu.state.depth_mask_set(False)
    gpu.state.line_width_set(3.0); gpu.state.point_size_set(5.0); gpu.state.color_mask_set(True, True, True, False)
    gpu.state.viewport_set(10, 10, 600, 400)
    pre = (gpu.state.blend_get(), gpu.state.depth_test_get(), gpu.state.depth_mask_get(), gpu.state.line_width_get(), gpu.state.viewport_get())
    RT.drawer.view_cb(_force=True)
    post = (gpu.state.blend_get(), gpu.state.depth_test_get(), gpu.state.depth_mask_get(), gpu.state.line_width_get(), gpu.state.viewport_get())
    gpu.state.viewport_set(0, 0, W, H)
rep("GPU state before / after view_cb (blend, depth test, depth mask, line width, viewport)", dict(before=pre, after=post, err=D.ERR["text"]))

# B1: two regions with different views (quad view / two 3D views) alternate: does the path layer rebuild every redraw?
specs = RT.specs
cf2 = RT.cfg
vdA = np.array([0, 1, 0], np.float32); vdB = np.array([0, 0, -1], np.float32)
RT.drawer.paths.refresh(RT, sc, cf2, specs, vdA, 0.02)
b0 = D.STATS["path_built"]; t0 = time.perf_counter()
for i in range(20):
    RT.drawer.paths.refresh(RT, sc, cf2, specs, vdA if i % 2 else vdB, 0.02)
alt_ms = (time.perf_counter() - t0) * 1e3 / 20; alt_built = D.STATS["path_built"] - b0
b0 = D.STATS["path_built"]; t0 = time.perf_counter()
for i in range(20):
    RT.drawer.paths.refresh(RT, sc, cf2, specs, vdA, 0.02)
same_ms = (time.perf_counter() - t0) * 1e3 / 20; same_built = D.STATS["path_built"] - b0
rep("two views alternating: path rebuilds per 20 redraws / ms per refresh (one view: rebuilds / ms)", dict(alternating=(alt_built, round(alt_ms, 3)), one_view=(same_built, round(same_ms, 3)), paths=len(specs)))

# B2: tick length in ortho: _tick_len multiplies by the view-space depth, which is meaningless in ortho
for dist in (2.0, 10.0, 40.0):
    vw = gfx.look_at((3.5, -dist, 0.5), (3.5, 0, 0.5)); pj = ortho(4.6, 4.6 * H / W, -1000, 1000)
    with off.frame(vw, pj):
        tl = RT.drawer._tick_len(specs, (0, 0, W, H))
    px = tl / (2 * 4.6 * H / W / H)
    rep("ortho tick half-length in px (intended ~5) at view distance %.0f m" % dist, round(px, 2))
for dist in (2.0, 10.0, 40.0):
    vw = gfx.look_at((3.5, -dist, 0.5), (3.5, 0, 0.5)); pj = gfx.persp(0.7, W / H, 0.01, 1000)
    with off.frame(vw, pj):
        tl = RT.drawer._tick_len(specs, (0, 0, W, H))
    # world size of one px at the path centre in persp
    t = math.tan(0.35); wpp = 2 * t * dist / H
    rep("persp tick half-length in px (intended ~5) at %.0f m" % dist, round(tl / wpp, 2))
rep("ui scale: path point/key size and line width are raw px (no prefs.system.ui_scale); hit thresholds 16/10 px fixed", dict(point_size=cf.point_size, key_size=cf.key_size, ui_scale=bpy.context.preferences.system.ui_scale))
RT.active = False
cache.drop_all()
rep.save()
