"""V6.3 item 1 proof: Ctrl (rotate) and Alt (twist) drags through the window's own PUPPET_OT_drag.invoke / modal, perspective camera stand-in, 12 camera directions, bones in all main directions.
bforartists -b <rig.blend> --python ctrl63.py -- <out dir>   env P63_KIND = plain | rigify | tentacle, P63_MAP = new | old (V57.SCREEN_ROT), P63_QUICK=1 fewer cameras"""
import sys, os, json, math, types
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/tests/p61"))
import numpy as np, bpy
from mathutils import Vector
import rv, ev61
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; KIND = os.environ.get("P63_KIND", "plain"); MAPMODE = os.environ.get("P63_MAP", "new"); QUICK = os.environ.get("P63_QUICK") == "1"
G = rv.init(KIND, OUT); C, R, S, PW, V57 = G["C"], G["R"], G["S"], G["PW"], G["V57"]; V57.SCREEN_ROT[0] = (MAPMODE == "new")
bpy.context.window_manager.puppet_w5.surface_drag = True; rv.autokey(False)
CAMS = [("front", 0, 6), ("back", 180, 6), ("left", 90, 6), ("right", 270, 6), ("3q front-left", 45, 6), ("3q front-right", 315, 6), ("3q back-left", 135, 6), ("3q back-right", 225, 6), ("top", 0, 80), ("bottom", 0, -80), ("3q high", 40, 35), ("3q low back", 220, -30)]
if QUICK: CAMS = CAMS[:3] + CAMS[8:10]
def unit(v): v = np.asarray(v, float); return v / np.linalg.norm(v)
class Cam:
    """pinhole camera (50 mm lens, 1400 x 900), the character fills 75 percent of the height, yaw / pitch about the character from its front"""
    def __init__(self, yaw, pitch, fill=0.75, W=1400, H=900, lens=50.0):
        up = unit(R.up); fwd = unit(R.fwd); lat = np.cross(up, fwd); y, p = math.radians(yaw), math.radians(pitch)
        back = fwd * math.cos(y) + lat * math.sin(y); back = unit(back * math.cos(p) + up * math.sin(p)); R.rebind(); P = R.to_world(R.joint_world()[0].copy()); h = float(R.height_world)
        self.W, self.H = W, H; self.f = (W / 2) / math.tan(math.atan(36.0 / (2 * lens))); self.dist = self.f * h / (fill * H); self.pos = P.mean(0) + back * self.dist; self.fw = -back
        self.rt = unit(np.cross(self.fw, up)) if abs(np.cross(self.fw, up) @ np.cross(self.fw, up)) > 1e-8 else unit(np.cross(self.fw, lat)); self.up = np.cross(self.rt, self.fw); self.view = self.fw.copy()
    def ray(self, x, y): d = self.fw * self.f + self.rt * (x - self.W / 2) + self.up * (y - self.H / 2); return self.pos.copy(), unit(d)
    def px(self, X):
        X = np.atleast_2d(np.asarray(X, float)) - self.pos; z = X @ self.fw; return np.stack([self.W / 2 + self.f * (X @ self.rt) / z, self.H / 2 + self.f * (X @ self.up) / z], 1)
def install(cam):
    def o3(region, rv3d, co): return Vector(cam.pos)
    def v3(region, rv3d, co): return Vector(cam.ray(co[0], co[1])[1])
    def l2(region, rv3d, p): x, y = cam.px(p)[0]; return Vector((x, y))
    PW.view3d_utils = types.SimpleNamespace(region_2d_to_origin_3d=o3, region_2d_to_vector_3d=v3, location_3d_to_region_2d=l2)
    vm = types.SimpleNamespace(inverted=lambda: types.SimpleNamespace(translation=Vector(cam.pos)))
    rv3d = types.SimpleNamespace(view_rotation=Vector((0, 0, -1)).rotation_difference(Vector(cam.fw)), view_perspective='PERSP', is_perspective=True, view_matrix=vm)
    return types.SimpleNamespace(width=1400, height=900, type='WINDOW'), rv3d
def jn(n): return next(s for s in S.names if s.split(":")[-1] == n)
BONES = {"plain": [("LeftArm", "LeftForeArm"), ("RightArm", "RightForeArm"), ("LeftForeArm", "LeftHand"), ("LeftUpLeg", "LeftLeg"), ("RightLeg", "RightFoot"), ("Spine", "Spine1"), ("Spine1", "Spine2"), ("Neck", "Head"), ("Head", "HeadTop_End")],
         "rigify": [("uarm_L", "farm_L"), ("uarm_R", "farm_R"), ("farm_L", "hand_L"), ("thigh_L", "shin_L"), ("shin_R", "foot_R"), ("spine1", "spine2"), ("spine2", "spine3"), ("neck", "head"), ("head", "head_end")],
         "tentacle": [("t03", "t04"), ("t05", "t06"), ("t07", "t08"), ("t09", "t10"), ("t11", "t12")]}[KIND]
def Pj(): return C.joint_positions().copy()
def Dj(): R.rebind(); return np.array(R.joint_world()[1]).copy()
def restore(): C.restore_all(C.init_snap); C.pins = {}; C.mem = None; C.dirty = True; R.rebind(); R.vl.update(); C.skin.invalidate(); C.hover = None; C.drag = None
def skin_pixel(cam, J, child, t_along=0.55):
    sk = C.skin; sk.refresh(force=True); P = Pj(); a = P[J]; L = P[child] - a; ll = float(L @ L); cands = []
    for it in sk.items:
        w = it["Wj"][:, J]; msk = (w > 0.5) & (it["Wj"].argmax(1) == J)
        if not msk.any(): continue
        ix = np.nonzero(msk)[0]; X = sk.world_pts(it, ix); N = sk.world_nrm(it, ix); face = N @ (-cam.view); t = ((X - a) @ L) / ll; sc = face - 3.0 * np.abs(t - t_along)
        for k in np.argsort(-sc)[:60]: cands.append(X[k])
    for X in cands:
        x, y = cam.px(X)[0]; o, v = cam.ray(x, y); h = C.skin_ray(o, v)
        if h is not None and h["joint"] == J: return (float(x), float(y))
    return None
def wrap(a): return (a + 180.0) % 360.0 - 180.0
def screen_cw(cam, P0, P1, J, c): 
    """clockwise change (deg) of the screen direction of the bone J -> c; None when the bone is shorter than 22 px on the screen at the start"""
    s0 = cam.px(P0[c])[0] - cam.px(P0[J])[0]; s1 = cam.px(P1[c])[0] - cam.px(P1[J])[0]
    if np.linalg.norm(s0) < 22.0 or np.linalg.norm(s1) < 6.0: return None, float(np.linalg.norm(s0))
    return -wrap(math.degrees(math.atan2(s1[1], s1[0]) - math.atan2(s0[1], s0[0]))), float(np.linalg.norm(s0))
def orient_cw(cam, D0, D1, J):
    """clockwise turn (deg) about the view axis of the joint's orientation, from the two screen axes"""
    M = D1[J] @ D0[J].T; n = -cam.view; out = []
    for e in (cam.rt, cam.up):
        q = M @ e; q = q - (q @ cam.view) * cam.view; out.append(math.degrees(math.atan2(float(np.cross(e, q) @ n), float(e @ q))))
    return -float(np.mean(out))
def sweep_events(c, p0, deg, steps=30, r_min=70.0):
    """mouse path (pixels): from the press p0 out to radius >= r_min along the same angle if needed, then an arc of `deg` degrees clockwise (y up) about the pivot pixel c, then hold"""
    c = np.asarray(c, float); p0 = np.asarray(p0, float); d = p0 - c; r0 = float(np.linalg.norm(d)); a0 = math.atan2(d[1], d[0]); ev = []
    if r0 < r_min:
        for k in range(1, 9): r = r0 + (r_min - r0) * k / 8; ev.append(c + r * np.array([math.cos(a0), math.sin(a0)]))
        r0 = r_min
    for k in range(1, steps + 1): a = a0 - math.radians(deg) * k / steps; ev.append(c + r0 * np.array([math.cos(a), math.sin(a)]))
    return ev
def drive(cam, region, rv3d, ctx, press, path, ctrl=False, alt=False, release=True):
    e = ev61.ev('LEFTMOUSE', 'PRESS', press[0], press[1], ctrl=ctrl, alt=alt); name, cls, _ = ev61.dispatch(PW, ctx, e)
    if name != "puppet.drag": return dict(error="dispatch " + str(name))
    op = ev61.make_op(cls); r = op.invoke(ctx, e)
    if r != {'RUNNING_MODAL'}: return dict(error="invoke " + str(r))
    ang = []
    for q in path: op.modal(ctx, ev61.ev('MOUSEMOVE', 'NOTHING', q[0], q[1], ctrl=ctrl, alt=alt))
    for _ in range(40):                                            # settle like the timer
        d = op.d
        if d.pending: op._settle(ctx)
        elif not d.is_tight: op._polish(ctx)
        else: break
    last = path[-1] if len(path) else press; fin = op.modal(ctx, ev61.ev('LEFTMOUSE', 'RELEASE', last[0], last[1])) if release else None
    return dict(op=op, fin=fin, surface=bool(op.surface), mode=(op.d.surf.kind if op.d.surf is not None else None))

_o = V57.surface_drag_target
def _w(g, T, mode='auto'):
    r = _o(g, T, mode); print('DBGW', mode, g.kind, r['mode'], round(r['angle_deg'], 2), g.rs); return r
V57.surface_drag_target = _w
cam = Cam(0, 6); region, rv3d = install(cam); ctx = ev61.Ctx(G, region, rv3d)
jb, cb = "LeftArm", "LeftForeArm"; J = S.idx[jn(jb)]; c = S.idx[jn(cb)]
restore(); P0 = Pj(); cpx = cam.px(P0[J])[0]; press = cpx.copy(); path = sweep_events(cpx, press, 30.0)
e = ev61.ev('LEFTMOUSE', 'PRESS', press[0], press[1], ctrl=True); name, cls, _ = ev61.dispatch(PW, ctx, e); op = ev61.make_op(cls); r = op.invoke(ctx, e)
print("DBG invoke", r, op.surface, op.d.surf.kind, "mode", op.d.sg)
for k, q in enumerate(path[:12]):
    op.modal(ctx, ev61.ev('MOUSEMOVE', 'NOTHING', q[0], q[1], ctrl=True)); print("DBG", k, q.round(1), op.d.surf_res and op.d.surf_res["mode"], op.mode_now, op.d.sg)
