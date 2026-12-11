"""Motion View (research prototype v4): onion-skin ghosts and editable motion paths drawn from one pose cache.

What: a plain-Python add-on (bpy, gpu, numpy). Onion skin ghosts of a character at its keys, live motion paths of the selected (or pinned)
bones and objects, and curve-like editing of those paths: key points, tangent handles and frame dots, with arc and timing as separate edits.
Why: to find out, with animators, which gestures and which placement of the controls feel right before anything is built natively.
Depends on: the other mv_* modules (this file only holds the settings, the registration order and the three-way on/off logic).
Nothing is stored in the .blend except the Blender motion paths you ask for with 'Bake'.

Layout of the package:
  mv_cache    pose cache (what the paths and ghosts are drawn from) and its invalidation
  mv_paths    path data from the cache, Blender's own motion paths (settings, take over, bake)
  mv_draw     everything that is drawn (ghosts, paths, keys, handles, edit ghost)
  mv_theme    colours and sizes from the user's theme and preferences
  mv_fade     eased fades for everything that appears on hover
  mv_editghost the edit ghost as one entity (settle delay, crossfade, gesture-bound) and the Follows Edit centre
  mv_log      the session event log (only when the launcher starts it)
  mv_manip    key editing of one pose (v1): move a key by aiming / translating a bone, write channels, restore
  mv_edit     the edit core: arc / timing edits, handle model, hit test, selection
  mv_gesture  one mouse gesture (press / move / release / cancel), shared by both input routes
  mv_gizmo    input route 1: a gizmo that makes the handles work with any tool
  mv_ops      input route 2: the Motion Path tool and the operators
  mv_ui       panels, menus and appended draw functions
  mv_runtime  the runtime: handlers, timer, what is tracked

Native mapping: the settings become properties of View3DOverlay (Onion Skin, Motion Paths, Path Handles, Edit Ghost), bAnimVizSettings
(Bone Point, Color By, ticks) and the armature (onion skinning), saved in the file with versioning. Registration order and the
enabled / ghost_on / paths_on guard (_LOCK) disappear: a native overlay has one flag per feature and no runtime switch.
"""
bl_info = {
    "name": "Motion View (prototype v4)",
    "author": "Bforartists research",
    "version": (0, 4, 0),
    "blender": (5, 4, 0),
    "location": "3D View header > Animation popover; Properties > Armature Data > Onion Skinning; Motion Paths",   # REVIEW5: was "3D View > Overlays > Motion" (v3)
    "description": "Onion skin and live, editable motion paths with curve-like handles from an automatic pose cache",
    "category": "Animation",
}

import bpy
from bpy.props import (BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty, IntProperty, PointerProperty, StringProperty)
from . import mv_cache, mv_paths, mv_draw, mv_manip, mv_runtime, mv_ops, mv_theme, mv_edit, mv_gesture, mv_gizmo, mv_ui, mv_editghost, mv_log
from .mv_runtime import RT, CfgView
from .mv_cache import DEFAULTS as DF

_LOCK = [False]           # guards the three switches (enabled, ghost_on, paths_on) against calling each other in a loop
_STATE = {"keymap": []}


def _touch(self, context):
    RT.targets_flag = True
    if RT.drawer:
        RT.drawer.paths.clear()
    RT.redraw()


def _style_touch(self, context):
    if RT.drawer:
        RT.drawer.ghosts.clear()
    _touch(self, context)


def _onoff_update(self, context):
    """Onion Skin / Motion Paths checkboxes: the runtime is on while at least one of them is on, off when both are off"""
    _touch(self, context)
    if _LOCK[0]:
        return
    want = bool(self.ghost_on or self.paths_on)
    if want != self.enabled:
        _LOCK[0] = True
        try:
            self.enabled = want
        finally:
            _LOCK[0] = False


def _enabled_update(self, context):
    """The runtime switch behind the two overlay checkboxes. Set directly (sidebar, launcher, tests) it brings both checkboxes along; set by
    them (under _LOCK) it only starts or stops the runtime. _LOCK stops the three properties calling each other in a loop."""
    ensure_runtime(context)
    if not _LOCK[0]:                                          # set directly (sidebar, launcher, tests): bring the two checkboxes along
        _LOCK[0] = True
        try:
            if self.enabled and not (self.ghost_on or self.paths_on):
                self.ghost_on = self.paths_on = True
            elif not self.enabled:
                self.ghost_on = self.paths_on = False
        finally:
            _LOCK[0] = False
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


def _edit_touch(self, context):
    RT.targets_flag = True
    RT.pickcache = None                                       # the pick cache depends on what is shown and clickable
    RT.refmemo.clear()
    RT.hmemo.clear()
    RT.redraw()


class MV_Settings(bpy.types.PropertyGroup):
    """All settings, on WindowManager so nothing is saved in the .blend. Names and items follow the Grease Pencil onion skinning where a
    counterpart exists (Mode, Opacity, Filter by Type, Fade, Custom Colors)."""
    enabled: BoolProperty(name="Motion View", description="The runtime switch behind Onion Skin and Motion Paths. Off means nothing runs: no handler, no timer, no drawing", default=False, update=_enabled_update)
    range_mode: EnumProperty(name="Cache Range", items=[('SCENE', "Scene / Preview Range", "Cache the whole playback range"), ('AROUND', "Around the Playhead", "Cache only a window around the current frame")], default=DF['range_mode'], update=_touch)   # REVIEW2: Title Case (shown in the sidebar)
    around: IntProperty(name="Frames each side", default=DF['around'], min=2, max=500, update=_touch)
    budget_mb: FloatProperty(name="Memory budget (MB)", description="Ghost shapes farthest from the playhead are dropped first when the cache is above this", default=DF['budget_mb'], min=8.0, max=8192.0, update=_touch)
    eval_method: EnumProperty(name="Filling method", items=[('HIDDEN', "Hidden scene (default)", "Evaluates other frames in a short-lived hidden scene: the playhead never moves and no frame-change handler fires"), ('PLAYHEAD', "Move the playhead", "Sets the real frame and restores it (tests only: fires handlers, may flicker)")], default='HIDDEN', update=_touch)
    # onion skin (ghosts): modelled on the Grease Pencil onion skinning
    ghost_on: BoolProperty(name="Onion Skin", description="Ghosts of the character at the keys (or frames) before and after the current frame", default=False, update=_onoff_update)
    ghost_mode: EnumProperty(name="Mode", items=[('KEYS', "Keyframes", "Ghosts at the keys before and after the current frame"), ('EVERY', "Frames", "Ghosts at fixed frame steps"), ('PINNED', "Selected", "Ghosts at the frames you pinned")], default=DF['ghost_mode'], update=_touch)
    ghost_before: IntProperty(name="Before", default=DF['ghost_before'], min=0, max=12, update=_touch)
    ghost_after: IntProperty(name="After", default=DF['ghost_after'], min=0, max=12, update=_touch)
    ghost_step: IntProperty(name="Frame Step", default=DF['ghost_step'], min=1, max=60, update=_touch)
    ghost_keys_of: EnumProperty(name="Keys of", items=[('ALL', "Whole Character", "Ghosts at the keys of any bone"), ('SELECTED', "Selected Bones", "Ghosts at the keys of the selected bones only")], default=DF['ghost_keys_of'], update=_touch)   # REVIEW2: Title Case, tooltips
    ghost_key_type: EnumProperty(name="Filter by Type", description="Show ghosts only for keys of this type", items=[
        ('ALL', "All", "All keys"), ('KEYFRAME', "Keyframe", "Normal keys"), ('BREAKDOWN', "Breakdown", "Breakdown keys"),
        ('MOVING_HOLD', "Moving Hold", "Moving hold keys"), ('EXTREME', "Extreme", "Extreme keys"), ('JITTER', "Jitter", "Jitter keys")], default='ALL', update=_touch)
    ghost_style: EnumProperty(name="Style", items=[('SOLID', "Solid", "Shaded silhouette"), ('WIRE', "Wire", "Edges only"), ('BONES', "Bone Lines", "Cheapest: only the bones")], default=DF['ghost_style'], update=_style_touch)
    ghost_custom_colors: BoolProperty(name="Custom Colors", description="Use the colors below instead of the Grease Pencil onion skin colors", default=DF['ghost_custom_colors'])
    col_before: FloatVectorProperty(name="Before", subtype='COLOR', size=3, min=0, max=1, default=DF['col_before'])
    col_after: FloatVectorProperty(name="After", subtype='COLOR', size=3, min=0, max=1, default=DF['col_after'])
    ghost_opacity: FloatProperty(name="Opacity", default=DF['ghost_opacity'], min=0.02, max=1.0)
    ghost_fade: BoolProperty(name="Fade", description="Ghosts get weaker the further they are from the current frame", default=DF['ghost_fade'])
    ghost_falloff: FloatProperty(name="Fall-off", description="How much weaker the farthest ghost is", default=DF['ghost_falloff'], min=0.0, max=0.95)
    selected_part: BoolProperty(name="Selected Part Only", description="Ghost only the mesh weighted to the selected bones (and the bones below them)", default=DF['selected_part'], update=_style_touch)
    ghost_pins_str: StringProperty(name="Pinned frames", default="")
    # paths
    paths_on: BoolProperty(name="Motion Paths", description="Live motion paths of the selected bones and objects, updated as you edit", default=False, update=_onoff_update)
    path_follow_selection: BoolProperty(name="Follow selection", description="Show paths for the selected bones (Pose Mode) and selected objects", default=DF['path_follow_selection'], update=_touch)
    path_bone_point: EnumProperty(name="Bone Point", items=[('AUTO', "Automatic", "Head for bones moved by location keys that are not connected (roots, IK controls), Tip for the others (limbs): a limb path does not start at its joint"), ('HEAD', "Head", "Where the bone starts"), ('TIP', "Tip", "Where the bone ends: shows rotation"), ('BOTH', "Both", "Head and tip")], default=DF['path_bone_point'], update=_touch)
    path_objects: BoolProperty(name="Selected objects", default=DF['path_objects'], update=_touch)
    path_camera: BoolProperty(name="Camera", description="Always show the scene camera's path", default=DF['path_camera'], update=_touch)
    use_blender_settings: BoolProperty(name="Use Blender's range", description="Read the range, step and heads/tails from Blender's own Motion Paths settings (and edit them there)", default=DF['use_blender_settings'], update=_touch)
    path_type: EnumProperty(name="Range", items=[('CURRENT_FRAME', "Around frame", ""), ('RANGE', "In range", "")], default=DF['path_type'], update=_touch)
    frame_before: IntProperty(name="Before", default=DF['frame_before'], min=0, update=_touch)
    frame_after: IntProperty(name="After", default=DF['frame_after'], min=0, update=_touch)
    frame_start: IntProperty(name="Start", default=DF['frame_start'], update=_touch)
    frame_end: IntProperty(name="End", default=DF['frame_end'], update=_touch)
    frame_step: IntProperty(name="Step", default=DF['frame_step'], min=1, update=_touch)
    color_mode: EnumProperty(name="Color By", items=[('SPEED', "Speed", "Slow = cool, fast = warm"), ('JITTER', "Evenness", "Smooth = green, jumpy = red (second difference)"), ('NONE', "Plain", "")], default=DF['color_mode'], update=_touch)
    speed_scale: FloatProperty(name="Scale", description="Distance per frame that counts as the warmest colour. 0 = automatic per path", default=0.0, min=0.0, update=_touch)
    show_numbers: BoolProperty(name="Frame Numbers", default=DF['show_numbers'], update=_touch)
    number_step: IntProperty(name="Number every", default=DF['number_step'], min=1, update=_touch)
    show_ticks: BoolProperty(name="Spacing Ticks", description="A short tick across the path at every frame: the spacing reads as timing", default=DF['show_ticks'], update=_touch)
    show_keys: BoolProperty(name="Keyframes", description="Key points on the path (off: they are not drawn and not clickable)", default=DF['show_keys'], update=_edit_touch)
    show_lines: BoolProperty(name="Lines", description="The path line (off keeps the dots)", default=DF['show_lines'], update=_edit_touch)
    show_frame_dots: BoolProperty(name="Frame Dots", description="A dot at every frame (off: they are not drawn and not clickable, spacing cannot be slipped)", default=DF['show_frame_dots'], update=_edit_touch)
    path_opacity: FloatProperty(name="Opacity", description="Opacity of the whole path: line, dots, ticks and key points", default=DF['path_opacity'], min=0.05, max=1.0, subtype='FACTOR', update=_edit_touch)
    handle_size: FloatProperty(name="Handle Size", description="Scale of the key points, handle dots and frame dots, and of what you can click", default=DF['handle_size'], min=0.5, max=2.0, update=_edit_touch)
    ghost_target: EnumProperty(name="Show On", description="Which objects get onion skins",
                               items=[('ACTIVE', "Active", "Only the active object or the active armature's character (and pinned ones)"),
                                      ('SELECTED', "Selected", "Every selected object and armature character (and pinned ones)")], default=DF['ghost_target'], update=_touch)
    spin_mode: EnumProperty(name="Mode", description="Display-only trails that show how things spin and scale over time (not editable). Drawn on at most 24 paths, the one you work on first",   # REVIEW6: the cap (mv_draw SPIN_MAX_PATHS)
                            items=[('OFF', "Off", "No spin trails"), ('AXES', "Axes", "The tips of the local X, Y and Z axes (red, green, blue) trace three lines over time"),
                                   ('BOX', "Bounding Box", "The eight corners of the bounding box trace lines over time: rotation and scale")], default=DF['spin_mode'], update=_touch)
    spin_size: FloatProperty(name="Size", description="Axis length as a factor of the bone length or object size (Axes), or a scale of the box (Bounding Box)", default=DF['spin_size'], min=0.05, max=4.0, update=_touch)
    spin_opacity: FloatProperty(name="Opacity", description="Opacity of the spin trails (they are meant to be faint)", default=DF['spin_opacity'], min=0.02, max=1.0, subtype='FACTOR', update=_edit_touch)
    spin_fade: BoolProperty(name="Fade", description="Trails get weaker with distance in time from the current or edited frame", default=DF['spin_fade'], update=_touch)
    spin_range: EnumProperty(name="Range", items=[('EDIT', "Around Edit", "The sections between keys on both sides of the hovered, dragged or selected key (or of the current frame)"),
                                                  ('WHOLE', "Whole Path", "The whole path")], default=DF['spin_range'], update=_touch)
    spin_step: IntProperty(name="Step", description="Sample every N frames", default=DF['spin_step'], min=1, max=12, update=_touch)
    ghost_follow_edit: BoolProperty(name="Follows Edit", description="While a point is hovered (after it settles) or dragged, the onion skins are centred on that frame instead of the playhead", default=DF['ghost_follow_edit'], update=_touch)
    point_size: FloatProperty(name="Point size", default=DF['point_size'], min=1, max=20)
    key_size: FloatProperty(name="Key size", default=DF['key_size'], min=2, max=30)
    line_width: FloatProperty(name="Thickness", description="Thickness of the path line", default=DF['line_width'], min=0.5, max=10, update=_edit_touch)
    take_over: BoolProperty(name="Take Over Blender's Drawing", description="While Motion View is on, hide Blender's own motion path drawing in the 3D views (its data is kept). Given back when Motion View is off or the file is saved", default=False, update=_takeover_update)
    two_bone: BoolProperty(name="2-Bone Aim for Tip Paths", description="Dragging a tip path key solves the two bones above it (keeps the bend plane) instead of rotating one bone. Holding Alt during a drag does the same for that drag. Refused chains (locked, IK, constraints) stay a plain aim", default=False)   # REVIEW2: Title Case; Alt reaches the gizmo only once the drag runs
    breakdown_insert: BoolProperty(name="Insert on drag (v1)", description="Not used in v2: a plain drag of a frame dot slips the spacing. Ctrl-click a frame dot inserts a key", default=False)
    # v2: path editing
    path_edit: BoolProperty(name="Path Handles", description="Key points, tangent handles and frame dots of the paths can be edited. Keys are written even with Auto Key off", default=DF['path_edit'], update=_edit_touch)
    edit_ghost: EnumProperty(name="Edit Ghost", description="Ghost of the part of the rig that belongs to the path, at the frame of the handle you are on",
                             items=[('OFF', "Off", "No edit ghost"), ('ACTIVE', "While Editing", "The hovered or dragged handle"), ('SELECTED', "On Selected Keys", "Also on every selected key")],
                             default=DF['edit_ghost'], update=_edit_touch)
    handles_mode: EnumProperty(name="Handles", description="How the path handles take the mouse",
                               items=[('GIZMO', "Always (Gizmo)", "Work with any active tool, like a transform gizmo"), ('TOOL', "Only with the Motion Path Tool", "Only while the Motion Path tool is active")],
                               default=DF['handles_mode'], update=_edit_touch)


def ensure_runtime(context=None):
    context = context or bpy.context
    if RT.cfg is None or RT.cache is None:
        RT.setup(CfgView(context.window_manager.motion_view, RT), context.scene)
    return RT


def C_character(context):
    ob = context.object
    if ob is None:
        return None
    if ob.type == 'MESH':
        return mv_cache.character_of(context) or ob
    return ob


CLASSES = (MV_Settings,)


def _register_keymap():
    wm = bpy.context.window_manager
    kc = wm.keyconfigs.addon if wm else None
    if kc is None:
        return
    km = kc.keymaps.new(name="3D View", space_type='VIEW_3D')
    kmi = km.keymap_items.new("motion_view.path_menu", 'RIGHTMOUSE', 'PRESS')      # poll is false unless the mouse is on a path point
    _STATE["keymap"].append((km, kmi))


def _unregister_keymap():
    for km, kmi in _STATE["keymap"]:
        try:
            km.keymap_items.remove(kmi)
        except Exception:   # already removed (the keyconfig was reloaded): unregister must always finish
            pass
    _STATE["keymap"].clear()


def register():
    """Idempotent: registering twice must not raise, so a second call unregisters first. Order matters: settings class before the panels that
    use it, the Animation popover is a panel of its own (v3.1)."""
    if getattr(bpy.types.WindowManager, "motion_view", None) is not None:       # registering twice must not raise
        unregister()
    for c in CLASSES + mv_ops.CLASSES + mv_gizmo.CLASSES:
        bpy.utils.register_class(c)
    for c in mv_ui.CLASSES:
        bpy.utils.register_class(c)
    bpy.types.WindowManager.motion_view = PointerProperty(type=MV_Settings)
    mv_ui.register_appends()
    mv_runtime.install_file_handlers()
    try:
        bpy.utils.register_tool(mv_ops.MV_TOOL_pose, after={"builtin.select_box"}, separator=False, group=False)
        bpy.utils.register_tool(mv_ops.MV_TOOL_object, after={"builtin.select_box"}, separator=False, group=False)
    except Exception as e:   # tools can fail to register (tool system not ready, background mode): the gizmo route does not need them
        print("Motion View: tool not registered:", repr(e))
    try:
        _register_keymap()
    except Exception as e:   # no addon keyconfig in background mode: the right-click menu is then simply absent
        print("Motion View: keymap not registered:", repr(e))


def unregister():
    """Removes every appended draw function, handler, tool, keymap item and class, in reverse order; each step is guarded so a half-registered
    state can still be cleaned up."""
    try:
        RT.disable()
    except Exception:   # unregister must work from any half-registered state
        pass
    _unregister_keymap()
    mv_ui.unregister_appends()
    mv_runtime.remove_file_handlers()
    for t in (mv_ops.MV_TOOL_pose, mv_ops.MV_TOOL_object):
        try:
            bpy.utils.unregister_tool(t)
        except Exception:   # the tool may not have been registered
            pass
    for c in reversed(CLASSES + mv_ops.CLASSES + mv_gizmo.CLASSES + mv_ui.CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:   # the class may not have been registered (a half-registered state)   # REVIEW5: v3.1 has no fall-back any more
            pass
    if hasattr(bpy.types.WindowManager, "motion_view"):
        del bpy.types.WindowManager.motion_view
    mv_paths.TakeOver.release()
    RT.cfg = None
    RT.cache = None
    RT.gizmo_failed = False
    mv_log.stop()                                                # REVIEW4: the event log file is closed with the add-on
