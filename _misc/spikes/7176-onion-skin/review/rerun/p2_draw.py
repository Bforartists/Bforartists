"""Part 2: ghost drawing in background mode on one backend.
Run: bforartists.exe -b --factory-startup --gpu-backend <opengl|vulkan> --python p2_draw.py -- <backend> <S|M|L> [save_images 0/1]"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu
gpu.init()
from common import *
from gcommon import *
backend, size = args()[:2]
save_img = (args()[2] != "0") if len(args()) > 2 else True
IMG = os.path.join(HERE, "img"); os.makedirs(IMG, exist_ok=True)
pc = time.perf_counter
out = dict(backend=backend, reported_backend=gpu.platform.backend_type_get(), renderer=gpu.platform.renderer_get(), size=size)
rig, ch = load_size(size)
sc = bpy.context.scene
sc.frame_set(CUR_FRAME)
fp0 = fingerprint()

# ---------------- fill (hidden scene, F2a) ----------------
frames = [CUR_FRAME + o for o in GHOST_OFFSETS]
t0 = pc()
s2 = bpy.data.scenes.new("_ghost_tmp"); s2.collection.objects.link(rig); s2.collection.objects.link(ch)
defs = [b.name for b in rig.data.bones if b.name.startswith("DEF-")]
ghost_pos = {}; ghost_bones = {}
for off, f in zip(GHOST_OFFSETS, frames):
    s2.frame_set(f); dg2 = s2.view_layers[0].depsgraph
    ghost_pos[off], _ = read_world_mesh(ch.evaluated_get(dg2))
    pbs = rig.evaluated_get(dg2).pose.bones
    Hh = np.array([tuple(pbs[n].head) for n in defs], np.float32); Tt = np.array([tuple(pbs[n].tail) for n in defs], np.float32)
    mw = np.array(rig.matrix_world); Hh = Hh @ mw[:3, :3].T + mw[:3, 3]; Tt = Tt @ mw[:3, :3].T + mw[:3, 3]
    ghost_bones[off] = np.concatenate([Hh, Tt]).astype(np.float32)   # first nd = heads, next nd = tails
bpy.data.scenes.remove(s2)
out["fill_5_ghosts_with_skeleton_ms"] = (pc() - t0) * 1e3
cur_pos, tris = read_world_mesh(ch.evaluated_get(bpy.context.evaluated_depsgraph_get()), True)
tris = tris.astype(np.int32)
nv = len(cur_pos); nd = len(defs)
out["verts"] = nv; out["tris"] = len(tris)

# ---------------- GPU objects ----------------
eye = (3.0, -3.6, 1.7)
view = look_at(eye, (0, 0, 0.95)); proj = persp(math.radians(30), W / H)
t0 = pc(); cur_col = vertex_shading(cur_pos, tris); out["cur_shading_cpu_ms"] = (pc() - t0) * 1e3
t0 = pc(); adj = edge_adjacency(tris); out["edge_adjacency_once_ms"] = (pc() - t0) * 1e3
t0 = pc()
cur_vbo = make_vbo(cur_pos, cur_col); cur_batch = tri_batch(cur_vbo, tris)
out["build_current_char_batch_ms"] = (pc() - t0) * 1e3
ghosts = {}
bt = []
for off in GHOST_OFFSETS:
    a = pc(); vbo = make_vbo(ghost_pos[off]); b = tri_batch(vbo, tris); bt.append((pc() - a) * 1e3)
    ghosts[off] = dict(vbo=vbo, batch=b)
out["build_ghost_batch_ms_each_median"] = med(bt)
sil_ms = []
for off in GHOST_OFFSETS:
    a = pc(); se = silhouette_edges(ghost_pos[off], tris, eye, adj); sil_ms.append((pc() - a) * 1e3)
    a = pc(); ghosts[off]["sil_batch"] = line_batch(ghosts[off]["vbo"], se); sil_ms[-1] += (pc() - a) * 1e3
    ghosts[off]["n_sil"] = len(se)
out["silhouette_cpu_plus_batch_ms_each_median"] = med(sil_ms); out["silhouette_edges_each"] = [ghosts[o]["n_sil"] for o in GHOST_OFFSETS]
for off in GHOST_OFFSETS:
    bp = ghost_bones[off]
    v = make_vbo(bp)
    segs = np.stack([np.arange(nd), np.arange(nd) + nd], 1).astype(np.int32)
    ghosts[off]["bone_batch"] = line_batch(v, segs); ghosts[off]["bone_vbo"] = v

sh_u = gpu.shader.from_builtin('UNIFORM_COLOR')
sh_s = gpu.shader.from_builtin('SMOOTH_COLOR')
sh_l = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
off_s = gpu.types.GPUOffScreen(W, H)
BG = (0.20, 0.21, 0.24, 1.0)
COL_BEFORE = (0.15, 0.45, 1.0); COL_AFTER = (1.0, 0.55, 0.1)
def ghost_color(off):
    base = COL_BEFORE if off < 0 else COL_AFTER
    a = 0.60 * (1.0 - 0.7 * abs(off) / 15.0)
    return base + (a,)
order = sorted(GHOST_OFFSETS, key=lambda o: -abs(o))   # farthest in time first, nearest on top

def draw_ghost_solid(g, col, prepass=True):
    sh_u.bind(); sh_u.uniform_float("color", col)
    if prepass:
        gpu.state.color_mask_set(False, False, False, False); gpu.state.depth_mask_set(True)
        g["batch"].draw(sh_u)
        gpu.state.color_mask_set(True, True, True, True); gpu.state.depth_mask_set(False)
    g["batch"].draw(sh_u)

def render(style, ghosts_on=True, fb_clear=True):
    gpu.matrix.push(); gpu.matrix.push_projection()
    gpu.matrix.load_matrix(view); gpu.matrix.load_projection_matrix(proj)
    fb = gpu.state.active_framebuffer_get()
    if fb_clear: fb.clear(color=BG, depth=1.0)
    gpu.state.blend_set('NONE'); gpu.state.depth_test_set('LESS_EQUAL'); gpu.state.depth_mask_set(True); gpu.state.face_culling_set('NONE')
    if style != "ghosts_only":
        cur_batch.draw(sh_s)
    if ghosts_on:
        gpu.state.blend_set('ALPHA')
        if style in ("depth", "depth_sil"):
            gpu.state.depth_test_set('LESS_EQUAL')
            for o in order:
                draw_ghost_solid(ghosts[o], ghost_color(o), prepass=True)
            gpu.state.depth_mask_set(True)
            if style == "depth_sil":
                gpu.state.blend_set('NONE'); gpu.state.depth_mask_set(False)
                sh_l.bind(); sh_l.uniform_float("viewportSize", (W, H)); sh_l.uniform_float("lineWidth", 2.0)
                for o in order:
                    c = ghost_color(o); sh_l.uniform_float("color", c[:3] + (1.0,)); ghosts[o]["sil_batch"].draw(sh_l)
        elif style == "naive":          # depth test, no prepass: shows self-overlap darkening
            gpu.state.depth_test_set('LESS_EQUAL'); gpu.state.depth_mask_set(False)
            for o in order: draw_ghost_solid(ghosts[o], ghost_color(o), prepass=False)
        elif style == "xray":           # ignore the character's depth; one layer per ghost via cleared depth + prepass
            gpu.state.depth_test_set('LESS_EQUAL')
            for o in order:
                fb.clear(depth=1.0)
                draw_ghost_solid(ghosts[o], ghost_color(o), prepass=True)
        elif style == "skeleton":       # armature-only ghosts, polyline
            gpu.state.blend_set('NONE'); gpu.state.depth_test_set('NONE')
            sh_l.bind(); sh_l.uniform_float("viewportSize", (W, H)); sh_l.uniform_float("lineWidth", 3.0)
            for o in order:
                c = ghost_color(o); sh_l.uniform_float("color", c[:3] + (1.0,)); ghosts[o]["bone_batch"].draw(sh_l)
    gpu.state.blend_set('NONE'); gpu.state.depth_test_set('NONE'); gpu.state.depth_mask_set(True)
    gpu.matrix.pop(); gpu.matrix.pop_projection()
    return fb

def one(style, ghosts_on=True, sync=True):
    with off_s.bind():
        fb = render(style, ghosts_on)
        if sync: fb.read_color(0, 0, 1, 1, 4, 0, 'UBYTE')

# --- first draw (upload + pipeline creation) timing
t = []
for i in range(3):
    a = pc(); one("depth"); t.append((pc() - a) * 1e3)
out["first_three_draws_ms_depth_style"] = t

# --- images
styles = ["depth", "naive", "xray", "depth_sil", "skeleton"]
imgs = {}
for st in styles:
    with off_s.bind():
        fb = render(st)
        img = read_rgba(fb)
    imgs[st] = img
    if save_img: save_png(os.path.join(IMG, "%s_%s_%s.png" % (backend, size, st)), img)
with off_s.bind():
    fb = render("depth", ghosts_on=False); img = read_rgba(fb)
if save_img: save_png(os.path.join(IMG, "%s_%s_noghost.png" % (backend, size)), img)

# --- redraw cost (include bind, clear, draw, 1px readback to wait for the GPU)
def bench(style, ghosts_on, n=100):
    for _ in range(5): one(style, ghosts_on, True)
    # (a) per-redraw synced: bind, clear, draw, 1-pixel readback each time
    ts = []
    for _ in range(n):
        a = pc()
        with off_s.bind():
            fb = render(style, ghosts_on); fb.read_color(0, 0, 1, 1, 4, 0, 'UBYTE')
        ts.append((pc() - a) * 1e3)
    # (b) throughput: n redraws queued, then one full-frame readback to wait for the GPU; readback cost measured and removed
    with off_s.bind():
        fb = gpu.state.active_framebuffer_get(); fb.read_color(0, 0, W, H, 4, 0, 'UBYTE')
        a = pc(); fb.read_color(0, 0, W, H, 4, 0, 'UBYTE'); rb = (pc() - a) * 1e3
    a = pc(); sub = []
    for _ in range(n):
        with off_s.bind():
            c = pc(); render(style, ghosts_on); sub.append((pc() - c) * 1e3)
    with off_s.bind():
        fb = gpu.state.active_framebuffer_get(); fb.read_color(0, 0, W, H, 4, 0, 'UBYTE')
    tot = (pc() - a) * 1e3
    return dict(synced_median_ms=med(ts), synced_mean_ms=float(np.mean(ts)), synced_p95_ms=float(np.percentile(ts, 95)),
                throughput_ms_per_redraw=(tot - rb) / n, cpu_submit_median_ms=med(sub), fullframe_readback_ms=rb)
cost = {}
cost["character_only"] = bench("depth", False)
for st in ("depth", "naive", "xray", "depth_sil", "skeleton"):
    cost[st] = bench(st, True)
    cost[st]["added_ms_synced"] = cost[st]["synced_median_ms"] - cost["character_only"]["synced_median_ms"]; cost[st]["added_ms_throughput"] = cost[st]["throughput_ms_per_redraw"] - cost["character_only"]["throughput_ms_per_redraw"]
out["redraw_100x"] = cost

# --- refill: update one ghost
# (1) new vbo + batch
a = pc(); v = make_vbo(ghost_pos[-5] * 1.0); b = tri_batch(v, tris); out["new_vbo_and_batch_ms"] = (pc() - a) * 1e3
ghosts[-5]["vbo"], ghosts[-5]["batch"] = v, b
t = []
for _ in range(10):
    a = pc(); v = make_vbo(ghost_pos[-5]); b = tri_batch(v, tris); t.append((pc() - a) * 1e3)
    a = pc(); ghosts[-5]["vbo"], ghosts[-5]["batch"] = v, b; one("depth"); t[-1] += (pc() - a) * 1e3
out["replace_ghost_batch_incl_first_draw_ms_median"] = med(t)
# (2) fill the existing vbo in place
upd = {}
try:
    v = ghosts[10]["vbo"]
    t = []
    for k in range(10):
        newp = ghost_pos[5].copy(); newp[:, 2] += 0.0
        a = pc(); v.attr_fill(id="pos", data=newp); t.append((pc() - a) * 1e3)
        a = pc(); one("depth"); t[-1] += (pc() - a) * 1e3
    upd["attr_fill_existing_vbo_then_draw_ms_median"] = med(t)
    # does the drawn result change? fill ghost +10 vbo with the +5 pose, redraw, compare to original
    with off_s.bind():
        fb = render("depth"); before = read_rgba(fb)
    v.attr_fill(id="pos", data=ghost_pos[5])
    with off_s.bind():
        fb = render("depth"); after = read_rgba(fb)
    upd["image_changed_after_in_place_fill"] = bool((before != after).any())
    upd["pixels_changed"] = int((before != after).any(axis=2).sum())
    v.attr_fill(id="pos", data=ghost_pos[10])
    with off_s.bind():
        fb = render("depth"); restored = read_rgba(fb)
    upd["image_restored_after_second_fill"] = bool((restored == before).all())
except Exception as e:
    upd["error"] = "%s: %s" % (type(e).__name__, e)
out["in_place_update"] = upd

# --- line width test (plain width vs polyline) on a small offscreen
LW, LH = 640, 400
off_l = gpu.types.GPUOffScreen(LW, LH)
def line_test():
    res = {}
    ys = np.linspace(-0.8, 0.8, 8)
    plain_w = [1, 4, 8, 16]; poly_w = [1, 4, 8, 16]
    with off_l.bind():
        fb = gpu.state.active_framebuffer_get(); fb.clear(color=(0, 0, 0, 1), depth=1.0)
        gpu.matrix.push(); gpu.matrix.push_projection(); gpu.matrix.load_identity(); gpu.matrix.load_projection_matrix(Matrix.Identity(4))
        gpu.state.depth_test_set('NONE'); gpu.state.blend_set('NONE')
        for i, w in enumerate(plain_w):
            gpu.state.line_width_set(float(w))
            vb = make_vbo(np.array([[-0.9, ys[i], 0], [-0.1, ys[i], 0]], np.float32))
            bt = gpu.types.GPUBatch(type='LINES', buf=vb); sh_u.bind(); sh_u.uniform_float("color", (1, 1, 1, 1)); bt.draw(sh_u)
        gpu.state.line_width_set(1.0)
        for i, w in enumerate(poly_w):
            vb = make_vbo(np.array([[0.1, ys[i], 0], [0.9, ys[i], 0]], np.float32))
            bt = gpu.types.GPUBatch(type='LINES', buf=vb); sh_l.bind(); sh_l.uniform_float("viewportSize", (LW, LH)); sh_l.uniform_float("lineWidth", float(w)); sh_l.uniform_float("color", (1, 1, 1, 1)); bt.draw(sh_l)
        buf = fb.read_color(0, 0, LW, LH, 4, 0, 'UBYTE')
        gpu.matrix.pop(); gpu.matrix.pop_projection()
        img = np.array(buf, dtype=np.uint8).reshape(LH, LW, 4)[::-1]
    # measure thickness: count lit pixels (r>128) in a column through each line
    def thickness(x):
        col = img[:, x, 0] > 128
        runs = []; i = 0
        while i < len(col):
            if col[i]:
                j = i
                while j < len(col) and col[j]: j += 1
                runs.append(j - i); i = j
            else: i += 1
        return runs
    res["plain_requested_widths"] = plain_w; res["plain_measured_px"] = thickness(int(LW * 0.25))[::-1]
    res["polyline_requested_widths"] = poly_w; res["polyline_measured_px"] = thickness(int(LW * 0.75))[::-1]
    if save_img: save_png(os.path.join(IMG, "%s_linewidth.png" % backend), img.copy())
    return res
out["line_width"] = line_test()

# --- handler register/remove (never fires in background; the API path only)
def _cb(): pass
h = bpy.types.SpaceView3D.draw_handler_add(_cb, (), 'WINDOW', 'POST_VIEW')
bpy.types.SpaceView3D.draw_handler_remove(h, 'WINDOW')

# --- GPU resource release
for g in ghosts.values():
    pass
off_s.free(); off_l.free()
fp1 = fingerprint()
out["fingerprint_diff"] = [(k, str(a)[:100], str(b)[:100]) for k, a, b in fp_diff(fp0, fp1)]
save_result("p2_%s_%s" % (backend, size), out)
print("P2DONE", json.dumps(out, indent=1, default=str))
