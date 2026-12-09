"""Modal prototype of puppet mode (Python). Generic: the rig map decides everything about the rig.

press   : pick the puppet joint nearest the cursor (screen distance), the pinned parts (per-joint flags from the map) stay put
move    : solve on the puppet skeleton toward the cursor on a plane facing the view
          variant 'a': write the controls and do one dependency update on every move (the mesh follows)
          variant 'b': write nothing during the drag, the puppet skeleton is drawn as lines (GPU), the mesh stays
release : fit the controls fully (updates until stable), key them if auto-key is on, one undo step for the drag
          (modal operator with the UNDO flag finishes once)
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
    mode = "fk"           # limbs written to FK or IK controls
    variant = "a"         # 'a' write every move, 'b' write on release and draw the skeleton
    start_from = "reread" # 'reread': read the rig at press; 'memory': start from the puppet pose left by the last drag
    pose = None           # puppet pose kept in memory between drags
    pin_flags = None      # part id -> bool, from the map
    active = False; started = 0
    t_sent = 0.0; handler_flag = False; draw_flag = False; t_draw = 0.0
    log = []; release = None; failed = None
    show_skel = False
    items = None; corr = None; snap = None


CTX = Ctx()


def init(map_path, tmp_dir, mode="fk", variant="a", start_from="reread"):
    CTX.R = pp.Rig(map_path, tmp_dir)
    CTX.solver = CTX.R.make_solver()
    CTX.mode = mode; CTX.variant = variant; CTX.start_from = start_from
    CTX.pin_flags = {pid: True for pid in CTX.R.map["pins"]["default"]}     # both feet by default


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
        R.rebind()
        S = R.S
        pose = C.pose if (C.start_from == "memory" and C.pose is not None) else R.read_pose()[0]
        region, rv3d = context.region, context.region_data
        mouse = Vector((event.mouse_region_x, event.mouse_region_y))
        best, bd = None, 1e9
        for j in range(S.N):
            if S.is_end[j]: continue
            p2 = view3d_utils.location_3d_to_region_2d(region, rv3d, Vector(pose.P[j]))
            if p2 is None: continue
            d = (p2 - mouse).length
            if d < bd: best, bd = j, d
        if best is None or bd > 80:
            return {'PASS_THROUGH'}
        self.dj = best
        # pins: the pinned parts hold where they are now, a pinned part that is dragged is released for the drag
        self.pose = pose
        pins = []; released = None
        for pid, on in C.pin_flags.items():
            joints = R.map["pins"]["parts"][pid]
            if on and S.names[best] in joints: released = pid; continue
            if on:
                for jn in joints: pins.append((S.idx[jn], pose.P[S.idx[jn]].copy()))
        self.pins = pins; self.released_pin = released
        view_dir = rv3d.view_rotation @ Vector((0, 0, -1))
        self.plane_co = Vector(pose.P[best]); self.plane_no = view_dir
        t0 = ray_target(context, event, self.plane_co, self.plane_no, np.zeros(3))
        self.offset = pose.P[best] - t0 if t0 is not None else np.zeros(3)
        R.set_mode(C.mode)
        self.items = R.plan(C.mode); self.corr = {}
        self.controls = [it[0] for it in self.items]
        self.snap = R.snapshot(self.controls)
        C.log = []; C.release = None; C.active = True; C.started += 1; C.failed = None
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
            self.pose = C.solver.solve(self.pose, self.pins, (self.dj, tg))
            t1 = time.perf_counter()
            w = u = 0.0
            if C.variant == "a":
                w, u = R.step(self.pose, self.items, self.corr)
            t2 = time.perf_counter()
            C.pose = self.pose
            if context.area: context.area.tag_redraw()
            C.log.append(dict(t_sent=C.t_sent, t_handler=t_h, deliver_ms=(t_h - C.t_sent) * 1e3 if C.t_sent else None, solve_ms=(t1 - t0) * 1e3,
                              write_ms=w * 1e3, update_ms=u * 1e3, handler_ms=(t2 - t_h) * 1e3, iters=self.pose.iters))
            C.handler_flag = True
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            t0 = time.perf_counter()
            fr = R.fit(self.pose, C.mode, items=self.items, corr=self.corr)
            t1 = time.perf_counter()
            keyed = 0
            if context.scene.tool_settings.use_keyframe_insert_auto:
                keyed = R.key_controls(self.controls, context.scene.frame_current)
            t2 = time.perf_counter()
            C.release = dict(fit_ms=(t1 - t0) * 1e3, key_ms=(t2 - t1) * 1e3, updates=fr["updates"], settled=fr["settled"], keyed_channels=keyed, change_mm=fr["change_mm"])
            C.show_skel = False; C.active = False; C.handler_flag = True
            if context.area: context.area.tag_redraw()
            return {'FINISHED'}
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            R.restore(self.snap)
            C.show_skel = False; C.active = False; C.handler_flag = True
            if context.area: context.area.tag_redraw()
            return {'CANCELLED'}
        return {'RUNNING_MODAL'}


_handlers = []

def _draw_stamp():
    CTX.t_draw = time.perf_counter(); CTX.draw_flag = True

_shader = None
def _draw_skeleton():
    C = CTX
    if not (C.show_skel and C.pose is not None): return
    S = C.R.S; global _shader
    if _shader is None: _shader = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
    P = C.pose.P
    co = []
    for j in range(S.N):
        p = S.parent[j]
        if p >= 0: co.append(tuple(P[p])); co.append(tuple(P[j]))
    batch = batch_for_shader(_shader, 'LINES', {"pos": co})
    gpu.state.depth_test_set('NONE')
    _shader.bind()
    _shader.uniform_float("viewportSize", gpu.state.viewport_get()[2:])
    _shader.uniform_float("lineWidth", 4.0)
    _shader.uniform_float("color", (1.0, 0.55, 0.0, 1.0))
    batch.draw(_shader)
    gpu.state.depth_test_set('LESS_EQUAL')


def register(keymap=True):
    bpy.utils.register_class(PUPPET_OT_drag)
    _handlers.append(bpy.types.SpaceView3D.draw_handler_add(_draw_skeleton, (), 'WINDOW', 'POST_VIEW'))
    _handlers.append(bpy.types.SpaceView3D.draw_handler_add(_draw_stamp, (), 'WINDOW', 'POST_PIXEL'))
    if keymap:
        kc = bpy.context.window_manager.keyconfigs.addon
        km = kc.keymaps.new(name='3D View', space_type='VIEW_3D')
        km.keymap_items.new('puppet.drag', 'LEFTMOUSE', 'PRESS')
