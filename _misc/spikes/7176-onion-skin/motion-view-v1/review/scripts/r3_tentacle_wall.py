"""R3 A3: the shipped tentacle scene: how much of the ghosts the Wall hides with the add-on's depth bias, front ortho view (launcher view)
and a perspective view. Works on a copy of the scene. bforartists -b --factory-startup <copy> --python r3_tentacle_wall.py"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcommon import *
sys.path.insert(0, os.path.join(V1, "tests"))
import gfx
import gpu
from gpu_extras.batch import batch_for_shader

rep = Rep("r3_tentacle_wall")
sc = bpy.context.scene
arm = bpy.data.objects["PLAIN ARMATURE T12"]; wall = bpy.data.objects["Wall"]; tm = bpy.data.objects["PLAIN MESH T12"]
sc.frame_set(20)
RT = R.RT
cf = cfg(ghost_mode='KEYS', ghost_before=3, ghost_after=3, ghost_style='SOLID', paths_on=False)
RT.setup(cf, sc); RT.active = True
cache = C.PoseCache(sc); RT.cache = cache
a = cache.track_arm(arm); cache.track_meshes(arm); cache.need_bones[arm.name] = set(); cache.set_window(sc.frame_start, sc.frame_end)
cache.want_mesh = set(f for f, _, _, _ in D.ghost_frames(cf, cache, sc, arm.name, ())) | {20}
fill_all(cache)
mc = cache.meshes[tm.name]
dg = bpy.context.evaluated_depsgraph_get()
we = wall.evaluated_get(dg); Ww = np.array(we.matrix_world)
wv = np.array([Ww @ np.array([*v.co, 1.0]) for v in we.data.vertices])[:, :3]
wt = [tuple(p.vertices) for p in we.data.polygons]
tris = []
for p in wt:
    for i in range(1, len(p) - 1):
        tris += [wv[p[0]], wv[p[i]], wv[p[i + 1]]]
allpos = np.concatenate([mc.pos[f] for f in mc.pos])
rep("tentacle ghosts: distance of ghost vertices to the wall plane (min, median) m; wall bbox", dict(
    wall_min=wv.min(0).round(3).tolist(), wall_max=wv.max(0).round(3).tolist(), ghost_min=allpos.min(0).round(3).tolist(), ghost_max=allpos.max(0).round(3).tolist()))
W, H = 1280, 720
off = gfx.Offscreen(W, H)
ctr = allpos.mean(0)


def ortho(hw, hh, n, f):
    return Matrix(((1 / hw, 0, 0, 0), (0, 1 / hh, 0, 0), (0, 0, -2 / (f - n), -(f + n) / (f - n)), (0, 0, 0, 1)))


ext = float(np.abs(allpos - ctr).max()) * 1.4
views = {"front ortho (clip +-500)": (gfx.look_at(tuple(ctr + (0, -15, 0)), tuple(ctr)), ortho(ext * W / H, ext, -500, 500)),
         "persp 6 m, clip 0.01": (gfx.look_at(tuple(ctr + (2.5, -5.5, 1.0)), tuple(ctr)), gfx.persp(0.7, W / H, 0.01, 1000))}


def draw_wall():
    sh = D.shader('flat'); b = batch_for_shader(sh, 'TRIS', {"pos": tris})
    gpu.state.depth_test_set('LESS_EQUAL'); gpu.state.depth_mask_set(True); sh.bind(); sh.uniform_float("color", (0.35, 0.35, 0.35, 1.0)); b.draw(sh)


def real():
    ent = RT.drawer.ghosts._build(mc, None, 20, 'SOLID', None, a)
    sh = D.shader('ghost'); gpu.state.depth_test_set('LESS_EQUAL'); gpu.state.depth_mask_set(True)
    sh.bind(); sh.uniform_float("mvp", D.mvp_matrix()); sh.uniform_float("tint", (0.62, 0.64, 0.68, 1.0)); sh.uniform_float("bias", 0.0); ent["batch"].draw(sh)


res = {}
for name, (v, p) in views.items():
    imgs = {}
    for wl in (False, True):
        for gh in (False, True):
            with off.frame(v, p):
                if wl: draw_wall()
                real()
                if gh: RT.drawer.ghosts.draw(RT, sc, cf, W, H)
                imgs[(wl, gh)] = off.read()
    d = lambda x, y: int((np.abs(x[..., :3].astype(int) - y[..., :3].astype(int)).sum(2) > 6).sum())
    nw = d(imgs[(False, True)], imgs[(False, False)]); ww = d(imgs[(True, True)], imgs[(True, False)])
    res[name] = dict(ghost_px_no_wall=nw, ghost_px_with_wall=ww, share=round(ww / max(1, nw), 3))
    if name.startswith("front"):
        gfx.save_png(os.path.join(PIC, "r3_tentacle_wall_front.png"), imgs[(True, True)])
rep("tentacle scene: ghost pixels kept when the Wall is drawn (add-on bias 0.0006)", res)
rep.save()
