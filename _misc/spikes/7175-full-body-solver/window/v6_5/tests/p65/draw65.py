"""stand-in for the GPU: runs the real PW._draw_overlay with a fake bpy.context (area / region), a recorded set of primitives, a fake clock. Used by hover34.py / marks34.py / pics34.py"""
import types, math, time as _time
import numpy as np, bpy
from mathutils import Vector
class Clock:
    def __init__(self): self.t = 1000.0
    def perf_counter(self): return self.t
    def __getattr__(self, k): return getattr(_time, k)
class FakeArea:
    def __init__(self): self.type = 'VIEW_3D'; self.n_tag = 0; self.regions = []
    def tag_redraw(self): self.n_tag += 1
class FakeCtx:
    def __init__(self, real, area, region, rv3d): self._r = real; self.area = area; self.region = region; self.region_data = rv3d
    def __getattr__(self, k): return getattr(self._r, k)
class FakeBpy:
    def __init__(self, ctx): self.context = ctx
    def __getattr__(self, k): return getattr(bpy, k)
class Rec:
    def __init__(self): self.items = []; self.pos = (0, 0); self.col = (1, 1, 1, 1); self.sz = 12
    def clear(self): self.items = []
class FakeBlf:
    def __init__(self, rec): self.rec = rec
    def size(self, i, s): self.rec.sz = s
    def color(self, i, *c): self.rec.col = c
    def position(self, i, x, y, z): self.rec.pos = (x, y)
    def draw(self, i, t): self.rec.items.append(("text", t, self.rec.pos, self.rec.col, self.rec.sz))
    def dimensions(self, i, t): return (len(t) * 0.55 * self.rec.sz, self.rec.sz)
class FakeState:
    def blend_set(self, *a): pass
    def depth_test_set(self, *a): pass
    def depth_mask_set(self, *a): pass
    def viewport_get(self): return (0, 0, 1000, 700)
class FakeGpu:
    state = FakeState()
def install(PW, G, W=1000, H=700, ui_scale=1.0):
    """returns (rec, area, clock, set_view). The joints are projected by a front view (x, z) of the rig, scaled to the region"""
    rec = Rec(); area = FakeArea(); clock = Clock(); R = G["R"]
    region = types.SimpleNamespace(width=W, height=H, type='WINDOW'); rv3d = types.SimpleNamespace()
    area.regions = [types.SimpleNamespace(type='WINDOW', width=W, height=H, alignment='NONE')]
    P = np.array(G["C"].joint_positions()); mn = P.min(axis=0); mx = P.max(axis=0); span = max(mx[0] - mn[0], mx[2] - mn[2], 1e-6)
    sc = 0.75 * H / max(span, mx[2] - mn[2]); cx = (mn[0] + mx[0]) / 2; cz = (mn[2] + mx[2]) / 2
    class VU:
        @staticmethod
        def location_3d_to_region_2d(region, rv3d, v): return Vector((W / 2 + (v[0] - cx) * sc, H / 2 + (v[2] - cz) * sc))
    PW.view3d_utils = VU; PW.gpu = FakeGpu(); PW.blf = FakeBlf(rec)
    PW._fill = lambda tris, col: rec.items.append(("fill", [tuple(map(float, p)) for p in tris], tuple(col)))
    PW._lines = lambda segs, col, width: rec.items.append(("lines", [tuple(map(float, p)) for p in segs], tuple(col), float(width)))
    PW.usable = lambda ctx: True; PW.tool_active = lambda ctx: True
    ctx = FakeCtx(bpy.context, area, region, rv3d); PW.bpy = FakeBpy(ctx); PW.time = clock
    return rec, area, clock, ctx
def uninstall(PW):
    PW.bpy = bpy; import time; PW.time = time


def install_real(PW, G, W=1000, H=700, ui_scale=1.0, pixel_size=1.0, theme=None):
    """the REAL gpu and blf (gpu.init() makes an offscreen context possible in -b); only the context, the projection and the clock are faked"""
    rec = Rec(); area = FakeArea(); clock = Clock(); R = G["R"]
    region = types.SimpleNamespace(width=W, height=H, type='WINDOW'); rv3d = types.SimpleNamespace(); area.regions = [types.SimpleNamespace(type='WINDOW', width=W, height=H, alignment='NONE')]
    P = np.array(G["C"].joint_positions()); mn = P.min(axis=0); mx = P.max(axis=0); sc = 0.8 * H / max(mx[0] - mn[0], mx[2] - mn[2], 1e-6); cx = (mn[0] + mx[0]) / 2; cz = (mn[2] + mx[2]) / 2
    class VU:
        @staticmethod
        def location_3d_to_region_2d(region, rv3d, v): return Vector((W / 2 + (v[0] - cx) * sc, H / 2 + (v[2] - cz) * sc))
    PW.view3d_utils = VU; PW.usable = lambda ctx: True; PW.tool_active = lambda ctx: True
    ctx = FakeCtx(bpy.context, area, region, rv3d); PW.bpy = FakeBpy(ctx); PW.time = clock
    ctx.preferences = types.SimpleNamespace(system=types.SimpleNamespace(ui_scale=ui_scale, pixel_size=pixel_size), themes=(theme if theme is not None else bpy.context.preferences.themes), view=bpy.context.preferences.view)   # V65 test: -b has ui_scale 0.0; the real window has 1.0 / 1.5 etc
    return area, clock, ctx, VU
