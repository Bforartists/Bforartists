"""W5 (window edition): Puppet Pose research prototype, hand-test version. NEW FILE (every line is W5). Uses puppet.py and the solver files unchanged.

Layers
  Core            : state (pins and locks per joint, hover, active joint, the solver) and the logic, no UI. begin_drag / move / finish / cancel are used by the modal operator
                    and by the headless tests. Pins are WORLD position (and world orientation) captured when placed and kept until removed (they survive drags and undo).
  W5Session       : DragSession that takes the captured pin positions and orientations instead of the press pose.
  operators       : puppet.drag (modal, coalesced mouse moves, one undo step per drag, Esc / right mouse cancels), puppet.toggle (the four switches, clear joint, clear all),
                    puppet.reset_pose, puppet.hover (keymap of the tool on MOUSEMOVE, passes through)
  tool + sidebar  : workspace tool "Puppet Pose" for Pose Mode with its own keymap, N panel tab "Puppet"
  overlay         : gpu / blf draw handler (dots, the four state markers, drag line, legend, key hints, step time)
Pins and locks are not saved in the .blend and not part of undo.
"""
import os, sys, time, math
import numpy as np
import bpy, gpu, blf
from gpu_extras.batch import batch_for_shader
from bpy_extras import view3d_utils
from mathutils import Vector, geometry

HERE = os.path.dirname(os.path.abspath(__file__))  # W5
if HERE not in sys.path: sys.path.insert(0, HERE)  # W5
import puppet as pp  # W5

TITLE = "Puppet Pose research prototype"  # W5
# W5: the keys (single plain keys, none of them is bound in Pose Mode of the Bforartists keymap: probed with the keymap, see TRY_ME.md)
KEYS = dict(PIN_LOC='P', PIN_ROT='O', LOCK_STOP='L', LOCK_ROT='J', CLEAR_JOINT='X', CLEAR_ALL='C')  # W5
LABEL = dict(PIN_LOC="PIN location", PIN_ROT="PIN rotation", LOCK_STOP="LOCK stop", LOCK_ROT="LOCK rotation", CLEAR_JOINT="clear joint", CLEAR_ALL="clear all")  # W5
HINT = "LMB drag: pull joint   Esc/RMB: cancel   P: PIN loc   O: PIN rot   L: LOCK stop   J: LOCK rot   X: clear joint   C: clear all   Ctrl+Z: undo"  # W5
RED = (0.93, 0.18, 0.12, 1.0); BLUE = (0.16, 0.38, 0.95, 1.0); ORANGE = (1.0, 0.55, 0.0, 1.0); YELLOW = (1.0, 0.9, 0.2, 1.0)  # W5
PICK_PX = 90.0; HOVER_PX = 45.0; KEY_PX = 70.0  # W5: how near (screen pixels) the cursor must be: to start a drag, to hover, to place a switch with a key


def short(n): return n.split(":")[-1]  # W5


class W5Session(pp.DragSession):  # W5
    """DragSession whose pins hold the positions (and orientations) captured when the pin was placed, not the pose at press"""
    w5_pos = {}; w5_rot = {}  # W5

    def _rebuild(self):  # W5
        super()._rebuild()  # W5
        for k, pn in enumerate(self.pins):  # W5
            if len(pn) == 2 and pn[0] in self.w5_pos: self.pins[k] = (pn[0], np.array(self.w5_pos[pn[0]], float))  # W5
        for j, Wm in self.w5_rot.items(): self.ref.W[j] = np.array(Wm, float)  # W5: the held orientation is the captured one


class Drag:  # W5
    """one drag, logic only. move() always solves for the target it is given (the caller hands over the newest mouse position)"""
    def __init__(self, core, jd, pose, items, controls, key, from_mem):  # W5
        self.core = core; R = core.R; S = R.S; self.jd = jd; self.items = items; self.controls = controls; self.from_mem = from_mem; self.pose0 = pose.copy(); self.pose = pose
        # a joint that is dragged is released from its own pins for the drag; they are captured again where it ends
        self.released = {j: dict(core.pins[j]) for j in core.pins if S.idx[j] == jd}  # W5
        specs = []; locks = []; pos = {}; rot = {}
        for jn, st in core.pins.items():  # W5
            j = S.idx[jn]
            if j != jd:
                kind = "both" if (st["loc"] is not None and st["rot"] is not None) else ("loc" if st["loc"] is not None else ("rot" if st["rot"] is not None else None))
                if kind: specs.append(dict(joint=jn, kind=kind, along=None, id=None))
                if st["loc"] is not None: pos[j] = st["loc"]
                if st["rot"] is not None: rot[j] = st["rot"]
            if st["stop"] or st["lrot"]: locks.append(dict(joint=jn, stop=bool(st["stop"]), rot=bool(st["lrot"]), id=None))
        sess = W5Session(R, core.solver, core.mode, pinned=[], memory=None); sess.w5_pos = pos; sess.w5_rot = rot
        sess.press(pose, jd, key=key, pin_specs=specs, locks=locks, authored=False)  # W5
        self.sess = sess; self.specs = specs; self.locks = locks
        self.digest0 = R.digest()
        self.snap = R.snapshot(self.controls)                        # W5: before the switches are flipped, so Esc restores them too
        self.flipped = R.set_mode(core.mode) if core.mode != "keep" else []
        if self.flipped: R.update()
        self.times = []; self.n_moves = 0

    def move(self, target):  # W5
        t0 = time.perf_counter(); self.pose = self.sess.move(np.asarray(target, float)); self.sess.write_step(); ms = (time.perf_counter() - t0) * 1e3
        self.times.append(ms); self.n_moves += 1; self.core.last_step_ms = ms; self.core.dirty = True; return ms

    def finish(self, autokey, frame):  # W5
        core = self.core; R = core.R; t0 = time.perf_counter(); fr = self.sess.release(); t1 = time.perf_counter(); keyed = 0
        if autokey: keyed = R.key_controls(self.controls, frame, switch_props='changed', changed_switches=self.flipped)
        core.mem = (self.pose.copy(), self.sess.key_end)
        for jn, st in self.released.items():                         # W5: the dragged joint's pins are captured again where it ended
            j = R.S.idx[jn]
            if st["loc"] is not None: st["loc"] = self.pose.P[j].copy()
            if st["rot"] is not None: st["rot"] = self.pose.W[j].copy()
            core.pins[jn] = st
        d1 = R.digest(); diff = R.diff_digest(self.digest0, d1, self.controls)
        self.result = dict(fit_ms=(t1 - t0) * 1e3, keyed_channels=keyed, updates=fr["updates"], settled=fr["settled"], n_moves=self.n_moves, changes_besides_controls=diff["other"],
                           controls_written=len(self.controls), overridden=fr.get("overridden", []), flipped=self.flipped)
        core.last_result = self.result; core.dirty = True; return self.result

    def cancel(self):  # W5
        R = self.core.R; R.restore(self.snap); R.clear_base(); R.pending_key_filter = None; self.core.dirty = True


class Core:  # W5
    def __init__(self):  # W5
        self.ready = False; self.R = None; self.solver = None; self.solver_name = "PUPPET"; self.mode = "keep"
        self.pins = {}; self.hover = None; self.active = None; self.mem = None; self.dirty = True; self.P = None
        self.drag = None; self.last_step_ms = None; self.last_result = None; self.msg = ""; self.msg_t = 0.0; self.init_snap = None
        self.events = 0; self.solved = 0; self.status_set = False; self.last_drag = None

    # ---- setup -------------------------------------------------------------------------------------------------------------------------------------
    def setup(self, map_path, tmp_dir, mode="keep", solver="PUPPET"):  # W5
        self.R = pp.Rig(map_path, tmp_dir); self.mode = mode; self.pins = {}; self.mem = None; self.hover = None; self.active = None; self.drag = None
        self.set_solver(solver); self.init_snap = self.snap_all(); self.ready = True; self.dirty = True; return self

    def set_solver(self, name):  # W5
        self.solver_name = name
        self.solver = self.R.make_solver("puppet", spring=1.0) if name == "PUPPET" else self.R.make_solver("press_e+")

    def snap_all(self):  # W5
        R = self.R; R.rebind(); s = {}
        for p in R.pb: s[p.name] = (tuple(p.location), tuple(p.rotation_quaternion), tuple(p.rotation_euler), tuple(p.rotation_axis_angle), tuple(p.scale))
        for b, pr in R.switches: s[(b, pr)] = R.pb[b][pr]
        return s

    def restore_all(self, s):  # W5
        R = self.R; R.rebind()
        for k, v in s.items():
            if isinstance(k, tuple): R.pb[k[0]][k[1]] = v
            else:
                p = R.pb[k]; p.location, p.rotation_quaternion, p.rotation_euler, p.rotation_axis_angle, p.scale = v
        R.ob.update_tag(); R.vl.update()

    # ---- poses -------------------------------------------------------------------------------------------------------------------------------------
    def get_pose(self):  # W5
        """(pose, items, controls, key, from_memory): the remembered pose only when the rig is exactly in the state the last drag left, otherwise read from the rig"""
        R = self.R; R.rebind(); items = R.plan(self.mode); controls = [it[0] for it in items]; key = R.state_key(controls)
        from_mem = bool(self.mem is not None and self.mem[1].shape == key.shape and np.abs(self.mem[1] - key).max() < 1e-9)
        pose = self.mem[0].copy() if from_mem else R.read_pose()[0]
        return pose, items, controls, key, from_mem

    def joint_positions(self):  # W5
        """joint positions in Blender world units for the overlay and for hovering (the rig as it is now; the puppet pose while dragging)"""
        R = self.R
        if self.drag is not None: return self.drag.pose.P / R.K
        if self.dirty or self.P is None:
            try: R.rebind(); self.P = R.joint_world()[0] / R.K
            except Exception: R.rebind(); self.P = R.joint_world()[0] / R.K
            self.dirty = False
        return self.P

    # ---- the four switches -------------------------------------------------------------------------------------------------------------------------
    def state_of(self, jn):  # W5
        return self.pins.get(jn) if jn else None

    def toggle(self, jn, what, pose=None):  # W5
        """returns a text for the user. Nothing is written to the rig."""
        R = self.R; S = R.S
        if what == "CLEAR_ALL": n = len(self.pins); self.pins = {}; return "cleared everything (%d joints)" % n
        if jn is None or jn not in S.idx: return "no joint"
        j = S.idx[jn]
        if what == "CLEAR_JOINT":
            had = self.pins.pop(jn, None); return "%s: cleared" % short(jn) if had else "%s: nothing to clear" % short(jn)
        if S.is_end[j] and what != "PIN_LOC": return "%s is an end point: only PIN location" % short(jn)
        st = self.pins.setdefault(jn, dict(loc=None, rot=None, stop=False, lrot=False))
        if what in ("PIN_LOC", "PIN_ROT") and ((what == "PIN_LOC" and st["loc"] is None) or (what == "PIN_ROT" and st["rot"] is None)):
            if pose is None: pose = self.get_pose()[0]
        if what == "PIN_LOC": st["loc"] = None if st["loc"] is not None else pose.P[j].copy(); on = st["loc"] is not None
        elif what == "PIN_ROT": st["rot"] = None if st["rot"] is not None else pose.W[j].copy(); on = st["rot"] is not None
        elif what == "LOCK_STOP": st["stop"] = not st["stop"]; on = st["stop"]
        elif what == "LOCK_ROT": st["lrot"] = not st["lrot"]; on = st["lrot"]
        else: return "unknown action"
        if st["loc"] is None and st["rot"] is None and not st["stop"] and not st["lrot"]: self.pins.pop(jn, None)
        return "%s: %s %s" % (short(jn), LABEL[what], "ON" if on else "off")

    def recapture_pins(self, pose):  # W5
        S = self.R.S
        for jn, st in self.pins.items():
            j = S.idx[jn]
            if st["loc"] is not None: st["loc"] = pose.P[j].copy()
            if st["rot"] is not None: st["rot"] = pose.W[j].copy()

    def say(self, text): self.msg = text; self.msg_t = time.perf_counter()  # W5

    # ---- a drag ------------------------------------------------------------------------------------------------------------------------------------
    def begin_drag(self, jd):  # W5
        pose, items, controls, key, from_mem = self.get_pose()
        self.drag = Drag(self, jd, pose, items, controls, key, from_mem); self.solved = 0; self.events = 0; self.last_result = None; return self.drag

    def end_drag(self): self.drag = None; self.dirty = True  # W5

    def pick(self, region, rv3d, mx, my, radius, P=None):  # W5
        P = self.joint_positions() if P is None else P; best, bd = None, radius; m = Vector((mx, my))
        for j in range(self.R.S.N):
            p2 = view3d_utils.location_3d_to_region_2d(region, rv3d, Vector(P[j]))
            if p2 is None: continue
            d = (p2 - m).length
            if d < bd: best, bd = j, d
        return best

    def reset_pose(self):  # W5
        self.restore_all(self.init_snap); self.mem = None; self.dirty = True
        pose = self.R.read_pose()[0]; self.recapture_pins(pose)          # the pins that are on follow the character back to where it starts


CORE = Core()  # W5


def ray_world(region, rv3d, mx, my, plane_co, plane_no):  # W5
    o = view3d_utils.region_2d_to_origin_3d(region, rv3d, (mx, my)); v = view3d_utils.region_2d_to_vector_3d(region, rv3d, (mx, my))
    hit = geometry.intersect_line_plane(o, o + v * 1000.0, plane_co, plane_no)
    return None if hit is None else np.array(hit)


def tool_active(context):  # W5
    try:
        t = context.workspace.tools.from_space_view3d_mode(context.mode, create=False)
        return t is not None and t.idname == "puppet.tool"
    except Exception: return True


def usable(context):  # W5
    C = CORE
    if not C.ready or context.area is None or context.area.type != 'VIEW_3D' or context.region_data is None: return False
    ob = context.object
    return ob is not None and ob.name == C.R.map["armature"] and ob.mode == 'POSE'


# ======================================================================================================================================================
class PUPPET_OT_hover(bpy.types.Operator):  # W5
    bl_idname = "puppet.hover"; bl_label = "Puppet hover"; bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, context): return usable(context) and CORE.drag is None

    def invoke(self, context, event):
        C = CORE; j = C.pick(context.region, context.region_data, event.mouse_region_x, event.mouse_region_y, HOVER_PX)
        jn = C.R.S.names[j] if j is not None else None
        if jn != C.hover:
            C.hover = jn
            if jn: C.active = jn
            context.area.tag_redraw()
        if not C.status_set:
            context.workspace.status_text_set(TITLE + ":  " + HINT); C.status_set = True
        return {'PASS_THROUGH'}


class PUPPET_OT_drag(bpy.types.Operator):  # W5
    bl_idname = "puppet.drag"; bl_label = "Puppet drag"; bl_description = "Drag the nearest puppet joint in the view plane"; bl_options = {'REGISTER', 'UNDO', 'BLOCKING'}

    @classmethod
    def poll(cls, context): return usable(context)

    def invoke(self, context, event):
        C = CORE; R = C.R; region, rv3d = context.region, context.region_data
        P = C.joint_positions(); mx, my = event.mouse_region_x, event.mouse_region_y
        j = C.pick(region, rv3d, mx, my, PICK_PX, P)
        if j is None: return {'CANCELLED'}                 # a press far from the character does nothing (and does not select)
        C.active = R.S.names[j]; C.hover = C.active
        self.d = C.begin_drag(j); d = self.d
        view_dir = rv3d.view_rotation @ Vector((0, 0, -1))
        self.plane_co = Vector(d.pose0.P[j] / R.K); self.plane_no = view_dir
        t0 = ray_world(region, rv3d, mx, my, self.plane_co, self.plane_no)
        self.offset = (d.pose0.P[j] / R.K - t0) if t0 is not None else np.zeros(3)
        self.latest = (mx, my); self.pending = False; self.last_end = 0.0; self.timer = context.window_manager.event_timer_add(0.008, window=context.window)
        context.workspace.status_text_set("Puppet drag: release = done (one undo step)   Esc / RMB = cancel")
        context.window_manager.modal_handler_add(self)
        context.area.tag_redraw(); return {'RUNNING_MODAL'}

    def _process(self, context):
        C = CORE; d = self.d; region, rv3d = context.region, context.region_data
        hit = ray_world(region, rv3d, self.latest[0], self.latest[1], self.plane_co, self.plane_no); self.pending = False
        if hit is None: return
        tgt = (hit + self.offset) * C.R.K; d.target_draw = tgt / C.R.K; self._last_solved = self.latest
        d.move(tgt); C.solved += 1; self.last_end = time.perf_counter(); context.area.tag_redraw()

    def _end(self, context):
        C = CORE
        try: context.window_manager.event_timer_remove(self.timer)
        except Exception: pass
        C.last_drag = self.d; C.end_drag(); C.status_set = False
        try: context.workspace.status_text_set(None)
        except Exception: pass
        if context.area: context.area.tag_redraw()

    def modal(self, context, event):
        C = CORE; d = self.d
        if event.type == 'MOUSEMOVE':
            C.events += 1; self.latest = (event.mouse_region_x, event.mouse_region_y); self.pending = True
            # coalescing: only the newest position is ever solved. A move that arrives right after a solve waits for the timer; moves that piled up meanwhile are dropped
            if time.perf_counter() - self.last_end > 0.004: self._process(context)
            return {'RUNNING_MODAL'}
        if event.type == 'TIMER':
            if self.pending: self._process(context)
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            self.latest = (event.mouse_region_x, event.mouse_region_y)
            if self.pending or self.latest != getattr(self, "_last_solved", None): self._process(context)
            d.finish(bool(context.scene.tool_settings.use_keyframe_insert_auto), context.scene.frame_current)
            self._end(context); return {'FINISHED'}
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            d.cancel(); self._end(context); return {'CANCELLED'}
        if event.type in {'MIDDLEMOUSE', 'WHEELUPMOUSE', 'WHEELDOWNMOUSE'}: return {'PASS_THROUGH'}
        return {'RUNNING_MODAL'}


class PUPPET_OT_toggle(bpy.types.Operator):  # W5
    bl_idname = "puppet.toggle"; bl_label = "Puppet pin / lock"; bl_description = "Toggle a pin or lock on a joint (nothing moves)"; bl_options = {'INTERNAL'}
    what: bpy.props.EnumProperty(items=[(k, LABEL[k], "") for k in ("PIN_LOC", "PIN_ROT", "LOCK_STOP", "LOCK_ROT", "CLEAR_JOINT", "CLEAR_ALL")], default="PIN_LOC")
    at_cursor: bpy.props.BoolProperty(default=False, options={'SKIP_SAVE'})
    joint: bpy.props.StringProperty(default="", options={'SKIP_SAVE'})

    @classmethod
    def poll(cls, context): return CORE.ready and CORE.drag is None

    def invoke(self, context, event):
        C = CORE
        if self.at_cursor:
            if not usable(context): return {'PASS_THROUGH'}
            j = C.pick(context.region, context.region_data, event.mouse_region_x, event.mouse_region_y, KEY_PX)
            if j is None:
                C.say("no joint near the cursor"); context.area.tag_redraw(); return {'CANCELLED'}
            self.joint = C.R.S.names[j]
        return self.execute(context)

    def execute(self, context):
        C = CORE; jn = self.joint or C.active
        txt = C.toggle(jn, self.what)
        if self.joint: C.active = self.joint
        C.say(txt)
        for w in context.window_manager.windows:
            for a in w.screen.areas: a.tag_redraw()
        return {'FINISHED'}


class PUPPET_OT_reset_pose(bpy.types.Operator):  # W5
    bl_idname = "puppet.reset_pose"; bl_label = "Reset pose to start"; bl_description = "Put every pose bone back to the pose the window started with (pins that are on follow the character back)"
    bl_options = {'REGISTER'}          # the undo step is pushed by hand below: the automatic push of an operator is skipped when the operator is called from a timer or a script (measured)

    @classmethod
    def poll(cls, context): return CORE.ready and CORE.drag is None

    def execute(self, context):
        CORE.reset_pose(); CORE.say("pose reset to start"); bpy.ops.ed.undo_push(message="Puppet: reset pose to start")
        for w in context.window_manager.windows:
            for a in w.screen.areas: a.tag_redraw()
        return {'FINISHED'}


# ======================================================================================================================================================
class PuppetW5Props(bpy.types.PropertyGroup):  # W5
    def _get(key):  # W5
        def g(self):
            st = CORE.state_of(CORE.active)
            return bool(st and ((st["loc"] is not None) if key == "loc" else (st["rot"] is not None) if key == "rot" else st[key]))
        return g

    def _set(what):  # W5
        def s(self, v):
            if CORE.active is None or CORE.drag is not None: return
            key = dict(PIN_LOC="loc", PIN_ROT="rot", LOCK_STOP="stop", LOCK_ROT="lrot")[what]; st = CORE.state_of(CORE.active)
            cur = bool(st and ((st["loc"] is not None) if key == "loc" else (st["rot"] is not None) if key == "rot" else st[key]))
            if bool(v) != cur: CORE.say(CORE.toggle(CORE.active, what))
        return s

    def _upd_solver(self, context):  # W5
        if CORE.ready: CORE.set_solver(self.solver)

    solver: bpy.props.EnumProperty(name="Solver", items=[("PUPPET", "Puppet", "Limbs first, the trunk only for what the limb cannot reach, free parts held softly"),
                                                        ("OLD", "Old", "The first solver: the whole body helps at once")], default="PUPPET", update=_upd_solver)
    show_overlay: bpy.props.BoolProperty(name="Show overlay", default=True)
    show_skeleton: bpy.props.BoolProperty(name="Show puppet skeleton", default=True)
    pin_loc: bpy.props.BoolProperty(name="PIN location (hold this point in the world)", get=_get("loc"), set=_set("PIN_LOC"))
    pin_rot: bpy.props.BoolProperty(name="PIN rotation (hold this orientation)", get=_get("rot"), set=_set("PIN_ROT"))
    lock_stop: bpy.props.BoolProperty(name="LOCK stop (influence does not pass)", get=_get("stop"), set=_set("LOCK_STOP"))
    lock_rot: bpy.props.BoolProperty(name="LOCK rotation (joint stays rigid)", get=_get("lrot"), set=_set("LOCK_ROT"))
    del _get, _set, _upd_solver


class VIEW3D_PT_puppet_w5(bpy.types.Panel):  # W5
    bl_label = "Puppet Pose"; bl_idname = "VIEW3D_PT_puppet_w5"; bl_space_type = 'VIEW_3D'; bl_region_type = 'UI'; bl_category = "Puppet"

    @classmethod
    def poll(cls, context): return CORE.ready

    def draw(self, context):
        C = CORE; L = self.layout; P = context.window_manager.puppet_w5
        L.label(text="Research prototype")
        if not tool_active(context): L.label(text="Select the Puppet Pose tool in the toolbar")
        b = L.box(); b.label(text="Joint: " + (short(C.active) if C.active else "none (hover a joint)"))
        col = b.column(align=True); col.enabled = C.active is not None and C.drag is None
        col.prop(P, "pin_loc", text="PIN location"); col.prop(P, "pin_rot", text="PIN rotation"); col.prop(P, "lock_stop", text="LOCK stop"); col.prop(P, "lock_rot", text="LOCK rotation")
        o = col.operator("puppet.toggle", text="Clear this joint"); o.what = "CLEAR_JOINT"; o.joint = C.active or ""
        L.separator(); L.label(text="Solver"); L.row().prop(P, "solver", expand=True)
        L.prop(context.scene.tool_settings, "use_keyframe_insert_auto", text="Auto key")
        L.prop(P, "show_overlay"); L.prop(P, "show_skeleton")
        L.separator(); L.label(text="Pins and locks (%d)" % len(C.pins))
        for jn, st in list(C.pins.items()):
            tags = [t for t, on in (("PIN loc", st["loc"] is not None), ("PIN rot", st["rot"] is not None), ("LOCK stop", st["stop"]), ("LOCK rot", st["lrot"])) if on]
            c = L.column(align=True); r = c.row(align=True); r.label(text=short(jn)); o = r.operator("puppet.toggle", text="Remove", icon='X'); o.what = "CLEAR_JOINT"; o.joint = jn
            c.label(text="   " + ", ".join(tags))
        o = L.operator("puppet.toggle", text="Clear all"); o.what = "CLEAR_ALL"; o.joint = ""
        L.operator("puppet.reset_pose")
        if C.last_step_ms is not None: L.label(text="last step %.1f ms" % C.last_step_ms)


# ======================================================================================================================================================
_sh = {}


def _shader(name):  # W5
    if name not in _sh: _sh[name] = gpu.shader.from_builtin(name)
    return _sh[name]


def _fill(tris, col):  # W5
    sh = _shader('UNIFORM_COLOR'); b = batch_for_shader(sh, 'TRIS', {"pos": tris}); sh.bind(); sh.uniform_float("color", col); b.draw(sh)


def _lines(segs, col, width):  # W5
    sh = _shader('POLYLINE_UNIFORM_COLOR'); b = batch_for_shader(sh, 'LINES', {"pos": segs}); sh.bind()
    sh.uniform_float("viewportSize", gpu.state.viewport_get()[2:]); sh.uniform_float("lineWidth", width); sh.uniform_float("color", col); b.draw(sh)


def disc(x, y, r, col, n=20):  # W5
    pts = [(x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    _fill([v for i in range(n) for v in ((x, y), pts[i], pts[(i + 1) % n])], col)


def ring(x, y, r, w, col, n=28):  # W5
    pts = [(x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    _lines([v for i in range(n) for v in (pts[i], pts[(i + 1) % n])], col, w)


def square(x, y, h, col):  # W5
    _fill([(x - h, y - h), (x + h, y - h), (x + h, y + h), (x - h, y - h), (x + h, y + h), (x - h, y + h)], col)


def square_outline(x, y, h, w, col):  # W5
    c = [(x - h, y - h), (x + h, y - h), (x + h, y + h), (x - h, y + h)]; _lines([v for i in range(4) for v in (c[i], c[(i + 1) % 4])], col, w)


def cross(x, y, h, w, col): _lines([(x - h, y - h), (x + h, y + h), (x - h, y + h), (x + h, y - h)], col, w)  # W5


def marks(x, y, st, s):  # W5
    """the four state markers of the pictures (v5\\pictures): PIN location = filled red dot, PIN rotation = red ring, LOCK stop = filled blue square, LOCK rotation = blue square outline.
    A joint can carry several: they are drawn on top of each other from the outside in, so every one stays visible."""
    if st["rot"] is not None: ring(x, y, 13 * s, 3.0 * s, (1, 1, 1, 0.9)); ring(x, y, 13 * s, 2.0 * s, RED)
    if st["lrot"]: square_outline(x, y, 9 * s, 3.4 * s, (1, 1, 1, 0.9)); square_outline(x, y, 9 * s, 2.2 * s, BLUE)
    if st["stop"]: square(x, y, 6 * s, (1, 1, 1, 0.9)); square(x, y, 5 * s, BLUE)
    if st["loc"] is not None: disc(x, y, 4.6 * s, (1, 1, 1, 0.9)); disc(x, y, 3.6 * s, RED)


def _text(x, y, t, size, col=(1, 1, 1, 1)):  # W5
    blf.size(0, size); blf.color(0, *col); blf.position(0, x, y, 0); blf.draw(0, t)


def _panel(x, y, w, h, a=0.6): square_pad(x, y, w, h, (0.05, 0.05, 0.06, a))  # W5


def square_pad(x, y, w, h, col): _fill([(x, y), (x + w, y), (x + w, y + h), (x, y), (x + w, y + h), (x, y + h)], col)  # W5


def _draw_overlay():  # W5
    C = CORE; context = bpy.context
    try:
        if not usable(context) or not tool_active(context): return
        wmp = context.window_manager.puppet_w5
        if not wmp.show_overlay: return
        region, rv3d = context.region, context.region_data
        if region is None or rv3d is None: return
        s = max(0.8, context.preferences.system.ui_scale); m = s * 1.35; R = C.R; S = R.S; P = C.joint_positions(); d = C.drag
        scr = []
        for j in range(S.N):
            p2 = view3d_utils.location_3d_to_region_2d(region, rv3d, Vector(P[j])); scr.append(None if p2 is None else (p2.x, p2.y))
        gpu.state.blend_set('ALPHA'); gpu.state.depth_test_set('NONE')
        if wmp.show_skeleton:
            segs = [v for j in range(S.N) if S.parent[j] >= 0 and scr[j] and scr[S.parent[j]] for v in (scr[S.parent[j]], scr[j])]
            if segs: _lines(segs, (0.1, 0.1, 0.12, 0.55), 2.0 * s)
        hj = S.idx.get(C.hover) if C.hover else None
        for j in range(S.N):
            if scr[j] is None: continue
            x, y = scr[j]
            if hj == j: disc(x, y, 12 * m, (YELLOW[0], YELLOW[1], YELLOW[2], 0.5)); ring(x, y, 12 * m, 2.0 * s, (0.1, 0.1, 0.1, 0.9))
            disc(x, y, (5.5 if hj == j else 3.4) * m, (0.05, 0.05, 0.05, 0.9)); disc(x, y, (4.0 if hj == j else 2.3) * m, YELLOW if hj == j else (0.95, 0.95, 0.95, 1))
            st = C.pins.get(S.names[j])
            if st: marks(x, y, st, m)
        if d is not None:
            tgt = getattr(d, "target_draw", None)
            j0 = d.jd
            if scr[j0] and tgt is not None:
                t2 = view3d_utils.location_3d_to_region_2d(region, rv3d, Vector(tgt))
                p0 = view3d_utils.location_3d_to_region_2d(region, rv3d, Vector(d.pose0.P[j0] / R.K))
                if t2 is not None and p0 is not None:
                    _lines([(p0.x, p0.y), (t2.x, t2.y)], (0, 0, 0, 0.8), 5.0 * s); _lines([(p0.x, p0.y), (t2.x, t2.y)], ORANGE, 3.0 * s); cross(t2.x, t2.y, 9 * s, 5.0 * s, (0, 0, 0, 1)); cross(t2.x, t2.y, 9 * s, 2.6 * s, ORANGE)
                    disc(p0.x, p0.y, 5 * s, (0, 0, 0, 1)); disc(p0.x, p0.y, 3.6 * s, ORANGE)
        if hj is not None and scr[hj]:                                                    # label of the hovered joint
            x, y = scr[hj]; st = C.pins.get(S.names[hj]); tags = [] if not st else [t for t, on in (("PIN loc", st["loc"] is not None), ("PIN rot", st["rot"] is not None), ("LOCK stop", st["stop"]), ("LOCK rot", st["lrot"])) if on]
            t = short(S.names[hj]) + ("  [" + ", ".join(tags) + "]" if tags else ""); blf.size(0, 13 * s); w, h = blf.dimensions(0, t)
            _panel(x + 14 * s, y + 8 * s, w + 10 * s, h + 8 * s, 0.7); _text(x + 19 * s, y + 12 * s, t, 13 * s)
        # text: bottom left, stacked upward, in the rectangle between the toolbar and the sidebar (Blender's own viewport text sits at the top left)
        left = 8 * s; right = region.width - 8 * s; bottom = 8 * s
        for r_ in context.area.regions:
            if r_.type == 'TOOLS' and r_.width > 1: left = r_.width + 8 * s
            if r_.type == 'UI' and r_.width > 1: right = region.width - r_.width - 8 * s
            if r_.alignment == 'BOTTOM' and r_.height > 1 and r_.type in ('ASSET_SHELF', 'ASSET_SHELF_HEADER'): bottom = max(bottom, r_.height + 8 * s)
        blf.size(0, 12 * s); hw, hh = blf.dimensions(0, HINT); _panel(left - 4 * s, bottom - 2 * s, min(hw + 8 * s, right - left), hh + 8 * s, 0.6); _text(left, bottom + 2 * s, HINT, 12 * s)
        y = bottom + hh + 14 * s
        items = [("PIN location [%s]" % KEYS["PIN_LOC"], dict(loc=1, rot=None, stop=False, lrot=False)), ("PIN rotation [%s]" % KEYS["PIN_ROT"], dict(loc=None, rot=1, stop=False, lrot=False)),
                 ("LOCK stop [%s]" % KEYS["LOCK_STOP"], dict(loc=None, rot=None, stop=True, lrot=False)), ("LOCK rotation [%s]" % KEYS["LOCK_ROT"], dict(loc=None, rot=None, stop=False, lrot=True))]
        blf.size(0, 12 * s); x = left; yy = y + 16 * s
        wtot = sum(blf.dimensions(0, t)[0] + 50 * s for t, _ in items); _panel(left - 4 * s, yy - 16 * s, min(wtot + 8 * s, right - left), 32 * s, 0.6)
        for t, st in items:
            marks(x + 16 * s, yy, st, s * 0.8); _text(x + 34 * s, yy - 5 * s, t, 12 * s); x += blf.dimensions(0, t)[0] + 50 * s
        y = yy + 22 * s
        lines = []
        stp = "last step: %s" % ("-" if C.last_step_ms is None else "%.1f ms" % C.last_step_ms)
        if d is not None and d.times: stp += "  (drag: median %.1f, worst %.1f ms, %d solved of %d mouse moves)" % (float(np.median(d.times)), max(d.times), C.solved, C.events)
        lines.append(("solver: %s    auto key: %s    pins/locks: %d    %s" % (C.solver_name.lower(), "on" if context.scene.tool_settings.use_keyframe_insert_auto else "off", len(C.pins), stp), 12 * s, (1, 1, 1, 1)))
        if C.msg and time.perf_counter() - C.msg_t < 4.0: lines.insert(0, (C.msg, 13 * s, (0.6, 1, 0.6, 1)))
        lines.append((TITLE, 15 * s, (1, 0.85, 0.3, 1)))
        for t, sz, col in lines:
            blf.size(0, sz); w, h = blf.dimensions(0, t); _panel(left - 4 * s, y - 3 * s, min(w + 8 * s, right - left), h + 8 * s, 0.6); _text(left, y + 1 * s, t, sz, col); y += h + 12 * s
    except Exception as e:
        if not getattr(C, "_draw_err", None): C._draw_err = repr(e); print("puppet overlay error:", repr(e))
    finally:
        gpu.state.blend_set('NONE'); gpu.state.depth_test_set('LESS_EQUAL')


# ======================================================================================================================================================
class PuppetTool(bpy.types.WorkSpaceTool):  # W5
    """Workspace tool whose keymap owns the left press and the pin and lock keys while it is active"""
    bl_space_type = 'VIEW_3D'; bl_context_mode = 'POSE'; bl_idname = "puppet.tool"; bl_label = "Puppet Pose"
    bl_description = "Drag a joint of the puppet skeleton (full body IK); P O L J place pins and locks over a joint"
    bl_icon = "ops.pose.push"; bl_widget = None
    bl_keymap = (
        ("puppet.drag", {"type": 'LEFTMOUSE', "value": 'PRESS'}, None),
        ("puppet.hover", {"type": 'MOUSEMOVE', "value": 'ANY'}, None),
        ("puppet.toggle", {"type": KEYS["PIN_LOC"], "value": 'PRESS'}, {"properties": [("what", 'PIN_LOC'), ("at_cursor", True)]}),
        ("puppet.toggle", {"type": KEYS["PIN_ROT"], "value": 'PRESS'}, {"properties": [("what", 'PIN_ROT'), ("at_cursor", True)]}),
        ("puppet.toggle", {"type": KEYS["LOCK_STOP"], "value": 'PRESS'}, {"properties": [("what", 'LOCK_STOP'), ("at_cursor", True)]}),
        ("puppet.toggle", {"type": KEYS["LOCK_ROT"], "value": 'PRESS'}, {"properties": [("what", 'LOCK_ROT'), ("at_cursor", True)]}),
        ("puppet.toggle", {"type": KEYS["CLEAR_JOINT"], "value": 'PRESS'}, {"properties": [("what", 'CLEAR_JOINT'), ("at_cursor", True)]}),
        ("puppet.toggle", {"type": KEYS["CLEAR_ALL"], "value": 'PRESS'}, {"properties": [("what", 'CLEAR_ALL'), ("at_cursor", False)]}),
    )


_classes = (PuppetW5Props, PUPPET_OT_hover, PUPPET_OT_drag, PUPPET_OT_toggle, PUPPET_OT_reset_pose, VIEW3D_PT_puppet_w5)
_handle = []


def _after_undo(*a):  # W5
    """after Ctrl+Z / Ctrl+Shift+Z the Blender data are new objects: bind again, forget the remembered pose (the kit then reads the rig), redraw"""
    C = CORE
    if not C.ready: return
    try: C.R.rebind()
    except Exception: pass
    C.mem = None; C.dirty = True; C.R.base = None


def _depsgraph(*a): CORE.dirty = True  # W5


def _watch():  # W5
    """clears the status bar text when the tool is no longer the active one"""
    C = CORE
    try:
        if C.status_set and C.drag is None and not tool_active(bpy.context):
            bpy.context.workspace.status_text_set(None); C.status_set = False
    except Exception: pass
    return 1.0


def register(map_path, tmp_dir, mode="keep", solver="PUPPET", use_tool=True):  # W5
    CORE.setup(map_path, tmp_dir, mode, solver)
    for c in _classes: bpy.utils.register_class(c)
    bpy.types.WindowManager.puppet_w5 = bpy.props.PointerProperty(type=PuppetW5Props)
    _handle.append(bpy.types.SpaceView3D.draw_handler_add(_draw_overlay, (), 'WINDOW', 'POST_PIXEL'))
    bpy.app.handlers.undo_post.append(_after_undo); bpy.app.handlers.redo_post.append(_after_undo); bpy.app.handlers.depsgraph_update_post.append(_depsgraph)
    bpy.app.timers.register(_watch, first_interval=1.0, persistent=True)
    info = dict(tool=False)
    if use_tool:
        try:
            bpy.utils.register_tool(PuppetTool, after={"builtin.select_box"}, separator=False, group=False); info["tool"] = True
        except Exception as e: info["tool_error"] = repr(e)
    return info


def unregister():  # W5
    for h in _handle: bpy.types.SpaceView3D.draw_handler_remove(h, 'WINDOW')
    _handle.clear()
    for f, lst in ((_after_undo, bpy.app.handlers.undo_post), (_after_undo, bpy.app.handlers.redo_post), (_depsgraph, bpy.app.handlers.depsgraph_update_post)):
        if f in lst: lst.remove(f)
    try: bpy.utils.unregister_tool(PuppetTool)
    except Exception: pass
    for c in reversed(_classes): bpy.utils.unregister_class(c)
    del bpy.types.WindowManager.puppet_w5; CORE.ready = False
