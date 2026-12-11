"""Motion View: input route 2 and the operators.

What: the Motion Path workspace tool and its modal operator (path_drag, path_hover) are the fall-back route when the gizmo is switched off or
fails; both routes call mv_gesture.PathGesture. Also the operators of the menus and buttons: handle type, insert / delete key, select all,
pin / unpin path, refresh, bake, sync, the right-click menu, and path_edit (the same edits as one undoable call, used by the tests).
Why a tool route at all: the gizmo route cannot be tried headless and may behave differently in a window; the tool route is the plain,
well-known way to take a press.

Native mapping: the keymap items of the 3D View for the path gizmo (no tool needed), operators in the animation editors for handle type /
insert / delete (they already exist for f-curves: graph.handle_type, anim.keyframe_insert), pin = a flag on the pose bone / object
(bAnimVizSettings or motion path data), bake and sync disappear.
"""
import time
import numpy as np
import bpy
from bpy.props import FloatVectorProperty, IntProperty, StringProperty, BoolProperty, FloatProperty, EnumProperty
from bpy_extras import view3d_utils
from mathutils import Vector
from . import mv_cache as C
from . import mv_paths as P
from . import mv_manip as M
from . import mv_draw as D
from . import mv_edit as E
from . import mv_gesture as G
from . import mv_log as LOG
from .mv_runtime import RT


def _cfg():
    return RT.cfg


def _poll_msg(cls, why):
    """a disabled entry with a clear reason instead of a vanished one (Blender's poll_message_set, shown in the tooltip). Always returns False."""
    try:
        cls.poll_message_set(why)
    except Exception:   # a build without poll_message_set: the entry is still disabled
        pass
    return False



class MV_OT_refresh(bpy.types.Operator):
    """Throw the cache away and fill it again (for changes the add-on cannot see)."""
    bl_idname = "motion_view.refresh"
    bl_label = "Refresh Now"                                                     # REVIEW2: Title Case (a sidebar button)
    bl_description = "Throw the cache away and fill it again (use after a change the add-on cannot see: a driver, a modifier, a custom property)"

    def execute(self, context):
        if RT.active:
            RT.cache.invalidate_all("manual")
            RT.drawer.clear()
            RT.targets_flag = True
        return {'FINISHED'}


class MV_OT_pin_ghost(bpy.types.Operator):
    """Pin the current frame as a ghost frame (mode Selected)."""
    bl_idname = "motion_view.pin_ghost"
    bl_label = "Pin Ghost at This Frame"                                         # REVIEW6: Title Case (F3 search, tooltips)
    bl_description = "Keep a ghost of the character at the current frame (mode: Selected frames)"
    frame: IntProperty(default=-99999)
    remove: BoolProperty(default=False)
    clear: BoolProperty(default=False)

    def execute(self, context):
        pg = context.window_manager.motion_view
        cur = set(int(x) for x in pg.ghost_pins_str.split(",") if x.strip().lstrip("-").isdigit())
        f = context.scene.frame_current if self.frame == -99999 else self.frame
        if self.clear:
            cur = set()
        elif self.remove:
            cur.discard(f)
        else:
            cur.add(f)
        pg.ghost_pins_str = ",".join(str(x) for x in sorted(cur))
        RT.targets_flag = True
        return {'FINISHED'}


class MV_OT_pin_bones(bpy.types.Operator):
    """Pin Path / Unpin / Clear: paths follow the selection; a pin keeps one when the selection moves on. Pins are (owner, bone or None, point or None)."""
    bl_idname = "motion_view.pin_bones"
    bl_label = "Pin Path"
    bl_description = ("Keep the path of the selected bones (Pose Mode) or selected objects even when they are not selected any more. "
                      "Paths follow the selection otherwise")
    remove: BoolProperty(default=False, description="Unpin the selected bones / objects instead")
    clear: BoolProperty(default=False, description="Unpin every path")
    owner: StringProperty(default="", description="Unpin this one (object or armature name)")
    bone: StringProperty(default="")

    @classmethod
    def poll(cls, context):
        return True if RT.active else _poll_msg(cls, "Switch Motion Paths on first")

    def execute(self, context):
        pins = RT.pins
        if self.clear:
            pins.clear()
        elif self.owner:
            pins[:] = [p for p in pins if not (p[0] == self.owner and (p[1] or "") == self.bone)]
        else:
            ob = context.object
            items = []
            if context.mode == 'POSE' and ob and ob.type == 'ARMATURE':
                items = [(ob.name, pb.name, None) for pb in ob.pose.bones if pb.select and not pb.bone.hide]
            else:
                items = [(o.name, None, None) for o in context.selected_objects if o.type != 'MESH' or not any(m.type == 'ARMATURE' for m in o.modifiers)]
            for it in items:
                same = [p for p in pins if p[0] == it[0] and p[1] == it[1]]
                if self.remove:
                    for p in same:
                        pins.remove(p)
                elif not same:
                    pins.append(it)
        RT.targets_flag = True
        RT.redraw()
        return {'FINISHED'}


class MV_OT_toggle_live(bpy.types.Operator):
    """Switch the live motion paths on or off (the tool shelf has no property toggles, so this is its "Live Motion Paths" entry)."""
    bl_idname = "motion_view.toggle_live_paths"
    bl_label = "Live Motion Paths"
    bl_description = "Switch the live motion paths on or off"

    def execute(self, context):
        pg = context.window_manager.motion_view
        pg.paths_on = not pg.paths_on
        return {'FINISHED'}


class MV_OT_sync(bpy.types.Operator):
    """Copy our own range and point settings into Blender's Motion Paths panel or back (see mv_paths)."""
    bl_idname = "motion_view.sync_settings"
    bl_label = "Sync with Legacy Settings"                                       # REVIEW6: Title Case, the v4 name of Blender's panel
    bl_description = "Copy our own range and point settings into the Legacy Motion Paths panel, or the other way round"
    to_blender: BoolProperty(default=True)

    def execute(self, context):
        ob = context.object or C.character_of(context)
        if ob is None:
            return {'CANCELLED'}
        arm = ob if ob.type == 'ARMATURE' else None
        cfg = context.window_manager.motion_view
        if self.to_blender:
            if arm:
                P.push_settings_to_blender(cfg, context.scene, arm, True)
            P.push_settings_to_blender(cfg, context.scene, ob, False)
        else:
            P.pull_settings_from_blender(cfg, arm or ob, bool(arm))
        return {'FINISHED'}


class MV_OT_bake(bpy.types.Operator):
    """Write the live paths into Blender's own motion paths with Blender's operators, so a plain Blender file shows them."""
    bl_idname = "motion_view.bake_blender"
    bl_label = "Bake to Legacy Motion Paths"
    bl_description = ("Write the live paths into the legacy motion paths (same range, same heads/tails), so the file shows them without live paths "
                      "and in Blender without this add-on")
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        if not RT.active:
            return _poll_msg(cls, "Switch Motion Paths on first")
        if not RT.specs:
            return _poll_msg(cls, "No motion path is shown: select a bone (Pose Mode) or an object, or pin a path")
        return True

    def execute(self, context):
        if not RT.active:
            self.report({'WARNING'}, "Switch Motion View on first")
            return {'CANCELLED'}
        rep = P.bake_to_blender(context, _cfg(), RT.specs, context.scene)
        self.report({'INFO'}, "Baked %d bone path(s) and %d object path(s) into Blender motion paths" % (len(rep["bones"]), len(rep["objects"])))
        return {'FINISHED'}


class MV_OT_clear_blender(bpy.types.Operator):
    """Remove the motion paths Blender stored (ours are live and never stored)."""
    bl_idname = "motion_view.clear_blender"
    bl_label = "Clear Legacy Motion Paths"                                      # REVIEW6: Title Case, the v4 name
    bl_description = "Remove the legacy motion paths stored in the file (live paths are never stored)"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        ob = context.object
        try:
            if ob and ob.type == 'ARMATURE' and ob.mode == 'POSE':
                bpy.ops.pose.paths_clear(only_selected=False)
            else:
                bpy.ops.object.paths_clear(only_selected=False)
        except RuntimeError as e:   # no paths to clear: report it, do not raise from an operator
            self.report({'WARNING'}, str(e))
        return {'FINISHED'}


# ---------------------------------------------------------------------------------------------------------------------
class MV_OT_path_drag(bpy.types.Operator):
    """Tool route: the same gestures as the gizmo (they share mv_gesture.PathGesture). Drag a key, a tangent handle or a frame dot of a path"""
    bl_idname = "motion_view.path_drag"
    bl_label = "Edit Path"
    bl_options = {'REGISTER', 'UNDO', 'BLOCKING'}      # REVIEW: no GRAB_CURSOR: the drag reads absolute coordinates, a wrapped cursor made the point jump

    def invoke(self, context, event):
        if not (RT.active and RT.cfg.paths_on and RT.cfg.path_edit) or context.region is None or context.region_data is None:
            return {'PASS_THROUGH'}
        if not _view_shows_paths(context):                  # REVIEW2: Overlays off: the paths are hidden, so are their handles
            return {'PASS_THROUGH'}
        mxy = (event.mouse_region_x, event.mouse_region_y)
        hit = G.update_hover(RT, context.region, context.region_data, mxy)
        LOG.log("press", route="tool", **LOG.hit_info(hit)) if hit is not None else LOG.log("press", route="tool", hit_kind=None)
        if hit is None:
            return {'PASS_THROUGH'}
        self.g = G.PathGesture(RT, context.region, context.region_data, hit, mxy, event.shift, event.ctrl, event.alt)
        if not self.g.start():
            self.report({'INFO'}, self.g.message)
            return {'CANCELLED', 'PASS_THROUGH'}             # REVIEW2: a refused point lets the click select (as the gizmo route does)
        context.window_manager.modal_handler_add(self)
        context.workspace.status_text_set(self.g.status_text())
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        g = self.g
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            g.cancel()
            self._end(context)
            return {'CANCELLED'}
        if event.type == 'MOUSEMOVE':
            g.move((event.mouse_region_x, event.mouse_region_y), event.alt)
            if context.area:
                context.area.tag_redraw()
        elif event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            res = g.release()
            self._end(context)
            if res in ('DONE', 'INSERT'):
                return {'FINISHED'}
            return {'CANCELLED'}                                         # a click: no keys, no undo step (selection is not an undo step)
        return {'RUNNING_MODAL'}

    def _end(self, context):
        try:
            context.workspace.status_text_set(None)
        except Exception:   # the status bar is a courtesy
            pass


class MV_OT_path_hover(bpy.types.Operator):
    """Tool route: highlight the key, handle or frame dot under the mouse (keeps the mouse event for everything else)"""
    bl_idname = "motion_view.path_hover"
    bl_label = "Path Hover"

    @classmethod
    def poll(cls, context):
        return bool(RT.active and RT.cfg is not None and RT.cfg.paths_on and RT.cfg.path_edit and RT.edit is None and context.region_data is not None
                    and _view_shows_paths(context))         # REVIEW2

    def invoke(self, context, event):
        G.update_hover(RT, context.region, context.region_data, (event.mouse_region_x, event.mouse_region_y))
        return {'PASS_THROUGH'}


def _view_shows_paths(context):
    """REVIEW2: False when the 3D view under the mouse has its Overlays switched off (the paths are not drawn there)"""
    from .mv_gizmo import view_allows
    return view_allows(context, need_gizmos=False)


class MV_OT_path_edit(bpy.types.Operator):
    """The same edits as the gestures, as one undoable call (scripting / tests)"""
    bl_idname = "motion_view.path_edit"
    bl_label = "Edit Path Point"
    bl_options = {'REGISTER', 'UNDO'}
    kind: StringProperty(default='KEY_MOVE')
    owner: StringProperty()
    bone: StringProperty()
    point: StringProperty(default='HEAD')
    frame: IntProperty()
    side: StringProperty(default='R')
    target: FloatVectorProperty(size=3, subtype='TRANSLATION')
    value: FloatProperty(default=0.0)
    two_bone: BoolProperty(default=False)

    def execute(self, context):
        spec = P.PathSpec('BONE' if self.bone else 'OBJ', self.owner, self.bone or None, self.point)
        s = E.EditSession(RT.cache, spec, self.frame, self.kind, RT.cfg, side=self.side, two_bone=self.two_bone, rt=RT)
        why = s.refusal()
        if why:
            self.report({'WARNING'}, why)
            return {'CANCELLED'}
        arg = np.array(self.target, np.float32) if self.kind in (E.KEY_MOVE, E.HANDLE_MOVE) else self.value
        s.update(arg, budget=1.0)
        s.finish()
        return {'FINISHED'}


class MV_OT_path_set(bpy.types.Operator):
    """The same edit as a path drag, as one undoable call (scripting / tests): move the path point at `frame` to `target`"""
    bl_idname = "motion_view.path_set"
    bl_label = "Set Path Point"                                                 # REVIEW6: Title Case
    bl_options = {'REGISTER', 'UNDO'}
    owner: StringProperty()
    bone: StringProperty()
    point: StringProperty(default='HEAD')
    frame: IntProperty()
    target: FloatVectorProperty(size=3, subtype='TRANSLATION')
    two_bone: BoolProperty(default=False)

    def execute(self, context):
        spec = P.PathSpec('BONE' if self.bone else 'OBJ', self.owner, self.bone or None, self.point)
        s = M.DragSession(RT.cache, spec, self.frame, RT.cfg)
        if self.two_bone and self.bone:
            b = s.ob.data.bones[self.bone]
            M.prepare_bones(s, [b.parent.name, b.parent.parent.name])
        s.update(np.array(self.target, np.float32), two_bone=self.two_bone, budget=1.0)
        return {'FINISHED'}


_HTYPES = [('AUTO', "Automatic", "Handles follow the neighbouring keys", 'HANDLE_AUTO', 0),
           ('AUTO_CLAMPED', "Auto Clamped", "Automatic handles that never overshoot the key", 'HANDLE_AUTOCLAMPED', 1),
           ('VECTOR', "Vector", "Handles point at the neighbouring keys", 'HANDLE_VECTOR', 2),
           ('ALIGNED', "Aligned", "The two handles stay in one line", 'HANDLE_ALIGNED', 3),
           ('FREE', "Free", "The two handles move on their own", 'HANDLE_FREE', 4)]


class MV_OT_handle_type(bpy.types.Operator):
    """Set the handle type of the selected path keys"""
    bl_idname = "motion_view.handle_type"
    bl_label = "Set Handle Type"
    bl_options = {'REGISTER', 'UNDO'}
    type: EnumProperty(name="Type", items=_HTYPES, default='ALIGNED')

    @classmethod
    def poll(cls, context):
        if not RT.active:
            return _poll_msg(cls, "Switch Motion Paths on first")
        if not any(RT.sel.values()):
            return _poll_msg(cls, "Select a key on a motion path first")
        if not E.selected_specs_frames(RT):                       # REVIEW4: only keys of paths that can be edited here
            return _poll_msg(cls, "The selected keys are on a path that is display only in this mode")
        return True

    def execute(self, context):
        n = E.set_handle_type(RT, self.type)
        RT.targets_flag = True
        RT.dirty_flag = True
        RT.last_update = 0.0
        if not n:
            self.report({'INFO'}, "No selected path key has a key on its driving channels")
        return {'FINISHED'} if n else {'CANCELLED'}


class MV_OT_insert_key(bpy.types.Operator):
    """Insert a key with the pose that is there: on the frame dot under the mouse (right-click menu), otherwise at the current frame of the
    path with selected keys, or of the first editable path (menus, tool shelf, sidebar: there is no point under the mouse there)"""
    bl_idname = "motion_view.insert_key"
    bl_label = "Insert Key Here"
    bl_options = {'REGISTER', 'UNDO'}
    # REVIEW4: the tooltip above says what it acts on from a menu; the menu, tool shelf and sidebar entries pass at_mouse=False (a stale
    # hover of the Tool route, which is not cleared when the mouse leaves the view, made the sidebar entry insert at a frame dot hovered
    # long before); the right-click menu keeps the default
    at_mouse: BoolProperty(default=True, options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        if not RT.active:
            return _poll_msg(cls, "Switch Motion Paths on first")
        if not RT.specs:
            return _poll_msg(cls, "No motion path is shown: select a bone (Pose Mode) or an object, or pin a path")
        if not E.editable_specs(RT):                              # REVIEW4: the shown paths are display only here (pins outside their mode)
            return _poll_msg(cls, "The shown paths cannot be edited in this mode (bone paths in Pose Mode, object paths in Object Mode)")
        return True

    def execute(self, context):
        h = RT.hover
        ed = E.editable_specs(RT)                                 # REVIEW4: never a display-only path (a pin outside its mode)
        if self.at_mouse and h is not None and h.kind == E.FRAME and any(x.key == h.spec.key for x in ed):
            sp, f = h.spec, h.frame
        else:
            sp = next((x for x in ed if RT.sel.get(x.key)), ed[0] if ed else None)
            f = context.scene.frame_current
        s = E.insert_key(RT, sp, f) if sp else None
        if s is None:
            self.report({'INFO'}, "Cannot insert a key here")
            return {'CANCELLED'}
        E.set_selection(RT, {sp.key: {int(f)}})
        RT.cache.finish()
        RT.dirty_flag = True
        return {'FINISHED'}


class MV_OT_delete_key(bpy.types.Operator):
    """Delete the selected path keys (every channel of that bone or object at that frame)"""
    bl_idname = "motion_view.delete_key"
    bl_label = "Delete Key"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        if not RT.active:
            return _poll_msg(cls, "Switch Motion Paths on first")
        if not any(RT.sel.values()):
            return _poll_msg(cls, "Select a key on a motion path first")
        if not E.selected_specs_frames(RT):                       # REVIEW4: only keys of paths that can be edited here
            return _poll_msg(cls, "The selected keys are on a path that is display only in this mode")
        return True

    def execute(self, context):
        n = E.delete_keys(RT)
        E.set_selection(RT, {})
        RT.dirty_flag = True
        RT.last_update = 0.0
        return {'FINISHED'} if n else {'CANCELLED'}


class MV_OT_select_all(bpy.types.Operator):
    """Select or deselect all keys of the shown paths"""
    bl_idname = "motion_view.select_all"
    bl_label = "Select Path Keys"
    bl_options = {'REGISTER'}
    action: EnumProperty(items=[('SELECT', "Select All", ""), ('DESELECT', "Select None", ""), ('TOGGLE', "Toggle", "")], default='SELECT')

    @classmethod
    def poll(cls, context):
        if not RT.active:
            return _poll_msg(cls, "Switch Motion Paths on first")
        if not RT.specs:
            return _poll_msg(cls, "No motion path is shown: select a bone (Pose Mode) or an object, or pin a path")
        return True

    def execute(self, context):
        E.select_all(RT, self.action)
        return {'FINISHED'}


class MV_MT_path(bpy.types.Menu):
    """The right-click menu of a path point: handle type, pin, insert / delete key, select all / none (no icons on sub-menu entries)."""
    bl_idname = "MV_MT_path"
    bl_label = "Motion Path"

    def draw(self, context):
        l = self.layout
        for ident, name, _d, icon, _n in _HTYPES:
            l.operator("motion_view.handle_type", text=name, icon=icon).type = ident
        l.separator()
        l.operator("motion_view.pin_bones", text="Pin Path", icon='PINNED')
        l.operator("motion_view.pin_bones", text="Unpin Path", icon='UNPINNED').remove = True     # REVIEW2: an icon like its neighbours
        l.separator()
        l.operator("motion_view.insert_key", icon='KEYFRAME_HLT')        # REVIEW4: at_mouse stays True here: the hovered frame dot is meant
        l.operator("motion_view.delete_key", icon='KEYFRAME')
        l.separator()
        l.operator("motion_view.select_all", text="Select All", icon='SELECT_SET').action = 'SELECT'
        l.operator("motion_view.select_all", text="Select None", icon='SELECT_NONE').action = 'DESELECT'


class MV_OT_path_menu(bpy.types.Operator):
    """Right-click menu of the paths: handle type, insert and delete a key, select all / none (only when the mouse is on a path point)"""
    bl_idname = "motion_view.path_menu"
    bl_label = "Motion Path Menu"

    @classmethod
    def poll(cls, context):
        return bool(RT.active and RT.cfg is not None and RT.cfg.paths_on and RT.cfg.path_edit and RT.hover is not None
                    and _view_shows_paths(context))         # REVIEW2: a stale hover must not open the menu in a view without paths

    def invoke(self, context, event):
        hit = G.update_hover(RT, context.region, context.region_data, (event.mouse_region_x, event.mouse_region_y)) if context.region_data else RT.hover
        if hit is None:
            return {'PASS_THROUGH'}
        if hit.kind in (E.KEY, E.HANDLE_L, E.HANDLE_R) and (hit.spec.key, hit.frame) not in [(k, f) for k, v in RT.sel.items() for f in v]:
            E.set_selection(RT, {hit.spec.key: {hit.frame}})
        bpy.ops.wm.call_menu(name=MV_MT_path.bl_idname)
        return {'FINISHED'}


class MV_OT_dump_stats(bpy.types.Operator):
    bl_idname = "motion_view.stats"
    bl_label = "Print Numbers"                                                  # REVIEW6: Title Case
    bl_description = "Print cache memory, fill speed and the last drawing costs to the system console"

    def execute(self, context):
        print("Motion View numbers:", memory_summary())
        return {'FINISHED'}


def memory_summary():
    """Numbers for the sidebar and the log: cache size, fill time, draw cost, last drag."""
    c = RT.cache
    if c is None:
        return {}
    r = c.memory_report()
    r.update(window=c.window, fill_ms_per_frame=(float(np.mean(c.stats["fill_ms"][-20:])) if c.stats["fill_ms"] else None),
             frames_filled=c.stats["frames_filled"], evicted=c.stats["evicted"], draw=dict(D.STATS), drag_ms=(float(np.mean(RT.drag_ms[-20:])) if RT.drag_ms else None),
             pending=len(c.pending()))
    return r


# ---------------------------------------------------------------------------------------------------------------------
_KM = (
    ("motion_view.path_drag", {"type": 'LEFTMOUSE', "value": 'PRESS', "any": True}, None),
    ("motion_view.path_hover", {"type": 'MOUSEMOVE', "value": 'ANY', "any": True}, None),
)


def draw_tool_settings(context, layout, tool):
    pg = context.window_manager.motion_view
    row = layout.row(align=True)
    row.label(text="Handle Type")
    for ident, name, _d, icon, _n in _HTYPES:
        row.operator("motion_view.handle_type", text="", icon=icon).type = ident
    layout.prop(pg, "two_bone", text="2-Bone Aim for Tip Paths")      # REVIEW2: Title Case
    layout.label(text="Keys are written even with Auto Key off")


class MV_TOOL_pose(bpy.types.WorkSpaceTool):
    """PROTOTYPE ONLY: a workspace tool as the fall-back input route. Native: the path gizmo needs no tool."""
    bl_space_type = 'VIEW_3D'
    bl_context_mode = 'POSE'
    bl_idname = "motion_view.path_tool"
    bl_label = "Motion Path"
    bl_description = ("Drag a key point to move the pose at that key, a tangent handle to bend the arc, a frame dot to slip the spacing. "
                      "Shift-drag a key slips it in time, Ctrl-drag slides it along the path, Ctrl-click a frame dot inserts a key")
    bl_icon = "ops.transform.translate"
    bl_widget = None
    bl_keymap = _KM
    bl_options = {'KEYMAP_FALLBACK'}      # REVIEW2: without it a click on a bone selected nothing while the tool was active (the tool's
    #                                       keymap only has the path gestures; wm_event_get_keymap_from_toolsystem_ex adds the select-box
    #                                       fallback keymap only with TOOLREF_FLAG_FALLBACK_KEYMAP)

    def draw_settings(context, layout, tool):
        draw_tool_settings(context, layout, tool)


class MV_TOOL_object(bpy.types.WorkSpaceTool):
    """Same tool for Object Mode."""
    bl_space_type = 'VIEW_3D'
    bl_context_mode = 'OBJECT'
    bl_idname = "motion_view.path_tool_object"
    bl_label = "Motion Path"
    bl_description = MV_TOOL_pose.bl_description
    bl_icon = "ops.transform.translate"
    bl_widget = None
    bl_keymap = _KM
    bl_options = {'KEYMAP_FALLBACK'}      # REVIEW2: without it a click on a bone selected nothing while the tool was active (the tool's
    #                                       keymap only has the path gestures; wm_event_get_keymap_from_toolsystem_ex adds the select-box
    #                                       fallback keymap only with TOOLREF_FLAG_FALLBACK_KEYMAP)

    def draw_settings(context, layout, tool):
        draw_tool_settings(context, layout, tool)


CLASSES = (MV_OT_refresh, MV_OT_pin_ghost, MV_OT_pin_bones, MV_OT_toggle_live, MV_OT_sync, MV_OT_bake, MV_OT_clear_blender, MV_OT_path_drag, MV_OT_path_hover,
           MV_OT_path_edit, MV_OT_path_set, MV_OT_handle_type, MV_OT_insert_key, MV_OT_delete_key, MV_OT_select_all, MV_MT_path, MV_OT_path_menu,
           MV_OT_dump_stats)
