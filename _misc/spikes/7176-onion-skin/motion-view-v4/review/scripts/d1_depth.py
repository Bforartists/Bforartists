"""D: the edit ghost "on top". A scene-like occluder (a full-view quad at depth 0.3, nearer than the character) is drawn into the offscreen first,
then the add-on's real draw callback with one edit ghost up. Saved per code tag: colour and depth. With both tags present the two pictures
are compared (colour equal? depth outside the ghost kept?). -- walk <code tag>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h import *
import gpu
from gpu_extras.batch import batch_for_shader
from mathutils import Matrix

kind, tag = args()[0], args()[1]
rows = Rows("d1_depth %s [%s]" % (kind, tag))
sc, arm, pg, sp = launch_like(kind)
fill_all()
win = make_win((0, 0, 1))
pd = RT.drawer.paths.items.get(sp.key) if RT.drawer.paths.items else None
a = RT.cache.arms[sp.owner]
mc = RT.cache.meshes[RT.cache.mesh_arms[sp.owner][0]]
f = next(fr for fr in sorted(a.mats) if mc.valid.get(fr, False) and abs(fr - sc.frame_current) > 4)
RT.eg.items = lambda drag_point=None, now=None: [(sp.key, f, 1.0)]
pg.ghost_on = False                                    # only the paths and the edit ghost (the mesh frame stays filled)
OUT = os.path.join(os.path.dirname(HERE), "out")


def occluder(depth_ndc):
    sh = gpu.shader.from_builtin('UNIFORM_COLOR')
    b = batch_for_shader(sh, 'TRIS', {"pos": [(-1, -1, depth_ndc), (1, -1, depth_ndc), (1, 1, depth_ndc), (-1, -1, depth_ndc), (1, 1, depth_ndc), (-1, 1, depth_ndc)]})
    gpu.matrix.push(); gpu.matrix.push_projection()
    gpu.matrix.load_identity(); gpu.matrix.load_projection_matrix(Matrix.Identity(4))
    gpu.state.depth_test_set('ALWAYS'); gpu.state.depth_mask_set(True)
    sh.bind(); sh.uniform_float("color", (0.3, 0.3, 0.32, 1.0))
    b.draw(sh)
    gpu.state.depth_test_set('NONE')
    gpu.matrix.pop(); gpu.matrix.pop_projection()


def render(with_occluder, with_ghost=True):
    if not with_ghost:
        saved = RT.eg.items
        RT.eg.items = lambda drag_point=None, now=None: []
    with win.off.frame(win.view, win.proj):
        if with_occluder:
            occluder(-0.4)                           # NDC z -0.4 -> depth 0.3
        RT.drawer.view_cb(_force=True)
        fb = gpu.state.active_framebuffer_get()
        col = np.array(fb.read_color(0, 0, W, H, 4, 0, 'UBYTE'), np.uint8).reshape(H, W, 4)
        dep = np.array(fb.read_depth(0, 0, W, H), np.float32).reshape(H, W)
    if not with_ghost:
        RT.eg.items = saved
    return col, dep


c_occ, d_occ = render(True)
c_free, d_free = render(False)
c_nog, d_nog = render(True, with_ghost=False)
ghost_px = np.any(c_occ != c_nog, axis=2)                 # pixels the edit ghost changed (over the occluder)
rows("edit ghost at frame %d over a nearer occluder: %d pixels changed by the ghost" % (f, int(ghost_px.sum())), ghost_px.sum() > 500)
outside = ~ghost_px
rows("depth outside the ghost after the callback: min %.4f max %.4f (occluder 0.3: kept = 0.3, cleared = 1.0)" % (float(d_occ[outside].min()), float(d_occ[outside].max())), True,
     dict(kept=float(np.mean(np.abs(d_occ[outside] - 0.3) < 1e-3))))
np.savez_compressed(os.path.join(OUT, "d1_depth_%s%s.npz" % (tag, os.environ.get("D1_SUFFIX", ""))), c_occ=c_occ, d_occ=d_occ, c_free=c_free, c_nog=c_nog, ghost_px=ghost_px)
gfx.save_png(os.path.join(OUT, "d1_depth_%s%s.png" % (tag, os.environ.get("D1_SUFFIX", ""))), c_occ[::-1].copy())
other = {"v4": "patched", "patched": "v4"}.get(tag)
p = os.path.join(OUT, "d1_depth_%s.npz" % other) if other else None
if p and os.path.exists(p):
    o = np.load(p)
    diff_occ = np.abs(o["c_occ"].astype(int) - c_occ.astype(int))
    diff_free = np.abs(o["c_free"].astype(int) - c_free.astype(int))
    rows("colour over the occluder, %s vs %s: %d pixels differ, max %d" % (tag, other, int((diff_occ.max(axis=2) > 0).sum()), int(diff_occ.max())), int(diff_occ.max()) <= 1)
    rows("colour with no occluder, %s vs %s: %d pixels differ, max %d" % (tag, other, int((diff_free.max(axis=2) > 0).sum()), int(diff_free.max())), int(diff_free.max()) <= 1)
rows.done("d1_depth_%s_%s" % (kind, tag))
pg.enabled = False
MV.unregister()
print("INFO gpu backend", gpu.platform.backend_type_get(), gpu.platform.renderer_get())
