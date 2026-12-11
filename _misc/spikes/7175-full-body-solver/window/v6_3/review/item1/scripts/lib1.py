"""review item 1 library (own harness, derived from the builder's ctrl63.py): cameras (perspective AND orthographic), operator driving through PUPPET_OT_drag.invoke/modal, measures.
env PUPPET_CODE = code under test (rv.py reads it). Use: import lib1; L = lib1.setup(KIND, OUT)"""
import sys, os, json, math, types
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/tests/p61"))
import numpy as np, bpy
from mathutils import Vector
import rv, ev61

def unit(v): v = np.asarray(v, float); return v / np.linalg.norm(v)
def wrap(a): return (a + 180.0) % 360.0 - 180.0

class L:  # namespace filled by setup
    pass

def setup(KIND, OUT):
    G = rv.init(KIND, OUT); L.G = G; L.KIND = KIND; L.C, L.R, L.S, L.PW, L.V57 = G["C"], G["R"], G["S"], G["PW"], G["V57"]
    bpy.context.window_manager.puppet_w5.surface_drag = True; rv.autokey(False)
    L.jn = jn; return L

def jn(n): return next(s for s in L.S.names if s.split(":")[-1] == n)

class Cam:
    """pinhole (50 mm, 1400 x 900) or ORTHOGRAPHIC (parallel rays, k px/m) camera, character fills 75 percent of the height; right handed: rt = fw x up, up' = rt x fw; pixel y points UP (Blender region)."""
    def __init__(self, yaw, pitch, fill=0.75, W=1400, H=900, lens=50.0, ortho=False, roll=0.0):
        R = L.R; up = unit(R.up); fwd = unit(R.fwd); lat = np.cross(up, fwd); y, p = math.radians(yaw), math.radians(pitch); self.ortho = ortho
        back = fwd * math.cos(y) + lat * math.sin(y); back = unit(back * math.cos(p) + up * math.sin(p)); R.rebind(); P = R.to_world(R.joint_world()[0].copy()); h = float(R.height_world)
        self.W, self.H = W, H; self.f = (W / 2) / math.tan(math.atan(36.0 / (2 * lens))); self.dist = self.f * h / (fill * H); self.ctr = P.mean(0); self.pos = self.ctr + back * self.dist; self.fw = -back
        self.rt = unit(np.cross(self.fw, up)) if abs(np.cross(self.fw, up) @ np.cross(self.fw, up)) > 1e-8 else unit(np.cross(self.fw, lat)); self.up = np.cross(self.rt, self.fw); self.view = self.fw.copy(); self.k = fill * H / h
        if roll:  # roll about the view axis (deg): the horizon tilts, the maths of the tool must not care
            c, s = math.cos(math.radians(roll)), math.sin(math.radians(roll)); self.rt, self.up = self.rt * c + self.up * s, -self.rt * s + self.up * c
    def ray(self, x, y):
        if self.ortho: o = self.ctr + self.rt * (x - self.W / 2) / self.k + self.up * (y - self.H / 2) / self.k - self.fw * self.dist; return o, self.fw.copy()
        d = self.fw * self.f + self.rt * (x - self.W / 2) + self.up * (y - self.H / 2); return self.pos.copy(), unit(d)
    def px(self, X):
        X = np.atleast_2d(np.asarray(X, float))
        if self.ortho: Y = X - self.ctr; return np.stack([self.W / 2 + self.k * (Y @ self.rt), self.H / 2 + self.k * (Y @ self.up)], 1)
        X = X - self.pos; z = X @ self.fw; return np.stack([self.W / 2 + self.f * (X @ self.rt) / z, self.H / 2 + self.f * (X @ self.up) / z], 1)

def install(cam):
    PW = L.PW
    def o3(region, rv3d, co): return Vector(cam.ray(co[0], co[1])[0])
    def v3(region, rv3d, co): return Vector(cam.ray(co[0], co[1])[1])
    def l2(region, rv3d, p): x, y = cam.px(p)[0]; return Vector((x, y))
    PW.view3d_utils = types.SimpleNamespace(region_2d_to_origin_3d=o3, region_2d_to_vector_3d=v3, location_3d_to_region_2d=l2)
    vm = types.SimpleNamespace(inverted=lambda: types.SimpleNamespace(translation=Vector(cam.pos)))
    rv3d = types.SimpleNamespace(view_rotation=Vector((0, 0, -1)).rotation_difference(Vector(cam.fw)), view_perspective='ORTHO' if cam.ortho else 'PERSP', is_perspective=not cam.ortho, view_matrix=vm)
    return types.SimpleNamespace(width=1400, height=900, type='WINDOW'), rv3d

def Pj(): return L.C.joint_positions().copy()
def Dj(): L.R.rebind(); return np.array(L.R.joint_world()[1]).copy()
def restore():
    C, R = L.C, L.R; C.restore_all(C.init_snap); C.pins = {}; C.mem = None; C.dirty = True; R.rebind(); R.vl.update(); C.skin.invalidate(); C.hover = None; C.drag = None

def skin_pixel(cam, J, child, t_along=None, avoid_px=24.0):
    """a skin pixel of joint J's section that (1) the skin ray really hits as J and (2) is farther than avoid_px from EVERY joint dot (DOT_PX = 18: a nearer press is a dot drag of that other joint: harness bias of the builder's version, which counted those as failures of J). None when no such pixel."""
    C = L.C; sk = C.skin; sk.refresh(force=True); P = Pj(); a = P[J]; Lv = P[child] - a; ll = float(Lv @ Lv); allpx = cam.px(P)
    for ta in ((0.55, 0.4, 0.7, 0.3, 0.85, 0.15) if t_along is None else (t_along,)):
        cands = []
        for it in sk.items:
            w = it["Wj"][:, J]; msk = (w > 0.5) & (it["Wj"].argmax(1) == J)
            if not msk.any(): continue
            ix = np.nonzero(msk)[0]; X = sk.world_pts(it, ix); N = sk.world_nrm(it, ix); face = N @ (-cam.view); t = ((X - a) @ Lv) / ll; sc = face - 3.0 * np.abs(t - ta)
            for k in np.argsort(-sc)[:120]: cands.append(X[k])
        for X in cands:
            x, y = cam.px(X)[0]; x, y = float(int(x)), float(int(y))     # the event carries int(mouse): verify the ray the operator will really cast
            if np.min(np.linalg.norm(allpx - np.array([x, y]), axis=1)) < avoid_px: continue
            o, v = cam.ray(x, y); h = C.skin_ray(o, v)
            if h is not None and h["joint"] == J: return (float(x), float(y))
    return None

def screen_cw(cam, P0, P1, J, c):
    s0 = cam.px(P0[c])[0] - cam.px(P0[J])[0]; s1 = cam.px(P1[c])[0] - cam.px(P1[J])[0]
    if np.linalg.norm(s0) < 22.0 or np.linalg.norm(s1) < 6.0: return None, float(np.linalg.norm(s0))
    return -wrap(math.degrees(math.atan2(s1[1], s1[0]) - math.atan2(s0[1], s0[0]))), float(np.linalg.norm(s0))

def orient_cw(cam, D0, D1, J):
    M = D1[J] @ D0[J].T; n = -cam.view; out = []
    for e in (cam.rt, cam.up):
        q = M @ e; q = q - (q @ cam.view) * cam.view; out.append(math.degrees(math.atan2(float(np.cross(e, q) @ n), float(e @ q))))
    return -float(np.mean(out))

def sweep_events(c, p0, deg, steps=30, r_min=70.0):
    c = np.asarray(c, float); p0 = np.asarray(p0, float); d = p0 - c; r0 = float(np.linalg.norm(d)); a0 = math.atan2(d[1], d[0]); ev = []
    if r0 < r_min:
        for k in range(1, 9): r = r0 + (r_min - r0) * k / 8; ev.append(c + r * np.array([math.cos(a0), math.sin(a0)]))
        r0 = r_min
    for k in range(1, steps + 1): a = a0 - math.radians(deg) * k / steps; ev.append(c + r0 * np.array([math.cos(a), math.sin(a)]))
    return ev

def drive(ctx, press, path, ctrl=False, alt=False, release=True, esc=False, keep_open=False):
    PW = L.PW
    e = ev61.ev('LEFTMOUSE', 'PRESS', press[0], press[1], ctrl=ctrl, alt=alt); name, cls, _ = ev61.dispatch(PW, ctx, e)
    if name != "puppet.drag": return dict(error="dispatch " + str(name))
    op = ev61.make_op(cls); r = op.invoke(ctx, e)
    if r != {'RUNNING_MODAL'}: return dict(error="invoke " + str(r))
    samples = []
    for q in path:
        op.modal(ctx, ev61.ev('MOUSEMOVE', 'NOTHING', q[0], q[1], ctrl=ctrl, alt=alt))
        if op.pending: op._process(ctx)
        samples.append(Pj())                                      # pose after EVERY mouse sample (before any settle): used for the dead-zone jump test
    for _ in range(40):
        d = op.d
        if d.pending: op._settle(ctx)
        elif not d.is_tight: op._polish(ctx)
        else: break
    last = path[-1] if len(path) else press
    fin = None
    if keep_open: return dict(op=op, samples=samples)
    if esc: fin = op.modal(ctx, ev61.ev('ESC', 'PRESS'))
    elif release: fin = op.modal(ctx, ev61.ev('LEFTMOUSE', 'RELEASE', last[0], last[1]))
    return dict(op=op, fin=fin, surface=bool(op.surface), mode=(op.d.surf.kind if op.d.surf is not None else None), samples=samples)

def dump(obj, path): json.dump(obj, open(path, "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
