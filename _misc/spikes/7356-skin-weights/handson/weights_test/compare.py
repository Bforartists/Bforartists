# Weights Test (issue #7356): side by side copies of the character, one per ticked method.
# Must never: change the artist's own meshes, or leave anything behind after "Remove Copies".
import bpy
import numpy as np
from mathutils import Matrix, Vector

from . import common as C
from . import controls, view, weigh

COLLECTION = "Weights Test Compare"
_KINDS = ("objects", "meshes", "armatures", "curves", "materials", "fonts", "collections", "shape_keys")


def copies():
    return [o for o in bpy.data.objects if "wtest_copy" in o]


def remove_all():
    """Every copy, label and the data made for them. Returns how many objects went."""
    gone = [o for o in bpy.data.objects if "wtest_copy" in o or "wtest_label" in o]
    data = {o.data for o in gone if o.data}
    count = len(gone)
    bpy.data.batch_remove(gone)
    bpy.data.batch_remove([d for d in data if d.users == 0])
    col = bpy.data.collections.get(COLLECTION)
    if col:
        bpy.data.collections.remove(col)
    C.last.pop("repaint", None)
    C.last.pop("difference", None)
    return count


def _bounds(meshes):
    pts = np.array([o.matrix_world @ v.co for o in meshes for v in o.data.vertices], np.float64)
    return pts.min(0), pts.max(0)


def _copy_mesh(context, obj, col, suffix):
    new = obj.copy()
    new.data = obj.data.copy()
    new.name = "%s | %s" % (obj.name, suffix)
    new["wtest_copy"] = suffix
    new["wtest_source"] = obj.name
    col.objects.link(new)
    return new


def weigh_copies(context, entry, sources, arm, col, at_origin, tag):
    """Copies of the source meshes weighted by one method, still standing where the originals stand."""
    made = [_copy_mesh(context, o, col, tag) for o in sources]
    context.view_layer.update()
    lo, hi = _bounds(sources)
    shift = Vector((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))
    if not at_origin:
        shift = Vector()
    saved = []
    # Always a throwaway armature: a method may write bone radii, and Compare must not change the artist's.
    temp_arm = arm.copy()
    temp_arm.data = arm.data.copy()
    try:
        temp_arm["wtest_copy"] = "temporary"
        col.objects.link(temp_arm)
        world = arm.matrix_world.copy()
        temp_arm.parent = None
        temp_arm.matrix_world = Matrix.Translation(shift) @ world
        for o in made:
            world = o.matrix_world.copy()
            saved.append((o, o.parent, o.matrix_parent_inverse.copy(), o.matrix_basis.copy()))
            o.parent = None
            o.matrix_world = Matrix.Translation(shift) @ world
            for m in o.modifiers:
                if m.type == 'ARMATURE' and m.object == arm:
                    m.object = temp_arm
        context.view_layer.update()
        reply = weigh.run(context, entry, made, temp_arm, weigh.options_for(entry, context.scene, made))
    finally:
        for o, parent, inverse, basis in saved:
            o.parent, o.matrix_parent_inverse, o.matrix_basis = parent, inverse, basis
            for m in o.modifiers:
                if m.type == 'ARMATURE' and m.object == temp_arm:
                    m.object = arm
        data = temp_arm.data
        bpy.data.objects.remove(temp_arm)
        bpy.data.armatures.remove(data)
    controls.forget_session()
    return made, reply


def frame_all(context):
    """Zoom out so that every copy is on screen; the artist's viewing direction stays."""
    for window in context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == 'VIEW_3D':
                region = next(r for r in area.regions if r.type == 'WINDOW')
                with context.temp_override(window=window, area=area, region=region):
                    bpy.ops.view3d.view_all()


def _label(col, text, location, size):
    """An empty that shows its name: viewport text stays readable at any zoom and needs no font data."""
    obj = bpy.data.objects.new(text, None)
    obj.location, obj.empty_display_size = location, size
    obj.show_name = obj.show_in_front = True
    obj["wtest_label"] = True
    obj.hide_select = True
    col.objects.link(obj)


class WTEST_OT_compare(weigh.Stepped, bpy.types.Operator):
    bl_idname = "wtest.compare"
    bl_label = "Compare Side by Side"
    bl_description = ("Make one copy of the character per ticked method, next to each other, all following the same "
                      "pose. Esc stops between two methods, not in the middle of one")
    bl_options = {'REGISTER', 'UNDO'}

    ask: bpy.props.BoolProperty(default=True, options={'SKIP_SAVE'})

    def invoke(self, context, event):
        arm, meshes = C.target_arm(context), C.target_meshes(context)
        if self.ask and arm and meshes:
            total = sum(C.estimate(C.method(i.name), meshes, arm)[0] or 0 for i in context.scene.wtest_ticks if i.use)
            if total > 20:
                return context.window_manager.invoke_confirm(
                    self, event, title="This takes a while", confirm_text="Compare",
                    message="About %s in all. The window stops answering. Esc stops after the running method."
                    % C.nice_time(total))
        return self.execute(context)

    def plan(self, context):
        scene = context.scene
        picked = [C.method(i.name) for i in scene.wtest_ticks if i.use]
        if not picked:
            picked = [C.reference()]
        sources, arm = C.target_meshes(context), C.target_arm(context)
        names, arm_name = [o.name for o in sources], arm.name
        remove_all()
        col = bpy.data.collections.new(COLLECTION)
        scene.collection.children.link(col)
        lo, hi = _bounds(sources)
        width, height = hi[0] - lo[0], hi[2] - lo[2]
        step = max(width * 1.1, width + 0.15 * height)
        size = 0.03 * height
        base = Vector((lo[0] + 0.35 * width, lo[1], lo[2] - 0.08 * height))    # names start at the point
        _label(col, "Yours, unchanged", base, size)
        self.lines = []
        self.errors = []

        def one(i, entry):
            def work():
                src = [bpy.data.objects[n] for n in names]
                with C.object_mode(context):
                    made, reply = weigh_copies(context, entry, src, bpy.data.objects[arm_name], col,
                                               scene.wtest_at_origin, entry["short"])
                dx = step * (i + 1)
                for o in made:
                    o["wtest_method"] = entry["name"]
                    # An offset after the Armature modifier: the copy keeps the artist's armature and pose.
                    mod = o.modifiers.new("Weights Test Offset", 'DISPLACE')
                    mod.direction, mod.space, mod.mid_level, mod.strength = 'X', 'GLOBAL', 0.0, float(dx)
                if reply["error"]:
                    self.errors.append("%s: %s" % (entry["short"], reply["error"]))
                _label(col, "%s, %s%s" % (entry["short"], C.nice_time(reply["seconds"]),
                                          ", ERROR" if reply["error"] else ""),
                       base + Vector((dx, 0, 0)), size)
                self.lines.append("%s: %s" % (entry["short"], C.nice_time(reply["seconds"])))
            return (entry["name"], work)

        return [one(i, e) for i, e in enumerate(picked)]

    def abort(self, context):
        remove_all()
        self.report({'WARNING'}, "Compare stopped; copies removed")
        return {'CANCELLED'}

    def done(self, context):
        C.last["compare"] = self.lines
        frame_all(context)
        C.last["error"] = " ".join(self.errors) or None
        if self.errors:
            self.report({'ERROR'}, C.last["error"])
        else:
            self.report({'INFO'}, "Copies ready. " + ", ".join(self.lines))
        return {'FINISHED'}


class WTEST_OT_compare_remove(bpy.types.Operator):
    bl_idname = "wtest.compare_remove"
    bl_label = "Remove Copies"
    bl_description = "Delete the compare copies and their labels, and show the normal viewport colours again"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        with C.object_mode(context):
            count = remove_all()
            view.normal_shading(context)
        C.last.pop("compare", None)
        self.report({'INFO'}, "Removed %d objects" % count)
        return {'FINISHED'}


def register():
    bpy.utils.register_class(WTEST_OT_compare)
    bpy.utils.register_class(WTEST_OT_compare_remove)


def unregister():
    bpy.utils.unregister_class(WTEST_OT_compare_remove)
    bpy.utils.unregister_class(WTEST_OT_compare)
