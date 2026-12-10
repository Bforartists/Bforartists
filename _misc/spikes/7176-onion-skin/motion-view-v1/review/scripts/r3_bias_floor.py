"""R3 A2: the clip-space depth bias against a floor, and a per-view bias of about 1 cm as the proposed fix.
bforartists -b --factory-startup --python r3_bias_floor.py"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcommon import *
sys.path.insert(0, os.path.join(V1, "tests"))
import gfx
import gpu
from gpu_extras.batch import batch_for_shader
import scene_dep

rep = Rep("r3_bias_floor")
clear_scene()
sc = bpy.context.scene
sc.frame_start, sc.frame_end = 1, 40
arm = scene_dep.make_armature("Arm1", [("b", (0, 0, 0), (0, 0, 1), None, False)])
pb = arm.pose.bones["b"]
for f, x in {1: 0.0, 4: 1.0, 7: 2.0, 11: 3.0, 21: 5.0, 25: 6.0, 29: 7.0}.items():
    pb.location = (x, 0, 0); pb.keyframe_insert("location", frame=f)
for fc in C.iter_fcurves(arm):
    for k in fc.keyframe_points:
        k.interpolation = 'LINEAR'
    fc.update()
skin = skinned_grid("Box", arm, [("b", 0.0, 1.0)], res=6, size=0.25)
CUR = 15
sc.frame_set(CUR)
RT = R.RT
cf = cfg(ghost_mode='KEYS', ghost_before=3, ghost_after=3, ghost_style='SOLID', paths_on=False)
RT.setup(cf, sc); RT.active = True
cache = C.PoseCache(sc); RT.cache = cache
a = cache.track_arm(arm); cache.track_meshes(arm); cache.need_bones[arm.name] = {0}; cache.set_window(1, 40)
cache.want_mesh = set(f for f, _, _, _ in D.ghost_frames(cf, cache, sc, arm.name, ())) | {CUR}
fill_all(cache)
mc = cache.meshes["Box"]
W, H = 1280, 720
off = gfx.Offscreen(W, H)
view = gfx.look_at((3.5, -8, 3.0), (3.5, 0, 0.5)); proj = gfx.persp(0.7, W / H, 0.01, 1000)
orig_draw_one = D.GhostLayer._draw_one
BIAS = {"v": None}


def draw_one_view_bias(self, ent, cfg_, col):
    """the add-on's _draw_one with the bias computed from the projection: about 1 cm at the distance of the drawn point"""
    b = ent["batch"]
    sh = D.shader('ghost')
    pm = gpu.matrix.get_projection_matrix(); mv = gpu.matrix.get_model_view_matrix()
    c = mv @ Vector((3.5, 0, 0.5, 1.0)); d = max(1e-3, abs(c[2]))
    persp = abs(pm[3][3]) < 0.5
    bias = 0.01 * (abs(pm[2][3]) / (d * d) if persp else abs(pm[2][2]))
    BIAS["v"] = bias
    sh.bind(); sh.uniform_float("mvp", D.mvp_matrix()); sh.uniform_float("tint", col); sh.uniform_float("bias", bias)
    gpu.state.color_mask_set(False, False, False, False); gpu.state.depth_mask_set(True); b.draw(sh)
    gpu.state.color_mask_set(True, True, True, True); gpu.state.depth_mask_set(False); b.draw(sh)
    gpu.state.depth_mask_set(True)


def floor():
    sh = D.shader('flat')
    b = batch_for_shader(sh, 'TRIS', {"pos": [(-5, -5, 0), (12, -5, 0), (12, 5, 0), (-5, -5, 0), (12, 5, 0), (-5, 5, 0)]})
    gpu.state.depth_test_set('LESS_EQUAL'); gpu.state.depth_mask_set(True)
    sh.bind(); sh.uniform_float("color", (0.35, 0.35, 0.35, 1.0)); b.draw(sh)


def real(frame):
    ent = RT.drawer.ghosts._build(mc, None, frame, 'SOLID', None, a)
    sh = D.shader('ghost'); gpu.state.depth_test_set('LESS_EQUAL'); gpu.state.depth_mask_set(True)
    sh.bind(); sh.uniform_float("mvp", D.mvp_matrix()); sh.uniform_float("tint", (0.62, 0.64, 0.68, 1.0)); sh.uniform_float("bias", 0.0)
    ent["batch"].draw(sh)


def render(with_floor, real_frame=CUR, ghosts=True):
    with off.frame(view, proj, bg=(0.23, 0.23, 0.25, 1.0)):
        if with_floor:
            floor()
        if real_frame:
            real(real_frame)
        if ghosts:
            RT.drawer.ghosts.draw(RT, sc, cf, W, H)
        return off.read()


def ghost_px(img, base):
    return int((np.abs(img[..., :3].astype(int) - base[..., :3].astype(int)).sum(2) > 6).sum())


out = {}
for tag, fn in (("addon bias 0.0006", orig_draw_one), ("per-view bias ~1 cm", draw_one_view_bias)):
    D.GhostLayer._draw_one = fn
    RT.drawer.ghosts.clear()
    base_nf = render(False, ghosts=False); g_nf = render(False)
    base_f = render(True, ghosts=False); g_f = render(True)
    vis_nf = ghost_px(g_nf, base_nf); vis_f = ghost_px(g_f, base_f)
    # coincident: the real mesh at ghost frame 21 and the ghost of frame 21: the ghost must not tint the real mesh
    base_c = render(False, real_frame=21, ghosts=False); g_c = render(False, real_frame=21)
    pp = (np.array(proj) @ np.array(view)) @ np.array([5.0, -0.25, 0.5, 1.0]); x = int((pp[0] / pp[3] * .5 + .5) * W); y = int(H - (pp[1] / pp[3] * .5 + .5) * H)
    tint = float(np.abs(g_c[y - 3:y + 4, x - 3:x + 4, :3].astype(int) - base_c[y - 3:y + 4, x - 3:x + 4, :3].astype(int)).max())
    out[tag] = dict(ghost_pixels_no_floor=vis_nf, ghost_pixels_with_floor=vis_f, share_kept_with_floor=round(vis_f / max(1, vis_nf), 3),
                    coincident_ghost_tints_real_mesh_max_dn=tint, bias=BIAS["v"] if fn is draw_one_view_bias else 0.0006)
    gfx.save_png(os.path.join(PIC, "r3_floor_%s.png" % ("addon" if fn is orig_draw_one else "viewbias")), g_f)
D.GhostLayer._draw_one = orig_draw_one
rep("ghosts over a floor, camera 8 m away looking down, clip 0.01-1000 (default viewport clip)", out)
rep.save()
