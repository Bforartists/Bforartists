"""Motion View: operators (buttons, the path drag) and the workspace tool."""
import time
import numpy as np
import bpy
from bpy.props import FloatVectorProperty, IntProperty, StringProperty, BoolProperty, FloatProperty
from bpy_extras import view3d_utils
from mathutils import Vector
from . import mv_cache as C
from . import mv_paths as P
from . import mv_manip as M
from . import mv_draw as D
from .mv_runtime import RT


def _cfg():
    return RT.cfg


class MV_OT_refresh(bpy.types.Operator):
    bl_idname = "motion_view.refresh"
    bl_label = "Refresh now"
    bl_description = "Throw the cache away and fill it again (use after a change the add-on cannot see: a driver, a modifier, a custom property)"

    def execute(self, context):
        if RT.active:
            RT.cache.invalidate_all("manual")
            RT.drawer.clear()
            RT.targets_flag = True
        return {'FINISHED'}


class MV_OT_pin_ghost(bpy.types.Operator):
    bl_idname = "motion_view.pin_ghost"
    bl_label = "Pin ghost at this frame"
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
    bl_idname = "motion_view.pin_bones"
    bl_label = "Pin selected bones"
    bl_description = "Keep paths for the selected bones even when they are not selected any more"
    remove: BoolProperty(default=False)
    clear: BoolProperty(default=False)

    def execute(self, context):
        ob = context.object
        if self.clear:
            RT.pins.clear()
        elif ob and ob.type == 'ARMATURE':
            for pb in ob.pose.bones:
                if pb.select and not pb.bone.hide:
                    k = (ob.name, pb.name)
                    if self.remove and k in RT.pins:
                        RT.pins.remove(k)
                    elif not self.remove and k not in RT.pins:
                        RT.pins.append(k)
        RT.targets_flag = True
        return {'FINISHED'}


class MV_OT_sync(bpy.types.Operator):
    bl_idname = "motion_view.sync_settings"
    bl_label = "Sync with Blender settings"
    bl_description = "Copy our own range and point settings into Blender's Motion Paths panel, or the other way round"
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
    bl_idname = "motion_view.bake_blender"
    bl_label = "Bake to Blender motion paths"
    bl_description = ("Write the paths shown here into Blender's own motion paths (same range, same heads/tails). "
                      "The file then shows normal motion paths in plain Blender without this add-on")
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        if not RT.active:
            self.report({'WARNING'}, "Switch Motion View on first")
            return {'CANCELLED'}
        rep = P.bake_to_blender(context, _cfg(), RT.specs, context.scene)
        self.report({'INFO'}, "Baked %d bone path(s) and %d object path(s) into Blender motion paths" % (len(rep["bones"]), len(rep["objects"])))
        return {'FINISHED'}


class MV_OT_clear_blender(bpy.types.Operator):
    bl_idname = "motion_view.clear_blender"
    bl_label = "Clear Blender motion paths"
    bl_description = "Remove the motion paths Blender stored (ours are live and never stored)"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        ob = context.object
        try:
            if ob and ob.type == 'ARMATURE' and ob.mode == 'POSE':
                bpy.ops.pose.paths_clear(only_selected=False)
            else:
                bpy.ops.object.paths_clear(only_selected=False)
        except RuntimeError as e:
            self.report({'WARNING'}, str(e))
        return {'FINISHED'}


# ---------------------------------------------------------------------------------------------------------------------
class MV_OT_path_drag(bpy.types.Operator):
    """Drag a point of a Motion View path: the pose at that key follows the mouse"""
    bl_idname = "motion_view.path_drag"
    bl_label = "Drag path point"
    bl_options = {'REGISTER', 'UNDO', 'BLOCKING'}      # REVIEW: no GRAB_CURSOR: the drag reads absolute coordinates, a wrapped cursor made the point jump

    def invoke(self, context, event):
        if not (RT.active and RT.cfg.paths_on) or context.region is None or context.region_data is None:
            return {'PASS_THROUGH'}
        hit = self._pick(context, event)
        if hit is None:
            return {'PASS_THROUGH'}
        sp, fi, frame, is_key = hit
        cfg = RT.cfg
        self.retime = bool(event.shift and is_key)
        if not is_key and not getattr(cfg, "breakdown_insert", True):
            self.report({'INFO'}, "Breakdown insert is off: drag a key point")
            return {'PASS_THROUGH'}
        try:
            self.s = M.DragSession(RT.cache, sp, frame, cfg)
        except Exception as e:
            self.report({'WARNING'}, "Cannot start: %r" % (e,))
            return {'PASS_THROUGH'}
        if not self.s.movable():
            self.report({'INFO'}, "This is the head of a connected bone: it follows its parent. Drag the tip path, or the parent's.")
            return {'PASS_THROUGH'}
        self.tb_ok = self.s.refusal(True) is None                           # REVIEW: refuse before any write (2-bone falls back to aim)
        self.aim_why = self.s.refusal(False)
        why = None if self.retime or (self.tb_ok and (cfg.two_bone or event.alt)) else self.aim_why
        if why:
            self.report({'INFO'}, "Motion View: cannot drag this point: " + why)
            return {'CANCELLED'}
        self.press = (event.mouse_region_x, event.mouse_region_y)           # REVIEW: drag threshold: nothing is written before a real drag
        self.threshold = max(1, context.preferences.inputs.drag_threshold_mouse)
        rv3d = context.region_data
        self.vdir = np.array(rv3d.view_rotation @ Vector((0, 0, -1)), np.float32)
        self.p0 = self.s.p0.copy()
        self.region = context.region
        self.rv3d = rv3d
        self.t_start = time.perf_counter()
        self.moved = False
        self.pd = RT.drawer.paths.items[sp.key]["pd"]
        if self.s.spec.kind == 'BONE' and cfg.two_bone:
            ob = self.s.ob
            b = ob.data.bones[sp.bone]
            if b.parent and b.parent.parent:
                M.prepare_bones(self.s, [b.parent.name, b.parent.parent.name])
        context.window_manager.modal_handler_add(self)
        context.window.cursor_set('SCROLL_XY')
        context.workspace.status_text_set("Motion View: drag to move the key (frame %d). Esc cancels. %s" %
                                          (frame, "Shift: retime" if self.retime else "Keys are written even with Auto Key off"))
        return {'RUNNING_MODAL'}

    def _pick(self, context, event):
        reg, rv3d = context.region, context.region_data
        mouse = np.array([event.mouse_region_x, event.mouse_region_y], np.float32)
        best, bd = None, 1e9
        cur = context.scene.frame_current
        for sp in RT.specs:
            it = RT.drawer.paths.items.get(sp.key)
            if it is None:
                continue
            pd = it["pd"]
            xy, front = D.project_to_region(rv3d, reg.width, reg.height, np.nan_to_num(pd.pos))
            d = np.linalg.norm(xy - mouse[None], axis=1)
            d[~(pd.have & front)] = 1e9
            thr = np.where(pd.iskey, 16.0, 10.0)
            ok = np.nonzero(d < thr)[0]
            if not len(ok):
                continue
            # keys win over plain frame points when both are in reach
            # a path that swings out and back overlaps itself: among equally near points the one closest in time to the playhead wins
            score = d[ok] - np.where(pd.iskey[ok], 4.0, 0.0) + 0.05 * np.abs(pd.frames[ok] - cur)
            j = ok[int(np.argmin(score))]
            if score.min() < bd:
                bd, best = float(score.min()), (sp, int(j), int(pd.frames[j]), bool(pd.iskey[j]))
        return best

    def modal(self, context, event):
        cfg = RT.cfg
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            self.s.cancel()
            self._end(context)
            return {'CANCELLED'}
        if event.type == 'MOUSEMOVE':
            if not self.moved and ((event.mouse_region_x - self.press[0]) ** 2 + (event.mouse_region_y - self.press[1]) ** 2) ** 0.5 <= self.threshold:
                return {'RUNNING_MODAL'}                                    # REVIEW: a click with jitter inserts nothing
            reg, rv3d = self.region, self.rv3d
            co = (event.mouse_region_x, event.mouse_region_y)
            ro = np.array(view3d_utils.region_2d_to_origin_3d(reg, rv3d, co))
            rd = np.array(view3d_utils.region_2d_to_vector_3d(reg, rv3d, co))
            T = M.plane_hit(ro, rd, self.p0, self.vdir)
            t0 = time.perf_counter()
            if self.retime:
                self._retime(context, event)
            else:
                tb = bool(cfg.two_bone or event.alt) and self.tb_ok           # REVIEW: Alt on a refused 2-bone chain stays a plain aim
                if tb or not self.aim_why:                                    # REVIEW: Alt released on a refused aim: hold the 2-bone pose
                    self.s.update(T, two_bone=tb)
            self.moved = True
            RT.drag_ms.append((time.perf_counter() - t0) * 1e3)
            RT.drawer.paths.items.pop(self.s.spec.key, None)          # rebuilt at the next redraw from the refilled cache
            RT.redraw()
            self._tag_view(context)
        elif event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            if not self.moved:                                              # REVIEW: a click: no keys, no undo step
                self._end(context)
                return {'CANCELLED'}
            self._finish(context)
            return {'FINISHED'}
        return {'RUNNING_MODAL'}

    def _retime(self, context, event):
        pd = self.pd
        reg, rv3d = self.region, self.rv3d
        xy, front = D.project_to_region(rv3d, reg.width, reg.height, np.nan_to_num(pd.pos))
        m = np.array([event.mouse_region_x, event.mouse_region_y], np.float32)
        d = np.linalg.norm(xy - m[None], axis=1)
        d[~(pd.have & front)] = 1e9
        lo, hi = self.s.prev_key + 1, self.s.next_key - 1
        d[(pd.frames < lo) | (pd.frames > hi)] = 1e9
        j = int(np.argmin(d))
        if d[j] > 1e8:
            return
        self.s.retime_to(int(pd.frames[j]))

    def _tag_view(self, context):
        if context.area:
            context.area.tag_redraw()

    def _finish(self, context):
        self._end(context)
        if self.moved and self.s.spec.kind == 'BONE':
            self.s.cache.fill_slice(0.05, playhead=self.s.frame, only_frames=self.s._span_frames())
        RT.targets_flag = True

    def _end(self, context):
        RT.cache.finish()                                          # the hidden scene was kept alive for the drag: remove it now
        context.workspace.status_text_set(None)
        context.window.cursor_set('DEFAULT')


class MV_OT_path_set(bpy.types.Operator):
    """The same edit as a path drag, as one undoable call (scripting / tests): move the path point at `frame` to `target`"""
    bl_idname = "motion_view.path_set"
    bl_label = "Set path point"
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


class MV_OT_dump_stats(bpy.types.Operator):
    bl_idname = "motion_view.stats"
    bl_label = "Print numbers"
    bl_description = "Print cache memory, fill speed and the last drawing costs to the system console"

    def execute(self, context):
        print("Motion View numbers:", memory_summary())
        return {'FINISHED'}


def memory_summary():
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
    ("motion_view.path_drag", {"type": 'LEFTMOUSE', "value": 'PRESS'}, None),
    ("motion_view.path_drag", {"type": 'LEFTMOUSE', "value": 'PRESS', "shift": True}, None),
    ("motion_view.path_drag", {"type": 'LEFTMOUSE', "value": 'PRESS', "alt": True}, None),
)


class MV_TOOL_pose(bpy.types.WorkSpaceTool):
    bl_space_type = 'VIEW_3D'
    bl_context_mode = 'POSE'
    bl_idname = "motion_view.path_tool"
    bl_label = "Motion Path"
    bl_description = "Drag a key point of a motion path to move that bone's pose at that key; drag a plain frame point to add a breakdown; Shift-drag retimes a key"
    bl_icon = "ops.transform.translate"
    bl_widget = None
    bl_keymap = _KM

    def draw_settings(context, layout, tool):
        pg = context.window_manager.motion_view
        layout.prop(pg, "breakdown_insert")
        layout.prop(pg, "two_bone")


class MV_TOOL_object(bpy.types.WorkSpaceTool):
    bl_space_type = 'VIEW_3D'
    bl_context_mode = 'OBJECT'
    bl_idname = "motion_view.path_tool_object"
    bl_label = "Motion Path"
    bl_description = MV_TOOL_pose.bl_description
    bl_icon = "ops.transform.translate"
    bl_widget = None
    bl_keymap = _KM

    def draw_settings(context, layout, tool):
        layout.prop(context.window_manager.motion_view, "breakdown_insert")


CLASSES = (MV_OT_refresh, MV_OT_pin_ghost, MV_OT_pin_bones, MV_OT_sync, MV_OT_bake, MV_OT_clear_blender, MV_OT_path_drag, MV_OT_path_set, MV_OT_dump_stats)
