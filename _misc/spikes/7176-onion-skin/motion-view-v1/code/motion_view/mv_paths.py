"""Motion View: path data (Part 3) and the fall-back to Blender's own motion paths. No gpu. bpy + numpy."""
import numpy as np
import bpy
from . import mv_cache as C


class PathSpec:
    """one path to show: a bone head / tip, or an object (camera included)"""
    __slots__ = ("kind", "owner", "bone", "point", "label")

    def __init__(self, kind, owner, bone=None, point='HEAD'):
        self.kind, self.owner, self.bone, self.point = kind, owner, bone, point
        self.label = ("%s:%s.%s" % (owner, bone, point.lower())) if kind == 'BONE' else owner

    @property
    def key(self):
        return (self.kind, self.owner, self.bone, self.point)


# ---------------------------------------------------------------------------------------------------------------------
# settings: Blender's own motion path settings are the source when cfg.use_blender_settings
def viz_for(ob, bone=False):
    """AnimVizMotionPaths for an object, or for the bones of an armature"""
    if bone and ob.type == 'ARMATURE' and ob.pose:
        return ob.pose.animation_visualization.motion_path
    return ob.animation_visualization.motion_path


def path_range(cfg, scene, ob, bone=False):
    """-> (first, last, step) honoring 'around frame' / 'in range' like Blender"""
    cur = scene.frame_current
    if cfg.use_blender_settings and ob is not None:
        v = viz_for(ob, bone)
        if v.type == 'CURRENT_FRAME':
            return cur - v.frame_before, cur + v.frame_after, max(1, v.frame_step)
        return v.frame_start, v.frame_end, max(1, v.frame_step)
    if cfg.path_type == 'CURRENT_FRAME':
        return cur - cfg.frame_before, cur + cfg.frame_after, max(1, cfg.frame_step)
    return cfg.frame_start, cfg.frame_end, max(1, cfg.frame_step)


def point_of_blender(ob):
    """'HEAD' / 'TIP' from Blender's bake_location (HEADS/TAILS)"""
    return 'TIP' if viz_for(ob, True).bake_location == 'TAILS' else 'HEAD'


def push_settings_to_blender(cfg, scene, ob, bone=True):
    """our own settings -> Blender's (so both stay in step when use_blender_settings is switched off)"""
    v = viz_for(ob, bone)
    v.type = cfg.path_type
    v.frame_before, v.frame_after = int(cfg.frame_before), int(cfg.frame_after)
    v.frame_start, v.frame_end, v.frame_step = int(cfg.frame_start), int(cfg.frame_end), int(cfg.frame_step)
    v.show_frame_numbers = bool(cfg.show_numbers)
    v.show_keyframe_highlight = bool(cfg.show_keys)
    if bone:
        v.bake_location = 'TAILS' if cfg.path_bone_point == 'TIP' else 'HEADS'


def pull_settings_from_blender(cfg, ob, bone=True):
    v = viz_for(ob, bone)
    cfg.path_type = v.type
    cfg.frame_before, cfg.frame_after = v.frame_before, v.frame_after
    cfg.frame_start, cfg.frame_end, cfg.frame_step = v.frame_start, v.frame_end, v.frame_step
    cfg.show_numbers = v.show_frame_numbers
    cfg.show_keys = v.show_keyframe_highlight
    if bone and cfg.path_bone_point != 'BOTH':
        cfg.path_bone_point = point_of_blender(ob)


def blender_path(pb_or_ob):
    """Blender's baked path of a pose bone / object as (frame_start, [n,3] world positions) or None"""
    mp = getattr(pb_or_ob, "motion_path", None)
    if mp is None or len(mp.points) == 0:
        return None
    n = len(mp.points)
    a = np.empty(n * 3, np.float32)
    mp.points.foreach_get("co", a)
    return mp.frame_start, a.reshape(-1, 3), mp


def blender_path_bone_point(pb):
    mp = pb.motion_path
    return 'HEAD' if mp.use_bone_head else 'TIP'


def existing_blender_paths(context):
    """list of (label, kind, owner, bone) that already carry a Blender motion path"""
    out = []
    for ob in context.view_layer.objects:
        if ob.motion_path and len(ob.motion_path.points):
            out.append((ob.name, 'OBJ', ob.name, None))
        if ob.type == 'ARMATURE' and ob.pose:
            for pb in ob.pose.bones:
                if pb.motion_path and len(pb.motion_path.points):
                    out.append(("%s:%s" % (ob.name, pb.name), 'BONE', ob.name, pb.name))
    return out


# ---------------------------------------------------------------------------------------------------------------------
def collect_specs(context, cfg, cache, pins=()):
    """which paths are wanted right now. pins = [(armature name, bone name)]; selected bones are added when following the selection"""
    specs, seen = [], set()

    def add(sp):
        if sp.key not in seen:
            seen.add(sp.key)
            specs.append(sp)

    arm_ob = None
    for n in cache.arms:
        arm_ob = bpy.data.objects.get(n)
    names = []
    for pin in pins:
        names.append((pin[0], pin[1], pin[2] if len(pin) > 2 else None))
    if cfg.path_follow_selection:
        for ob in context.selected_objects if context.mode != 'POSE' else [context.object]:
            if ob and ob.type == 'ARMATURE' and ob.pose and context.mode == 'POSE':
                for pb in ob.pose.bones:
                    if pb.select and not pb.bone.hide:
                        names.append((ob.name, pb.name, None))
    for an, bn, one in names:
        a = cache.arms.get(an)
        if a is None or bn not in a.bidx:
            continue
        pts = (one,) if one else (('HEAD', 'TIP') if cfg.path_bone_point == 'BOTH' else (cfg.path_bone_point,))
        for p in pts:
            add(PathSpec('BONE', an, bn, p))
    if cfg.path_objects:
        for ob in context.selected_objects:
            if ob.type != 'ARMATURE' and ob.type != 'MESH' or (ob.type == 'MESH' and ob.name not in cache.meshes):
                add(PathSpec('OBJ', ob.name))
    if cfg.path_camera and context.scene.camera and context.scene.camera.name in cache.objs:
        add(PathSpec('OBJ', context.scene.camera.name))
    return specs


def wanted_objects(context, cfg):
    """objects that need an ObjCache for paths"""
    out = []
    if cfg.path_objects:
        for ob in context.selected_objects:
            if ob.type not in ('ARMATURE',) and not (ob.type == 'MESH' and any(m.type == 'ARMATURE' for m in ob.modifiers)):
                out.append(ob)
    if cfg.path_camera and context.scene.camera:
        out.append(context.scene.camera)
    return out


# ---------------------------------------------------------------------------------------------------------------------
class PathData:
    """the arrays of one path, built from the cache. Rebuilt only when the cache version or the settings key changed."""
    __slots__ = ("spec", "frames", "pos", "have", "keys", "iskey", "speed", "jitter", "colors", "sig", "bbox", "stale")


def build_path(cache, spec, f0, f1, step, cfg, scene):
    fr = np.arange(int(f0), int(f1) + 1, int(step), dtype=np.int32)
    pos = np.full((len(fr), 3), np.nan, np.float32)
    ver = []
    keys = []
    if spec.kind == 'BONE':
        a = cache.arms.get(spec.owner)
        if a is None:
            return None
        bi = a.bidx[spec.bone]
        for i, f in enumerate(fr):
            m = a.mats.get(int(f))
            if m is not None:
                mm = m[bi]
                pos[i] = mm[:3, 3] if spec.point == 'HEAD' else mm[:3, 3] + mm[:3, 1] * a.length[bi]
                ver.append(a.ver.get(int(f), 0))
        keys = C.key_frames_of_bone(a, spec.bone)
    else:
        o = cache.objs.get(spec.owner)
        if o is None:
            return None
        for i, f in enumerate(fr):
            m = o.mats.get(int(f))
            if m is not None:
                pos[i] = m[:3, 3]
                ver.append(o.ver.get(int(f), 0))
        keys = C.key_frames_of_object(o)
    pd = PathData()
    pd.spec, pd.frames, pd.pos = spec, fr, pos
    pd.have = ~np.isnan(pos[:, 0])
    kk = np.round(np.array(keys)).astype(np.int32) if keys else np.zeros(0, np.int32)
    ex = np.abs(np.array(keys) - np.round(np.array(keys))) < 1e-3 if keys else np.zeros(0, bool)
    pd.iskey = np.isin(fr, kk[ex]) if len(kk) else np.zeros(len(fr), bool)
    pd.keys = kk
    pd.speed, pd.jitter = speed_and_jitter(pos, step)
    pd.sig = hash(tuple(ver)) ^ hash((int(f0), int(f1), int(step)))
    pd.colors = colorize(pd, cfg.color_mode, cfg.speed_scale)
    pd.stale = False
    ok = pos[pd.have]
    pd.bbox = (ok.min(0), ok.max(0)) if len(ok) else None
    return pd


def speed_and_jitter(pos, step=1):
    """speed = distance per frame between neighbouring samples; jitter = |second difference| (a smooth arc is near zero)"""
    n = len(pos)
    sp = np.zeros(n, np.float32)
    jt = np.zeros(n, np.float32)
    if n >= 2:
        d = np.linalg.norm(pos[1:] - pos[:-1], axis=1) / float(step)
        sp[1:] = d
        sp[0] = d[0]
        # average the two segments that meet at a sample so the colour belongs to the frame point
        sp[1:-1] = 0.5 * (d[:-1] + d[1:])
    if n >= 3:
        j = np.linalg.norm(pos[2:] - 2 * pos[1:-1] + pos[:-2], axis=1) / float(step * step)
        jt[1:-1] = j
        jt[0], jt[-1] = j[0], j[-1]
    return np.nan_to_num(sp, nan=0.0), np.nan_to_num(jt, nan=0.0)      # frames not cached yet have no position: speed 0 there


_RAMP_SPEED = np.array([[0.20, 0.35, 1.00], [0.10, 0.85, 0.95], [1.00, 0.90, 0.20], [1.00, 0.25, 0.10]], np.float32)   # slow cool -> fast warm
_RAMP_JITTER = np.array([[0.30, 0.85, 0.45], [0.85, 0.90, 0.25], [1.00, 0.55, 0.15], [1.00, 0.10, 0.10]], np.float32)   # even green -> jittery red
_RAMP_NONE = np.array([[0.9, 0.9, 0.9]], np.float32)


def ramp(t, stops):
    t = np.clip(np.nan_to_num(t, nan=0.0), 0.0, 1.0) * (len(stops) - 1)
    i = np.minimum(t.astype(np.int32), len(stops) - 2)
    f = (t - i)[:, None]
    return stops[i] * (1 - f) + stops[i + 1] * f


def norm_scale(v, fixed):
    if fixed and fixed > 0:
        return float(fixed)
    ok = v[np.isfinite(v)]
    return float(np.percentile(ok, 95)) if len(ok) and np.percentile(ok, 95) > 1e-9 else 1.0


def colorize(pd, mode, fixed_scale=0.0):
    n = len(pd.frames)
    rgba = np.ones((n, 4), np.float32)
    if mode == 'SPEED':
        t = pd.speed / norm_scale(pd.speed, fixed_scale)
        rgba[:, :3] = ramp(t, _RAMP_SPEED)
    elif mode == 'JITTER':
        t = pd.jitter / norm_scale(pd.jitter, fixed_scale)
        rgba[:, :3] = ramp(t, _RAMP_JITTER)
    else:
        rgba[:, :3] = (0.85, 0.85, 0.9) if pd.spec.point == 'HEAD' else (0.7, 0.9, 0.7)
    return rgba


def line_segments(pd):
    """vertex arrays for the path as a polyline with per-vertex colour, split where samples are missing -> (pos [m,3], col [m,4]) as LINES pairs"""
    h = pd.have
    idx = np.nonzero(h[:-1] & h[1:])[0]
    a = np.empty((len(idx) * 2, 3), np.float32)
    c = np.empty((len(idx) * 2, 4), np.float32)
    a[0::2], a[1::2] = pd.pos[idx], pd.pos[idx + 1]
    c[0::2], c[1::2] = pd.colors[idx], pd.colors[idx + 1]
    return a, c


def point_arrays(pd):
    """-> dict of (pos, col) for: plain frame points, key points, current-frame point is added by the caller"""
    h = pd.have
    k = pd.iskey & h
    p = h & ~k
    return dict(plain=(pd.pos[p], pd.colors[p]), keys=(pd.pos[k], pd.colors[k]), key_frames=pd.frames[k], plain_frames=pd.frames[p])


def tick_segments(pd, view_dir, length):
    """short segments across the path at each frame point: their spacing reads as timing. view_dir: unit vector from camera into the scene."""
    h = pd.have
    idx = np.nonzero(h)[0]
    if len(idx) < 2:
        return np.zeros((0, 3), np.float32)
    P = pd.pos
    tg = np.zeros_like(P)
    tg[1:-1] = P[2:] - P[:-2]
    tg[0] = P[1] - P[0]
    tg[-1] = P[-1] - P[-2]
    side = np.cross(tg, view_dir[None, :])
    nrm = np.linalg.norm(side, axis=1, keepdims=True)
    side = np.where(nrm > 1e-9, side / np.maximum(nrm, 1e-9), 0)
    a = P[idx] - side[idx] * length
    b = P[idx] + side[idx] * length
    out = np.empty((len(idx) * 2, 3), np.float32)
    out[0::2], out[1::2] = a, b
    return out


def tick_colors(pd):
    idx = np.nonzero(pd.have)[0]
    out = np.empty((len(idx) * 2, 4), np.float32)
    out[0::2] = pd.colors[idx]
    out[1::2] = pd.colors[idx]
    return out


# ---------------------------------------------------------------------------------------------------------------------
# fall-back: take over, bake
class TakeOver:
    """hides Blender's own motion path overlay while our live paths are on; remembers what to give back. Nothing is written to the data."""
    saved = {}

    @classmethod
    def apply(cls, wm=None):
        wm = wm or bpy.context.window_manager
        for win in wm.windows:
            for a in win.screen.areas:
                if a.type == 'VIEW_3D':
                    sp = a.spaces.active
                    if sp.as_pointer() not in cls.saved:
                        cls.saved[sp.as_pointer()] = (sp, sp.overlay.show_motion_paths)
                    sp.overlay.show_motion_paths = False

    @classmethod
    def release(cls):
        for ptr, (sp, v) in list(cls.saved.items()):
            try:
                sp.overlay.show_motion_paths = v
            except Exception:
                pass
        cls.saved.clear()


def bake_to_blender(context, cfg, specs, scene):
    """write our paths into Blender's own motion paths with its operator, same range and heads/tails. Returns a report dict."""
    rep = dict(bones={}, objects=[], calls=0)
    ctx = context
    # REVIEW: remember active object, its mode and the object selection: the bake left the user in Object Mode with another active object
    vl = context.view_layer
    keep_active = vl.objects.active
    keep_mode = keep_active.mode if keep_active else 'OBJECT'
    keep_sel = [(o, o.select_get()) for o in vl.objects]
    by_arm = {}
    for sp in specs:
        if sp.kind == 'BONE':
            by_arm.setdefault(sp.owner, {}).setdefault(sp.point, set()).add(sp.bone)
    for an, pts in by_arm.items():
        ob = bpy.data.objects[an]
        f0, f1, st = path_range(cfg, scene, ob, True)
        for point, bones in pts.items():
            sel_before = {pb.name: pb.select for pb in ob.pose.bones}
            for pb in ob.pose.bones:
                pb.select = pb.name in bones
            v = viz_for(ob, True)
            old = (v.type, v.frame_start, v.frame_end, v.frame_step, v.bake_location)
            v.type, v.frame_start, v.frame_end, v.frame_step = 'RANGE', int(f0), int(f1), int(st)
            v.bake_location = 'TAILS' if point == 'TIP' else 'HEADS'
            prev_obj, prev_mode = context.view_layer.objects.active, ob.mode
            context.view_layer.objects.active = ob
            if ob.mode != 'POSE':
                bpy.ops.object.mode_set(mode='POSE')
            bpy.ops.pose.paths_clear(only_selected=True)       # an existing path keeps its old heads/tails flag: start clean
            bpy.ops.pose.paths_calculate(display_type='RANGE', range='MANUAL', bake_location='TAILS' if point == 'TIP' else 'HEADS')
            rep["calls"] += 1
            rep["bones"].update({b: point for b in bones})
            v.type, v.frame_start, v.frame_end, v.frame_step, v.bake_location = old
            for pb in ob.pose.bones:
                pb.select = sel_before[pb.name]
    objs = [bpy.data.objects[sp.owner] for sp in specs if sp.kind == 'OBJ']
    if objs:
        prev = [(o, o.select_get()) for o in context.view_layer.objects]
        for o in context.view_layer.objects:
            o.select_set(o in objs)
        olds = {}
        for o in objs:                                     # each object has its own motion path settings
            f0, f1, st = path_range(cfg, scene, o, False)
            v = viz_for(o)
            olds[o.name] = (v.type, v.frame_start, v.frame_end, v.frame_step)
            v.type, v.frame_start, v.frame_end, v.frame_step = 'RANGE', int(f0), int(f1), int(st)
        if context.object and context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        bpy.ops.object.paths_clear(only_selected=True)
        bpy.ops.object.paths_calculate(display_type='RANGE', range='MANUAL')
        rep["calls"] += 1
        rep["objects"] = [o.name for o in objs]
        for o in objs:
            v = viz_for(o)
            v.type, v.frame_start, v.frame_end, v.frame_step = olds[o.name]
        for o, s in prev:
            o.select_set(s)
    # REVIEW: give back the active object, its mode and the selection
    cur = vl.objects.active
    if cur is not None and cur != keep_active and cur.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    if keep_active is not None:
        vl.objects.active = keep_active
        if keep_active.mode != keep_mode:
            bpy.ops.object.mode_set(mode=keep_mode)
    for o, s in keep_sel:
        o.select_set(s)
    return rep
