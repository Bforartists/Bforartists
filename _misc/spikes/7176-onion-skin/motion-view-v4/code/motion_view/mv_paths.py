"""Motion View: path data and the fall-back to Blender's own motion paths. No gpu. bpy + numpy.

What: which paths are wanted right now (collect_specs: selected bones / objects, pins, camera), the arrays of one path built from the cache
(build_path: positions, speed, evenness, colours, key flags), and the bridge to Blender's own motion paths (read its range and head / tail
settings, hide its drawing while ours is shown, bake ours into it).
Why: the live paths are the thing under test; Blender's own paths are kept compatible so a file shows normal motion paths without this
add-on (Bake) and the existing Motion Paths panel settings keep their meaning.

Native mapping: build_path becomes the motion path cache of the overlay engine fed from the animation evaluation; the settings are
bAnimVizSettings (already there: range, step, heads / tails); 'take over' and 'bake' disappear because there is only one drawing.
"""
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


def path_range_for(cache, cfg, scene, spec, ob):
    """path_range widened to the keys of the path (v3, found with the animator's cube): Blender's range defaults to 1..250, so a key before
    the start (frame 0, negative frames) or after the end was neither drawn nor grabbable, which looked like "the first key cannot be
    grabbed". Only for a RANGE path; an "around the frame" path is a window by design. Capped so a stray key at 100000 cannot make a huge cache
    (REVIEW4: at most KEY_REACH frames beyond each end of the range; the cache window itself is still capped at 2000 frames by set_window)."""
    f0, f1, st = path_range(cfg, scene, ob, spec.kind == 'BONE')
    v = viz_for(ob, spec.kind == 'BONE') if cfg.use_blender_settings and ob is not None else None
    is_range = (v.type == 'RANGE') if v is not None else (cfg.path_type == 'RANGE')
    if not is_range:
        return f0, f1, st
    try:
        keys = (C.key_frames_of_bone(cache.arms[spec.owner], spec.bone) if spec.kind == 'BONE' else C.key_frames_of_object(cache.objs[spec.owner]))
    except KeyError:
        keys = []
    if keys:
        # REVIEW4: the cap is per side, around the range. min(f1, f0 + 2000) kept the START: one stray key at frame -5000 made the path
        # -5000..-3000 and every key of the shot vanished; a range longer than 2000 frames was cut at f0 + 2000 even without stray keys
        f0 = max(min(f0, int(np.floor(min(keys)))), f0 - KEY_REACH)
        f1 = min(max(f1, int(np.ceil(max(keys)))), f1 + KEY_REACH)
    return f0, f1, st


KEY_REACH = 1000           # REVIEW4: how far beyond the range a path grows to reach its keys (each side)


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
    """Blender's motion path settings -> ours (so both stay in step when 'Use Blender's range' is switched off)."""
    v = viz_for(ob, bone)
    cfg.path_type = v.type
    cfg.frame_before, cfg.frame_after = v.frame_before, v.frame_after
    cfg.frame_start, cfg.frame_end, cfg.frame_step = v.frame_start, v.frame_end, v.frame_step
    cfg.show_numbers = v.show_frame_numbers
    cfg.show_keys = v.show_keyframe_highlight
    if bone and cfg.path_bone_point not in ('BOTH', 'AUTO'):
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
        if not animated_hint(bpy.data.objects.get(an)):  # v3.1: nothing animated: nothing to show a path of
            continue
        if bn is None:                                   # v2: a pinned OBJECT path
            if an in cache.objs:
                add(PathSpec('OBJ', an))
            continue
        a = cache.arms.get(an)
        if a is None or bn not in a.bidx:
            continue
        mode = cfg.path_bone_point
        if one:
            pts = (one,)
        elif mode == 'BOTH':
            pts = ('HEAD', 'TIP')
        elif mode == 'AUTO':
            pts = (auto_bone_point(cache, an, bn),)
        else:
            pts = (mode,)
        for p in pts:
            add(PathSpec('BONE', an, bn, p))
    if cfg.path_objects and context.mode == 'OBJECT':          # v3 (mode rules): selected object paths only in Object Mode; pins are always shown
        # REVIEW4: "a character's own mesh" means a mesh listed under an armature, not any MeshCache: v3 gives a deforming ghost object a
        # MeshCache too (key '__obj__<name>'), and its path vanished as soon as Onion Skin was on (measured: a selected cube with a
        # keyed Simple Deform, or with any Geometry Nodes modifier)
        char_meshes = {n for k, v in cache.mesh_arms.items() if not k.startswith("__obj__") for n in v}
        for ob in context.selected_objects:
            if (ob.type != 'ARMATURE' and ob.type != 'MESH' or (ob.type == 'MESH' and ob.name not in char_meshes)) and animated_hint(ob):
                add(PathSpec('OBJ', ob.name))
    if cfg.path_camera and context.scene.camera and context.scene.camera.name in cache.objs and animated_hint(context.scene.camera):
        add(PathSpec('OBJ', context.scene.camera.name))
    return specs


def is_pinned(pins, spec):
    """Is this path kept by a pin? Bone pins may name one point or both (None)."""
    for pin in pins:
        if pin[0] != spec.owner:
            continue
        if spec.kind == 'OBJ' and pin[1] is None:
            return True
        if spec.kind == 'BONE' and pin[1] == spec.bone and (len(pin) < 3 or pin[2] in (None, spec.point)):
            return True
    return False


def auto_bone_point(cache, arm_name, bone):
    """Bone Point "Automatic": the HEAD when the bone is moved by location keys and is not connected (roots, IK and other controls: the
    head is the thing the animator moves), otherwise the TIP (a limb bone that only rotates: its head sits on the parent's joint, so a head
    path would start at the joint and look like it came out of it; the tip shows the rotation). Decided per bone from the cached key scan."""
    a = cache.arms.get(arm_name)
    ob = bpy.data.objects.get(arm_name)
    if a is None or ob is None or bone not in ob.data.bones:
        return 'HEAD'
    loc = getattr(a, "_loc_bones", None)
    if loc is None or loc[0] is not a.scan:                 # remembered until the animation scan changes
        # REVIEW3: only location curves that MOVE the bone count (key or handle values differ). The Whole Character keying set keys
        # location on every unconnected bone with unlocked location, and FBX / mocap imports key it on every bone: with "has a location
        # curve" every limb of such a file got HEAD (its path at the joint, drags writing location keys). Measured on the walk: keying
        # constant location on Spine1 flipped it from TIP to HEAD.
        loc = (a.scan, {C.bone_of_path(k[1]) for k, arr in a.scan.items() if len(k) == 3 and k[0] == "ob" and k[1].endswith(".location")
                        and len(arr) and float(np.ptp(np.asarray(arr)[:, [1, 3, 5]])) > 1e-6})
        a._loc_bones = loc
    return 'HEAD' if (bone in loc[1] and not ob.data.bones[bone].use_connect) else 'TIP'


def animated_hint(ob, _depth=0):
    """v3.1: can this object change over time at all? A CHEAP pre-test with no caching: animation data (an action, drivers, NLA) or constraints on
    the object, on its parent chain, on the armature that deforms it (and its bones' constraints), or animated shape keys. False means the
    subject is static: it gets no onion skin, no path and no edit ghost (the animator: "when something is not animated, the ghost stays behind
    every transform"). True is only a hint: Runtime.is_static() then compares the cached frames. PROTOTYPE ONLY: natively the animation
    system's "is animated" flag on the evaluated object."""
    if ob is None or _depth > 8:
        return False

    def own(o):
        ad = o.animation_data
        if ad is not None and (ad.action is not None or len(ad.drivers) or len(ad.nla_tracks)):
            return True
        if any(not getattr(c, "mute", False) for c in o.constraints):
            return True
        if o.type == 'ARMATURE' and o.pose and any(not getattr(c, "mute", False) for pb in o.pose.bones for c in pb.constraints):
            return True
        if o.type == 'MESH':
            sk = o.data.shape_keys
            if sk is not None and sk.animation_data is not None and (sk.animation_data.action is not None or len(sk.animation_data.drivers)):
                return True                                       # REVIEW5: driven shape keys too (they had no onion skin and no path)
        return False
    if own(ob):
        return True
    arm = arm_of_mesh(ob) if ob.type == 'MESH' else None
    if arm is not None and animated_hint(arm, _depth + 1):
        return True
    return ob.parent is not None and animated_hint(ob.parent, _depth + 1)


def _visible(ob):
    """REVIEW5: shown in the viewport of the current view layer (not hidden with H, not in a hidden or excluded collection)"""
    try:
        return bool(ob.visible_get())
    except Exception:   # not in the current view layer
        return False


def arm_of_mesh(ob):
    """the armature that deforms this mesh (its character), or None"""
    for m in ob.modifiers:
        if m.type == 'ARMATURE' and m.object:
            return m.object
    return None


def ghost_subjects(context, cfg, pins=()):
    """v3.1: WHO gets onion skins -> ([armature objects], [mesh objects]). The animator's walk scene showed the character's ghosts while he
    wanted the Ball: before, the scene's character (character_of) always got them and selected objects were added on top.
      ACTIVE ("Show On: Active", default): only the active subject: the active armature (Object or Pose Mode) or the armature that deforms
              the active mesh (its character), or the active mesh object when it is selected (Object Mode).
      SELECTED: every selected armature / character mesh (its character) and every selected plain mesh, and the active armature in Pose Mode.
      Both: pinned bones (their armature's character) and pinned objects always keep theirs.
    A subject must also pass animated_hint (it can change over time; the character's meshes count too) and be visible in the viewport
    (REVIEW5), and a static one is dropped later by Runtime.is_static. Characters' own meshes are drawn with their armature, not as objects.
    PROTOTYPE ONLY: natively this is the overlay's own object loop with a per-object test (active / selected / pinned) and no cache of 'subjects'."""
    arms, objs = [], []

    def add_arm(a):
        if a is not None and a.type == 'ARMATURE' and a not in arms:
            meshes = C.find_character_meshes(a)
            # REVIEW5: a character whose only animation is on its meshes (keyed / driven shape keys) is animated too; a character hidden in
            # the viewport (rig and meshes: H, or a hidden collection) gets no onion skin (it did: measured on walk and Rigify)
            if (animated_hint(a) or any(animated_hint(m) for m in meshes)) and (_visible(a) or any(_visible(m) for m in meshes)):
                arms.append(a)

    def add_obj(o):
        if o is not None and o.type == 'MESH' and o not in objs and arm_of_mesh(o) is None and animated_hint(o) and _visible(o):
            objs.append(o)
    obj_mode = context.mode == 'OBJECT'
    act = context.view_layer.objects.active
    if getattr(cfg, "ghost_target", 'ACTIVE') == 'SELECTED':
        for ob in context.selected_objects:
            if ob.type == 'ARMATURE':
                add_arm(ob)
            elif ob.type == 'MESH':
                if arm_of_mesh(ob) is not None:
                    add_arm(arm_of_mesh(ob))
                elif obj_mode:
                    add_obj(ob)
        if act is not None and act.type == 'ARMATURE' and context.mode == 'POSE':
            add_arm(act)
    elif act is not None:
        if act.type == 'ARMATURE':
            add_arm(act)
        elif act.type == 'MESH':
            if arm_of_mesh(act) is not None:
                add_arm(arm_of_mesh(act))
            elif obj_mode and act.select_get():
                add_obj(act)
    for p in pins:
        if p[0] in bpy.data.objects:
            if len(p) > 1 and p[1] is None:
                add_obj(bpy.data.objects[p[0]])
            else:
                add_arm(bpy.data.objects[p[0]])
    return arms, objs


def wanted_objects(context, cfg, pins=()):
    """objects that need an ObjCache for paths (selected objects, the camera if asked, pinned objects)"""
    out = [bpy.data.objects[p[0]] for p in pins if len(p) > 1 and p[1] is None and p[0] in bpy.data.objects]
    if cfg.path_objects and context.mode == 'OBJECT':
        for ob in context.selected_objects:
            if ob.type not in ('ARMATURE',) and not (ob.type == 'MESH' and any(m.type == 'ARMATURE' for m in ob.modifiers)) and animated_hint(ob):
                out.append(ob)
    if cfg.path_camera and context.scene.camera:
        out.append(context.scene.camera)
    return out


# ---------------------------------------------------------------------------------------------------------------------
class PathData:
    """the arrays of one path, built from the cache. Rebuilt only when the cache version or the settings key changed."""
    __slots__ = ("spec", "frames", "pos", "have", "keys", "iskey", "speed", "jitter", "colors", "sig", "bbox", "stale")


def build_path(cache, spec, f0, f1, step, cfg, scene):
    """The arrays of one path from the cache between f0 and f1: positions (NaN where a frame is not cached yet), key flags, speed and evenness, colours.
    Rebuilt only when the arm's / object's cache revision changes."""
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
    """Per-frame colour: speed (slow cool, fast warm), evenness (smooth green, jumpy red) or plain; the scale is the 95th percentile unless fixed."""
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
    """hides Blender's own motion path overlay while our live paths are on; remembers what to give back. Nothing is written to the data.
    PROTOTYPE ONLY: two drawings of motion paths exist only because this add-on is separate from Blender's; natively there is one."""
    saved = {}

    @classmethod
    def apply(cls, wm=None):
        """Hide Blender's own motion path overlay in every 3D view while ours is shown; remembers what to give back. Data is never touched."""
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
            except Exception:   # the space may be gone (area closed): nothing to give back
                pass
        cls.saved.clear()


def bake_to_blender(context, cfg, specs, scene):
    """write our paths into Blender's own motion paths with its operator, same range and heads/tails. Returns a report dict.
    PROTOTYPE ONLY: lets a file show the paths without the add-on. Natively the paths are Blender's own and nothing needs baking."""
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


# ---------------------------------------------------------------------------------------------------------------------
# v4: Spin Trails (display only). Built from the cached per-frame world matrices: no extra evaluation, no editing.
BOX_CORNERS = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], np.float64)           # 8 corners of a unit box
BOX_EDGES = [(a, b) for a in range(8) for b in range(a + 1, 8) if bin(a ^ b).count("1") == 1]                  # its 12 edges


def spin_reference(cache, spec, ob):
    """the length the Size setting scales: the bone length, or the largest dimension of the object (1.0 when it has none)"""
    if spec.kind == 'BONE':
        a = cache.arms[spec.owner]
        return float(a.length[a.bidx[spec.bone]]) or 1.0
    d = max(ob.dimensions) if ob is not None else 0.0
    return float(d) if d > 1e-6 else 1.0


def _spin_box_local(cache, spec, ob, size):
    """the 8 corners of the local box (bone space: x, z across, y along the bone; object: its own bound_box) scaled by `size` about its centre"""
    if spec.kind == 'BONE':
        b = ob.data.bones[spec.bone]
        L = float(b.length)
        w = max(0.15 * L, 0.5 * (b.head_radius + b.tail_radius), 0.5 * max(b.bbone_x, b.bbone_z))
        lo, hi = np.array([-w, 0.0, -w]), np.array([w, L, w])
    else:
        bb = np.array([list(c) for c in ob.bound_box], np.float64)
        lo, hi = bb.min(0), bb.max(0)
    c, h = (lo + hi) * 0.5, (hi - lo) * 0.5 * size
    return c + BOX_CORNERS * h


def spin_geometry(cache, spec, ob, frames, cfg):
    """-> (P [n,3] the path point, A [3,n,3] the tips of the local X, Y, Z axes, B [8,n,3] the box corners) at the given frames (all cached).
    A tip is P + (the matrix column of that axis) * L, L = Size * reference length; for an object the column is normalised (its scale is shown by
    the box, not twice). The box is the local box transformed by the frame's world matrix: it turns with the rotation and grows with the scale."""
    fr = [int(f) for f in frames]
    if spec.kind == 'BONE':
        a = cache.arms[spec.owner]
        bi = a.bidx[spec.bone]
        M = np.stack([a.mats[f][bi] for f in fr]).astype(np.float64)
        head = M[:, :3, 3]
        P = head if spec.point == 'HEAD' else head + M[:, :3, 1] * float(a.length[bi])
        cols = M[:, :3, :3]
    else:
        o = cache.objs[spec.owner]
        M = np.stack([o.mats[f] for f in fr]).astype(np.float64)
        P = M[:, :3, 3]
        cols = M[:, :3, :3]
        n = np.linalg.norm(cols, axis=1, keepdims=True)
        cols = cols / np.maximum(n, 1e-12)
    L = float(cfg.spin_size) * spin_reference(cache, spec, ob)
    A = np.stack([P + cols[:, :, i] * L for i in range(3)])
    box = _spin_box_local(cache, spec, ob, float(cfg.spin_size))
    B = np.einsum('nij,kj->kni', M[:, :3, :3], box) + M[:, None, :3, 3].transpose(1, 0, 2)
    return P, A, B


def spin_section(keys, focus):
    """the frames of the key-to-key sections on both sides of `focus` (a key or any frame): [previous key, next key]"""
    ks = sorted(set(int(round(k)) for k in keys))
    prev = max([k for k in ks if k < focus], default=focus)
    nxt = min([k for k in ks if k > focus], default=focus)
    return prev, nxt


def build_spin(cache, spec, pd, cfg, ob, focus, keys):
    """the polylines of one path: dict(frames, P, A, B, lo, hi) over the chosen range and step. None when there is nothing to show."""
    if cfg.spin_mode == 'OFF':
        return None
    fr = pd.frames[pd.have]
    if cfg.spin_range == 'EDIT':
        lo, hi = spin_section(keys, int(focus))
        if hi == lo:
            lo, hi = int(focus) - 6, int(focus) + 6
        fr = fr[(fr >= lo) & (fr <= hi)]
    step = max(1, int(cfg.spin_step))
    if step > 1 and len(fr):                     # REVIEW6: keep the section's last frame (a key): fr[::step] alone stopped short of it (Step 5 over
        fr = np.unique(np.concatenate([fr[::step], fr[-1:]]))   # 19..31 drew 19, 24, 29: the trail ended 2 frames before the key, review f_rules)
    fr = np.array([f for f in fr if (spec.kind == 'BONE' and int(f) in cache.arms[spec.owner].mats) or (spec.kind == 'OBJ' and int(f) in cache.objs[spec.owner].mats)])
    if len(fr) < 2:
        return None
    P, A, B = spin_geometry(cache, spec, ob, fr, cfg)
    return dict(frames=fr, P=P, A=A, B=B, focus=int(focus))
