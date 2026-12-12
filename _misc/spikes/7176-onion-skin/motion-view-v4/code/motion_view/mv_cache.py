"""Motion View: the pose cache. No gpu, no UI. bpy + numpy only.

What it stores, per frame of a window, for a few tracked things:
  ArmCache   world matrices of ALL bones of one armature  (heads and tails come from them)  float32 [B,4,4] per frame
  ObjCache   world matrix of one object (selected objects, the camera)                       float32 [4,4] per frame
  MeshCache  world-space evaluated vertex positions of the character's meshes (ghosts)      float32 [V,3] per frame
Why it exists: paths and ghosts need the pose at frames other than the current one, without moving the playhead and without wiping an
unkeyed pose the animator is working on. Evaluating by changing the scene frame does both.

How it is filled: a hidden scene that links the same objects. A frame is evaluated by setting the hidden scene's frame_current and
updating ITS depsgraph (not view_layer.update(): that makes the hidden graph the active one and flushes its animation into the real
objects). The user's playhead never moves; foreign frame / depsgraph handlers are muted during a fill so they never see the hidden scene.
How it stays right: the key points of every f-curve are snapshotted (scan_object); a diff gives the changed keys and the span between their
neighbours; only the bones that depend on the keyed bone (children, constraint and IK users, driver sources) and the meshes are marked dirty
in that span. Anything the diff cannot see (parents, constraint targets, other armatures, NLA) is caught by a coarser fall-back that
dirties the dependent item whole. Meshes are evicted farthest-from-the-playhead first under a memory budget.

Native mapping: a private depsgraph kept per character (no hidden scene, no handler muting, no scene in the scene list), and the animation
system's change notifications (an f-curve / action update tag) instead of snapshotting and diffing f-curves. Dirty ranges come from the
notifier and the dependency graph, drivers included. The numpy arrays become plain float arrays owned by the overlay engine.
"""
import re
import time
import itertools
import numpy as np
import bpy

HID = "_MV_hidden"
_PB = re.compile(r'^pose\.bones\["((?:[^"\\]|\\.)*)"\]')
_counter = itertools.count(1)

DEFAULTS = dict(
    range_mode='SCENE', around=24, budget_mb=256.0, eval_method='HIDDEN',
    ghost_on=True, ghost_mode='KEYS', ghost_before=3, ghost_after=3, ghost_step=4, ghost_keys_of='ALL',
    ghost_style='SOLID', col_before=(0.25, 0.55, 1.0), col_after=(1.0, 0.55, 0.15), ghost_opacity=0.45, ghost_falloff=0.6,
    selected_part=False, ghost_pins=(),
    paths_on=True, path_follow_selection=True, path_pins=(), path_bone_point='AUTO', path_objects=True, path_camera=False,
    use_blender_settings=True, path_type='RANGE', frame_before=15, frame_after=15, frame_start=1, frame_end=250, frame_step=1,
    color_mode='SPEED', speed_scale=0.0, show_numbers=False, number_step=4, show_ticks=True, show_keys=True,
    point_size=4.0, key_size=9.0, line_width=1.7, take_over=False, breakdown_insert=False, two_bone=False,
    # v2
    show_lines=True, show_frame_dots=True, path_opacity=1.0, handle_size=1.0, ghost_follow_edit=True, ghost_target='ACTIVE', spin_mode='OFF', spin_size=0.5, spin_opacity=0.35, spin_fade=True, spin_range='EDIT', spin_step=1, ghost_key_type='ALL', ghost_custom_colors=False, ghost_fade=True, path_edit=True, edit_ghost='ACTIVE', handles_mode='GIZMO',
)


# ----------------------------------------------------------------------------------------------------------------------
# f-curve access (Blender 5.x layered actions, with the legacy fallback)
def iter_fcurves(idb):
    """All f-curves of an ID, for Blender 5's layered actions (keyframe strips, the slot's channelbag) with the legacy fall-back. One place, so
    the rest of the code never touches the action layout."""
    ad = getattr(idb, "animation_data", None)
    act = ad.action if ad else None
    if not act:
        return
    if hasattr(act, "layers"):
        slot = ad.action_slot
        for layer in act.layers:
            for strip in layer.strips:
                if strip.type != 'KEYFRAME':
                    continue
                try:
                    cb = strip.channelbag(slot) if slot else None
                except Exception:   # a slot without a channelbag (no animation for it yet): no f-curves, not an error
                    cb = None
                if cb:
                    yield from cb.fcurves
    elif hasattr(act, "fcurves"):
        yield from act.fcurves


def new_fcurve(ob, path, idx, group=""):
    """a new f-curve on the object's action (layered actions of Blender 5; legacy fall-back)"""
    ad = ob.animation_data or ob.animation_data_create()
    if ad.action is None:
        ad.action = bpy.data.actions.new(ob.name + "Action")
    act = ad.action
    if hasattr(act, "layers"):
        if getattr(ad, "action_slot", None) is None:
            slot = act.slots.new('OBJECT', ob.name)
            ad.action_slot = slot
        if not act.layers:
            act.layers.new("Layer")
        layer = act.layers[0]
        if not layer.strips:
            layer.strips.new(type='KEYFRAME')
        cb = layer.strips[0].channelbag(ad.action_slot, ensure=True)
        fc = cb.fcurves.find(path, index=idx)
        return fc or cb.fcurves.new(path, index=idx, group_name=group)
    return act.fcurves.find(path, index=idx) or act.fcurves.new(path, index=idx, action_group=group)


def fcurve_arrays(fc):
    """[n, 8] snapshot of one f-curve: key, left handle, right handle, interpolation, easing. The unit of comparison for invalidation, so
    anything that changes the curve (including interpolation) shows up as a changed row."""
    n = len(fc.keyframe_points)
    a = np.empty(n * 2, np.float64)
    l = np.empty(n * 2, np.float64)
    r = np.empty(n * 2, np.float64)
    ie = np.zeros((n, 2), np.int32)
    if n:
        kp = fc.keyframe_points
        kp.foreach_get("co", a); kp.foreach_get("handle_left", l); kp.foreach_get("handle_right", r)
        # REVIEW: interpolation and easing are part of the key: a Constant -> Bezier switch (blocking to spline) must dirty the span
        it = np.empty(n, np.int32); ea = np.empty(n, np.int32)
        kp.foreach_get("interpolation", it); kp.foreach_get("easing", ea)
        ie[:, 0], ie[:, 1] = it, ea
    return np.concatenate([a.reshape(-1, 2), l.reshape(-1, 2), r.reshape(-1, 2), ie.astype(np.float64)], 1)  # [n,8]


def fcurve_extra(fc):
    """REVIEW: what changes a curve outside its keys: extrapolation and f-curve modifiers (Cycles repeats a key everywhere)"""
    sig = [fc.extrapolation]
    for m in fc.modifiers:
        sig.append((m.type, m.mute, m.active, m.use_influence, round(m.influence, 6), m.use_restricted_range, m.frame_start, m.frame_end,
                    tuple(round(float(getattr(m, p)), 6) for p in ("scale", "strength", "phase", "offset", "depth", "cycles_before", "cycles_after")
                          if hasattr(m, p)), getattr(m, "mode_before", ""), getattr(m, "mode_after", "")))
    return tuple(sig)


def nla_signature(idb):
    """REVIEW: NLA strips are not in the active action: any strip change dirties the whole object (the safe fall-back)"""
    ad = getattr(idb, "animation_data", None)
    if ad is None:
        return ()
    out = [(ad.use_nla, ad.use_tweak_mode, ad.action_blend_type, round(ad.action_influence, 6))]
    for tr in ad.nla_tracks:
        out.append(("T", tr.name, tr.mute, tr.is_solo))
        for st in tr.strips:
            out.append((st.name, st.action.name if st.action else None, round(st.frame_start, 4), round(st.frame_end, 4),
                        round(st.action_frame_start, 4), round(st.action_frame_end, 4), round(st.scale, 6), round(st.repeat, 6),
                        st.blend_type, st.extrapolation, st.mute, round(st.influence, 6), round(st.blend_in, 4), round(st.blend_out, 4)))
            if st.action:                                 # keys inside a strip's action (edited outside tweak mode too)
                for layer in getattr(st.action, "layers", ()):
                    for s2 in layer.strips:
                        for cb in getattr(s2, "channelbags", ()):
                            for fc in cb.fcurves:
                                out.append((fc.data_path, fc.array_index, hash(fcurve_arrays(fc).tobytes()), fcurve_extra(fc), fc.mute))
    return tuple(out)


def bone_of_path(path):
    m = _PB.match(path)
    return m.group(1).replace('\\"', '"') if m else None


def scan_object(ob):
    """snapshot of the animation of one object: {(owner_tag, path, index): [n,6] array}, plus the action signature"""
    out = {}
    sig = []
    for tag, idb in (("ob", ob), ("data", getattr(ob, "data", None))):
        if idb is None or not getattr(idb, "animation_data", None):
            continue
        ad = idb.animation_data
        sig.append((tag, ad.action.name if ad.action else None, ad.action_slot.identifier if getattr(ad, "action_slot", None) else None))
        for fc in iter_fcurves(idb):
            out[(tag, fc.data_path, fc.array_index)] = fcurve_arrays(fc)
            if fc.mute:
                out[(tag, fc.data_path, fc.array_index, "mute")] = np.zeros(1)
            ex = fcurve_extra(fc)
            if ex != ('CONSTANT',):                       # REVIEW: extrapolation / modifiers: a change dirties the whole range of that channel
                out[(tag, fc.data_path, fc.array_index, "extra")] = np.frombuffer(repr(ex).encode(), np.uint8).astype(np.float64)
        if ad.nla_tracks:                                 # REVIEW: NLA strips: whole object dirty on any change (see diff_scans)
            out[(tag, "__nla__", 0, "nla")] = np.frombuffer(repr(nla_signature(idb)).encode(), np.uint8).astype(np.float64)
    return out, tuple(sig)


def static_snapshot(ob, scan, is_arm):
    """values of the channels that have NO f-curve (a pose the user set by hand): they are not animated, so a change must be seen too.
    {bone name or '': tuple}; the object's own transform is under ''."""
    animated = set()
    for k in scan:
        if len(k) == 3 and k[0] == "ob":
            b = bone_of_path(k[1])
            animated.add((b or "", k[1].rsplit(".", 1)[-1], k[2]))
    out = {}

    def grab(owner, name):
        vals = []
        for prop, n in (("location", 3), ("rotation_quaternion", 4), ("rotation_euler", 3), ("scale", 3)):
            v = getattr(owner, prop)
            for i in range(n):
                if (name, prop, i) not in animated:
                    vals.append(round(float(v[i]), 6))
        return tuple(vals)

    out[""] = grab(ob, "")
    if is_arm and ob.pose:
        for pb in ob.pose.bones:
            out[pb.name] = grab(pb, pb.name)
    return out


def dependency_objects(ob, depth=0, seen=None):
    """REVIEW: objects other than `ob` whose change can move it: parent chain, constraint targets (object and bone level), driver targets"""
    seen = {ob.name} if seen is None else seen
    out = []

    def add(o):
        if isinstance(o, bpy.types.Object) and o.name not in seen:
            seen.add(o.name)
            out.append(o)
            if depth < 3:
                out.extend(dependency_objects(o, depth + 1, seen))
    add(ob.parent)
    cons = list(ob.constraints)
    if ob.type == 'ARMATURE' and ob.pose:
        for pb in ob.pose.bones:
            cons += list(pb.constraints)
    for c in cons:
        add(getattr(c, "target", None))
        add(getattr(c, "pole_target", None))
        for t in getattr(c, "targets", ()):
            add(getattr(t, "target", None))
    ad = ob.animation_data
    if ad:
        for d in ad.drivers:
            for v in d.driver.variables:
                for t in v.targets:
                    add(t.id)
    return out


def dep_signature(o):
    scan, sig = scan_object(o)
    st = static_snapshot(o, scan, o.type == 'ARMATURE')
    return (sig, tuple(sorted((k, hash(v.tobytes())) for k, v in scan.items())), tuple(sorted(st.items())))


def diff_scans(old, new):
    """-> list of (tag, path, index, frame_lo, frame_hi): the span of frames whose value may have changed"""
    res = []
    for k in set(old) | set(new):
        a, b = old.get(k), new.get(k)
        if a is not None and b is not None and a.shape == b.shape and np.array_equal(a, b):
            continue
        tag, path, idx = k[0], k[1], k[2]
        xa = a[:, 0] if a is not None and a.ndim == 2 and len(a) else np.zeros(0)
        xb = b[:, 0] if b is not None and b.ndim == 2 and len(b) else np.zeros(0)
        rows_a = {tuple(r) for r in a} if a is not None and a.ndim == 2 else set()
        rows_b = {tuple(r) for r in b} if b is not None and b.ndim == 2 else set()
        changed = [r[0] for r in rows_a ^ rows_b]
        if not changed:
            lo, hi = -1e9, 1e9
        else:
            c0, c1 = min(changed), max(changed)
            lo, hi = c0, c1
            for xs in (xa, xb):
                if len(xs):
                    prev = xs[xs < c0]
                    nxt = xs[xs > c1]
                    lo2 = prev.max() if len(prev) else -1e9      # first key changed: the extrapolation before it changes too
                    hi2 = nxt.min() if len(nxt) else 1e9
                    lo, hi = min(lo, lo2), max(hi, hi2)
        if (tag, path, idx, "extra") in old or (tag, path, idx, "extra") in new:
            lo, hi = -1e9, 1e9                                # REVIEW: Cycles / extrapolation: a key edit changes frames outside its span
        res.append((tag, path, idx, lo, hi))
    return res


# ----------------------------------------------------------------------------------------------------------------------
class ArmCache:
    """World matrices of all bones of one armature per frame. rev is bumped on every fill or dirty, so drawings rebuild only what depends on it;
    ver is per frame, bvalid says which bones of a frame are filled (only the bones the drawings need are evaluated first)."""
    def __init__(self, ob):
        self.name = ob.name
        self.rebuild_topology(ob)
        self.mats = {}     # frame -> float32 [B,4,4] world
        self.bvalid = {}   # frame -> bool [B]
        self.ver = {}      # frame -> int
        self.wmat = {}     # frame -> float32 [4,4] object world matrix at that frame
        self.rev = 0       # bumped on every fill / dirty: drawings rebuild only what depends on it
        self.scan = {}
        self.static = {}
        self.sig = ()

    def rebuild_topology(self, ob):
        """Rebuild everything that depends on the armature's structure: names, parents, lengths, and dep (bone -> bones that move with it:
        children, constraint targets, IK chains, driver sources). topo_sig lets check_topology tell when to throw the frames away."""
        bones = list(ob.data.bones)
        self.bnames = [b.name for b in bones]
        self.bidx = {n: i for i, n in enumerate(self.bnames)}
        self.length = np.array([b.length for b in bones], np.float32)
        self.parent = [self.bidx[b.parent.name] if b.parent else -1 for b in bones]
        self.deform = np.array([b.use_deform for b in bones], bool)
        self.hidden = np.array([b.hide for b in bones], bool)
        n = len(bones)
        dep = [set() for _ in range(n)]          # dep[i] = bones that move when i moves
        for i, p in enumerate(self.parent):
            if p >= 0:
                dep[p].add(i)
        for pb in ob.pose.bones:
            i = self.bidx.get(pb.name)
            if i is None:
                continue
            for c in pb.constraints:
                tg = getattr(c, "target", None)
                subs = []
                if tg == ob:
                    for a in ("subtarget", "pole_subtarget"):
                        s = getattr(c, a, "")
                        if s in self.bidx:
                            subs.append(self.bidx[s])
                    if hasattr(c, "targets"):                 # Armature constraint
                        for t in c.targets:
                            if t.target == ob and t.subtarget in self.bidx:
                                subs.append(self.bidx[t.subtarget])
                for s in subs:
                    dep[s].add(i)
                    if c.type == 'IK':                      # an IK chain moves its parents too
                        cnt = c.chain_count or 999
                        j = self.parent[i]
                        k = 1
                        while j >= 0 and k < cnt:
                            dep[s].add(j); j = self.parent[j]; k += 1
        if ob.animation_data:                               # drivers that read another bone
            for d in ob.animation_data.drivers:
                m = _PB.match(d.data_path)
                tgt = self.bidx.get(m.group(1)) if m else None
                for v in d.driver.variables:
                    for t in v.targets:
                        if t.id == ob and t.bone_target in self.bidx and tgt is not None:
                            dep[self.bidx[t.bone_target]].add(tgt)
        self.direct_dep = dep
        self._closure = {}
        self.topo_sig = hash((tuple(self.bnames), tuple(self.parent), tuple(round(float(x), 5) for x in self.length),
                              tuple(tuple(sorted(d)) for d in dep)))

    def closure(self, i):
        """All bones that move when bone i moves (transitive over dep), memoised. This is what is marked dirty when a key of bone i changes."""
        if i in self._closure:
            return self._closure[i]
        seen = {i}
        st = [i]
        while st:
            j = st.pop()
            for k in self.direct_dep[j]:
                if k not in seen:
                    seen.add(k); st.append(k)
        self._closure[i] = np.array(sorted(seen), np.int32)
        return self._closure[i]

    def nbytes(self):
        return sum(m.nbytes for m in self.mats.values())

    def head_tip(self, frame, bi):
        m = self.mats[frame][bi]
        return m[:3, 3], m[:3, 3] + m[:3, 1] * self.length[bi]


class ObjCache:
    """World matrix per frame of one tracked object (a selected object, the camera, a pinned object)."""
    def __init__(self, ob):
        self.name = ob.name
        self.rev = 0
        self.mats = {}
        self.valid = {}
        self.ver = {}
        self.scan = {}
        self.static = {}
        self.sig = ()

    def nbytes(self):
        return sum(m.nbytes for m in self.mats.values())


class MeshCache:
    """Evaluated world-space vertices per frame of one character mesh, plus its triangles / edges / weights. skip marks frames whose vertex count
    differs (topology-changing modifiers): those get no ghost instead of refilling forever."""
    def __init__(self, ob, arm_name):
        self.name = ob.name
        self.arm = arm_name
        self.pos = {}        # frame -> float32 [V,3] world
        self.ver = {}
        self.valid = {}
        self.nverts = -1
        self.tris = None
        self.edges = None
        self.weights = None  # {group name: (idx int32, w float32)}
        self.skip = set()    # REVIEW: frames whose evaluated vertex count differs from the others (Build, Weld, geometry nodes): no ghost there
        self.base_n = -1     # REVIEW: vertex count of the original mesh: a change means the user edited the mesh

    def nbytes(self):
        return sum(p.nbytes for p in self.pos.values())


# ----------------------------------------------------------------------------------------------------------------------
_MUTED = ("frame_change_pre", "frame_change_post", "depsgraph_update_pre", "depsgraph_update_post")


def mute_handlers():
    """PROTOTYPE ONLY (a private native depsgraph fires no handlers).
    REVIEW: other add-ons' frame/depsgraph handlers must not see the hidden scene: a frame handler that writes shared data (an object,
    a property) would write the hidden frame's value into the user's file. Measured before: 2 frame_change and 52 depsgraph_update calls
    with the hidden scene per 48-frame fill, and a handler-written value left at frame 19 while the user was on frame 25."""
    H = bpy.app.handlers
    saved = {}
    for n in _MUTED:
        lst = getattr(H, n)
        saved[n] = list(lst)
        lst.clear()
    return saved


def unmute_handlers(saved):
    H = bpy.app.handlers
    for n, fns in saved.items():
        lst = getattr(H, n)
        added = [f for f in lst if f not in fns]          # anything registered meanwhile is kept, after the original ones
        lst.clear()
        lst.extend(fns + added)


class Evaluator:
    """frame -> depsgraph, without moving the user's playhead.

    PROTOTYPE ONLY: the hidden scene is the way to get a second evaluation from Python. The native version keeps a private depsgraph per
    character (no scene in the scene list, no handlers fire, nothing to sweep after an undo or a crash)."""

    def __init__(self, scene, method='HIDDEN'):
        self.scene = scene
        self.method = method
        self.h = None
        self.primed = False
        self.linked = set()
        self.calls = 0
        self.t_total = 0.0

    def sweep(self):
        """Remove every hidden scene (also leftovers of an earlier crash or undo). Called before use and whenever the fill ends."""
        for s in list(bpy.data.scenes):
            if s.name.startswith(HID):
                try:
                    bpy.data.scenes.remove(s)
                except Exception:   # a scene still in use by a window cannot be removed: the next sweep takes it
                    pass
        self.h = None
        self.primed = False
        self.linked = set()

    def begin(self, objs):
        """Make sure the hidden scene exists and links exactly the tracked objects. Linking invalidates the primed graph (primed = False), so the next
        frame goes through frame_set once."""
        if self.method != 'HIDDEN':
            return
        h = None
        if self.h is not None:
            try:
                h = bpy.data.scenes.get(self.h.name)
            except ReferenceError:   # the hidden scene was freed (undo, file load): build a new one
                h = None
        if h is None:
            self.sweep()
            h = bpy.data.scenes.new(HID)
            self.primed = False
            h.render.fps = self.scene.render.fps
            h.render.fps_base = self.scene.render.fps_base
            self.linked = set()
        self.h = h
        names = {o.name for o in objs}
        for o in objs:
            if o.name not in self.linked or o.name not in h.collection.objects:
                try:
                    h.collection.objects.link(o)
                except RuntimeError:   # already linked (re-link after an undo): fine
                    pass
                self.linked.add(o.name)
                self.primed = False
        for n in list(self.linked - names):
            ob = bpy.data.objects.get(n)
            if ob and n in h.collection.objects:
                h.collection.objects.unlink(ob)
            self.linked.discard(n)

    def depsgraph_at(self, frame):
        """Evaluate the hidden scene at `frame` and return its depsgraph. The first frame of a burst uses frame_set (builds the graph, fires one
        frame-change handler call, which fill_slice has muted); later frames only set frame_current and update the depsgraph: no handler, no flush into the real objects."""
        t = time.perf_counter()
        if self.method == 'HIDDEN':
            # NOT view_layer.update(): that makes the hidden graph the active one and it would flush its animation into the
            # real objects (wiping an unkeyed pose edit). scene.frame_set on the hidden scene builds the graph (one frame-change
            # handler call per burst); after that frame_current + Depsgraph.update() evaluates with no handler and no flush.
            vl = self.h.view_layers[0]
            if vl.depsgraph is None or not self.primed:
                self.h.frame_set(int(frame))
                self.primed = True
            else:
                self.h.frame_current = int(frame)
                vl.depsgraph.update()
            dg = vl.depsgraph
        else:                                                 # 'PLAYHEAD': moves the real frame (kept for comparison; restores it)
            self.scene.frame_set(int(frame))
            dg = bpy.context.evaluated_depsgraph_get()
        self.calls += 1
        self.t_total += time.perf_counter() - t
        return dg

    def end(self, restore_frame=None):
        if self.method == 'HIDDEN':
            self.sweep()
        elif restore_frame is not None:
            self.scene.frame_set(restore_frame)


# ----------------------------------------------------------------------------------------------------------------------
def find_character_meshes(arm_ob):
    out = []
    for o in bpy.data.objects:
        if o.type != 'MESH':
            continue
        if any(m.type == 'ARMATURE' and m.object == arm_ob for m in o.modifiers):
            out.append(o)
    return out


def character_of(context):
    """-> (armature object or None, [other objects to track])"""
    ob = context.view_layer.objects.active
    arm = None
    if ob and ob.type == 'ARMATURE':
        arm = ob
    elif ob and ob.type == 'MESH':
        for m in ob.modifiers:
            if m.type == 'ARMATURE' and m.object:
                arm = m.object
                break
    if arm is None:
        for o in context.selected_objects:
            if o.type == 'ARMATURE':
                arm = o
                break
    return arm


class PoseCache:
    """The whole cache: what is tracked, the frame window, what the drawings need (need_bones, want_mesh), the budget, and the fill / invalidate
    methods. Single owner of the hidden scene (via Evaluator)."""
    def __init__(self, scene):
        self.scene = scene
        self.arms = {}      # name -> ArmCache
        self.objs = {}      # name -> ObjCache
        self.meshes = {}    # name -> MeshCache
        self.window = (1, 1)
        self.need_bones = {}       # arm name -> set of bone idx the drawings need
        self.want_mesh = set()     # frames the ghosts want
        # REVIEW4: v3 puts the MeshCaches of deforming ghost OBJECTS next to the character meshes, and every wanted frame filled every mesh:
        # the character's full meshes at the object's key frames and the object at the character's (measured on the walk: 4 + 6 frames
        # nobody draws). want_mesh_of limits an object mesh to its own frames; obj_only_frames keeps the character meshes off them.
        self.want_mesh_of = {}     # object mesh name -> frames its onion skin wants
        self.obj_only_frames = set()
        self.mesh_arms = {}        # arm name -> [mesh names]
        self.ev = Evaluator(scene)
        self.stats = dict(frames_filled=0, fill_time=0.0, evicted=0, dirty_events=0, scans=0, fill_ms=[])
        self.budget = 256.0
        self.filling = False
        self.log = []

    # ---- tracking ------------------------------------------------------------------------------------------------
    def track_arm(self, ob):
        a = self.arms.get(ob.name)
        if a is None:
            a = ArmCache(ob)
            self.arms[ob.name] = a
            a.scan, a.sig = scan_object(ob)
            a.static = static_snapshot(ob, a.scan, True)
        return a

    def track_obj(self, ob):
        o = self.objs.get(ob.name)
        if o is None:
            o = ObjCache(ob)
            o.scan, o.sig = scan_object(ob)
            o.static = static_snapshot(ob, o.scan, False)
            self.objs[ob.name] = o
        return o

    def track_obj_mesh(self, ob):
        """v3: per-frame vertices for an object whose mesh deforms over time (modifiers, shape keys): a MeshCache like a character's, under the key
        '__obj__<name>' so the ghost drawing finds it. A rigid object has no entry (its ghosts use matrices only)."""
        if ob.name not in self.meshes:
            self.meshes[ob.name] = MeshCache(ob, "")
        self.mesh_arms["__obj__" + ob.name] = [ob.name]

    def untrack_obj_meshes(self, keep):
        """drop the object MeshCaches of objects that are no longer ghosted"""
        for n in [n for n, m in self.meshes.items() if m.arm == "" and n not in keep]:
            del self.meshes[n]
            self.mesh_arms.pop("__obj__" + n, None)

    def track_meshes(self, arm_ob):
        names = []
        for m in find_character_meshes(arm_ob):
            if m.name not in self.meshes:
                self.meshes[m.name] = MeshCache(m, arm_ob.name)
            names.append(m.name)
        self.mesh_arms[arm_ob.name] = names
        return names

    def set_window(self, f0, f1, cap=2000):
        """Frames the cache holds. Unchanged window: nothing happens (refresh_targets calls this every 0.25 s; a revision bump there rebuilt every path 4 times a second)."""
        f1 = min(f1, f0 + cap)
        if (int(f0), int(f1)) == self.window:            # REVIEW2: unchanged: nothing to drop and no revision bump. refresh_targets calls this
            return                                       # every 0.25 s and the bump rebuilt EVERY path at the next redraw (r4: 151 ms per
        self.window = (int(f0), int(f1))                 # rebuild with Rigify's 222 bones selected, a hitch 4 times a second)
        for a in self.arms.values():                    # drop what left the window
            for d in (a.mats, a.bvalid, a.ver, a.wmat):
                for f in [f for f in d if f < f0 or f > f1]:
                    del d[f]
            a.rev += 1
        for o in self.objs.values():
            for d in (o.mats, o.valid, o.ver):
                for f in [f for f in d if f < f0 or f > f1]:
                    del d[f]
            o.rev += 1

    # ---- queries -------------------------------------------------------------------------------------------------
    def frames(self):
        return range(self.window[0], self.window[1] + 1)

    def missing_arm_frames(self, a):
        """Frames where some bone the drawings need is not valid yet (frames with no matrices at all, or without the needed bones)."""
        need = self.need_bones.get(a.name)
        if need is None:
            return []
        idx = np.fromiter(need, np.int32) if need else np.zeros(0, np.int32)
        out = []
        for f in self.frames():
            v = a.bvalid.get(f)
            if v is None or (len(idx) and not v[idx].all()):
                out.append(f)
        return out

    def missing_obj_frames(self, o):
        return [f for f in self.frames() if not o.valid.get(f, False)]

    def missing_mesh_frames(self):
        out = set()
        for mc in self.meshes.values():
            for f in self.want_mesh:
                if not mc.valid.get(f, False) and f not in mc.skip and self.mesh_wants(mc, f):     # REVIEW4
                    out.add(f)
        return out

    def pending(self):
        s = set(self.missing_mesh_frames())
        for a in self.arms.values():
            s.update(self.missing_arm_frames(a))
        for o in self.objs.values():
            s.update(self.missing_obj_frames(o))
        return s

    def bytes(self):
        return sum(a.nbytes() for a in self.arms.values()) + sum(o.nbytes() for o in self.objs.values()) + \
            sum(m.nbytes() for m in self.meshes.values())

    def memory_report(self):
        nf = max(1, len(self.frames()))
        r = dict(total_mb=self.bytes() / 1048576.0, arm_bytes_per_frame={n: (a.nbytes() / max(1, len(a.mats))) for n, a in self.arms.items()},
                 mesh_bytes_per_frame={n: (m.nbytes() / max(1, len(m.pos))) for n, m in self.meshes.items()},
                 frames_cached={n: len(a.mats) for n, a in self.arms.items()}, mesh_frames={n: len(m.pos) for n, m in self.meshes.items()})
        return r

    # ---- invalidation --------------------------------------------------------------------------------------------
    def _dirty_arm(self, a, lo, hi, bones):
        """Mark bones (None = all) dirty on frames lo..hi: the frame's version changes so drawings rebuild, and the fill will re-evaluate them."""
        n = 0
        a.rev += 1
        for f, v in a.bvalid.items():
            if lo <= f <= hi:
                if bones is None:
                    v[:] = False
                else:
                    v[bones] = False
                a.ver[f] = next(_counter)
                n += 1
        return n

    def _dirty_mesh(self, arm_name, lo, hi):
        for mn in self.mesh_arms.get(arm_name, []):
            mc = self.meshes[mn]
            for f in list(mc.valid):
                if lo <= f <= hi:
                    mc.valid[f] = False
            mc.skip = {f for f in mc.skip if not (lo <= f <= hi)}

    def invalidate_all(self, why=""):
        """Throw everything away (Refresh button): used for changes the scan cannot see (drivers' inputs, modifier settings, custom properties)."""
        for a in self.arms.values():
            self._dirty_arm(a, -1e9, 1e9, None)
        for o in self.objs.values():
            for f in o.valid:
                o.valid[f] = False
            o.rev += 1
        for mc in self.meshes.values():
            for f in mc.valid:
                mc.valid[f] = False
        self.log.append(("invalidate_all", why))

    def scan_changes(self):
        """re-snapshot the f-curves of every tracked object, dirty what changed. Returns the list of dirty events."""
        self.stats["scans"] += 1
        events = []
        for name, a in list(self.arms.items()):
            ob = bpy.data.objects.get(name)
            if ob is None:
                continue
            events += self._scan_one(a, ob, True)
        for name, o in list(self.objs.items()):
            ob = bpy.data.objects.get(name)
            if ob is None:
                continue
            events += self._scan_one(o, ob, False)
        events += self._scan_dependencies()
        self.stats["dirty_events"] += len(events)
        return events

    def _scan_dependencies(self):
        """REVIEW: the safe fall-back for what the per-key diff cannot see: objects a tracked item depends on (parents, constraint and
        driver targets, another armature, the armature a prop hangs on). If any of them changed, the dependent item is dirtied whole."""
        ev = []
        for is_arm, items in ((True, self.arms), (False, self.objs)):
            for name, c in list(items.items()):
                ob = bpy.data.objects.get(name)
                if ob is None:
                    continue
                snap = {d.name: dep_signature(d) for d in dependency_objects(ob)}
                old = getattr(c, "depsnap", None)
                c.depsnap = snap
                if old is None or old == snap:
                    continue
                changed = sorted(k for k in set(old) | set(snap) if old.get(k) != snap.get(k))
                if is_arm:
                    self._dirty_arm(c, -1e9, 1e9, None)
                    self._dirty_mesh(c.name, -1e9, 1e9)
                else:
                    c.rev += 1
                    for f in c.valid:
                        c.valid[f] = False
                        c.ver[f] = next(_counter)
                ev.append((c.name, "dependency", tuple(changed)))
        return ev

    def _scan_one(self, c, ob, is_arm):
        """Compare one object's f-curves with the last snapshot and dirty the span of each change: unanimated channel changes (a pose set by hand)
        dirty the keyed bone's whole closure; key edits dirty the span between the neighbouring keys (auto handles move the neighbours);
        extrapolation / modifier / NLA changes dirty the channel whole. Returns the list of events (for the log and the tests)."""
        new, sig = scan_object(ob)
        ev = []
        if sig != c.sig:
            c.scan, c.sig = new, sig
            if is_arm:
                self._dirty_arm(c, -1e9, 1e9, None)
                self._dirty_mesh(c.name, -1e9, 1e9)
            else:
                for f in c.valid:
                    c.valid[f] = False
            return [("action_changed", c.name)]
        d = diff_scans(c.scan, new)
        if any(len(k) == 4 and k[3] == "nla" for k in new):   # REVIEW: with NLA strips, key times are strip-local: dirty everything changed
            d = [(t, p, i, -1e9, 1e9) for t, p, i, lo, hi in d]
        c.scan = new
        st = static_snapshot(ob, new, is_arm)
        for key in set(st) | set(c.static):
            if st.get(key) != c.static.get(key):
                if is_arm and key and key in c.bidx:
                    self._dirty_arm(c, -1e9, 1e9, c.closure(c.bidx[key]))
                    self._dirty_mesh(c.name, -1e9, 1e9)
                    ev.append((c.name, key, "static", "static"))
                elif is_arm:
                    self._dirty_arm(c, -1e9, 1e9, None)
                    self._dirty_mesh(c.name, -1e9, 1e9)
                    ev.append((c.name, None, "static", "static"))
                else:
                    c.rev += 1
                    for f in c.valid:
                        c.valid[f] = False
                        c.ver[f] = next(_counter)
                    ev.append((c.name, None, "static", "static"))
        c.static = st
        for tag, path, idx, lo, hi in d:
            b = bone_of_path(path) if (is_arm and tag == "ob") else None
            if is_arm and b is not None and b in c.bidx:
                n = self._dirty_arm(c, lo, hi, c.closure(c.bidx[b]))
                self._dirty_mesh(c.name, lo, hi)
                ev.append((c.name, b, lo, hi))
            elif is_arm:
                self._dirty_arm(c, lo, hi, None)
                self._dirty_mesh(c.name, lo, hi)
                ev.append((c.name, None, lo, hi))
            else:
                c.rev += 1
                for f in c.valid:
                    if lo <= f <= hi:
                        c.valid[f] = False
                        c.ver[f] = next(_counter)
                ev.append((c.name, None, lo, hi))
        return ev

    def invalidate_frames(self, arm_name, bone, lo, hi):
        """explicit invalidation (used by the path drag): bone's dependents between lo..hi"""
        a = self.arms[arm_name]
        self._dirty_arm(a, lo, hi, a.closure(a.bidx[bone]) if bone else None)
        self._dirty_mesh(arm_name, lo, hi)

    def check_topology(self, arm_ob):
        """True when bones were added, removed, renamed, re-parented or resized: the cached matrices are then meaningless and are dropped."""
        a = self.arms.get(arm_ob.name)
        if a is None:
            return False
        old = a.topo_sig
        ArmCache.rebuild_topology(a, arm_ob)
        if a.topo_sig != old:
            a.mats.clear(); a.bvalid.clear(); a.ver.clear()
            return True
        return False

    # ---- filling -------------------------------------------------------------------------------------------------
    def tracked_objects(self):
        objs = []
        for n in list(self.arms) + list(self.objs) + list(self.meshes):
            ob = bpy.data.objects.get(n)
            if ob:
                objs.append(ob)
        return objs

    def fill_slice(self, budget_s=0.025, playhead=None, only_frames=None):
        """evaluate pending frames, nearest to the playhead first, for about budget_s seconds. Returns frames done."""
        pend = self.pending() if only_frames is None else set(only_frames)
        if not pend:
            return 0
        start_frame = self.scene.frame_current
        ph = start_frame if playhead is None else playhead
        order = sorted(pend, key=lambda f: (abs(f - ph), f))
        t0 = time.perf_counter()
        self.filling = True
        done = 0
        muted = mute_handlers() if self.ev.method == 'HIDDEN' else None
        try:
            self.ev.begin(self.tracked_objects())
            for f in order:
                self._fill_frame(f)
                done += 1
                if time.perf_counter() - t0 > budget_s:
                    break
        finally:
            self.filling = False
            if muted is not None:
                unmute_handlers(muted)
        left = len(order) - done
        if left == 0 and only_frames is None and not self.pending():
            self.ev.end(start_frame)
        elif self.ev.method == 'PLAYHEAD':
            self.ev.end(start_frame)
        dt = time.perf_counter() - t0
        self.stats["frames_filled"] += done
        self.stats["fill_time"] += dt
        self.stats["fill_ms"].append(dt * 1e3 / max(1, done))
        self.enforce_budget()
        return done

    def finish(self):
        self.ev.end(self.scene.frame_current if self.ev.method == 'HIDDEN' else getattr(self, "_restore", self.scene.frame_current))

    def _fill_frame(self, f):
        """Evaluate one frame in the hidden scene and copy what is needed: bone matrices (only if some needed bone is missing), tracked object matrices,
        mesh vertices if the ghosts want this frame. Writes only into the cache, never into the user's data."""
        dg = self.ev.depsgraph_at(f)
        for a in self.arms.values():
            ob = bpy.data.objects.get(a.name)
            if ob is None:
                continue
            need = self.need_bones.get(a.name)
            v = a.bvalid.get(f)
            if v is None or (need and not v[np.fromiter(need, np.int32)].all()) or (f not in a.mats):
                eo = ob.evaluated_get(dg)
                B = len(a.bnames)
                buf = np.empty(B * 16, np.float32)
                eo.pose.bones.foreach_get("matrix", buf)
                m = buf.reshape(B, 4, 4).transpose(0, 2, 1)   # foreach_get gives the columns first
                W = np.array(eo.matrix_world, np.float32)
                a.mats[f] = np.matmul(W[None], m)
                a.wmat[f] = W
                a.bvalid[f] = np.ones(B, bool)
                a.ver[f] = next(_counter)
                a.rev += 1
        for o in self.objs.values():
            if not o.valid.get(f, False):
                ob = bpy.data.objects.get(o.name)
                if ob is not None:
                    o.mats[f] = np.array(ob.evaluated_get(dg).matrix_world, np.float32)
                    o.valid[f] = True
                    o.ver[f] = next(_counter)
                    o.rev += 1
        if f in self.want_mesh:
            for mc in self.meshes.values():
                if not mc.valid.get(f, False) and self.mesh_wants(mc, f):     # REVIEW4: only the meshes that want this frame
                    ob = bpy.data.objects.get(mc.name)
                    if ob is not None:
                        self._fill_mesh(mc, ob, dg, f)

    def _fill_mesh(self, mc, ob, dg, f):
        """Copy the evaluated mesh of one frame. A vertex count that differs from the other frames (and from the base mesh) is a topology-changing
        modifier: skip that frame (see MeshCache.skip), clearing every frame here made the fill / evict loop run forever."""
        eo = ob.evaluated_get(dg)
        me = eo.data
        n = len(me.vertices)
        co = np.empty(n * 3, np.float32)
        me.vertices.foreach_get("co", co)
        W = np.array(eo.matrix_world, np.float32)
        pos = co.reshape(-1, 3) @ W[:3, :3].T + W[:3, 3]
        base_n = len(ob.data.vertices)
        if mc.nverts > 0 and n != mc.nverts and base_n == mc.base_n:
            # REVIEW: the evaluated vertex count changes with the frame (topology-changing modifier). Clearing every frame here made the
            # ghosts refill forever (fill/evict loop). Keep the frames we have, skip this one.
            mc.skip.add(f)
            mc.valid.pop(f, None); mc.pos.pop(f, None)
            return
        mc.base_n = base_n
        mc.skip.discard(f)
        if mc.nverts != n or mc.tris is None:
            if mc.nverts != n:
                mc.pos.clear(); mc.valid.clear(); mc.ver.clear(); mc.weights = None; mc.skip.clear()
            mc.nverts = n
            nt = len(me.loop_triangles)
            tri = np.empty(nt * 3, np.int32)
            me.loop_triangles.foreach_get("vertices", tri)
            mc.tris = tri.reshape(-1, 3)
            ne = len(me.edges)
            ed = np.empty(ne * 2, np.int32)
            me.edges.foreach_get("vertices", ed)
            mc.edges = ed.reshape(-1, 2)
        mc.pos[f] = np.ascontiguousarray(pos, np.float32)
        mc.valid[f] = True
        mc.ver[f] = next(_counter)

    def mesh_wants(self, mc, f):
        """REVIEW4: does this mesh need frame f? An object mesh: only its own onion frames; a character mesh: every wanted frame except the
        frames only an object asked for."""
        if f not in self.want_mesh:
            return False
        w = self.want_mesh_of.get(mc.name)
        if w is not None:
            return f in w
        return f not in self.obj_only_frames

    def trim_wanted(self):
        """the ghosts may only ask for as many mesh frames as the budget holds (nearest the playhead first), so filling never thrashes"""
        per = sum(mc.nverts * 12 for mc in self.meshes.values() if mc.nverts > 0)
        if per <= 0 or not self.want_mesh:
            return 0
        room = self.budget * 1048576.0 - sum(a.nbytes() for a in self.arms.values()) - sum(o.nbytes() for o in self.objs.values())
        k = max(1, int(room // per))
        if len(self.want_mesh) <= k:
            return 0
        ph = self.scene.frame_current
        keep = sorted(self.want_mesh, key=lambda f: (abs(f - ph), f))[:k]
        cut = len(self.want_mesh) - k
        self.want_mesh = set(keep)
        self.stats["trimmed"] = self.stats.get("trimmed", 0) + cut
        return cut

    def enforce_budget(self):
        """evict mesh frames nobody asks for, farthest from the playhead first. Wanted frames are never evicted (trim_wanted caps them)."""
        cap = self.budget * 1048576.0
        if self.bytes() <= cap:
            return 0
        ph = self.scene.frame_current
        items = sorted(((abs(f - ph), mc.name, f) for mc in self.meshes.values() for f in mc.pos if not self.mesh_wants(mc, f)), reverse=True)   # REVIEW4
        n = 0
        for _, name, f in items:
            if self.bytes() <= cap:
                break
            mc = self.meshes[name]
            mc.pos.pop(f, None); mc.valid.pop(f, None); mc.ver.pop(f, None)
            n += 1
        self.stats["evicted"] += n
        return n

    def drop_all(self):
        self.ev.end()
        self.arms.clear(); self.objs.clear(); self.meshes.clear()


# ----------------------------------------------------------------------------------------------------------------------
def key_frames_of_bone(c, bone):
    """frames of the keys of one bone (all channels), from the scan snapshot"""
    s = set()
    for k, arr in c.scan.items():
        if len(k) == 3 and k[0] == "ob" and bone_of_path(k[1]) == bone and arr.ndim == 2 and len(arr):
            s.update(np.round(arr[:, 0], 3).tolist())
    return sorted(s)


def key_frames_of_object(c):
    s = set()
    for k, arr in c.scan.items():
        if len(k) == 3 and k[0] == "ob" and arr.ndim == 2 and len(arr):
            s.update(np.round(arr[:, 0], 3).tolist())
    return sorted(s)


def key_types_of(ob, bones=None):
    """{frame: set of key types} of the keys of an armature's f-curves ('KEYFRAME', 'BREAKDOWN', 'MOVING_HOLD', 'EXTREME', 'JITTER'),
    optionally only the channels of some bones. Used by the 'Filter by Type' of the onion skin."""
    out = {}
    for fc in iter_fcurves(ob):
        if bones is not None and bone_of_path(fc.data_path) not in bones:
            continue
        for k in fc.keyframe_points:
            out.setdefault(int(round(k.co[0])), set()).add(k.type)
    return out


def key_frames_of_all(a):
    s = set()
    for k, arr in a.scan.items():
        if len(k) == 3 and arr.ndim == 2 and len(arr):
            s.update(np.round(arr[:, 0], 3).tolist())
    return sorted(s)


def deform_groups_for(arm_cache, bone_name, vgroup_names, include_children=True):
    """vertex groups that follow a bone: its own, its children's, and for control rigs (Rigify) the DEF- bones of the same name"""
    names = set()
    cands = [bone_name]
    if include_children and bone_name in arm_cache.bidx:
        for j in arm_cache.closure(arm_cache.bidx[bone_name]):
            cands.append(arm_cache.bnames[int(j)])
    core = re.sub(r'(_fk|_ik|_tweak|_parent|_master)(?=(\.|$))', '', bone_name)
    side = re.search(r'\.(L|R)$', core)
    base = re.sub(r'\.(L|R)(\.\d+)?$', '', core)
    for g in vgroup_names:
        if g in cands:
            names.add(g)
        elif g.startswith("DEF-" + base):
            gs = re.search(r'\.(L|R)(\.\d+)?$', g)
            if (side is None and gs is None) or (side and gs and gs.group(1) == side.group(1)):
                if re.fullmatch(re.escape("DEF-" + base) + r'(\.\d+)?(\.(L|R))?(\.\d+)?', g):
                    names.add(g)
    return names


def mesh_weights(mc, ob):
    """{group name: (vertex idx int32, weight float32)} of the ORIGINAL mesh (topology of the base mesh)"""
    if mc.weights is not None:
        return mc.weights
    me = ob.data
    names = {g.index: g.name for g in ob.vertex_groups}
    acc = {}
    for v in me.vertices:
        for g in v.groups:
            acc.setdefault(names.get(g.group), []).append((v.index, g.weight))
    mc.weights = {k: (np.array([a for a, _ in v], np.int32), np.array([b for _, b in v], np.float32)) for k, v in acc.items() if k}
    return mc.weights


def selected_part_mask(mc, ob, arm_cache, bones, include_children=True):
    """bool mask over the evaluated vertices (only valid when the evaluated mesh keeps the base vertex order: no topology change)"""
    w = mesh_weights(mc, ob)
    groups = set()
    for b in bones:
        groups |= deform_groups_for(arm_cache, b, list(w), include_children)
    mask = np.zeros(mc.nverts, bool)
    acc = np.zeros(len(ob.data.vertices), np.float32)
    for g in groups:
        idx, ww = w[g]
        acc[idx] += ww
    base = acc > 0.5
    if len(base) == mc.nverts:
        mask = base
    else:                                                     # subdivided: no clean mapping, fall back to the whole mesh
        mask[:] = True
    return mask, groups
