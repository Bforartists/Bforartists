# Weights Test (issue #7356): the sidebar tab. Bforartists habits: checkbox left of its label, plain titles.
# Must never: do work in draw() beyond reading data.
import textwrap

import bpy

from . import common as C
from . import controls, posing

_MODES = {'OBJECT', 'POSE', 'PAINT_WEIGHT', 'EDIT_MESH', 'EDIT_ARMATURE'}


def note(layout, context, text):
    """A label wrapped to the sidebar's width, so nothing is cut off."""
    width = context.region.width / context.preferences.system.ui_scale
    col = layout.column(align=True)
    col.scale_y = 0.8
    for line in textwrap.wrap(text, max(20, int((width - 30) / 6.8))):
        col.label(text=line)


def error_line(layout, context):
    """A failed or unsolved run in the alert colour, above the ordinary result lines."""
    text = C.last.get("error")
    if not text:
        return
    box = layout.box()
    box.alert = True
    box.label(text="Error", icon='ERROR')
    note(box, context, text)


def _method_items(self, context):
    items = [(e["name"], e["name"], e["note"]) for e in C.methods()]
    C.last["items"] = items          # Blender needs the strings to stay alive
    return items


class WTEST_PG_tick(bpy.types.PropertyGroup):
    use: bpy.props.BoolProperty(name="Compare this method")


class Panel:
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Weights Test"

    @classmethod
    def poll(cls, context):
        return context.mode in _MODES


class WTEST_PT_weigh(Panel, bpy.types.Panel):
    bl_label = "Weigh"

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        layout.menu("WTEST_MT_cases", icon='ARMATURE_DATA')
        layout.prop(scene, "wtest_arm", text="")
        arm, meshes = C.target_arm(context), C.target_meshes(context)
        if meshes:
            names = ", ".join(o.name for o in meshes)
            note(layout, context, "Meshes: %s (%d points)" % (names, sum(len(o.data.vertices) for o in meshes)))
            if arm and not any(g.name in arm.data.bones for o in meshes for g in o.vertex_groups):
                note(layout, context, "No bone weights yet: posing will not move the mesh. Press Weigh.")
        else:
            note(layout, context, "Meshes: select one or more")
        if arm and scene.wtest_arm != arm:
            note(layout, context, "Using armature: %s" % arm.name)
        layout.prop(scene, "wtest_method", text="")
        entry = C.method(scene.wtest_method)
        note(layout, context, entry["note"])
        if arm and meshes:
            seconds, words = C.estimate(entry, meshes, arm)
            if seconds and seconds > 10:
                words += ". The window stops answering while it works; that is normal. It cannot be cancelled."
            note(layout, context, words)
        row = layout.row()
        row.scale_y = 1.4
        row.operator("wtest.weigh", icon='MOD_ARMATURE')
        error_line(layout, context)
        for line in C.last.get("result", []):
            note(layout, context, line)


class WTEST_PT_compare(Panel, bpy.types.Panel):
    bl_label = "Compare"

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        col = layout.column(align=True)
        for tick in scene.wtest_ticks:
            col.prop(tick, "use", text=C.method(tick.name)["short"])
        layout.prop(scene, "wtest_at_origin")
        if scene.wtest_at_origin:
            note(layout, context, "Each copy is weighed at the origin and then moved aside.")
        col = layout.column(align=True)
        col.operator("wtest.compare", icon='DUPLICATE')
        col.operator("wtest.compare_remove", icon='TRASH')
        col = layout.column(align=True)
        col.operator("wtest.difference", text="Differences from Today", icon='COLOR')
        col.operator("wtest.repaint", text="Points to Repaint", icon='BRUSH_DATA')
        col.operator("wtest.normal_shading", icon='SHADING_SOLID')
        for line in C.last.get("difference", []) + C.last.get("repaint", []):
            note(layout, context, line)
        if C.last.get("difference"):
            note(layout, context, "Grey same, yellow some, red half or more, pink no weight.")


class WTEST_PT_poses(Panel, bpy.types.Panel):
    bl_label = "Test Poses"

    def draw(self, context):
        layout = self.layout
        arm = C.target_arm(context)
        if arm is None:
            note(layout, context, "Pick an armature.")
            return
        kind = posing.kind_of(arm)
        if posing.is_control_rig(arm):
            note(layout, context, "This is a control rig. Pose it with its own controls.")
        elif kind is None:
            note(layout, context, "These bone names are not the test skeletons'. Pose it yourself in Pose Mode.")
        else:
            grid = layout.grid_flow(columns=2, align=True, even_columns=True, row_major=True)
            for label, _ in posing.buttons(arm):
                grid.operator("wtest.pose", text=label, icon='POSE_HLT').pose = label
        layout.operator("wtest.pose_reset", icon='LOOP_BACK')


class _Control(Panel):
    control = ""

    @classmethod
    def poll(cls, context):
        return context.mode in _MODES and cls.control in C.method(context.scene.wtest_method)["controls"]


class WTEST_PT_ring(_Control, bpy.types.Panel):
    bl_label = "Joint Ring"
    control = "ring"

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        marked = C.method(scene.wtest_method)["options"].get("radii") == "marked"
        if marked:
            note(layout, context, "The ring is a factor stored on the bone (volume_ring): below 1 is a tight joint, "
                                  "above 1 a soft one. Bone radii only show it.")
        else:
            note(layout, context, "The ring is the bone's envelope radius: small is a tight joint, large a soft one.")
        note(layout, context, "Works at elbow, knee and finger. Where three or more bones meet (hip, palm, "
                              "shoulder) it does little or goes the wrong way: a known open point.")
        arm = C.target_arm(context)
        shown = arm is not None and arm.data.display_type == 'ENVELOPE'
        layout.operator("wtest.rings_show", text="Hide Rings" if shown else "Show Rings", icon='BONE_DATA')
        if marked:
            note(layout, context, "Select bones in Pose Mode and use the button below. Scaling a ball by hand "
                                  "is ignored by this method.")
            for name, value in controls.stored_rings(context, arm):
                note(layout, context, "%s: %.2f x" % (name, value))
        else:
            note(layout, context, "By hand: Edit Mode on the armature, click a joint ball, then "
                                  "Armature menu, Transform, Scale Radius. Or here: select bones in Pose Mode.")
        col = layout.column(align=True)
        col.prop(scene, "wtest_ring_factor")
        col.operator("wtest.rings_scale", icon='DRIVER_DISTANCE')
        layout.operator("wtest.resolve", icon='FILE_REFRESH')
        error_line(layout, context)
        if marked:
            for line in C.last.get("result", [])[:1]:
                note(layout, context, line)
        note(layout, context, "Re-solve: up to a few seconds at an elbow; 4 to 28 s at shoulder, hip or chest "
                              "of a detailed body.")
        layout.operator("wtest.rings_measure", icon='DRIVER_DISTANCE')


class WTEST_PT_cut(_Control, bpy.types.Panel):
    bl_options = {'DEFAULT_CLOSED'}
    bl_label = "Cut and Protect"
    control = "cut"

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        note(layout, context, "Select in Edit Mode, then press a button. Weigh again to use the marks.")
        note(layout, context, "Cut with a single line of edges or whole faces. A wide painted band cuts nothing.")
        layout.prop(scene, "wtest_use_cut")
        col = layout.column(align=True)
        col.operator("wtest.mark_cut", text="Mark Cut from Selection", icon='MOD_BEVEL').clear = False
        col.operator("wtest.mark_cut", text="Clear Cut", icon='X').clear = True
        layout.prop(scene, "wtest_use_protect")
        col = layout.column(align=True)
        col.operator("wtest.mark_protect", text="Protect Selected Vertices", icon='PINNED').clear = False
        col.operator("wtest.mark_protect", text="Clear Protect", icon='X').clear = True


class WTEST_PT_clothes(_Control, bpy.types.Panel):
    bl_options = {'DEFAULT_CLOSED'}
    bl_label = "Clothes"
    control = "clothes"

    def draw(self, context):
        layout = self.layout
        layout.prop(context.scene, "wtest_clothes", text="")
        note(layout, context, "Tick the meshes that are clothing:")
        col = layout.column(align=True)
        for o in C.target_meshes(context):
            col.prop(o, "wtest_clothing", text=o.name)


_CLASSES = (WTEST_PG_tick, WTEST_PT_weigh, WTEST_PT_compare, WTEST_PT_poses, WTEST_PT_ring, WTEST_PT_cut,
            WTEST_PT_clothes)


def fill_ticks(scene):
    """One tick per listed method; new lines in the list file appear unticked."""
    ticks = scene.wtest_ticks
    names = [e["name"] for e in C.methods()]
    if [t.name for t in ticks] == names:
        return
    old = {t.name: t.use for t in ticks}
    first = not old
    ticks.clear()
    for e in C.methods():
        t = ticks.add()
        t.name = e["name"]
        t.use = old.get(t.name, first and e["short"] in ("Today", "Volume walls", "Volume ring"))


def _tick_timer():
    for scene in bpy.data.scenes:
        fill_ticks(scene)
    return 2.0


def register():
    for c in _CLASSES:
        bpy.utils.register_class(c)
    S = bpy.types.Scene
    S.wtest_arm = bpy.props.PointerProperty(type=bpy.types.Object, poll=lambda s, o: o.type == 'ARMATURE')
    S.wtest_method = bpy.props.EnumProperty(name="Method", items=_method_items)
    S.wtest_ticks = bpy.props.CollectionProperty(type=WTEST_PG_tick)
    S.wtest_at_origin = bpy.props.BoolProperty(
        name="Weigh Copies at the Origin", default=True,
        description="Today's method gives wrong weights away from the world origin. Off shows that")
    S.wtest_ring_factor = bpy.props.FloatProperty(name="Ring Scale", default=2.0, min=0.1, max=6.0,
                                                  description="Multiplier for the rings of the selected bones")
    S.wtest_use_cut = bpy.props.BoolProperty(name="Use Cut Marks", default=True,
                                             description="Weights do not cross the marked places")
    S.wtest_use_protect = bpy.props.BoolProperty(name="Keep Protected Weights", default=True,
                                                 description="Points marked as protected keep their weights")
    S.wtest_clothes = bpy.props.EnumProperty(name="Clothes", items=[
        ('BODY', "With the body", "Clothes and skin are weighed as one body"),
        ('COPY', "Copy from skin below (for tight clothes)",
         "Skin is weighed alone, clothing takes the weights under it. Not for loose clothes")])
    bpy.types.Object.wtest_clothing = bpy.props.BoolProperty(name="Clothing", default=False)
    bpy.app.timers.register(_tick_timer, first_interval=0.1, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(_tick_timer):
        bpy.app.timers.unregister(_tick_timer)
    for name in ("arm", "method", "ticks", "at_origin", "ring_factor", "use_cut", "use_protect",
                 "clothes"):
        delattr(bpy.types.Scene, "wtest_" + name)
    del bpy.types.Object.wtest_clothing
    for c in reversed(_CLASSES):
        bpy.utils.unregister_class(c)
