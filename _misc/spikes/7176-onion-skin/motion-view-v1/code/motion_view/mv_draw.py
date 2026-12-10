"""Motion View: drawing (Part 2 ghosts, Part 3 paths) from the pose cache. gpu + blf. Every callback is guarded."""
import time
import traceback
import numpy as np
import bpy
import gpu
from gpu_extras.batch import batch_for_shader
from . import mv_cache as C
from . import mv_paths as P

ERR = {"text": None, "count": 0}
STATS = dict(ghost_build_ms=0.0, ghost_draw_ms=0.0, path_build_ms=0.0, path_draw_ms=0.0, ghost_batches=0, ghost_verts=0, ghost_tris=0,
             ghost_bytes=0, path_points=0, path_bytes=0, redraws=0, ghost_built=0, path_built=0)
_SH = {}
LIGHT = np.array([0.35, -0.45, 0.82], np.float32)
LIGHT /= np.linalg.norm(LIGHT)


# ---------------------------------------------------------------------------------------------------------------------
# shaders
def shader(name):
    s = _SH.get(name)
    if s is not None:
        return s
    if name == 'ghost':
        try:
            vi = gpu.types.GPUStageInterfaceInfo("mv_iface")
            vi.smooth('FLOAT', "vShade")
            info = gpu.types.GPUShaderCreateInfo()
            info.push_constant('MAT4', "mvp")
            info.push_constant('VEC4', "tint")
            info.push_constant('FLOAT', "bias")
            info.vertex_in(0, 'VEC3', "pos")
            info.vertex_in(1, 'FLOAT', "shade")
            info.vertex_out(vi)
            info.fragment_out(0, 'VEC4', "fragColor")
            info.vertex_source("void main(){ vShade = shade; vec4 p = mvp * vec4(pos, 1.0); p.z += bias * p.w; gl_Position = p; }")
            info.fragment_source("void main(){ fragColor = vec4(tint.rgb * vShade, tint.a); }")
            s = gpu.shader.create_from_info(info)
        except Exception as e:                                # fall back to the flat builtin: ghosts stay usable, only the shading is lost
            ERR["shader"] = "ghost shader failed: %r" % (e,)
            s = None
        _SH[name] = s if s is not None else "FLAT"
        return _SH[name]
    names = dict(flat='UNIFORM_COLOR', line='POLYLINE_SMOOTH_COLOR', point='POINT_FLAT_COLOR', lineflat='POLYLINE_UNIFORM_COLOR')
    _SH[name] = gpu.shader.from_builtin(names[name])
    return _SH[name]


def reset_shaders():
    _SH.clear()


def mvp_matrix():
    return gpu.matrix.get_projection_matrix() @ gpu.matrix.get_model_view_matrix()


# ---------------------------------------------------------------------------------------------------------------------
def vertex_shade(pos, tris):
    v0, v1, v2 = pos[tris[:, 0]], pos[tris[:, 1]], pos[tris[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    vn = np.zeros_like(pos)
    for k in range(3):
        for c in range(3):
            vn[:, c] += np.bincount(tris[:, k], weights=fn[:, c], minlength=len(pos)).astype(np.float32)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
    return (0.5 + 0.5 * np.clip(np.abs(vn @ LIGHT), 0, 1)).astype(np.float32)


def ghost_frames(cfg, cache, scene, arm_name, sel_bones):
    """-> list of (frame, side, rank, count_on_side) with side -1 before / +1 after; rank 0 = nearest in time"""
    cur = scene.frame_current
    w0, w1 = cache.window
    a = cache.arms.get(arm_name)
    before, after = [], []
    if cfg.ghost_mode == 'EVERY':
        before = [cur - k * cfg.ghost_step for k in range(1, cfg.ghost_before + 1)]
        after = [cur + k * cfg.ghost_step for k in range(1, cfg.ghost_after + 1)]
    elif cfg.ghost_mode == 'KEYS' and a is not None:
        if cfg.ghost_keys_of == 'SELECTED' and sel_bones:
            ks = set()
            for b in sel_bones:
                ks.update(C.key_frames_of_bone(a, b))
            ks = sorted(ks)
        else:
            ks = C.key_frames_of_all(a)
        ks = [int(round(k)) for k in ks]
        before = [k for k in ks if k < cur][::-1][:cfg.ghost_before]
        after = [k for k in ks if k > cur][:cfg.ghost_after]
    elif cfg.ghost_mode == 'PINNED':
        pins = sorted(set(int(f) for f in cfg.ghost_pins))
        before = [f for f in pins if f < cur][::-1]
        after = [f for f in pins if f > cur]
    out = []
    for side, lst in ((-1, before), (1, after)):
        lst = [f for f in lst if w0 <= f <= w1]
        for r, f in enumerate(lst):
            out.append((f, side, r, len(lst)))
    return out


def ghost_color(cfg, side, rank, n):
    base = cfg.col_before if side < 0 else cfg.col_after
    k = (rank / max(1, n - 1)) if n > 1 else 0.0
    alpha = cfg.ghost_opacity * (1.0 - cfg.ghost_falloff * k)
    return (base[0], base[1], base[2], max(0.02, alpha))


# ---------------------------------------------------------------------------------------------------------------------
class GhostLayer:
    def __init__(self):
        self.batches = {}      # (mesh, frame, style, subset sig) -> dict(ver, batch, nbytes, tris)
        self.used = set()
        self.sweep = 0

    def clear(self):
        self.batches.clear()

    def _build(self, mc, ob_for_weights, f, style, sub, a):
        t0 = time.perf_counter()
        pos = mc.pos[f]
        if style == 'WIRE':
            e = mc.edges if sub is None else mc.edges[sub[mc.edges[:, 0]] & sub[mc.edges[:, 1]]]
            vbo = gpu.types.GPUVertBuf(_fmt_pos(), len=len(pos))
            vbo.attr_fill(id="pos", data=pos)
            ibo = gpu.types.GPUIndexBuf(type='LINES', seq=e)
            b = gpu.types.GPUBatch(type='LINES', buf=vbo, elem=ibo)
            nb = pos.nbytes + e.nbytes
            nt = 0
        else:
            tris = mc.tris if sub is None else mc.tris[sub[mc.tris].all(1)]
            sh = vertex_shade(pos, mc.tris)
            fmt = gpu.types.GPUVertFormat()
            fmt.attr_add(id="pos", comp_type='F32', len=3, fetch_mode='FLOAT')
            fmt.attr_add(id="shade", comp_type='F32', len=1, fetch_mode='FLOAT')
            vbo = gpu.types.GPUVertBuf(fmt, len=len(pos))
            vbo.attr_fill(id="pos", data=pos)
            vbo.attr_fill(id="shade", data=sh)
            ibo = gpu.types.GPUIndexBuf(type='TRIS', seq=tris)
            b = gpu.types.GPUBatch(type='TRIS', buf=vbo, elem=ibo)
            nb = pos.nbytes + sh.nbytes + tris.nbytes
            nt = len(tris)
        STATS["ghost_build_ms"] += (time.perf_counter() - t0) * 1e3
        STATS["ghost_built"] += 1
        return dict(batch=b, nbytes=nb, tris=nt, verts=len(pos))

    def bones_batch(self, a, f, only_deform):
        key = ("__bones__", a.name, f, only_deform)
        ent = self.batches.get(key)
        ver = a.ver.get(f, 0)
        if ent is None or ent["ver"] != ver:
            m = a.mats[f]
            sel = a.deform if (only_deform and a.deform.any()) else ~a.hidden
            head = m[sel][:, :3, 3]
            tip = head + m[sel][:, :3, 1] * a.length[sel][:, None]
            seg = np.empty((len(head) * 2, 3), np.float32)
            seg[0::2], seg[1::2] = head, tip
            b = batch_for_shader(shader('flat'), 'LINES', {"pos": seg})
            ent = dict(ver=ver, batch=b, nbytes=seg.nbytes, tris=0, verts=len(seg))
            self.batches[key] = ent
            STATS["ghost_built"] += 1
        return ent

    def draw(self, rt, scene, cfg, region_w, region_h):
        t0 = time.perf_counter()
        cache = rt.cache
        STATS["ghost_batches"] = 0
        STATS["ghost_verts"] = 0
        STATS["ghost_tris"] = 0
        STATS["ghost_bytes"] = 0
        self.used = set()
        for arm_name in list(cache.arms):
            a = cache.arms[arm_name]
            fr = ghost_frames(cfg, cache, scene, arm_name, rt.sel_bones.get(arm_name, ()))
            if not fr:
                continue
            fr = sorted(fr, key=lambda t: -abs(t[0] - scene.frame_current))      # farthest in time first
            self.bias = view_bias(a, scene.frame_current)    # REVIEW: depth bias of ~1 cm at the character, not a fixed clip-space 0.0006 (metres at clip start 0.01)
            gpu.state.blend_set('ALPHA')
            gpu.state.depth_test_set('LESS_EQUAL')
            for f, side, rank, n in fr:
                col = ghost_color(cfg, side, rank, n)
                if cfg.ghost_style == 'BONES':
                    if f not in a.mats:
                        continue
                    ent = self.bones_batch(a, f, True)
                    self.used.add(("__bones__", a.name, f, True))
                    sh = shader('flat')
                    sh.bind()
                    sh.uniform_float("color", (col[0], col[1], col[2], min(1.0, col[3] * 1.6)))
                    gpu.state.line_width_set(2.0)
                    gpu.state.depth_test_set('NONE')
                    ent["batch"].draw(sh)
                    gpu.state.depth_test_set('LESS_EQUAL')
                    self._count(ent)
                    continue
                for mn in cache.mesh_arms.get(arm_name, []):
                    mc = cache.meshes[mn]
                    if not mc.valid.get(f, False) and f not in mc.pos:
                        continue
                    sub = None
                    ssig = 0
                    if cfg.selected_part and rt.sel_bones.get(arm_name):
                        ob = bpy.data.objects.get(mn)
                        sub = rt.part_mask(mc, ob, a, rt.sel_bones[arm_name])
                        ssig = hash(sub.tobytes()) if sub is not None else 0
                    key = (mn, f, cfg.ghost_style, ssig)
                    ent = self.batches.get(key)
                    if ent is None or ent["ver"] != mc.ver.get(f):
                        ent = self._build(mc, None, f, cfg.ghost_style, sub, a)
                        ent["ver"] = mc.ver.get(f)
                        self.batches[key] = ent
                    self.used.add(key)
                    self._count(ent)
                    self._draw_one(ent, cfg, col)
        gpu.state.blend_set('NONE')
        gpu.state.depth_test_set('NONE')
        gpu.state.depth_mask_set(True)
        self.sweep += 1
        if self.sweep % 60 == 0:                                   # drop batches nothing asked for in a while
            for k in [k for k in self.batches if k not in self.used]:
                del self.batches[k]
        STATS["ghost_draw_ms"] = (time.perf_counter() - t0) * 1e3

    def _count(self, ent):
        STATS["ghost_batches"] += 1
        STATS["ghost_verts"] += ent["verts"]
        STATS["ghost_tris"] += ent["tris"]
        STATS["ghost_bytes"] += ent["nbytes"]

    def _draw_one(self, ent, cfg, col):
        b = ent["batch"]
        if cfg.ghost_style == 'WIRE':
            sh = shader('flat')
            sh.bind()
            sh.uniform_float("color", (col[0], col[1], col[2], min(1.0, col[3] * 1.4)))
            gpu.state.depth_mask_set(False)
            b.draw(sh)
            return
        sh = shader('ghost')
        if sh == "FLAT":
            sh = shader('flat')
            sh.bind()
            sh.uniform_float("color", col)
            gpu.state.color_mask_set(False, False, False, False)
            gpu.state.depth_mask_set(True)
            b.draw(sh)
            gpu.state.color_mask_set(True, True, True, True)
            gpu.state.depth_mask_set(False)
            b.draw(sh)
            return
        sh.bind()
        sh.uniform_float("mvp", mvp_matrix())
        sh.uniform_float("tint", col)
        sh.uniform_float("bias", getattr(self, "bias", 0.0006))     # REVIEW: per-view bias, see view_bias()
        gpu.state.color_mask_set(False, False, False, False)      # pass 1: depth only, so one ghost never blends with itself
        gpu.state.depth_mask_set(True)
        b.draw(sh)
        gpu.state.color_mask_set(True, True, True, True)          # pass 2: colour where the ghost's own depth is the nearest
        gpu.state.depth_mask_set(False)
        b.draw(sh)
        gpu.state.depth_mask_set(True)


def view_bias(a, frame, metres=0.01):
    """REVIEW: clip-space depth offset equal to about `metres` at the character's distance. A fixed clip-space bias is not linear in
    depth: 0.0006 hid ghosts up to 0.8 m (5 m away) and >3 m (10 m away) in front of a floor or wall at the default clip start 0.01."""
    try:
        m = a.mats.get(frame)
        if m is None:
            m = next(iter(a.mats.values()))
        c = m[:, :3, 3].mean(0)
        pm = gpu.matrix.get_projection_matrix()
        if abs(pm[3][3]) > 0.5:                                  # orthographic: depth is linear
            return metres * abs(pm[2][2])
        vc = gpu.matrix.get_model_view_matrix() @ __import__("mathutils").Vector((float(c[0]), float(c[1]), float(c[2]), 1.0))
        d = max(abs(vc[2]), 1e-3)
        return metres * abs(pm[2][3]) / (d * d)
    except Exception:
        return 0.0006


def _fmt_pos():
    f = gpu.types.GPUVertFormat()
    f.attr_add(id="pos", comp_type='F32', len=3, fetch_mode='FLOAT')
    return f


# ---------------------------------------------------------------------------------------------------------------------
class PathLayer:
    def __init__(self):
        self.items = {}        # spec.key -> dict(sig, pd, batches...)
        self.view_dir = np.array([0, 1, 0], np.float32)
        self.last_specs = []

    def clear(self):
        self.items.clear()

    def _rev(self, rt, spec):
        c = rt.cache
        if spec.kind == 'BONE':
            return c.arms[spec.owner].rev if spec.owner in c.arms else -1
        return c.objs[spec.owner].rev if spec.owner in c.objs else -1

    def refresh(self, rt, scene, cfg, specs, view_dir, tick_len):
        """rebuild the data and batches of the paths whose cache part changed"""
        t0 = time.perf_counter()
        live = set()
        vd_changed = float(np.dot(view_dir, self.view_dir)) < 0.9986              # more than about 3 degrees: ticks turn with the view
        for sp in specs:
            live.add(sp.key)
            ob = bpy.data.objects.get(sp.owner)
            if ob is None:
                continue
            f0, f1, st = P.path_range(cfg, scene, ob, sp.kind == 'BONE')
            sig = (self._rev(rt, sp), f0, f1, st, cfg.color_mode, round(cfg.speed_scale, 5), cfg.show_ticks, cfg.point_size, cfg.key_size)
            it = self.items.get(sp.key)
            if it is not None and it["sig"] == sig and not (cfg.show_ticks and vd_changed):
                continue
            pd = P.build_path(rt.cache, sp, f0, f1, st, cfg, scene)
            if pd is None:
                continue
            new = dict(sig=sig, pd=pd)
            ln, lc = P.line_segments(pd)
            if len(ln):
                new["line"] = batch_for_shader(shader('line'), 'LINES', {"pos": ln, "color": lc})
            pa = P.point_arrays(pd)
            if len(pa["plain"][0]):
                new["plain"] = batch_for_shader(shader('point'), 'POINTS', {"pos": pa["plain"][0], "color": pa["plain"][1]})
            if len(pa["keys"][0]):
                new["keys"] = batch_for_shader(shader('point'), 'POINTS', {"pos": pa["keys"][0], "color": pa["keys"][1]})
            new["key_frames"] = pa["key_frames"]
            if cfg.show_ticks:
                tk = P.tick_segments(pd, view_dir, tick_len)
                if len(tk):
                    new["ticks"] = batch_for_shader(shader('line'), 'LINES', {"pos": tk, "color": P.tick_colors(pd)})
            new["nbytes"] = ln.nbytes + lc.nbytes + pa["plain"][0].nbytes * 2 + pa["keys"][0].nbytes * 2
            self.items[sp.key] = new
            STATS["path_built"] += 1
        if vd_changed:
            self.view_dir = view_dir.copy()
        for k in [k for k in self.items if k not in live]:
            del self.items[k]
        self.last_specs = specs
        STATS["path_build_ms"] += (time.perf_counter() - t0) * 1e3
        STATS["path_points"] = sum(int(it["pd"].have.sum()) for it in self.items.values())
        STATS["path_bytes"] = sum(it["nbytes"] for it in self.items.values())

    def draw(self, rt, scene, cfg, vp):
        t0 = time.perf_counter()
        gpu.state.blend_set('ALPHA')
        gpu.state.depth_test_set('NONE')
        cur = scene.frame_current
        for sp in self.last_specs:
            it = self.items.get(sp.key)
            if it is None:
                continue
            if "ticks" in it:
                self._poly(it["ticks"], vp, 1.2)
            if "line" in it:
                self._poly(it["line"], vp, cfg.line_width)
            pt = shader('point')
            for k, size in (("plain", cfg.point_size), ("keys", cfg.key_size)):
                if k in it:
                    gpu.state.point_size_set(size)
                    pt.bind()
                    it[k].draw(pt)
            pd = it["pd"]
            i = np.nonzero((pd.frames == cur) & pd.have)[0]
            if len(i):
                gpu.state.point_size_set(cfg.key_size + 4)
                b = batch_for_shader(pt, 'POINTS', {"pos": pd.pos[i], "color": np.array([[1, 1, 1, 1]], np.float32)})
                pt.bind()
                b.draw(pt)
        gpu.state.point_size_set(1.0)
        gpu.state.blend_set('NONE')
        STATS["path_draw_ms"] = (time.perf_counter() - t0) * 1e3

    def _poly(self, batch, vp, width):
        sh = shader('line')
        sh.bind()
        sh.uniform_float("viewportSize", (vp[2], vp[3]))
        sh.uniform_float("lineWidth", float(width))
        batch.draw(sh)

    def labels(self, cfg, scene, project):
        """[(x, y, text)] for frame numbers; project(np [n,3]) -> [n,2] or None"""
        out = []
        for sp in self.last_specs:
            it = self.items.get(sp.key)
            if it is None:
                continue
            pd = it["pd"]
            sel = pd.have & ((pd.frames % max(1, cfg.number_step) == 0) | pd.iskey)
            idx = np.nonzero(sel)[0][:90]
            if not len(idx):
                continue
            xy = project(pd.pos[idx])
            for j, i in enumerate(idx):
                if xy[j] is not None:
                    out.append((xy[j][0] + 7, xy[j][1] + 5, str(int(pd.frames[i]))))
        return out


# ---------------------------------------------------------------------------------------------------------------------
class Drawer:
    """owns the two layers; the callbacks are guarded: one traceback is kept and shown as a small red text, GPU state is restored"""

    def __init__(self, rt):
        self.rt = rt
        self.ghosts = GhostLayer()
        self.paths = PathLayer()

    def clear(self):
        self.ghosts.clear()
        self.paths.clear()

    def view_cb(self, _force=False):
        try:
            rt = self.rt
            cfg = rt.cfg
            sc = bpy.context.scene
            if not rt.active or (bpy.context.region_data is None and not _force):
                return
            if not _force and not _overlays_on():                       # REVIEW: Overlays off hides ghosts and paths like Blender's own
                return
            STATS["redraws"] += 1
            vp = gpu.state.viewport_get()
            if cfg.ghost_on and rt.cache.arms:
                self.ghosts.draw(rt, sc, cfg, vp[2], vp[3])
            if cfg.paths_on:
                mv = gpu.matrix.get_model_view_matrix()
                vd = -np.array([mv[2][0], mv[2][1], mv[2][2]], np.float32)
                vd /= max(1e-9, np.linalg.norm(vd))
                specs = rt.specs
                tick_len = self._tick_len(specs, vp)
                self.paths.refresh(rt, sc, cfg, specs, vd, tick_len)
                self.paths.draw(rt, sc, cfg, vp)
        except Exception:
            ERR["text"] = ERR["text"] or traceback.format_exc()
            ERR["count"] += 1
            if ERR["count"] == 1:
                print("Motion View draw error:\n" + ERR["text"])
        finally:
            try:
                gpu.state.blend_set('NONE')
                gpu.state.depth_test_set('NONE')
                gpu.state.depth_mask_set(True)
                gpu.state.color_mask_set(True, True, True, True)
                gpu.state.line_width_set(1.0)
                gpu.state.point_size_set(1.0)
            except Exception:
                pass

    def _tick_len(self, specs, vp):
        try:
            proj = gpu.matrix.get_projection_matrix()
            mv = gpu.matrix.get_model_view_matrix()
            first = next(iter(self.paths.items.values()), None)
            if first is None or first["pd"].bbox is None:
                return 0.02
            c = (first["pd"].bbox[0] + first["pd"].bbox[1]) * 0.5
            vc = mv @ __import__("mathutils").Vector((c[0], c[1], c[2], 1.0))
            dist = abs(vc[2])
            if abs(proj[3][3]) > 0.5:                                           # REVIEW: ortho has no depth scaling (ticks were 10-200 px long)
                return float(5.0 * 2.0 / (proj[1][1] * max(1, vp[3])))
            return float(5.0 * 2.0 * dist / (proj[1][1] * max(1, vp[3])))        # about 5 px
        except Exception:
            return 0.02

    def pixel_cb(self):
        try:
            import blf
            rt = self.rt
            if not rt.active:
                return
            if ERR["text"]:
                blf.size(0, 13)
                blf.color(0, 1.0, 0.25, 0.25, 1.0)
                blf.position(0, 14, 40, 0)
                blf.draw(0, "Motion View error (see the system console)")
                return
            cfg = rt.cfg
            if not _overlays_on():                                      # REVIEW: no frame numbers with Overlays off
                return
            reg = bpy.context.region
            rv3d = bpy.context.region_data
            if cfg.paths_on and cfg.show_numbers and rv3d is not None and reg is not None:
                pm = np.array(rv3d.perspective_matrix, np.float32)
                w, h = reg.width, reg.height

                def project(p):
                    q = np.concatenate([p, np.ones((len(p), 1), np.float32)], 1) @ pm.T
                    out = []
                    for r in q:
                        out.append(None if r[3] <= 1e-6 else ((r[0] / r[3] * 0.5 + 0.5) * w, (r[1] / r[3] * 0.5 + 0.5) * h))
                    return out
                blf.size(0, 11)
                blf.color(0, 0.95, 0.95, 0.95, 0.9)
                for x, y, t in self.paths.labels(cfg, bpy.context.scene, project):
                    blf.position(0, x, y, 0)
                    blf.draw(0, t)
        except Exception:
            ERR["text"] = ERR["text"] or traceback.format_exc()
            ERR["count"] += 1


def _overlays_on():
    """REVIEW: False only when the 3D view being drawn has its Overlays switched off (no space: headless/offscreen, draw)"""
    sd = getattr(bpy.context, "space_data", None)
    ov = getattr(sd, "overlay", None) if sd is not None else None
    return True if ov is None else bool(ov.show_overlays)


def project_to_region(rv3d, region_w, region_h, p):
    pm = np.array(rv3d.perspective_matrix, np.float32)
    q = np.concatenate([p, np.ones((len(p), 1), np.float32)], 1) @ pm.T
    w = np.where(np.abs(q[:, 3]) < 1e-9, 1e-9, q[:, 3])
    return np.stack([(q[:, 0] / w * 0.5 + 0.5) * region_w, (q[:, 1] / w * 0.5 + 0.5) * region_h], 1), q[:, 3] > 0
