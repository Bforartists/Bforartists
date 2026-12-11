"""REVIEW v6.1: my own window stand-in (not the builder's ev61). Works with any window version (v5.7 .. v6.1): mini init, a camera stand-in framed like
window_setup.frame_view (yaw 28 deg, pitch 6 deg, character ~ 59 % of the region height), a context stand-in, and Blender's keymap rules for a press:
the tool keymap items are tried in order; an item whose poll fails or whose operator returns CANCELLED / PASS_THROUGH lets the next item see the event;
a DOUBLE_CLICK that is not handled is sent again as PRESS (wm_handlers_do)."""
import sys, os, json, math, types
CODE = os.environ.get("PUPPET_CODE", (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_1/code")).replace("\\", "/")
if CODE not in sys.path: sys.path.insert(0, CODE)
import numpy as np, bpy
from mathutils import Vector, Quaternion
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/puppet-round")
MAPS = dict(tentacle=W + "/variety/tube/review/maps/T12__tilt30.json", rigify=W + "/v6_1_window/code/maps/rigify__biped_light__readorg.json")


def init(kind, tmp):
    import puppet_window as PW
    if kind in ("plain", "steps"):
        import automap
        arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
        meshes = [o.name for o in bpy.data.objects if o.type == 'MESH' and any(md.type == 'ARMATURE' and md.object == arm for md in o.modifiers)] or [o.name for o in bpy.data.objects if o.type == 'MESH']
        m = automap.auto_map(arm, meshes); mp = os.path.join(tmp, "auto_map_%d.json" % os.getpid()); json.dump(m, open(mp, "w"), indent=1)
    elif kind in MAPS: mp = MAPS[kind]
    else: mp = kind
    arm = bpy.data.objects[json.load(open(mp))["armature"]]
    for o in bpy.context.view_layer.objects: o.select_set(False)
    bpy.context.view_layer.objects.active = arm; arm.select_set(True)
    if arm.mode != 'POSE': bpy.ops.object.mode_set(mode='POSE')
    bpy.context.scene.tool_settings.use_keyframe_insert_auto = False
    PW.register(mp, tmp, mode="keep", solver="PUPPET")
    C = PW.CORE; R = C.R
    if kind == "rigify": R.reset_pose("fk"); R.vl.update()
    C.init_snap = C.snap_all()
    try: C.save_pins()
    except Exception: pass
    PW.puppet_tool_now = lambda: True
    return PW, C, R, arm, mp


class Cam:
    """orthographic stand-in of the window's opening view (window_setup.frame_view): view direction from yaw / pitch about the map's forward axis, character height = px pixels"""
    def __init__(self, R, meshes, yaw=28.0, pitch=6.0, px=470.0, W_=1100, H_=800):
        pts = []
        for n in meshes:
            ob = bpy.data.objects[n]; Mo = np.array(ob.matrix_world)
            for c in ob.bound_box: pts.append(Mo[:3, :3] @ np.array(c) + Mo[:3, 3])
        pts = np.array(pts); lo, hi = pts.min(0), pts.max(0); center = (lo + hi) / 2
        fwd = np.array(R.fwd, float); up = np.array(R.up, float); lat = np.cross(up, fwd); height = float((hi - lo) @ np.abs(up))
        y = math.radians(yaw); p = math.radians(pitch); d = fwd * math.cos(y) + lat * math.sin(y); d = d * math.cos(p) + up * math.sin(p); d /= np.linalg.norm(d)
        self.q = Vector(d).to_track_quat('Z', 'Y'); M = np.array(self.q.to_matrix())
        self.xax, self.yax, self.zax = M[:, 0], M[:, 1], M[:, 2]; self.vdir = -self.zax      # looks along -Z
        self.k = px / max(height, 1e-6); self.c0 = center; self.W = W_; self.H = H_; self.height = height
    def to2(self, p):
        p = np.asarray(p, float) - self.c0; return (float(p @ self.xax) * self.k + self.W / 2, float(p @ self.yax) * self.k + self.H / 2)
    def ray(self, mx, my):
        o = self.c0 + self.xax * ((mx - self.W / 2) / self.k) + self.yax * ((my - self.H / 2) / self.k) + self.zax * 10.0 * self.height; return o, self.vdir.copy()


def install(PW, cam):
    def o3(region, rv3d, co): return Vector(cam.ray(co[0], co[1])[0])
    def v3(region, rv3d, co): return Vector(cam.ray(co[0], co[1])[1])
    def l2(region, rv3d, p): x, y = cam.to2(p); return Vector((x, y))
    PW.view3d_utils = types.SimpleNamespace(region_2d_to_origin_3d=o3, region_2d_to_vector_3d=v3, location_3d_to_region_2d=l2)
    rv3d = types.SimpleNamespace(view_rotation=cam.q.copy(), view_perspective='ORTHO', is_perspective=False)
    region = types.SimpleNamespace(width=cam.W, height=cam.H, type='WINDOW')
    return region, rv3d


class FakeWM:
    def __init__(self, wm): self._wm = wm; self.handlers = 0; self.timers = 0
    def __getattr__(self, k): return getattr(self._wm, k)
    def modal_handler_add(self, op): self.handlers += 1; return True
    def event_timer_add(self, *a, **k): self.timers += 1; return object()
    def event_timer_remove(self, t): self.timers -= 1


class Ctx:
    def __init__(self, arm, region, rv3d, scale=1.0):
        self.calls = []
        self.area = types.SimpleNamespace(type='VIEW_3D', tag_redraw=lambda: None); self.region = region; self.region_data = rv3d; self.object = arm
        self.window_manager = FakeWM(bpy.context.window_manager); self.preferences = types.SimpleNamespace(system=types.SimpleNamespace(ui_scale=scale))
        self.workspace = types.SimpleNamespace(status_text_set=lambda t: self.calls.append(("status", t)), tools=None); self.window = None; self.scene = bpy.context.scene; self.mode = 'POSE'
        self.screen = None


def ev(type, value, mx=0, my=0, ctrl=False, alt=False, shift=False):
    return types.SimpleNamespace(type=type, value=value, mouse_region_x=int(round(mx)), mouse_region_y=int(round(my)), ctrl=ctrl, alt=alt, shift=shift, oskey=False)


def make_op(cls, props=None):
    op = types.SimpleNamespace(report=lambda *a, **k: None)
    for k, v in cls.__dict__.items():
        if isinstance(v, types.FunctionType): setattr(op, k, types.MethodType(v, op))
    for k, v in (props or {}).items(): setattr(op, k, v)
    for k in ("joint",):
        if not hasattr(op, k): setattr(op, k, "")
    return op


def _match(it, e, value):
    typ = it[1]
    if typ["type"] != e.type: return False
    if typ["value"] != value and typ["value"] != 'ANY': return False
    return bool(typ.get("ctrl", False)) == bool(e.ctrl) and bool(typ.get("alt", False)) == bool(e.alt) and bool(typ.get("shift", False)) == bool(e.shift)


def _props(it):
    out = {}
    ex = it[2] or {}
    for k, v in ex.get("properties", []): out[k] = v
    return out


def handle(PW, ctx, e, opclasses):
    """Blender's rule for the tool keymap: items in order; poll false -> next; CANCELLED / PASS_THROUGH -> next; RUNNING_MODAL / FINISHED -> handled.
    DOUBLE_CLICK not handled -> the same event again as PRESS. Returns list of (idname, result, op) tried, last one handled (or none)."""
    tried = []
    values = [e.value] + (['PRESS'] if e.value == 'DOUBLE_CLICK' else [])
    for val in values:
        for it in PW.PuppetTool.bl_keymap:
            if not _match(it, e, val): continue
            cls = opclasses.get(it[0])
            if cls is None: tried.append((it[0], "no class", None)); continue
            if hasattr(cls, "poll") and not cls.poll(ctx): tried.append((it[0], "poll false", None)); continue
            op = make_op(cls, _props(it)); e2 = types.SimpleNamespace(**dict(e.__dict__, value=val))
            if hasattr(cls, "invoke"): r = op.invoke(ctx, e2)
            else: r = op.execute(ctx)
            tried.append((it[0], sorted(r), op))
            if r & {'RUNNING_MODAL', 'FINISHED'}: return tried
    return tried


def opclasses(PW):
    out = {}
    for n in ("drag", "hover", "toggle", "pie_open", "context_menu"):
        c = getattr(PW, "PUPPET_OT_" + n, None)
        if c is not None: out["puppet." + n] = c
    return out
