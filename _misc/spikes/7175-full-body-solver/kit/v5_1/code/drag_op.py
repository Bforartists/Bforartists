"""Modal prototype of puppet mode, version 2 (Python). Generic: the rig map decides everything about the rig.

press   : pick the puppet joint nearest the cursor (screen distance). The press is consumed (the operator is the keymap of a workspace
          tool, so the select tool does not see the click: no selection, no extra undo step). The pose comes from the remembered pose
          when the rig state is exactly the state the last drag left (validated by the written channel values), otherwise from the rig.
move    : solve on the puppet skeleton toward the cursor on a plane facing the view, reference = the pose at press
          variant 'a': write the controls and do one dependency update on every move (the mesh follows)
          variant 'b': write nothing during the drag, the puppet skeleton is drawn as lines (GPU), the mesh stays
release : fit the controls fully (updates until stable), key them if auto-key is on, one undo step for the drag.
          Records what changed on the rig besides the controls it was asked to move.
write mode is an explicit setting: 'keep' (each limb in the mode the rig is in, nothing is flipped), 'fk', 'ik' (flips the limb switches
and keys them).
"""
import os, sys, time, math
import numpy as np
import bpy, gpu
from gpu_extras.batch import batch_for_shader
from bpy_extras import view3d_utils
from mathutils import Vector, geometry

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path: sys.path.insert(0, HERE)
import puppet as pp


class Ctx:
    R = None; solver = None
    mode = "keep"         # write mode: keep | fk | ik
    variant = "a"         # 'a' write every move, 'b' write on release and draw the skeleton
    memory = True         # use the remembered puppet pose when the rig state is unchanged since the last drag
    magnet = False        # return magnet (pp.HomeMemory), an option
    home = None
    mem = None            # (pose, state key)
    pose = None
    pin_flags = None      # part id -> bool, from the map
    active = False; started = 0
    t_sent = 0.0; handler_flag = False
    post = []; pre = []   # stamps of draw callbacks (PRE_VIEW, POST_PIXEL)
    log = []; release = None; failed = None; last_press = None
    show_skel = False; session = None


CTX = Ctx()


def init(map_path, tmp_dir, mode="keep", variant="a", preset=None, memory=True, magnet=False):
    CTX.R = pp.Rig(map_path, tmp_dir); CTX.magnet = magnet; CTX.home = pp.HomeMemory(CTX.R) if magnet else None
    CTX.solver = CTX.R.make_solver(preset)
    CTX.mode = mode; CTX.variant = variant; CTX.memory = memory; CTX.mem = None
    CTX.pin_flags = {pid: True for pid in CTX.R.map["pins"]["default"]}


def ray_target(context, event, plane_co, plane_no, offset):
    region, rv3d = context.region, context.region_data
    mouse = (event.mouse_region_x, event.mouse_region_y)
    o = view3d_utils.region_2d_to_origin_3d(region, rv3d, mouse)
    v = view3d_utils.region_2d_to_vector_3d(region, rv3d, mouse)
    hit = geometry.intersect_line_plane(o, o + v * 1000.0, plane_co, plane_no)
    if hit is None: return None
    return np.array(hit) + offset


class PUPPET_OT_drag(bpy.types.Operator):
    bl_idname = "puppet.drag"
    bl_label = "Puppet drag"
    bl_options = {'REGISTER', 'UNDO', 'BLOCKING'}

    def invoke(self, context, event):
        C = CTX; R = C.R
        if context.region_data is None or context.area is None or context.area.type != 'VIEW_3D':
            return {'PASS_THROUGH'}
        R.rebind(); S = R.S
        plan_mode = C.mode
        self.items = R.plan(plan_mode); self.controls = [it[0] for it in self.items]
        key = R.state_key(self.controls)
        from_mem = bool(C.memory and C.mem is not None and C.mem[1].shape == key.shape and np.abs(C.mem[1] - key).max() < 1e-9)
        pose = C.mem[0].copy() if from_mem else R.read_pose()[0]
        region, rv3d = context.region, context.region_data
        mouse = Vector((event.mouse_region_x, event.mouse_region_y))
        best, bd = None, 1e9
        for j in range(S.N):
            if S.is_end[j]: continue
            p2 = view3d_utils.location_3d_to_region_2d(region, rv3d, Vector(R.to_world(pose.P[j])))   # V51 (F11): the pose is in puppet units, the region is in scene units
            if p2 is None: continue
            d = (p2 - mouse).length
            if d < bd: best, bd = j, d
        if best is None or bd > 80:
            return {'PASS_THROUGH'}
        self.sess = pp.DragSession(R, C.solver, plan_mode, pinned=[p for p, on in C.pin_flags.items() if on], memory=C.home).press(pose, best, key=key)
        self.dj = best; self.pose = pose
        view_dir = rv3d.view_rotation @ Vector((0, 0, -1))
        self.plane_co = Vector(R.to_world(pose.P[best])); self.plane_no = view_dir   # V51 (F11)
        t0 = ray_target(context, event, self.plane_co, self.plane_no, np.zeros(3))
        self.offset = R.to_world(pose.P[best]) - t0 if t0 is not None else np.zeros(3)   # V51 (F11)
        # explicit write mode: flip the switches only if the mode says so, and remember what was flipped
        self.digest0 = R.digest()
        self.flipped = R.set_mode(plan_mode) if plan_mode != "keep" else []
        if self.flipped: R.update()
        self.snap = R.snapshot(self.controls)
        C.log = []; C.release = None; C.active = True; C.started += 1; C.failed = None
        C.last_press = dict(from_memory=from_mem, joint=S.names[best], pinned_released=self.sess.released, flipped=self.flipped, mode=plan_mode)
        C.show_skel = (C.variant == "b"); C.pose = pose
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def modal(self, context, event):
        C = CTX; R = C.R
        if event.type == 'MOUSEMOVE':
            t_h = time.perf_counter()
            tg = ray_target(context, event, self.plane_co, self.plane_no, self.offset)
            if tg is None: return {'RUNNING_MODAL'}
            t0 = time.perf_counter()
            self.pose = self.sess.move_world(tg)   # V51 (F11): tg is a scene position; move_world converts to puppet units
            t1 = time.perf_counter()
            w = u = 0.0
            if C.variant == "a": w, u = self.sess.write_step()
            t2 = time.perf_counter()
            C.pose = self.pose
            if context.area: context.area.tag_redraw()
            C.log.append(dict(t_sent=C.t_sent, t_handler=t_h, deliver_ms=(t_h - C.t_sent) * 1e3 if C.t_sent else None, solve_ms=(t1 - t0) * 1e3,
                              write_ms=w * 1e3, update_ms=u * 1e3, handler_ms=(t2 - t_h) * 1e3, iters=self.pose.iters))
            C.handler_flag = True
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            t0 = time.perf_counter()
            fr = self.sess.release()
            t1 = time.perf_counter()
            keyed = 0
            if context.scene.tool_settings.use_keyframe_insert_auto:
                keyed = R.key_controls(self.controls, context.scene.frame_current, switch_props='changed', changed_switches=self.flipped)
            t2 = time.perf_counter()
            C.mem = (self.pose.copy(), self.sess.key_end)
            d1 = R.digest(); diff = R.diff_digest(self.digest0, d1, self.controls)
            C.release = dict(fit_ms=(t1 - t0) * 1e3, key_ms=(t2 - t1) * 1e3, updates=fr["updates"], settled=fr["settled"], keyed_channels=keyed, change_mm=fr["change_mm"],
                             n_moves=self.sess.n_moves, controls_written=len(self.controls), controls_changed=len(diff["controls_changed"]), changes_besides_controls=diff["other"],
                             flipped_switches=self.flipped)
            C.show_skel = False; C.active = False; C.handler_flag = True
            if context.area: context.area.tag_redraw()
            return {'FINISHED'}
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            R.restore(self.snap); R.clear_base()          # V3 F1 (relative write, from the v2 review)
            C.show_skel = False; C.active = False; C.handler_flag = True
            if context.area: context.area.tag_redraw()
            return {'CANCELLED'}
        return {'RUNNING_MODAL'}


_handlers = []
_shader = None

def _stamp_post():
    CTX.post.append(time.perf_counter())
    if len(CTX.post) > 4000: del CTX.post[:2000]

def _stamp_pre():
    CTX.pre.append(time.perf_counter())
    if len(CTX.pre) > 4000: del CTX.pre[:2000]

def _draw_skeleton():
    C = CTX
    if not (C.show_skel and C.pose is not None): return
    S = C.R.S; global _shader
    if _shader is None: _shader = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
    P = C.pose.P; co = []
    for j in range(S.N):
        p = S.parent[j]
        if p >= 0: co.append(tuple(P[p])); co.append(tuple(P[j]))
    batch = batch_for_shader(_shader, 'LINES', {"pos": co})
    gpu.state.depth_test_set('NONE'); _shader.bind()
    _shader.uniform_float("viewportSize", gpu.state.viewport_get()[2:]); _shader.uniform_float("lineWidth", 4.0); _shader.uniform_float("color", (1.0, 0.55, 0.0, 1.0))
    batch.draw(_shader); gpu.state.depth_test_set('LESS_EQUAL')


class PuppetTool(bpy.types.WorkSpaceTool):
    """Workspace tool whose keymap owns the left mouse press. A tool keymap is read before the select tool's, so the click is consumed here."""
    bl_space_type = 'VIEW_3D'
    bl_context_mode = 'OBJECT'
    bl_idname = "puppet.tool"
    bl_label = "Puppet"
    bl_description = "Drag a joint of the puppet skeleton; the rig's own controls are fitted and keyed"
    bl_icon = "ops.generic.select"
    bl_widget = None
    bl_keymap = (("puppet.drag", {"type": 'LEFTMOUSE', "value": 'PRESS'}, None),)


def register(use_tool=True):
    bpy.utils.register_class(PUPPET_OT_drag)
    _handlers.append(bpy.types.SpaceView3D.draw_handler_add(_draw_skeleton, (), 'WINDOW', 'POST_VIEW'))
    _handlers.append(bpy.types.SpaceView3D.draw_handler_add(_stamp_post, (), 'WINDOW', 'POST_PIXEL'))
    _handlers.append(bpy.types.SpaceView3D.draw_handler_add(_stamp_pre, (), 'WINDOW', 'PRE_VIEW'))
    info = dict(tool=False)
    if use_tool:
        try:
            bpy.utils.register_tool(PuppetTool, after={"builtin.select_box"}, separator=False, group=False)
            bpy.ops.wm.tool_set_by_id(name="puppet.tool")
            info["tool"] = True
        except Exception as e:
            info["tool_error"] = repr(e)
    if not info["tool"]:
        kc = bpy.context.window_manager.keyconfigs.addon
        km = kc.keymaps.new(name='3D View', space_type='VIEW_3D')
        km.keymap_items.new('puppet.drag', 'LEFTMOUSE', 'PRESS')
        info["keymap"] = "addon 3D View (loses to the active tool's keymap)"
    return info
