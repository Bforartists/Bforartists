# Weights Test (issue #7356): the artist's controls of the new method: joint ring, cut, protect, re-solve.
# Data conventions are those of the ring record: the ring is the child bone's head radius (and a connected
# parent's tail radius); cut and protect are the vertex groups "weights_cut" and "weights_protect".
# Must never: change bone positions or mesh shape, or switch envelope deformation on.
import contextlib
import importlib
import time

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import common as C

_session = {}


def _by_envelope(meshes):
    return any(m.type == 'ARMATURE' and m.use_bone_envelopes for o in meshes for m in o.modifiers)


def _marked(entry):
    """True for the method that reads a ring from the bone's own property and ignores bone radii."""
    return bool(entry) and entry["options"].get("radii") == "marked"


def stored_rings(context, arm, limit=6):
    """(bone, factor) of the selected bones, else of all bones, that carry a ring. For the panel: reads only."""
    if arm is None:
        return []
    names = selected_bones(arm) or [b.name for b in arm.data.bones]
    found = [(n, arm.data.bones[n].get("volume_ring")) for n in names if n in arm.data.bones]
    return [(n, v) for n, v in found if isinstance(v, float)][:limit]


def scale_marked(entry, meshes, arm, names, factor):
    """Multiply the stored ring of these bones, then let the method redraw the radii. Object Mode must be on.
    Returns (rings scaled, bones without a joint)."""
    cloth = []
    if bpy.context.scene.wtest_clothes == 'COPY' and not all(m.wtest_clothing for m in meshes):
        cloth = [m for m in meshes if m.wtest_clothing]
    with C.loaded(entry) as module:
        method = module.controls
        o = dict(module.DEFAULTS, radii="marked", write_radii=True)
        rings = method.Rings([m for m in meshes if m not in cloth], arm, o)
        joints = {j["name"]: j for j in rings.joints}
        for name in names:
            if name in joints:
                rings.mark(joints[name], (method.marked_factor(arm.data.bones[name]) or 1.0) * factor)
        rings.read()
        rings.write_measured()
    done = [n for n in names if n in joints]
    return len(done), len(names) - len(done)


def measure_rings(entry, meshes, arm, only_default=False):
    """Ring = thickness of the body at each joint, computed the way the method computes it, so that its
    "auto" rule later sees these rings as measured and not as dragged. only_default: leave set rings alone."""
    if _by_envelope(meshes):
        raise RuntimeError("A mesh deforms by envelopes: its bone radii are not to be overwritten")
    cloth = []
    if bpy.context.scene.wtest_clothes == 'COPY' and not all(m.wtest_clothing for m in meshes):
        cloth = [m for m in meshes if m.wtest_clothing]
    meshes = [m for m in meshes if m not in cloth]
    am = np.array(arm.matrix_world, np.float64)
    bones = [b for b in arm.data.bones if b.use_deform]
    scale = float(abs(np.linalg.det(am[:3, :3])) ** (1 / 3))
    count = 0
    with C.loaded(entry) as module:
        merged = getattr(module, "controls", None)
        if merged:
            # The merged method owns its ring rule (one shared value for connected siblings): use it as it is.
            keep = "marked" if _marked(entry) else "auto"
            o = dict(module.DEFAULTS, radii=keep if only_default else "measure", write_radii=True)
            rings = merged.Rings(meshes, arm, o)
            rings.write_measured()
            return len(rings.joints) - len(rings.kept)
        volume_heat, vh_ring = module.volume_heat, module.vh_ring
        points, normals, tris, counts = volume_heat.collect(meshes)
        centre = (points.min(0) + points.max(0)) / 2
        points = points - centre
        segments = [tuple(am[:3, :3] @ np.array(v) + am[:3, 3] - centre for v in (b.head_local, b.tail_local))
                    for b in bones]
        h, _ = volume_heat.choose_cube_size(points, normals, tris, counts, points.min(0), points.max(0),
                                            dict(module.DEFAULTS))
        tree = BVHTree.FromPolygons(points.tolist(), tris.tolist())
        extra = []
        if vh_ring.find_joints.__code__.co_argcount > 2:          # the reviewed version also follows rig parents
            extra = [lambda v: am[:3, :3] @ np.array(v) + am[:3, 3] - centre]
        for joint in vh_ring.find_joints(bones, segments, *extra):
            child, parent = bones[joint["child"]], bones[joint["parent"]]
            joined = joint["connected"] and child.parent == parent
            if only_default and not module.looks_default(child, parent, joined):
                continue
            child.head_radius = max(vh_ring.body_radius(tree, joint), 0.5 * h) / scale
            if joined:
                parent.tail_radius = child.head_radius
            count += 1
    return count


# ---- keeping the solver of the last run, so a dragged ring is solved in seconds ----

@contextlib.contextmanager
def capture_session(module):
    """Get hold of the method's Session object without changing what compute_weights does."""
    made = []
    owner = getattr(module, "controls", module)       # the merged method keeps Session in its controls.py
    original = getattr(owner, "Session", None)
    if original is None:
        yield made
        return

    class Kept(original):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            made.append(self)

    owner.Session = Kept
    try:
        yield made
    finally:
        owner.Session = original


def _state(meshes, arm):
    """What the kept solver was built from. Any change means: solve from the start."""
    out = [arm.name, tuple(tuple(np.round(b.head_local, 5)) + tuple(np.round(b.tail_local, 5))
                           for b in arm.data.bones if b.use_deform)]
    for o in meshes:
        co = np.empty(len(o.data.vertices) * 3, np.float32)
        o.data.vertices.foreach_get("co", co)
        out.append((o.name, hash(co.tobytes()), tuple(tuple(r) for r in o.matrix_world)))
        for name in (C.CUT, C.PROTECT):
            g = o.vertex_groups.get(name)
            if g is None:
                continue
            marked = [(v.index, tuple((o.vertex_groups[e.group].name, round(e.weight, 3)) for e in v.groups))
                      for v in o.data.vertices if any(e.group == g.index and e.weight > 0.5 for e in v.groups)]
            out.append((name, hash(tuple(marked))))
    return tuple(out)


def remember_session(entry, meshes, arm, options, session):
    _session.clear()
    _session.update(method=entry["name"], meshes=[o.name for o in meshes], arm=arm.name, options=dict(options),
                    session=session)
    _session["state"] = None             # filled once the parents are back


def forget_session():
    _session.clear()


def settle_session(context):
    """Called after a run, when the scene is as the artist has it again."""
    if _session and _session["state"] is None:
        meshes = [bpy.data.objects[n] for n in _session["meshes"]]
        _session["state"] = _state(meshes, bpy.data.objects[_session["arm"]])


def resolve(context, entry, meshes, arm):
    """Only the joints whose ring changed, when the last solve can be reused; otherwise a full solve."""
    from . import weigh
    C.last["error"] = None
    names = [o.name for o in meshes]
    scene = context.scene
    options = weigh.options_for(entry, scene, meshes)
    reusable = (_session.get("method") == entry["name"] and _session.get("meshes") == names
                and _session.get("arm") == arm.name and _session.get("state") == _state(meshes, arm)
                and _session["options"] == options)
    if not reusable:
        reply = weigh.run(context, entry, meshes, arm, options)
        settle_session(context)
        C.last["error"] = reply["error"]
        return "Full solve: %s" % C.nice_time(reply["seconds"])
    start = time.perf_counter()
    s = _session["session"]
    with C.loaded(entry) as module:
        cloth = [m for m in meshes if m.name in set(options.get("clothes", ()))]
        s.meshes = [m for m in meshes if m not in cloth]      # fresh references: undo replaces objects
        s.arm = arm
        s.bones = [b for b in arm.data.bones if b.use_deform]
        merged = getattr(module, "controls", None)
        if merged:
            # There a bone radius is a factor on the measured ring, by the method's own "auto" rule.
            s.rings.bones = s.bones
            s.rings.read()
            wanted = [f * j["body"] for f, j in zip(s.rings.factors, s.joints)]
        else:
            wanted = [arm.data.bones[j["name"]].head_radius * s.scale for j in s.joints]
        changed = [(j["name"], new) for j, new, old in zip(s.joints, wanted, s.radii)
                   if abs(new - old) > 1e-4 * max(old, 1e-9)]
        seen = len(getattr(s, "warnings", ()))           # the kept solver collects them: look at new ones only
        for name, radius in changed:
            s.drag(name, radius, local=True, write=False)
        w = s.weights()
        s.write(w)
        if entry.get("errors"):
            lost = int((w.sum(1) < 1e-4).sum())
            C.last["error"] = weigh.failure(entry, {"warnings": s.warnings[seen:], "ok": not lost,
                                                    "points_without_weight": lost, "message": "re-solve"})
        if cloth:
            vh_clothes = importlib.import_module("vh_clothes")       # the method's own, path set by loaded()
            extra = [(merged or module).read_groups] if "read" in vh_clothes.copy_from_skin.__code__.co_varnames else []
            vh_clothes.copy_from_skin(cloth, s.meshes, arm, s.names, w, *extra)
    if C.last["error"]:
        forget_session()
    return "Re-solved %d changed rings in %s" % (len(changed), C.nice_time(time.perf_counter() - start))


# ---- operators ----

def _ring_entry(context):
    entry = C.method(context.scene.wtest_method)
    if "ring" in entry["controls"]:
        return entry
    return next((e for e in C.methods() if "ring" in e["controls"]), None)


class WTEST_OT_rings_show(bpy.types.Operator):
    bl_idname = "wtest.rings_show"
    bl_label = "Show or Hide Rings"
    bl_description = ("Switch the armature between Envelope display (the round ends are the joint rings) and the "
                      "display it had. Rings that were never set are measured first")
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        arm, meshes, entry = C.target_arm(context), C.target_meshes(context), _ring_entry(context)
        if arm is None or entry is None:
            self.report({'ERROR'}, "Pick an armature")
            return {'CANCELLED'}
        data = arm.data
        if data.display_type == 'ENVELOPE':
            data.display_type = data.get("weights_test_old_display", 'OCTAHEDRAL')
        else:
            if meshes:
                with C.object_mode(context):
                    measure_rings(entry, meshes, arm, only_default=True)
            data["weights_test_old_display"] = data.display_type
            data.display_type = 'ENVELOPE'
            arm.show_in_front = True
        return {'FINISHED'}


class WTEST_OT_rings_measure(bpy.types.Operator):
    bl_idname = "wtest.rings_measure"
    bl_label = "Measure Rings Again"
    bl_description = "Set every ring to the thickness of the body at its joint. Overwrites rings you have dragged"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        arm, meshes, entry = C.target_arm(context), C.target_meshes(context), _ring_entry(context)
        if arm is None or entry is None or not meshes:
            self.report({'ERROR'}, "Pick an armature and select the meshes")
            return {'CANCELLED'}
        with C.object_mode(context):
            count = measure_rings(entry, meshes, arm)
        self.report({'INFO'}, "Measured %d rings" % count)
        return {'FINISHED'}


def selected_bones(arm):
    if arm.mode == 'EDIT':
        return [b.name for b in arm.data.edit_bones if b.select or b.select_head]
    return [pb.name for pb in arm.pose.bones if getattr(pb, "select", getattr(pb.bone, "select", False))]


class WTEST_OT_rings_scale(bpy.types.Operator):
    bl_idname = "wtest.rings_scale"
    bl_label = "Scale Selected Rings"
    bl_description = ("Multiply the ring of each selected bone (the joint at its start) by the slider value. "
                      "Then press Re-solve")
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        arm = C.target_arm(context)
        if arm is None:
            self.report({'ERROR'}, "Pick an armature")
            return {'CANCELLED'}
        names = selected_bones(arm)
        if not names:
            self.report({'WARNING'}, "Select a bone in Pose Mode first: the ring at its start is scaled")
            return {'CANCELLED'}
        entry, meshes = _ring_entry(context), C.target_meshes(context)
        factor = context.scene.wtest_ring_factor
        if _marked(entry):
            if not meshes:
                self.report({'ERROR'}, "Select the meshes too: the ring is a share of the body's size there")
                return {'CANCELLED'}
            with C.object_mode(context):
                done, without = scale_marked(entry, meshes, arm, names, factor)
            if not done:
                self.report({'WARNING'}, "No joint at the start of the selected bones: nothing to scale")
                return {'CANCELLED'}
            extra = " (%d bones have no joint)" % without if without else ""
            self.report({'INFO'}, "Scaled %d rings by %.2f%s. Now press Re-solve" % (done, factor, extra))
            return {'FINISHED'}
        if entry and meshes:                         # never scale a radius that was never measured
            with C.object_mode(context):
                measure_rings(entry, meshes, arm, only_default=True)
        with C.object_mode(context):
            for name in names:
                bone = arm.data.bones[name]
                bone.head_radius *= factor
                parent = bone.parent
                if parent and (parent.tail_local - bone.head_local).length < 1e-4 * max(bone.length, 1e-9):
                    parent.tail_radius = bone.head_radius
        self.report({'INFO'}, "Scaled %d rings by %.2f. Now press Re-solve" % (len(names), factor))
        return {'FINISHED'}


class WTEST_OT_resolve(bpy.types.Operator):
    bl_idname = "wtest.resolve"
    bl_label = "Re-solve"
    bl_description = ("Weigh again with your rings. After a Weigh with the same settings only the joints whose ring "
                      "changed are solved; otherwise it is a full solve and cannot be cancelled")
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        arm, meshes, entry = C.target_arm(context), C.target_meshes(context), _ring_entry(context)
        if arm is None or entry is None or not meshes:
            self.report({'ERROR'}, "Pick an armature and select the meshes")
            return {'CANCELLED'}
        if context.window:
            context.window.cursor_set('WAIT')
        try:
            with C.object_mode(context):
                text = resolve(context, entry, meshes, arm)
        finally:
            if context.window:
                context.window.cursor_set('DEFAULT')
        C.last["result"] = [text]
        if C.last.get("error"):
            self.report({'ERROR'}, C.last["error"])
        else:
            self.report({'INFO'}, text)
        return {'FINISHED'}


class _Mark:
    bl_options = {'REGISTER', 'UNDO'}
    group = C.CUT
    clear: bpy.props.BoolProperty(options={'SKIP_SAVE'})

    def execute(self, context):
        obj = context.view_layer.objects.active
        meshes = C.target_meshes(context)
        if obj and obj.type == 'MESH' and obj.mode != 'OBJECT':
            meshes = [obj]
        if not meshes:
            self.report({'ERROR'}, "Select a mesh")
            return {'CANCELLED'}
        total = 0
        with C.object_mode(context):
            for o in meshes:
                g = o.vertex_groups.get(self.group)
                if self.clear:
                    if g:
                        o.vertex_groups.remove(g)
                        total += 1
                    continue
                picked = [v.index for v in o.data.vertices if v.select]
                if not picked:
                    continue
                if len(picked) == len(o.data.vertices):
                    self.report({'WARNING'}, "Everything is selected on %s: select only the part (Edit Mode)" % o.name)
                    return {'CANCELLED'}
                g = g or o.vertex_groups.new(name=self.group)
                g.add(picked, 1.0, 'REPLACE')
                total += len(picked)
        if self.clear:
            self.report({'INFO'}, "Cleared on %d meshes" % total)
        elif not total:
            self.report({'WARNING'}, "Nothing selected: select in Edit Mode first")
            return {'CANCELLED'}
        else:
            self.report({'INFO'}, "Marked %d points in the group %s" % (total, self.group))
        return {'FINISHED'}


class WTEST_OT_mark_cut(_Mark, bpy.types.Operator):
    bl_idname = "wtest.mark_cut"
    bl_label = "Mark Cut"

    @classmethod
    def description(cls, context, properties):
        if properties.clear:
            return "Remove all cut marks of the selected meshes"
        return ("Add the selected points to the group weights_cut. A face with all corners marked is a wall; "
                "other marked edges are a cut line driven into the body")


class WTEST_OT_mark_protect(_Mark, bpy.types.Operator):
    bl_idname = "wtest.mark_protect"
    bl_label = "Protect"
    group = C.PROTECT

    @classmethod
    def description(cls, context, properties):
        if properties.clear:
            return "Remove all protect marks of the selected meshes"
        return "Add the selected points to the group weights_protect: the next run keeps their painted weights"


_CLASSES = (WTEST_OT_rings_show, WTEST_OT_rings_measure, WTEST_OT_rings_scale, WTEST_OT_resolve,
            WTEST_OT_mark_cut, WTEST_OT_mark_protect)


def register():
    for c in _CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(_CLASSES):
        bpy.utils.unregister_class(c)
    forget_session()
