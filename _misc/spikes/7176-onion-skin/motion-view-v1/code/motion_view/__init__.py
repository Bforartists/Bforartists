"""Motion View (research prototype v1): onion-skin ghosts and editable motion paths drawn from one pose cache.
Plain Python (bpy, gpu, numpy). Nothing is stored in the .blend except the Blender motion paths you ask for with 'Bake'."""
bl_info = {
    "name": "Motion View (prototype)",
    "author": "Bforartists research",
    "version": (0, 1, 0),
    "blender": (5, 4, 0),
    "location": "3D View > Sidebar > Motion",
    "description": "Ghosts and live, editable motion paths from an automatic pose cache",
    "category": "Animation",
}

import bpy
from bpy.props import (BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty, IntProperty, PointerProperty, StringProperty)
from . import mv_cache, mv_paths, mv_draw, mv_manip, mv_runtime, mv_ops
from .mv_runtime import RT, CfgView
from .mv_cache import DEFAULTS as DF


def _touch(self, context):
    RT.targets_flag = True
    if RT.drawer:
        RT.drawer.paths.clear()
        RT.drawer.ghosts.clear() if False else None
    RT.redraw()


def _style_touch(self, context):
    if RT.drawer:
        RT.drawer.ghosts.clear()
    _touch(self, context)


def _enabled_update(self, context):
    ensure_runtime(context)
    if self.enabled:
        RT.enable(context)
        if self.take_over:
            mv_paths.TakeOver.apply()
    else:
        RT.disable()


def _takeover_update(self, context):
    if not RT.active:
        return
    if self.take_over:
        mv_paths.TakeOver.apply()
    else:
        mv_paths.TakeOver.release()


class MV_Settings(bpy.types.PropertyGroup):
    enabled: BoolProperty(name="Motion View", description="Show ghosts and live paths. Off means nothing runs: no handler, no timer, no drawing", default=False, update=_enabled_update)
    range_mode: EnumProperty(name="Cache range", items=[('SCENE', "Scene / preview range", "Cache the whole playback range"), ('AROUND', "Around the playhead", "Cache only a window around the current frame")], default=DF['range_mode'], update=_touch)
    around: IntProperty(name="Frames each side", default=DF['around'], min=2, max=500, update=_touch)
    budget_mb: FloatProperty(name="Memory budget (MB)", description="Ghost shapes farthest from the playhead are dropped first when the cache is above this", default=DF['budget_mb'], min=8.0, max=8192.0, update=_touch)
    eval_method: EnumProperty(name="Filling method", items=[('HIDDEN', "Hidden scene (default)", "Evaluates other frames in a short-lived hidden scene: the playhead never moves and no frame-change handler fires"), ('PLAYHEAD', "Move the playhead", "Sets the real frame and restores it (comparison only: fires handlers, may flicker)")], default='HIDDEN', update=_touch)
    # ghosts
    ghost_on: BoolProperty(name="Ghosts", default=DF['ghost_on'], update=_touch)
    ghost_mode: EnumProperty(name="Ghost frames", items=[('KEYS', "On keys only", "Ghosts at the keys before and after the current frame"), ('EVERY', "Every N frames", "Ghosts at fixed steps"), ('PINNED', "Selected frames", "Ghosts at frames you pinned")], default=DF['ghost_mode'], update=_touch)
    ghost_before: IntProperty(name="Before", default=DF['ghost_before'], min=0, max=12, update=_touch)
    ghost_after: IntProperty(name="After", default=DF['ghost_after'], min=0, max=12, update=_touch)
    ghost_step: IntProperty(name="Every", default=DF['ghost_step'], min=1, max=60, update=_touch)
    ghost_keys_of: EnumProperty(name="Keys of", items=[('ALL', "Whole character", ""), ('SELECTED', "Selected bones", "")], default=DF['ghost_keys_of'], update=_touch)
    ghost_style: EnumProperty(name="Style", items=[('SOLID', "Solid", "Shaded silhouette"), ('WIRE', "Wire", "Edges only"), ('BONES', "Bone lines", "Cheapest: only the bones")], default=DF['ghost_style'], update=_style_touch)
    col_before: FloatVectorProperty(name="Before", subtype='COLOR', size=3, min=0, max=1, default=DF['col_before'])
    col_after: FloatVectorProperty(name="After", subtype='COLOR', size=3, min=0, max=1, default=DF['col_after'])
    ghost_opacity: FloatProperty(name="Opacity", default=DF['ghost_opacity'], min=0.02, max=1.0)
    ghost_falloff: FloatProperty(name="Fall-off", description="How much weaker the ghosts get with distance in time", default=DF['ghost_falloff'], min=0.0, max=0.95)
    selected_part: BoolProperty(name="Selected part only", description="Ghost only the mesh weighted to the selected bones (and the bones below them)", default=DF['selected_part'], update=_style_touch)
    ghost_pins_str: StringProperty(name="Pinned frames", default="")
    # paths
    paths_on: BoolProperty(name="Paths", default=DF['paths_on'], update=_touch)
    path_follow_selection: BoolProperty(name="Follow selection", description="Show paths for the selected bones (Pose Mode) and selected objects", default=DF['path_follow_selection'], update=_touch)
    path_bone_point: EnumProperty(name="Bone point", items=[('HEAD', "Head", "Where the bone starts"), ('TIP', "Tip", "Where the bone ends: shows rotation"), ('BOTH', "Head and tip", "Both paths")], default=DF['path_bone_point'], update=_touch)
    path_objects: BoolProperty(name="Selected objects", default=DF['path_objects'], update=_touch)
    path_camera: BoolProperty(name="Camera", default=DF['path_camera'], update=_touch)
    use_blender_settings: BoolProperty(name="Use Blender's range", description="Read the range, step and heads/tails from Blender's own Motion Paths settings (and edit them here)", default=DF['use_blender_settings'], update=_touch)
    path_type: EnumProperty(name="Range", items=[('CURRENT_FRAME', "Around frame", ""), ('RANGE', "In range", "")], default=DF['path_type'], update=_touch)
    frame_before: IntProperty(name="Before", default=DF['frame_before'], min=0, update=_touch)
    frame_after: IntProperty(name="After", default=DF['frame_after'], min=0, update=_touch)
    frame_start: IntProperty(name="Start", default=DF['frame_start'], update=_touch)
    frame_end: IntProperty(name="End", default=DF['frame_end'], update=_touch)
    frame_step: IntProperty(name="Step", default=DF['frame_step'], min=1, update=_touch)
    color_mode: EnumProperty(name="Colour by", items=[('SPEED', "Speed", "Slow = cool, fast = warm"), ('JITTER', "Evenness", "Smooth = green, jumpy = red (second difference)"), ('NONE', "Plain", "")], default=DF['color_mode'], update=_touch)
    speed_scale: FloatProperty(name="Scale", description="Distance per frame that counts as the warmest colour. 0 = automatic per path", default=0.0, min=0.0, update=_touch)
    show_numbers: BoolProperty(name="Frame numbers", default=DF['show_numbers'], update=_touch)
    number_step: IntProperty(name="Number every", default=DF['number_step'], min=1, update=_touch)
    show_ticks: BoolProperty(name="Spacing ticks", description="A short tick across the path at every frame: the spacing reads as timing", default=DF['show_ticks'], update=_touch)
    show_keys: BoolProperty(name="Key points", default=DF['show_keys'], update=_touch)
    point_size: FloatProperty(name="Point size", default=DF['point_size'], min=1, max=20)
    key_size: FloatProperty(name="Key size", default=DF['key_size'], min=2, max=30)
    line_width: FloatProperty(name="Line width", default=DF['line_width'], min=1, max=10)
    take_over: BoolProperty(name="Take over Blender's drawing", description="While Motion View is on, hide Blender's own motion path drawing in the 3D views (its data is kept). Given back when Motion View is off or the file is saved", default=False, update=_takeover_update)
    breakdown_insert: BoolProperty(name="Drag a plain frame = insert a key", description="Dragging a non-key frame point inserts a breakdown key there", default=True)
    two_bone: BoolProperty(name="2-bone aim for tip paths", description="Dragging a tip path solves the two bones above it (keeps the bend plane) instead of rotating one bone", default=False)


def ensure_runtime(context=None):
    context = context or bpy.context
    if RT.cfg is None or RT.cache is None:
        RT.setup(CfgView(context.window_manager.motion_view, RT), context.scene)
    return RT


class MVPanel:
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Motion"


class MV_PT_main(MVPanel, bpy.types.Panel):
    bl_label = "Motion View"
    bl_idname = "MV_PT_main"

    def draw(self, context):
        l = self.layout
        pg = context.window_manager.motion_view
        l.prop(pg, "enabled", toggle=True, icon='HIDE_OFF' if pg.enabled else 'HIDE_ON')
        if not pg.enabled:
            l.label(text="Off: nothing runs and nothing is drawn.")
            return
        c = RT.cache
        if c is not None:
            pend = len(c.pending())
            mb = c.bytes() / 1048576.0
            l.label(text="Cache %.1f MB, %s" % (mb, "filling %d frames" % pend if pend else "up to date"), icon='SORTTIME' if pend else 'CHECKMARK')
        row = l.row(align=True)
        row.prop(pg, "range_mode", text="")
        if pg.range_mode == 'AROUND':
            row.prop(pg, "around", text="")
        l.prop(pg, "budget_mb")
        l.operator("motion_view.refresh", icon='FILE_REFRESH')
        if mv_draw.ERR["text"]:
            l.alert = True
            l.label(text="Drawing error: see the system console", icon='ERROR')


class MV_PT_ghosts(MVPanel, bpy.types.Panel):
    bl_label = "Ghosts"
    bl_parent_id = "MV_PT_main"
    bl_options = set()

    @classmethod
    def poll(cls, context):
        return context.window_manager.motion_view.enabled

    def draw_header(self, context):
        self.layout.prop(context.window_manager.motion_view, "ghost_on", text="")

    def draw(self, context):
        l = self.layout
        pg = context.window_manager.motion_view
        l.active = pg.ghost_on
        l.prop(pg, "ghost_mode", text="")
        if pg.ghost_mode == 'EVERY':
            l.prop(pg, "ghost_step")
        if pg.ghost_mode == 'KEYS':
            l.prop(pg, "ghost_keys_of", text="")
        if pg.ghost_mode != 'PINNED':
            r = l.row(align=True)
            r.prop(pg, "ghost_before")
            r.prop(pg, "ghost_after")
        else:
            r = l.row(align=True)
            op = r.operator("motion_view.pin_ghost", text="Pin this frame", icon='PINNED')
            op = r.operator("motion_view.pin_ghost", text="", icon='X')
            op.clear = True
            for f in RT.cfg.ghost_pins if RT.cfg else ():
                rr = l.row(align=True)
                rr.label(text="Frame %d" % f)
                o = rr.operator("motion_view.pin_ghost", text="", icon='X')
                o.frame, o.remove = f, True
        l.prop(pg, "ghost_style", text="")
        r = l.row(align=True)
        r.prop(pg, "col_before", text="")
        r.prop(pg, "col_after", text="")
        l.prop(pg, "ghost_opacity")
        l.prop(pg, "ghost_falloff")
        l.prop(pg, "selected_part")


class MV_PT_paths(MVPanel, bpy.types.Panel):
    bl_label = "Paths"
    bl_parent_id = "MV_PT_main"

    @classmethod
    def poll(cls, context):
        return context.window_manager.motion_view.enabled

    def draw_header(self, context):
        self.layout.prop(context.window_manager.motion_view, "paths_on", text="")

    def draw(self, context):
        l = self.layout
        pg = context.window_manager.motion_view
        l.active = pg.paths_on
        l.prop(pg, "path_bone_point", text="")
        l.prop(pg, "path_follow_selection")
        r = l.row(align=True)
        r.operator("motion_view.pin_bones", text="Pin selected bones", icon='PINNED')
        o = r.operator("motion_view.pin_bones", text="", icon='X')
        o.clear = True
        for pin in RT.pins:
            l.label(text="%s%s" % (pin[1], (" (%s)" % pin[2].lower()) if len(pin) > 2 and pin[2] else ""), icon='BONE_DATA')
        r = l.row(align=True)
        r.prop(pg, "path_objects", toggle=True)
        r.prop(pg, "path_camera", toggle=True)
        l.separator()
        l.prop(pg, "use_blender_settings")
        ob = C_character(context)
        if pg.use_blender_settings and ob:
            v = mv_paths.viz_for(ob, ob.type == 'ARMATURE')
            l.prop(v, "type", text="")
            if v.type == 'CURRENT_FRAME':
                r = l.row(align=True)
                r.prop(v, "frame_before")
                r.prop(v, "frame_after")
            else:
                r = l.row(align=True)
                r.prop(v, "frame_start")
                r.prop(v, "frame_end")
            l.prop(v, "frame_step")
            if ob.type == 'ARMATURE':
                l.prop(v, "bake_location", text="Blender: ")
        else:
            l.prop(pg, "path_type", text="")
            if pg.path_type == 'CURRENT_FRAME':
                r = l.row(align=True)
                r.prop(pg, "frame_before")
                r.prop(pg, "frame_after")
            else:
                r = l.row(align=True)
                r.prop(pg, "frame_start")
                r.prop(pg, "frame_end")
            l.prop(pg, "frame_step")
        l.separator()
        l.prop(pg, "color_mode", text="")
        if pg.color_mode != 'NONE':
            l.prop(pg, "speed_scale")
        l.prop(pg, "show_ticks")
        l.prop(pg, "show_keys")
        r = l.row(align=True)
        r.prop(pg, "show_numbers")
        if pg.show_numbers:
            r.prop(pg, "number_step", text="")


def C_character(context):
    ob = context.object
    if ob is None:
        return None
    if ob.type == 'MESH':
        return mv_cache.character_of(context) or ob
    return ob


class MV_PT_blender(MVPanel, bpy.types.Panel):
    bl_label = "Blender motion paths"
    bl_parent_id = "MV_PT_main"
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        return context.window_manager.motion_view.enabled

    def draw(self, context):
        l = self.layout
        pg = context.window_manager.motion_view
        ex = mv_paths.existing_blender_paths(context)
        if ex:
            l.label(text="In this file (Blender's own):")
            for lab, kind, owner, bone in ex[:8]:
                l.label(text=lab, icon='CURVE_PATH')
        else:
            l.label(text="None in this file.")
        l.prop(pg, "take_over")
        l.operator("motion_view.bake_blender", icon='EXPORT')
        l.operator("motion_view.clear_blender", icon='TRASH')
        r = l.row(align=True)
        o = r.operator("motion_view.sync_settings", text="Ours to Blender")
        o.to_blender = True
        o = r.operator("motion_view.sync_settings", text="Blender to ours")
        o.to_blender = False


class MV_PT_edit(MVPanel, bpy.types.Panel):
    bl_label = "Edit with the Motion Path tool"
    bl_parent_id = "MV_PT_main"
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        return context.window_manager.motion_view.enabled

    def draw(self, context):
        l = self.layout
        pg = context.window_manager.motion_view
        l.label(text="Pick the 'Motion Path' tool, then drag:")
        l.label(text="a key point: moves the pose at that key")
        l.label(text="a plain frame point: adds a breakdown key")
        l.label(text="Shift-drag a key: slides it in time")
        l.label(text="Esc cancels. Keys are written even with Auto Key off.", icon='INFO')
        l.prop(pg, "breakdown_insert")
        l.prop(pg, "two_bone")


class MV_PT_numbers(MVPanel, bpy.types.Panel):
    bl_label = "Numbers"
    bl_parent_id = "MV_PT_main"
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        return context.window_manager.motion_view.enabled

    def draw(self, context):
        l = self.layout
        s = mv_ops.memory_summary()
        if not s:
            return
        l.label(text="Cache: %.2f MB   window %s" % (s["total_mb"], s["window"]))
        if s.get("fill_ms_per_frame"):
            l.label(text="Fill: %.2f ms per frame" % s["fill_ms_per_frame"])
        d = s["draw"]
        l.label(text="Ghosts: %d batches, %dk verts, draw %.2f ms" % (d["ghost_batches"], d["ghost_verts"] // 1000, d["ghost_draw_ms"]))
        l.label(text="Paths: %d points, draw %.2f ms" % (d["path_points"], d["path_draw_ms"]))
        if s.get("drag_ms") is not None:
            l.label(text="Last drag: %.1f ms per move" % s["drag_ms"])
        l.prop(context.window_manager.motion_view, "eval_method")


CLASSES = (MV_Settings, MV_PT_main, MV_PT_ghosts, MV_PT_paths, MV_PT_blender, MV_PT_edit, MV_PT_numbers)


def register():
    for c in CLASSES + mv_ops.CLASSES:
        bpy.utils.register_class(c)
    bpy.types.WindowManager.motion_view = PointerProperty(type=MV_Settings)
    mv_runtime.install_file_handlers()
    try:
        bpy.utils.register_tool(mv_ops.MV_TOOL_pose, after={"builtin.select_box"}, separator=False, group=False)
        bpy.utils.register_tool(mv_ops.MV_TOOL_object, after={"builtin.select_box"}, separator=False, group=False)
    except Exception as e:
        print("Motion View: tool not registered:", repr(e))


def unregister():
    try:
        RT.disable()
    except Exception:
        pass
    mv_runtime.remove_file_handlers()
    for t in (mv_ops.MV_TOOL_pose, mv_ops.MV_TOOL_object):
        try:
            bpy.utils.unregister_tool(t)
        except Exception:
            pass
    for c in reversed(CLASSES + mv_ops.CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
    if hasattr(bpy.types.WindowManager, "motion_view"):
        del bpy.types.WindowManager.motion_view
    mv_paths.TakeOver.release()
    RT.cfg = None
    RT.cache = None
