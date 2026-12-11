"""Motion View: drawing of the ghosts, the paths, the key points, the tangent handles and the edit ghost. gpu + blf.

What: GhostLayer builds one GPU batch per (mesh, frame, style, part) keyed by the cache version (a redraw without a change rebuilds nothing)
and draws solid ghosts with a custom shader (depth-only pass, then colour pass, so one ghost never blends with itself). PathLayer draws the
path line, tick marks, frame dots, key points, handles and the hover / drag highlight. Drawer owns both and guards every callback.
Why a custom shader and a view-dependent depth bias: a fixed bias hid ghosts behind floors; the bias is about 1 cm at the character.
Every colour and size comes from mv_theme; every hover element is multiplied by an alpha from mv_fade (nothing pops).
Every callback is wrapped in try / except: a draw error is kept once, shown as small red text, and GPU state is always restored.

Native mapping: the overlay engine (overlay_motion_path / overlay_onion or a new overlay for armature ghosts): mesh copies per ghost frame
with its own shading and outline, paths as overlay primitives with real line widths, handles as gizmo geometry. The shader, the batch cache
and the offscreen-in-background workaround disappear.
"""
import math
import time
import traceback
import numpy as np
import bpy
import gpu
from gpu_extras.batch import batch_for_shader
from . import mv_cache as C
from . import mv_paths as P
from . import mv_theme as TH

ERR = {"text": None, "count": 0}
STATS = dict(ghost_build_ms=0.0, ghost_draw_ms=0.0, path_build_ms=0.0, path_draw_ms=0.0, ghost_batches=0, ghost_verts=0, ghost_tris=0,
             ghost_bytes=0, path_points=0, path_bytes=0, redraws=0, ghost_built=0, path_built=0)
_SH = {}
LIGHT = np.array([0.35, -0.45, 0.82], np.float32)
LIGHT /= np.linalg.norm(LIGHT)


# ---------------------------------------------------------------------------------------------------------------------
# shaders
def shader(name):
    """Shaders by name, created once. The ghost shader adds shading and a per-view depth bias; if it cannot be created the flat builtin is
    used and only the shading is lost. PROTOTYPE ONLY: the native overlay engine has its own shaders."""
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
    """Baked per-vertex shade from the angle between the vertex normal and a fixed light: ghosts read as solid shapes without lighting.
    PROTOTYPE ONLY: native ghosts use the overlay engine's shading."""
    v0, v1, v2 = pos[tris[:, 0]], pos[tris[:, 1]], pos[tris[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    vn = np.zeros_like(pos)
    for k in range(3):
        for c in range(3):
            vn[:, c] += np.bincount(tris[:, k], weights=fn[:, c], minlength=len(pos)).astype(np.float32)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
    return (0.5 + 0.5 * np.clip(np.abs(vn @ LIGHT), 0, 1)).astype(np.float32)


def _key_types(a, ob, bones):
    """{frame: key types}, remembered until the animation scan of the armature changes"""
    memo = getattr(a, "_ktypes", None)
    bk = tuple(sorted(bones)) if bones else None
    if memo is not None and memo[0] is a.scan and memo[1] == bk:
        return memo[2]
    kt = C.key_types_of(ob, set(bones) if bones else None) if ob is not None else {}
    a._ktypes = (a.scan, bk, kt)
    return kt


def _thin(ks, cur, nb, na):
    """v2: when the keys are denser than 3 frames around the playhead, show every Nth key so the ghosts do not pile up on the character.
    -> N (1 = no thinning)"""
    if not ks:
        return 1
    near = sorted(sorted(ks, key=lambda k: abs(k - cur))[:2 * max(nb, na, 1) + 2])
    if len(near) < 2:
        return 1
    gaps = np.diff(near)
    med = float(np.median(gaps))
    if med >= 3.0:
        return 1
    return int(math.ceil(3.0 / max(med, 1.0)))


def ghost_frames(cfg, cache, scene, arm_name, sel_bones, rt=None, centre=None):
    """-> list of (frame, side, rank, count_on_side) with side -1 before / +1 after; rank 0 = nearest in time.
    `arm_name` is an armature (a character) or, v3, an animated object. `centre` (v3, Onion Skin Follows Edit) replaces the playhead as the
    frame the before / after sides are counted from."""
    cur = scene.frame_current if centre is None else int(centre)
    w0, w1 = cache.window
    a = cache.arms.get(arm_name)
    o = cache.objs.get(arm_name) if a is None else None
    before, after = [], []
    if cfg.ghost_mode == 'EVERY':
        before = [cur - k * cfg.ghost_step for k in range(1, cfg.ghost_before + 1)]
        after = [cur + k * cfg.ghost_step for k in range(1, cfg.ghost_after + 1)]
    elif cfg.ghost_mode == 'KEYS' and a is not None:
        bones = None
        if cfg.ghost_keys_of == 'SELECTED' and sel_bones:
            ks = set()
            for b in sel_bones:
                ks.update(C.key_frames_of_bone(a, b))
            ks = sorted(ks)
            bones = list(sel_bones)
        else:
            ks = C.key_frames_of_all(a)
        ks = [int(round(k)) for k in ks]
        ft = getattr(cfg, "ghost_key_type", 'ALL')
        if ft != 'ALL':                                           # v2: Filter by Type, read from the key types of the f-curves
            kt = _key_types(a, bpy.data.objects.get(arm_name), bones)
            ks = [k for k in ks if ft in kt.get(k, ())]
        n = _thin(ks, cur, cfg.ghost_before, cfg.ghost_after)
        if rt is not None:
            if n > 1:
                rt.thin_note[arm_name] = n
            else:
                rt.thin_note.pop(arm_name, None)
        before = [k for k in ks if k < cur][::-1][::n][:cfg.ghost_before]
        after = [k for k in ks if k > cur][::n][:cfg.ghost_after]
    elif cfg.ghost_mode == 'KEYS' and o is not None:          # v3: an animated object: its own keys, with the same type filter and thinning
        ks = [int(round(k)) for k in C.key_frames_of_object(o)]
        ft = getattr(cfg, "ghost_key_type", 'ALL')
        if ft != 'ALL':
            kt = C.key_types_of(bpy.data.objects.get(arm_name), None) if bpy.data.objects.get(arm_name) is not None else {}
            ks = [k for k in ks if ft in kt.get(k, ())]
        n = _thin(ks, cur, cfg.ghost_before, cfg.ghost_after)
        before = [k for k in ks if k < cur][::-1][::n][:cfg.ghost_before]
        after = [k for k in ks if k > cur][::n][:cfg.ghost_after]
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
    """before / after colour: Grease Pencil's own defaults unless Custom Colors is on; Fade off = every ghost equally strong"""
    if getattr(cfg, "ghost_custom_colors", False):
        base = cfg.col_before if side < 0 else cfg.col_after
    else:
        base = TH.gp_onion_default('before' if side < 0 else 'after')
    k = (rank / max(1, n - 1)) if n > 1 else 0.0
    fall = cfg.ghost_falloff if getattr(cfg, "ghost_fade", True) else 0.0
    alpha = cfg.ghost_opacity * (1.0 - fall * k)
    return (base[0], base[1], base[2], max(0.02, alpha))


_TIME_VARYING_MODS = {'ARMATURE', 'LATTICE', 'CURVE', 'HOOK', 'SHRINKWRAP', 'SIMPLE_DEFORM', 'CAST', 'WAVE', 'DISPLACE', 'MESH_DEFORM', 'SURFACE_DEFORM',
                      'CLOTH', 'SOFT_BODY', 'BUILD', 'EXPLODE', 'PARTICLE_SYSTEM', 'NODES', 'OCEAN', 'WARP', 'MESH_CACHE', 'MESH_SEQUENCE_CACHE',
                      'CORRECTIVE_SMOOTH', 'LAPLACIANDEFORM', 'VOLUME_DISPLACE', 'SKIN', 'FLUID', 'COLLISION'}


def obj_deforms(ob):
    """True when the object's mesh can change shape over time (a time-varying modifier, or animated shape keys): its ghosts then need per-frame
    vertices from the cache. Otherwise the mesh is evaluated once and only the world matrix of each frame differs: much cheaper.
    PROTOTYPE ONLY: natively BKE_modifier_depends_ontime (ModifierTypeInfo::depends_on_time) per modifier plus the animated / driven
    modifier and shape key properties decide this; there is no single "geometry changes over time" flag (REVIEW4: corrected). The type list
    here also counts static modifiers (a Geometry Nodes, Displace or Simple Deform modifier that does not change) as deforming."""
    try:
        if any(m.type in _TIME_VARYING_MODS and m.show_viewport for m in ob.modifiers):
            return True
        sk = getattr(ob.data, "shape_keys", None)
        return bool(sk is not None and sk.animation_data is not None)
    except Exception:   # not a mesh object: treat as rigid
        return False


# ---------------------------------------------------------------------------------------------------------------------
class GhostLayer:
    """Onion skin ghosts and the edit ghost. Batches are cached by (mesh, frame, style, part) and rebuilt only when the cache entry's version changes."""
    def __init__(self):
        self.batches = {}      # (mesh, frame, style, subset sig) -> dict(ver, batch, nbytes, tris)
        self.used = set()
        self.sweep = 0

    def clear(self):
        self.batches.clear()

    def _build(self, mc, ob_for_weights, f, style, sub, a):
        """Build the GPU batch of one ghost frame in the wanted style; `sub` is a vertex mask (selected part only / the edit ghost's part)."""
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
        """Cheapest ghost style: the bones as lines (head to tip) of one frame."""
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
        """Draw all ghosts, farthest in time first, so near ghosts overlay far ones. Ghost depth uses LESS_EQUAL with a bias so a ghost
        coinciding with the mesh adds no tint."""
        t0 = time.perf_counter()
        cache = rt.cache
        STATS["ghost_batches"] = 0
        STATS["ghost_verts"] = 0
        STATS["ghost_tris"] = 0
        STATS["ghost_bytes"] = 0
        self.used = set()
        gpu.state.blend_set('ALPHA')
        gpu.state.depth_test_set('LESS_EQUAL')
        # v3: the onion skins are centred on the playhead, or (Follows Edit) on the settled / dragged edit frame; while the two are
        # crossfading both sets are drawn with complementary weights
        for centre, weight in rt.follow_centre(scene):
            for sk in rt.fades.keys("subj"):                      # v3.1: only the subjects (active / selected / pinned), each with its own fade
                name = sk[1]
                sw = rt.fades.alpha(sk)
                if sw <= 0.01 or (name not in cache.arms and name not in cache.objs) or rt.is_moving(name) or rt.is_static(name):
                    continue                                              # v3.1: nothing stale (a transform in progress) and nothing static
                a = cache.arms.get(name)
                fr = ghost_frames(cfg, cache, scene, name, rt.sel_bones.get(name, ()), rt, centre)
                fr = [t for t in fr if not rt.in_stale_span(name, t[0])]   # REVIEW6: frames a key edit made stale wait for the scan
                if not fr:
                    continue
                fr = sorted(fr, key=lambda t: -abs(t[0] - centre))      # farthest in time first
                if a is not None:
                    self.bias = view_bias(a, scene.frame_current)    # REVIEW: depth bias of ~1 cm at the character, not a fixed clip-space 0.0006 (metres at clip start 0.01)
                self._draw_set(rt, scene, cfg, name, a, fr, weight * sw)
        gpu.state.blend_set('NONE')
        gpu.state.depth_test_set('NONE')
        gpu.state.depth_mask_set(True)
        self.sweep += 1
        if self.sweep % 60 == 0:                                   # drop batches nothing asked for in a while
            for k in [k for k in self.batches if k not in self.used]:
                del self.batches[k]
        STATS["ghost_draw_ms"] = (time.perf_counter() - t0) * 1e3

    def _draw_set(self, rt, scene, cfg, name, a, fr, weight):
        """One character (a) or one animated object (a is None) at the given ghost frames; `weight` scales every alpha (the crossfade)."""
        cache = rt.cache
        ob_obj = bpy.data.objects.get(name) if a is None else None
        for f, side, rank, n in fr:
            col = ghost_color(cfg, side, rank, n)
            col = (col[0], col[1], col[2], col[3] * weight)
            if a is not None and cfg.ghost_style == 'BONES':
                if f not in a.mats:
                    continue
                ent = self.bones_batch(a, f, True)
                self.used.add(("__bones__", a.name, f, True))
                sh = shader('flat')
                sh.bind()
                sh.uniform_float("color", (col[0], col[1], col[2], min(1.0, col[3] * 1.6)))
                gpu.state.line_width_set(2.0 * TH.scale())
                gpu.state.depth_test_set('NONE')
                ent["batch"].draw(sh)
                gpu.state.depth_test_set('LESS_EQUAL')
                self._count(ent)
                continue
            if a is None and ob_obj is not None and not obj_deforms(ob_obj):
                o = cache.objs.get(name)                          # v3: a rigid object: its mesh once, only the matrix changes per frame
                if o is None or f not in o.mats or not o.valid.get(f, False) or ob_obj.type != 'MESH':
                    continue                                          # v3.1: a frame being refilled is not drawn from its old matrix
                ent = self.obj_local_batch(ob_obj)
                from mathutils import Matrix
                self.bias = view_bias_at(o.mats[f][:3, 3])
                gpu.matrix.push()
                gpu.matrix.multiply_matrix(Matrix([list(map(float, r)) for r in o.mats[f]]))
                try:
                    self._count(ent)
                    if cfg.ghost_style == 'WIRE':
                        self._draw_one(dict(batch=ent["wire"]), cfg, col, 'WIRE')
                    else:
                        self._draw_one(ent, cfg, col, 'SOLID')
                finally:
                    gpu.matrix.pop()
                continue
            for mn in cache.mesh_arms.get(name if a is not None else "__obj__" + name, []):
                mc = cache.meshes[mn]
                if not mc.valid.get(f, False):
                    continue                                          # v3.1: valid only: a dirty frame still holds its old vertices (stale until refilled)
                sub = None
                ssig = 0
                if a is not None and cfg.selected_part and rt.sel_bones.get(name):
                    ob = bpy.data.objects.get(mn)
                    sub = rt.part_mask(mc, ob, a, rt.sel_bones[name])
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

    def _count(self, ent):
        STATS["ghost_batches"] += 1
        STATS["ghost_verts"] += ent["verts"]
        STATS["ghost_tris"] += ent["tris"]
        STATS["ghost_bytes"] += ent["nbytes"]

    def _draw_one(self, ent, cfg, col, style=None):
        """Two passes per ghost: depth only, then colour where the ghost's own depth is nearest, so one ghost never blends with itself."""
        if getattr(self, "_reset_pass", False):                   # REVIEW6: pass 1 of the edit ghost (see draw_edit_ghost)
            self._far_depth(ent)
            return
        b = ent["batch"]
        if (style or cfg.ghost_style) == 'WIRE':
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



    # ---- v2: the edit ghost: the PART of the rig that belongs to the path being edited, at the frame of the handle
    def edit_items(self, rt, cfg):
        """[(spec, frame, alpha)] to draw. v3: AT MOST ONE ghost at full strength plus one fading out (EditGhost), never one per hovered dot.
        While a gesture runs it is the gesture's own ghost (the session's current frame, alpha 1, no fade, no duplicate); otherwise the settled
        hover ghost and the one crossfading out; with 'On Selected Keys' and nothing else up, the most recently selected key (one, not all)."""
        from . import mv_edit as E
        mode = getattr(cfg, "edit_ghost", 'OFF')
        if mode == 'OFF' or not cfg.paths_on or not getattr(cfg, "path_edit", False):
            return []
        out = []
        playing = rt.edit is None and rt.playing()              # REVIEW4: no hover ghost during playback (see Runtime.tick); On Selected Keys stays
        for sk, f, al in ([] if playing else rt.eg.items(drag_point=rt.drag_point())):
            sp = E.spec_of_key(rt, sk)
            if sp is not None:
                out.append((sp, f, al))
        if mode == 'SELECTED' and not out and rt.last_selected is not None:
            sp = E.spec_of_key(rt, rt.last_selected[0])
            if sp is not None and int(rt.last_selected[1]) in rt.sel.get(sp.key, ()):
                out.append((sp, int(rt.last_selected[1]), 1.0))
        return out

    def draw_edit_ghost(self, rt, scene, cfg):
        """The edit ghost: SOLID only, drawn last and ON TOP of the character and every onion skin, so it only occludes itself (the animator
        wanted the ghost always readable; the v3 fixed 4 cm bias let an onion skin more than 4 cm nearer cover it). REVIEW6: done with a depth
        reset under its own silhouette (pass 1), not by clearing the whole depth buffer as v4 did. When the mesh of the wanted frame is not
        filled yet the previous ghost frame stays drawn for at most HOLD_MAX_S (no blank, no flash to bone lines)."""
        items = self.edit_items(rt, cfg)
        last = self.__dict__.setdefault("_ghost_last", {})        # spec key -> (last drawn frame, time its successor was first missing)
        if not items:
            last.clear()                                          # REVIEW6: leaving the path drops the held ghost (it was kept for good, see below)
            return
        col = TH.gizmo('gizmo_primary')
        gpu.state.blend_set('ALPHA')
        gpu.state.depth_test_set('LESS_EQUAL')
        # REVIEW6: which frame each part shows. A bone part whose mesh frame is not filled yet shows the previous frame, but only for
        # HOLD_MAX_S: v4 held it for good, so a frame that never fills (a topology-changing modifier, a refused fill) showed the ghost of
        # another frame at the hovered dot for as long as the mouse stayed, and an old frame came back when the same path was hovered later.
        now = time.perf_counter()
        plan = []
        for sp, f, al in items:
            ff = f
            if sp.kind == 'BONE':
                if self._bone_part_ready(rt, sp, f):
                    last[sp.key] = (f, None)
                else:
                    ent = last.get(sp.key)
                    ff = None
                    if ent is not None:
                        if ent[1] is None:
                            ent = last[sp.key] = (ent[0], now)
                        if now - ent[1] < self.HOLD_MAX_S:
                            ff = ent[0]
                    if ff is None:
                        ff = f                                    # nothing to hold: draw what the frame has (bone lines without a mesh, else nothing)
            plan.append((sp, ff, al))
        # REVIEW6: "on top" without clearing the shared depth buffer. v4 cleared the WHOLE depth buffer of the viewport inside this POST_VIEW
        # callback (gpu.state.active_framebuffer_get().clear(depth=1.0)); everything drawn after it in the same redraw lost the scene's
        # depth: the 3D gizmos of groups with WM_GIZMOGROUPTYPE_DEPTH_3D (draw_context.cc drw_callbacks_post_scene_view3d -> DRW_draw_gizmo_3d,
        # wm_gizmo_map.cc gizmos_draw_list), other add-ons' POST_VIEW handlers that depth-test, and the 3D gizmo hit test and NDOF orbit,
        # which read the viewport depth texture of the last redraw (wm_gizmo_map.cc gizmo_find_intersected_3d, view3d_navigate_view_ndof.cc).
        # Instead, pass 1 pushes the depth to the far plane under the ghost's own silhouette only (depth test ALWAYS, colour off, a projection
        # that puts every vertex at the far plane); pass 2 is the old pre-pass + colour. The ghost shows exactly as with the clear (it only
        # occludes itself) and the scene's depth outside the ghost is untouched (both proven offscreen: review d1_depth.py).
        self._reset_pass = True
        try:
            for sp, f, al in plan:
                try:
                    if sp.kind == 'BONE':
                        self._edit_part_bone(rt, sp, f, None, cfg)
                    else:
                        self._edit_part_object(rt, sp, f, None, cfg)
                except Exception:   # one failing edit-ghost part must not stop the other drawings; kept for the error text
                    ERR["part"] = traceback.format_exc()
        finally:
            self._reset_pass = False
            gpu.state.color_mask_set(True, True, True, True)
            gpu.state.depth_test_set('LESS_EQUAL')
        for sp, f, al in plan:
            rgba = (col[0], col[1], col[2], 0.6 * al)             # the fade only scales the alpha
            try:
                if sp.kind == 'BONE':
                    self._edit_part_bone(rt, sp, f, rgba, cfg)
                else:
                    self._edit_part_object(rt, sp, f, rgba, cfg)
            except Exception:   # one failing edit-ghost part must not stop the other drawings; kept for the error text
                ERR["part"] = traceback.format_exc()
        gpu.state.blend_set('NONE')
        gpu.state.depth_test_set('NONE')
        gpu.state.depth_mask_set(True)

    HOLD_MAX_S = 0.5            # REVIEW6: the longest the previous edit ghost stands in for a frame whose mesh is not filled yet

    def _bone_part_ready(self, rt, sp, f):
        """REVIEW6: True when _edit_part_bone can draw frame f (a mesh of the character is filled there, or the character has no mesh)"""
        cache = rt.cache
        a = cache.arms.get(sp.owner)
        if a is None or f not in a.mats:
            return False
        meshes = cache.mesh_arms.get(sp.owner, [])
        return not meshes or any(f in cache.meshes[mn].pos and cache.meshes[mn].valid.get(f, False) for mn in meshes)

    def _far_depth(self, ent):
        """REVIEW6: pass 1 of the edit ghost: write a depth at the far plane where this batch covers the view (colour off, test ALWAYS), so
        the ghost's own pre-pass is not hidden by the scene there and nothing outside the silhouette changes"""
        from mathutils import Matrix
        far = Matrix(((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 0.999999), (0, 0, 0, 1)))   # clip z = 0.999999 w: depth just in front of the far plane
        gpu.state.color_mask_set(False, False, False, False)
        gpu.state.depth_mask_set(True)
        gpu.state.depth_test_set('ALWAYS')
        sh = shader('ghost')
        if sh == "FLAT":
            sh = shader('flat')
            gpu.matrix.push_projection()
            try:
                gpu.matrix.load_projection_matrix(far @ gpu.matrix.get_projection_matrix())
                sh.bind()
                sh.uniform_float("color", (0.0, 0.0, 0.0, 0.0))
                ent["batch"].draw(sh)
            finally:
                gpu.matrix.pop_projection()
        else:
            sh.bind()
            sh.uniform_float("mvp", far @ mvp_matrix())
            sh.uniform_float("tint", (0.0, 0.0, 0.0, 0.0))
            sh.uniform_float("bias", 0.0)
            ent["batch"].draw(sh)
        gpu.state.color_mask_set(True, True, True, True)
        gpu.state.depth_test_set('LESS_EQUAL')

    def _edit_part_bone(self, rt, sp, f, rgba, cfg):
        """Bone path: the mesh weighted to this bone and its dependents (part mask), solid. Falls back to the bone lines of the sub-chain only
        when the character has no mesh at all; when the mesh of this frame is merely not filled yet nothing is drawn (the ghost holds, it does not
        flicker between mesh and lines)."""
        cache = rt.cache
        a = cache.arms.get(sp.owner)
        if a is None or f not in a.mats:
            return
        meshes = cache.mesh_arms.get(sp.owner, [])
        drew = False
        for mn in meshes:
            mc = cache.meshes[mn]
            if f not in mc.pos or not mc.valid.get(f, False):
                continue
            ob = bpy.data.objects.get(mn)
            sub = rt.part_mask(mc, ob, a, [sp.bone])
            ssig = hash(sub.tobytes()) if sub is not None else 0
            key = (mn, f, 'SOLID', ssig)
            ent = self.batches.get(key)
            if ent is None or ent["ver"] != mc.ver.get(f):
                ent = self._build(mc, None, f, 'SOLID', sub, a)
                ent["ver"] = mc.ver.get(f)
                self.batches[key] = ent
            self.used.add(key)
            self.bias = 0.0                                       # v4: no bias: the depth under the edit ghost was reset in pass 1 (REVIEW6)
            self._draw_one(ent, cfg, rgba, 'SOLID')
            drew = True
        if not meshes and not getattr(self, "_reset_pass", False):   # no mesh at all: the bones of the sub-chain as lines (REVIEW6: not in pass 1)
            idx = a.closure(a.bidx[sp.bone])
            m = a.mats[f][idx]
            head = m[:, :3, 3]
            tip = head + m[:, :3, 1] * a.length[idx][:, None]
            seg = np.empty((len(head) * 2, 3), np.float32)
            seg[0::2], seg[1::2] = head, tip
            sh = shader('flat')
            b = batch_for_shader(sh, 'LINES', {"pos": seg})
            sh.bind()
            sh.uniform_float("color", (rgba[0], rgba[1], rgba[2], min(1.0, rgba[3] * 1.58)))
            gpu.state.line_width_set(3.0 * TH.scale())
            gpu.state.depth_test_set('NONE')
            b.draw(sh)
            gpu.state.depth_test_set('LESS_EQUAL')
        return drew or not meshes

    def obj_local_batch(self, ob):
        """the object's own mesh in its local space, built once per mesh (a rigid object: only its matrix changes with the frame)"""
        me = ob.data
        key = ("__obj__", ob.name, me.name, len(me.vertices), len(me.polygons))
        ent = self.batches.get(key)
        if ent is not None:
            return ent
        try:                                                      # v3: the EVALUATED mesh once (a rigid object with a subdivision still looks right)
            me_eval = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
            if len(me_eval.vertices):
                me = me_eval
        except Exception:   # no depsgraph (background, stand-in): the original mesh
            pass
        n = len(me.vertices)
        co = np.empty(n * 3, np.float32)
        me.vertices.foreach_get("co", co)
        pos = co.reshape(-1, 3)
        me.calc_loop_triangles()
        nt = len(me.loop_triangles)
        tri = np.empty(nt * 3, np.int32)
        me.loop_triangles.foreach_get("vertices", tri)
        tris = tri.reshape(-1, 3)
        ne = len(me.edges)
        ed = np.empty(ne * 2, np.int32)
        me.edges.foreach_get("vertices", ed)
        sh = vertex_shade(pos, tris) if nt else np.ones(n, np.float32)
        fmt = gpu.types.GPUVertFormat()
        fmt.attr_add(id="pos", comp_type='F32', len=3, fetch_mode='FLOAT')
        fmt.attr_add(id="shade", comp_type='F32', len=1, fetch_mode='FLOAT')
        vbo = gpu.types.GPUVertBuf(fmt, len=n)
        vbo.attr_fill(id="pos", data=pos)
        vbo.attr_fill(id="shade", data=sh)
        solid = gpu.types.GPUBatch(type='TRIS', buf=vbo, elem=gpu.types.GPUIndexBuf(type='TRIS', seq=tris))
        vbo2 = gpu.types.GPUVertBuf(_fmt_pos(), len=n)
        vbo2.attr_fill(id="pos", data=pos)
        wire = gpu.types.GPUBatch(type='LINES', buf=vbo2, elem=gpu.types.GPUIndexBuf(type='LINES', seq=ed.reshape(-1, 2)))
        ent = dict(ver=0, batch=solid, wire=wire, nbytes=pos.nbytes + tris.nbytes, tris=nt, verts=n)
        self.batches[key] = ent
        self.used.add(key)
        return ent

    def _edit_part_object(self, rt, sp, f, rgba, cfg):
        """Object path: the object's own mesh (REVIEW4: the EVALUATED mesh of the current frame since v3, modifiers included, built once;
        only its matrix changes with the frame, so a deforming object shows its current shape), or a small axis cross for non-mesh objects."""
        o = rt.cache.objs.get(sp.owner)
        ob = bpy.data.objects.get(sp.owner)
        if o is None or ob is None or f not in o.mats:
            return
        Mf = o.mats[f]
        if ob.type == 'MESH' and len(ob.data.vertices):
            ent = self.obj_local_batch(ob)
            self.used.add(("__obj__", ob.name, ob.data.name, len(ob.data.vertices), len(ob.data.polygons)))
            self.bias = 0.0
            from mathutils import Matrix
            mm = Matrix([list(map(float, r)) for r in Mf])
            gpu.matrix.push()
            gpu.matrix.multiply_matrix(mm)
            try:
                self._draw_one(ent, cfg, rgba, 'SOLID')
            finally:
                gpu.matrix.pop()
        elif not getattr(self, "_reset_pass", False):              # not a mesh: a small axis cross at the object (REVIEW6: not in pass 1)
            r = 0.15 * float(max(ob.empty_display_size if ob.type == 'EMPTY' else 1.0, 0.2))
            c = Mf[:3, 3]
            ax = Mf[:3, :3]
            seg = []
            for i in range(3):
                seg += [c - ax[:, i] * r, c + ax[:, i] * r]
            sh = shader('flat')
            b = batch_for_shader(sh, 'LINES', {"pos": np.array(seg, np.float32)})
            sh.bind()
            sh.uniform_float("color", (rgba[0], rgba[1], rgba[2], min(1.0, rgba[3] * 1.58)))
            gpu.state.line_width_set(3.0 * TH.scale())
            gpu.state.depth_test_set('NONE')
            b.draw(sh)


def view_bias_at(c, metres=0.01):
    """same as view_bias for a world point c"""
    try:
        pm = gpu.matrix.get_projection_matrix()
        if abs(pm[3][3]) > 0.5:
            return metres * abs(pm[2][2])
        vc = gpu.matrix.get_model_view_matrix() @ __import__("mathutils").Vector((float(c[0]), float(c[1]), float(c[2]), 1.0))
        d = max(abs(vc[2]), 1e-3)
        return metres * abs(pm[2][3]) / (d * d)
    except Exception:   # no gpu matrices (nothing is being drawn): the old fixed bias, the ghost is still usable
        return 0.0006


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
    except Exception:   # character not cached yet: the old fixed bias
        return 0.0006


def _fmt_pos():
    f = gpu.types.GPUVertFormat()
    f.attr_add(id="pos", comp_type='F32', len=3, fetch_mode='FLOAT')
    return f


# ---------------------------------------------------------------------------------------------------------------------
class PathLayer:
    """Per-path drawing data (line, ticks, dots) rebuilt only when the path's cache revision, range, colour mode or the view direction (for ticks) change."""
    def __init__(self):
        self.items = {}        # spec.key -> dict(sig, pd, batches...)
        self.view_dir = np.array([0, 1, 0], np.float32)
        self.last_specs = []

    def clear(self):
        self.items.clear()

    TICK_DIRS = 6              # REVIEW4: tick batches kept per path (one per view direction: quad view needs four)

    def _ticks_for(self, it, view_dir, tick_len, vkey):
        """REVIEW4: the tick batch of this path for this view direction, built once per direction; it["ticks"] is the one to draw now"""
        tb = it.setdefault("ticks_by", {})
        if vkey not in tb:
            tk = P.tick_segments(it["pd"], view_dir, tick_len)
            tb[vkey] = batch_for_shader(shader('line'), 'LINES', {"pos": tk, "color": P.tick_colors(it["pd"])}) if len(tk) else None
            STATS["tick_built"] = STATS.get("tick_built", 0) + 1
            while len(tb) > self.TICK_DIRS:
                tb.pop(next(iter(tb)))
        b = tb[vkey]
        if b is None:
            it.pop("ticks", None)
        else:
            it["ticks"] = b

    def _rev(self, rt, spec):
        c = rt.cache
        if spec.kind == 'BONE':
            return c.arms[spec.owner].rev if spec.owner in c.arms else -1
        return c.objs[spec.owner].rev if spec.owner in c.objs else -1

    def refresh(self, rt, scene, cfg, specs, view_dir, tick_len):
        """rebuild the data and batches of the paths whose cache part changed. REVIEW4: the spacing ticks are kept per view direction
        (TICK_DIRS buckets of about 3 degrees) and are the only thing rebuilt for a new direction. Before, a turn of more than 3 degrees
        rebuilt the WHOLE path, and two 3D views looking from different sides (the Animation workspace, quad view) took turns: every
        redraw of either rebuilt every path and invalidated the pick cache (measured: Rigify, 222 paths, 96.9 ms per redraw instead of
        11.2 ms; the walk, 25 paths, 15.5 ms instead of 3.8 ms)."""
        t0 = time.perf_counter()
        live = set()
        vkey = tuple(int(x) for x in np.round(np.asarray(view_dir, np.float64) * 20.0))
        spin_on = getattr(cfg, "spin_mode", 'OFF') != 'OFF'              # v4: Spin Trails: nothing at all is built or hashed while Off
        spin_keys = self._spin_paths(rt, specs) if spin_on else set()
        playing = spin_on and rt.playing()
        for sp in specs:
            live.add(sp.key)
            ob = bpy.data.objects.get(sp.owner)
            if ob is None:
                continue
            f0, f1, st = P.path_range_for(rt.cache, cfg, scene, sp, ob)
            # REVIEW6: the spin trails are no longer part of the path's sig. v4 put the focus (the current frame when nothing is hovered or
            # selected) into it, so with Fade or Around Edit every frame change rebuilt EVERY path (line, dots, ticks) and its trails:
            # measured on Rigify, 222 paths, a frame change + redraw took 164 ms (Axes) / 184 ms (Box) instead of 12 ms (review f_cost), and a
            # hover along a path rebuilt that whole path at every dot. Now only the trail batch is rebuilt (spin_sig below).
            sig = (self._rev(rt, sp), f0, f1, st, cfg.color_mode, round(cfg.speed_scale, 5), cfg.show_ticks, round(getattr(cfg, "path_opacity", 1.0), 3))
            it = self.items.get(sp.key)
            if it is not None and it["sig"] == sig:
                if cfg.show_ticks:
                    self._ticks_for(it, view_dir, tick_len, vkey)
                self._refresh_spin(rt, sp, scene, cfg, ob, it, sp.key in spin_keys, playing)
                continue
            pd = P.build_path(rt.cache, sp, f0, f1, st, cfg, scene)
            if pd is None:
                continue
            op = float(getattr(cfg, "path_opacity", 1.0))             # v3: Opacity of the whole path (line, dots, ticks, keys)
            if op < 0.999:
                pd.colors = pd.colors.copy()
                pd.colors[:, 3] *= op
            new = dict(sig=sig, pd=pd, ticks_by={})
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
                self._ticks_for(new, view_dir, tick_len, vkey)
            new["nbytes"] = ln.nbytes + lc.nbytes + pa["plain"][0].nbytes * 2 + pa["keys"][0].nbytes * 2
            self.items[sp.key] = new
            STATS["path_built"] += 1
            self._refresh_spin(rt, sp, scene, cfg, ob, new, sp.key in spin_keys, False)
        self.view_dir = np.asarray(view_dir, np.float32).copy()
        for k in [k for k in self.items if k not in live]:
            del self.items[k]
        self.last_specs = specs
        STATS["path_build_ms"] += (time.perf_counter() - t0) * 1e3
        STATS["path_points"] = sum(int(it["pd"].have.sum()) for it in self.items.values())
        STATS["path_bytes"] = sum(it["nbytes"] for it in self.items.values())

    SPIN_MAX_PATHS = 24         # REVIEW6: trails on at most this many paths (the dragged / hovered path first, then the order of the paths)

    def _spin_paths(self, rt, specs):
        """REVIEW6: the keys of the paths that get Spin Trails. v4 drew them on every path: Rigify with every bone selected, Whole Path, was
        29 ms per redraw instead of 11 and 1.7 / 4.5 MB of lines (Axes / Box), a faint tangle nobody can read. The dragged and the hovered path
        come first so the one you work on always has them."""
        first = [k for k in (getattr(rt.edit, "spec", None), getattr(rt.hover, "spec", None)) if k is not None]
        order = [s.key for s in first] + [s.key for s in specs]
        out = []
        for k in order:
            if k not in out:
                out.append(k)
            if len(out) >= self.SPIN_MAX_PATHS:
                break
        return set(out)

    def _refresh_spin(self, rt, sp, scene, cfg, ob, it, wanted, playing):
        """REVIEW6: (re)build the trail batch of one path only when its own sig changed: the path's sig, the spin settings, the Around Edit section
        and, with Fade, the focus frame. During playback a built trail is kept as it is (the focus would change every frame); it follows the
        playhead again when playback stops."""
        if not wanted:
            it.pop("spin", None)
            it.pop("spin_sig", None)
            it.pop("marks", None)
            return
        if playing and "spin_sig" in it and it["spin_sig"][0] == it["sig"]:
            return
        focus = rt.spin_focus(sp, scene)
        keys = C.key_frames_of_bone(rt.cache.arms[sp.owner], sp.bone) if sp.kind == 'BONE' else C.key_frames_of_object(rt.cache.objs[sp.owner])
        sect = P.spin_section(keys, focus) if cfg.spin_range == 'EDIT' else None
        ssig = (it["sig"], cfg.spin_mode, round(cfg.spin_size, 3), cfg.spin_range, cfg.spin_step, cfg.spin_fade, round(cfg.spin_opacity, 3), sect,
                focus if cfg.spin_fade else None)
        if it.get("spin_sig") == ssig:
            return
        t_s = time.perf_counter()
        it["spin"] = self._build_spin(rt, sp, it["pd"], cfg, ob, focus, keys)
        it["spin_sig"] = ssig
        STATS["spin_build_ms"] = STATS.get("spin_build_ms", 0.0) + (time.perf_counter() - t_s) * 1e3

    def _build_spin(self, rt, sp, pd, cfg, ob, focus, keys):
        """the trail polylines of one path as ONE batch (per-vertex colour with alpha): three axis lines (theme axis colours) or eight box corner lines
        (the path's colour at that frame). Built by _refresh_spin when its spin_sig changes (REVIEW6: v4 said "only when the path is
        rebuilt or the section changes", but the focus frame was in the path sig: every frame change rebuilt every path)."""
        d = P.build_spin(rt.cache, sp, pd, cfg, ob, focus, keys)
        if d is None:
            return None
        fr, n = d["frames"], len(d["frames"])
        op = float(cfg.spin_opacity) * float(getattr(cfg, "path_opacity", 1.0))
        if cfg.spin_fade:
            span = max(1.0, float(np.abs(fr - focus).max()))
            fade = 1.0 - 0.85 * np.abs(fr - focus) / span
        else:
            fade = np.ones(n)
        lines = d["A"] if cfg.spin_mode == 'AXES' else d["B"]
        cols = TH.axis_colors() if cfg.spin_mode == 'AXES' else None
        idx = np.searchsorted(pd.frames, fr)
        pos, col = [], []
        for k in range(len(lines)):
            pts = np.asarray(lines[k], np.float32)
            rgb = np.tile(np.array(cols[k], np.float32), (n, 1)) if cols else pd.colors[np.clip(idx, 0, len(pd.colors) - 1)][:, :3]
            rgba = np.concatenate([rgb, (op * fade)[:, None]], 1).astype(np.float32)
            pos.append(np.stack([pts[:-1], pts[1:]], 1).reshape(-1, 3))
            col.append(np.stack([rgba[:-1], rgba[1:]], 1).reshape(-1, 4))
        b = batch_for_shader(shader('line'), 'LINES', {"pos": np.concatenate(pos), "color": np.concatenate(col)})
        STATS["spin_batches"] = STATS.get("spin_batches", 0) + 1
        return b

    def _spin_marks(self, rt, sp, scene, cfg, it, sc, vp):
        """the axis cross (three short solid lines) or the box (thin wire) at the current frame and at the focus frame, so the trails can be read"""
        ob = bpy.data.objects.get(sp.owner)
        cache = rt.cache
        cur = int(scene.frame_current)
        focus = rt.spin_focus(sp, scene)
        frames = [f for f in dict.fromkeys([cur, focus]) if (f in cache.arms[sp.owner].mats if sp.kind == 'BONE' else f in cache.objs[sp.owner].mats)]
        if not frames or ob is None:
            return
        # REVIEW6: the marks are kept until the frame, the focus, the path or a setting changes. v4 recomputed spin_geometry for every path at
        # every redraw (Rigify, 222 paths: 13 ms of each redraw while nothing moved, review f_cost).
        mkey = (it["sig"], tuple(frames), cfg.spin_mode, round(cfg.spin_size, 3), round(cfg.spin_opacity, 3), round(float(getattr(cfg, "path_opacity", 1.0)), 3))
        mk = it.get("marks")
        if mk is not None and mk[0] == mkey:
            if mk[1] is not None:
                self._poly(mk[1], vp, 1.0 * cfg.line_width * 0.5 * sc * 1.4)
            return
        Pp, A, Bx = P.spin_geometry(cache, sp, ob, frames, cfg)     # may raise while a frame is filling: then nothing is kept, retried next redraw
        op = min(1.0, float(cfg.spin_opacity) * 3.0) * float(getattr(cfg, "path_opacity", 1.0))
        pos, col = [], []
        if cfg.spin_mode == 'AXES':
            for k, c in enumerate(TH.axis_colors()):
                for i in range(len(frames)):
                    pos += [Pp[i], A[k][i]]
                    col += [(c[0], c[1], c[2], op)] * 2
        else:
            for i in range(len(frames)):
                for a_, b_ in P.BOX_EDGES:
                    pos += [Bx[a_][i], Bx[b_][i]]
                    col += [(0.9, 0.9, 0.95, op)] * 2
        if pos:
            b = batch_for_shader(shader('line'), 'LINES', {"pos": np.array(pos, np.float32), "color": np.array(col, np.float32)})
            it["marks"] = (mkey, b)
            self._poly(b, vp, 1.0 * cfg.line_width * 0.5 * sc * 1.4)
        else:
            it["marks"] = (mkey, None)

    def _dots(self, pos, rgba, size):
        if len(pos) == 0:
            return
        pt = shader('point')
        b = batch_for_shader(pt, 'POINTS', {"pos": np.asarray(pos, np.float32).reshape(-1, 3), "color": np.asarray(rgba, np.float32).reshape(-1, 4)})
        gpu.state.point_size_set(max(1.0, float(size)))
        pt.bind()
        b.draw(pt)

    def draw(self, rt, scene, cfg, vp):
        """frame dots (path colour, small), tick marks, the path line, then key points, tangent handles and the hover / drag highlight.
        Every colour and size comes from the theme and the preferences (mv_theme)."""
        from . import mv_edit as E
        t0 = time.perf_counter()
        gpu.state.blend_set('ALPHA')
        gpu.state.depth_test_set('NONE')
        cur = scene.frame_current
        sc = TH.scale()
        edit_on = bool(getattr(cfg, "path_edit", False)) and _handles_live(cfg)      # REVIEW2: no tangent handles where they cannot be grabbed
        spin_ms = 0.0
        for sp in self.last_specs:
            it = self.items.get(sp.key)
            if it is None:
                continue
            if getattr(cfg, "spin_mode", 'OFF') != 'OFF' and "spin_sig" in it:   # v4: under the path line and the handles; never clickable, no hit target
                t_d = time.perf_counter()
                if it.get("spin") is not None:
                    self._poly(it["spin"], vp, max(0.5, cfg.line_width * 0.5) * sc)
                try:
                    self._spin_marks(rt, sp, scene, cfg, it, sc, vp)
                except Exception:   # a frame that is not cached yet (while filling): the marks come with the next redraw
                    pass
                STATS["spin_draw_ms"] = spin_ms = spin_ms + (time.perf_counter() - t_d) * 1e3   # REVIEW6: summed over the paths (v4 kept the last path's)
            if "ticks" in it and cfg.show_ticks:
                self._poly(it["ticks"], vp, 1.2 * sc)
            if "line" in it and getattr(cfg, "show_lines", True):          # v3: Lines off keeps the dots
                self._poly(it["line"], vp, cfg.line_width * sc)
            if "plain" in it and getattr(cfg, "show_frame_dots", True):    # v3: Frame Dots off (they are then not clickable either, see mv_edit.pick)
                gpu.state.point_size_set(TH.frame_dot_size() * sc)
                pt = shader('point')
                pt.bind()
                it["plain"].draw(pt)
        hov, edit = rt.hover, rt.edit
        for sp in self.last_specs:
            it = self.items.get(sp.key)
            if it is None:
                continue
            pd = it["pd"]
            ksel = rt.sel.get(sp.key, ())
            ki = np.nonzero(pd.iskey & pd.have)[0] if getattr(cfg, "show_keys", True) else np.zeros(0, np.int64)     # v3: Keyframes off
            op = float(getattr(cfg, "path_opacity", 1.0))
            # the current frame: a halo under everything (the playhead dot is plain white where it is not a key)
            i = np.nonzero((pd.frames == cur) & pd.have)[0]
            if len(i) and P.is_pinned(rt.pins, sp):          # a pinned path shows a ring at the playhead: that is why it is still here
                g2 = TH.gizmo('gizmo_secondary')
                self._dots(pd.pos[i], [[g2[0], g2[1], g2[2], 1.0]], (TH.key_dot(False)[1] + 9.0) * sc)
            if len(i):
                big = (TH.key_dot(False)[1] if pd.iskey[i[0]] else TH.frame_dot_size()) + 4.0
                cc = TH.current_frame_color()
                self._dots(pd.pos[i], [[cc[0], cc[1], cc[2], 1.0]], big * sc)
            # highlight under the dot: hover (gizmo_hi), dragged (gizmo_primary), a frame dot being slipped (gizmo_secondary)
            hl = []
            if edit is not None and edit.spec.key == sp.key:
                f_e = int(edit.cur_frame) if edit.kind == E.KEY_SLIP_TIME else int(edit.frame)
                if edit.kind == E.SPACING_SLIP:
                    hl.append((f_e, TH.gizmo('gizmo_secondary'), TH.frame_dot_size() + 5.0, 1.0))
                elif edit.kind != E.HANDLE_MOVE:
                    hl.append((f_e, TH.gizmo('gizmo_primary'), TH.key_dot(False)[1] + 5.0, 1.0))
            else:                                                    # hover highlight: fades in and out (mv_fade), never pops
                for fk in rt.fades.keys('hl'):
                    _fam, sk, kind, ff, _side = fk
                    a_ = rt.fades.alpha(fk)
                    if sk == sp.key and kind in (E.KEY, E.FRAME) and a_ > 0.01:
                        hl.append((int(ff), TH.gizmo('gizmo_hi'), (TH.key_dot(False)[1] if kind == E.KEY else TH.frame_dot_size()) + 5.0, a_))
            for f, c, size, al in hl:
                j = np.nonzero((pd.frames == f) & pd.have)[0]
                if len(j):
                    self._dots(pd.pos[j], [[c[0], c[1], c[2], al]], size * sc)
            if len(ki):
                sel = np.array([int(pd.frames[k]) in ksel for k in ki], bool)
                osz = TH.key_dot(False)[1]
                oc = TH.OUTLINE
                # REVIEW4: a display-only path (a pin outside its mode, the head of a connected bone) drew its keys exactly like an editable
                # one, so a click on them "did nothing": keys of such a path are drawn without the light outline and at half strength
                if not E.path_editable(rt, sp):
                    op = op * 0.5
                else:
                    self._dots(pd.pos[ki], np.tile([oc[0], oc[1], oc[2], op], (len(ki), 1)), (osz + 2.0) * sc)      # 1 px light outline: the unselected colour is black
                for state in (False, True):
                    m = sel == state
                    if m.any():
                        c, size = TH.key_dot(state)
                        self._dots(pd.pos[ki][m], np.tile([c[0], c[1], c[2], op], (int(m.sum()), 1)), size * sc)
        # tangent handles of the selected keys and of the hovered one
        if edit_on:
            lines, lcol, hpos, hcol, hsize = [], [], [], [], []
            for sp, f in E.visible_handle_keys(rt):
                if E.handles_allowed(rt, sp):
                    continue
                hm = E.handle_model_for(rt, sp, f)
                if hm is None:
                    continue
                selected = int(f) in rt.sel.get(sp.key, ())
                ha = E.handle_alpha(rt, sp, f)                       # 1.0 for selected / dragged keys, else the hover fade
                if ha <= 0.01:
                    continue
                for side, ht in (('L', hm["types"][0]), ('R', hm["types"][1])):
                    lc = TH.handle_color(ht, selected)
                    dc, ds = TH.handle_dot(selected)
                    pos = hm[side]
                    lines += [hm["key"], pos]
                    lcol += [(lc[0], lc[1], lc[2], ha)] * 2
                    drag = edit is not None and edit.kind == E.HANDLE_MOVE and edit.spec.key == sp.key and edit.frame == f and edit.side == side
                    over = rt.fades.alpha(('hl', sp.key, E.HANDLE_L if side == 'L' else E.HANDLE_R, int(f), side))
                    if drag or over > 0.01:
                        g = TH.gizmo('gizmo_primary' if drag else 'gizmo_hi')
                        hpos.append(pos); hcol.append((g[0], g[1], g[2], 1.0 if drag else over * ha)); hsize.append((ds + 6.0) * sc)
                    hpos.append(pos); hcol.append((TH.OUTLINE[0], TH.OUTLINE[1], TH.OUTLINE[2], ha)); hsize.append((ds + 2.0) * sc)
                    hpos.append(pos); hcol.append((dc[0], dc[1], dc[2], ha)); hsize.append(ds * sc)
            if lines:
                b = batch_for_shader(shader('line'), 'LINES', {"pos": np.array(lines, np.float32), "color": np.array(lcol, np.float32)})
                self._poly(b, vp, 1.6 * sc)
            if hpos:
                by_size = {}
                for p_, c_, s_ in zip(hpos, hcol, hsize):
                    by_size.setdefault(round(s_, 2), []).append((p_, c_))
                for s_ in sorted(by_size, reverse=True):                     # big first (highlight ring), the dot itself last
                    pp, cc2 = zip(*by_size[s_])
                    self._dots(np.array(pp, np.float32), np.array(cc2, np.float32), s_)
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
        """POST_VIEW callback: ghosts, edit ghost, paths. Guarded: one traceback is kept and shown as red text; GPU state is always restored in finally."""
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
            if cfg.ghost_on and rt.fades.keys("subj"):
                self.ghosts.draw(rt, sc, cfg, vp[2], vp[3])
            if cfg.paths_on and rt.cache.arms or cfg.paths_on and rt.cache.objs:
                self.ghosts.draw_edit_ghost(rt, sc, cfg)           # v2: the part of the rig the hovered / dragged handle belongs to
            if cfg.paths_on:
                mv = gpu.matrix.get_model_view_matrix()
                vd = -np.array([mv[2][0], mv[2][1], mv[2][2]], np.float32)
                vd /= max(1e-9, np.linalg.norm(vd))
                specs = rt.specs
                tick_len = self._tick_len(specs, vp)
                self.paths.refresh(rt, sc, cfg, specs, vd, tick_len)
                self.paths.draw(rt, sc, cfg, vp)
        except Exception:   # drawing must never raise into Blender: keep the first traceback for the red error text
            ERR["text"] = ERR["text"] or traceback.format_exc()
            ERR["count"] += 1
            _log_draw_error()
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
            except Exception:   # state reset is best effort; the viewport is being torn down
                pass

    def _tick_len(self, specs, vp):
        """Length of a spacing tick in world units so it is about 5 px at UI scale 1 (and follows the UI scale): in orthographic views the tick must not
        grow with depth."""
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
                return float(5.0 * TH.scale() * 2.0 / (proj[1][1] * max(1, vp[3])))
            return float(5.0 * TH.scale() * 2.0 * dist / (proj[1][1] * max(1, vp[3])))        # about 5 px at UI scale 1; follows the UI scale
        except Exception:   # no matrices (not drawing): a fixed tick length is fine
            return 0.02

    def pixel_cb(self):
        """POST_PIXEL callback: frame numbers and the text near the cursor during a gesture; sizes follow the UI scale."""
        try:
            import blf
            rt = self.rt
            if not rt.active:
                return
            if ERR["text"]:
                blf.size(0, int(round(13 * TH.scale())))
                blf.color(0, 1.0, 0.25, 0.25, 1.0)
                blf.position(0, 14, 40, 0)
                blf.draw(0, "Motion View error (see the system console)")
                return
            cfg = rt.cfg
            if not _overlays_on():                                      # REVIEW: no frame numbers with Overlays off
                return
            if rt.edit_text:                                            # v2: "frame 12 -> 15" near the cursor while a gesture runs
                blf.size(0, int(round(14 * TH.scale())))
                blf.color(0, 1.0, 1.0, 1.0, 1.0)
                blf.position(0, rt.edit_text_pos[0] + 16, rt.edit_text_pos[1] + 14, 0)
                blf.draw(0, rt.edit_text)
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
                blf.size(0, int(round(11 * TH.scale())))
                blf.color(0, 0.95, 0.95, 0.95, 0.9)
                for x, y, t in self.paths.labels(cfg, bpy.context.scene, project):
                    blf.position(0, x, y, 0)
                    blf.draw(0, t)
        except Exception:   # same rule as view_cb: never raise from a draw callback
            ERR["text"] = ERR["text"] or traceback.format_exc()
            ERR["count"] += 1


def _log_draw_error():
    """a caught draw exception goes to the session event log too (v3)"""
    from . import mv_log
    mv_log.log("exception", where="draw", text=ERR["text"])


def _overlays_on():
    """REVIEW: False only when the 3D view being drawn has its Overlays switched off (no space: headless/offscreen, draw)"""
    sd = getattr(bpy.context, "space_data", None)
    ov = getattr(sd, "overlay", None) if sd is not None else None
    return True if ov is None else bool(ov.show_overlays)


def _handles_live(cfg):
    """REVIEW2: the gizmo route follows the header's Gizmos toggle (see mv_gizmo.view_allows): with Gizmos off the tangent handles are
    not drawn either, so nothing on screen looks grabbable that is not"""
    if getattr(cfg, "handles_mode", 'GIZMO') != 'GIZMO':
        return True
    sd = getattr(bpy.context, "space_data", None)
    return True if sd is None else bool(getattr(sd, "show_gizmo", True))


def project_to_region(rv3d, region_w, region_h, p):
    pm = np.array(rv3d.perspective_matrix, np.float32)
    q = np.concatenate([p, np.ones((len(p), 1), np.float32)], 1) @ pm.T
    w = np.where(np.abs(q[:, 3]) < 1e-9, 1e-9, q[:, 3])
    return np.stack([(q[:, 0] / w * 0.5 + 0.5) * region_w, (q[:, 1] / w * 0.5 + 0.5) * region_h], 1), q[:, 3] > 0
