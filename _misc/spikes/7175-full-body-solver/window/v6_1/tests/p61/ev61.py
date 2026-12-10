"""V61w (item 1, 2): emulates the REAL event path of the window headless: a camera stand-in (orthographic, character 700 px high) replaces bpy_extras.view3d_utils inside puppet_window,
a context stand-in carries what the operators read, and the operators' own invoke / modal methods are called (not the Core functions behind them). Also a keymap matcher
that reads PuppetTool.bl_keymap and says which operator an event goes to (first item whose type / value / modifiers match, and whose poll passes)."""
import math, types
import numpy as np, bpy
from mathutils import Vector, Quaternion

class Cam:
    def __init__(self, R, P, yaw=0.0, px=700.0):
        up = np.array(R.up, float); fwd = np.array(R.fwd, float); H = float((P @ up).max() - (P @ up).min()); self.k = px / max(H, 1e-6); self.H = H; y = math.radians(yaw)
        lat = np.cross(up, fwd); self.vdir = -(fwd * math.cos(y) + lat * math.sin(y)); self.vdir /= np.linalg.norm(self.vdir); self.xax = np.cross(self.vdir, up); self.xax /= np.linalg.norm(self.xax)
        self.up = up; self.c0 = P.mean(0)
    def to2(self, p):
        p = np.asarray(p, float); return (float((p - self.c0) @ self.xax) * self.k + 600.0, float((p - self.c0) @ self.up) * self.k + 450.0)
    def ray(self, mx, my):
        o = self.c0 + self.xax * ((mx - 600.0) / self.k) + self.up * ((my - 450.0) / self.k) - self.vdir * 5.0 * self.H; return o, self.vdir

def install(PW, cam):
    """replace view3d_utils in puppet_window by the stand-in; returns (region, rv3d)"""
    def o3(region, rv3d, co): return Vector(cam.ray(co[0], co[1])[0])
    def v3(region, rv3d, co): return Vector(cam.ray(co[0], co[1])[1])
    def l2(region, rv3d, p): x, y = cam.to2(p); return Vector((x, y))
    PW.view3d_utils = types.SimpleNamespace(region_2d_to_origin_3d=o3, region_2d_to_vector_3d=v3, location_3d_to_region_2d=l2)
    rv3d = types.SimpleNamespace(view_rotation=Vector((0, 0, -1)).rotation_difference(Vector(cam.vdir)), view_perspective='ORTHO')
    region = types.SimpleNamespace(width=1200, height=900, type='WINDOW')
    return region, rv3d

class FakeWM:
    def __init__(self, wm): self._wm = wm; self.handlers = 0; self.timers = 0
    def __getattr__(self, k): return getattr(self._wm, k)
    def modal_handler_add(self, op): self.handlers += 1; return True
    def event_timer_add(self, *a, **k): self.timers += 1; return object()
    def event_timer_remove(self, t): self.timers -= 1
    def popup_menu(self, *a, **k): return None
    def popup_menu_pie(self, *a, **k): return None

class Ctx:
    def __init__(self, G, region, rv3d, scale=1.0):
        arm = bpy.data.objects[G["arm_name"]]; self.calls = []
        self.area = types.SimpleNamespace(type='VIEW_3D', tag_redraw=lambda: None); self.region = region; self.region_data = rv3d; self.object = arm
        self.window_manager = FakeWM(bpy.context.window_manager); self.preferences = types.SimpleNamespace(system=types.SimpleNamespace(ui_scale=scale))
        self.workspace = types.SimpleNamespace(status_text_set=lambda t: self.calls.append(("status", t)), tools=None); self.window = None; self.scene = bpy.context.scene; self.mode = 'POSE'
        self.screen = None

def ev(type, value, mx=0, my=0, ctrl=False, alt=False, shift=False):
    return types.SimpleNamespace(type=type, value=value, mouse_region_x=int(mx), mouse_region_y=int(my), ctrl=ctrl, alt=alt, shift=shift, oskey=False)

def match(km_item, e):
    idn, typ, extra = km_item[0], km_item[1], km_item[2]
    if typ["type"] != e.type or (typ["value"] != e.value and typ["value"] != 'ANY'): return False
    return bool(typ.get("ctrl", False)) == bool(e.ctrl) and bool(typ.get("alt", False)) == bool(e.alt) and bool(typ.get("shift", False)) == bool(e.shift)

def dispatch(PW, ctx, e):
    """which operator the tool keymap hands this event to: the first matching item whose class poll passes (a failed poll lets the next item see the event)"""
    cls = {"puppet.drag": PW.PUPPET_OT_drag, "puppet.hover": PW.PUPPET_OT_hover, "puppet.toggle": PW.PUPPET_OT_toggle, "puppet.pie_open": getattr(PW, "PUPPET_OT_pie_open", None)}
    for it in PW.PuppetTool.bl_keymap:
        if match(it, e):
            c = cls.get(it[0])
            if c is not None and c.poll(ctx): return it[0], c, (it[2] or {})
    return None, None, None

def make_op(cls):
    """an instance stand-in: the operator's plain methods bound to a namespace (bpy operator instances cannot be made by hand)"""
    op = types.SimpleNamespace()
    for k, v in cls.__dict__.items():
        if isinstance(v, types.FunctionType): setattr(op, k, types.MethodType(v, op))
    return op

def run_drag(PW, ctx, mx, my, to, steps=8, ctrl=False, alt=False, rest=None, release=True):
    """press at (mx, my) through the keymap, drag to `to` in steps, optionally settle, release. Returns (dispatch name, invoke result, op, finish result)"""
    e = ev('LEFTMOUSE', 'PRESS', mx, my, ctrl=ctrl, alt=alt); name, cls, _ = dispatch(PW, ctx, e)
    if name != "puppet.drag": return name, None, None, None
    op = make_op(cls); r = op.invoke(ctx, e)
    if r != {'RUNNING_MODAL'}: return name, r, op, None
    for k in range(1, steps + 1):
        t = k / steps; op.modal(ctx, ev('MOUSEMOVE', 'NOTHING', mx + (to[0] - mx) * t, my + (to[1] - my) * t, ctrl=ctrl, alt=alt))
    if rest: rest(op.d)
    fin = None
    if release: fin = op.modal(ctx, ev('LEFTMOUSE', 'RELEASE', to[0], to[1]))
    return name, r, op, fin


class _Ops:
    def __init__(self, rec): self.wm = types.SimpleNamespace(call_menu_pie=lambda name="": rec.append(name), call_menu=lambda name="": rec.append(name))

class _BpyProxy:
    def __init__(self, rec): self._rec = rec; self.ops = _Ops(rec)
    def __getattr__(self, k): return getattr(bpy, k)

def stub_menu_calls(PW):
    """puppet_window calls bpy.ops.wm.call_menu_pie: it needs a window, so the call is recorded instead. Returns the record list"""
    rec = []; PW.bpy = _BpyProxy(rec); return rec


class FakeLayout:
    """records what a Menu.draw asks of its layout (operator / label / box / column / separator / menu_pie)"""
    def __init__(self, log=None, name="root"): self.log = [] if log is None else log; self.name = name; self.scale_y = 1.0; self.enabled = True
    def menu_pie(self): return FakeLayout(self.log, "pie")
    def box(self): self.log.append(("box", self.name)); return FakeLayout(self.log, self.name + "/box")
    def column(self, align=False): self.log.append(("column", self.name)); return FakeLayout(self.log, self.name + "/col")
    def row(self, align=False): return FakeLayout(self.log, self.name + "/row")
    def separator(self): self.log.append(("separator", self.name))
    def label(self, text="", icon='NONE'): self.log.append(("label", self.name, text, icon))
    def prop(self, data, name, text=None, **k): self.log.append(("prop", self.name, name, text)); return None
    def progress(self, factor=0.0, type='BAR', text=""): self.log.append(("progress", self.name, text, factor))
    def operator(self, idname, text="", icon='NONE', depress=False, emboss=True):
        o = types.SimpleNamespace(what=None, joint=None); self.log.append(("operator", self.name, idname, text, icon, bool(depress), o)); return o
