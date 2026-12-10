"""item 1: dead zone exit jump, re-entry / crossing the pivot, press without move, Esc, undo-step count, on perspective and orthographic cameras.
env P_KIND, P_MAP new|old, P_ORTHO"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
import lib1
from lib1 import *
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; KIND = os.environ.get("P_KIND", "plain"); MAPMODE = os.environ.get("P_MAP", "new")
L = lib1.setup(KIND, OUT); S, V57, PW, C, R = L.S, L.V57, L.PW, L.C, L.R
if MAPMODE in ("new", "old") and hasattr(V57, "SCREEN_ROT"): V57.SCREEN_ROT[0] = (MAPMODE == "new")   # P_MAP=env: leave it to the PUPPET_ROT_MAP environment variable (v6.2 code has no SCREEN_ROT)
import ev61
BONES = {"plain": [("LeftArm", "LeftForeArm"), ("LeftForeArm", "LeftHand"), ("LeftUpLeg", "LeftLeg"), ("Spine1", "Spine2"), ("Head", "HeadTop_End")],
         "rigify": [("uarm_L", "farm_L"), ("farm_L", "hand_L"), ("thigh_L", "shin_L"), ("spine2", "spine3"), ("head", "head_end")],
         "tentacle": [("t03", "t04"), ("t07", "t08"), ("t11", "t12")]}[KIND]
undo_log = []
_pu = L.C.__class__.push_undo
L.C.__class__.push_undo = lambda self, msg: undo_log.append(msg)
_pl = PW._push_later; PW._push_later = lambda msg: undo_log.append("later:" + msg)
def circ(c, r, a): return np.array([c[0] + r * math.cos(a), c[1] + r * math.sin(a)])
def dz_path(c, a0, r_out, r_in, dead_px):
    P = []; n = 8
    for k in range(1, n + 1): P.append(("out", circ(c, r_out * k / n + 0.0 * (1 - k / n), a0)))
    for k in range(1, 9): P.append(("arm1", circ(c, r_out, a0 - math.radians(20) * k / 8)))
    a1 = a0 - math.radians(20)
    for k in range(1, 13): P.append(("in", circ(c, r_out + (3.0 - r_out) * k / 12, a1)))                  # radially in to 3 px
    for k in range(1, 25): P.append(("cross", circ(c, 3.0 + (r_out - 3.0) * k / 24, a1 + math.pi)))     # out the opposite side (not through the exact pivot: 3 px off)
    a2 = a1 + math.pi
    for k in range(1, 9): P.append(("arm2", circ(c, r_out, a2 - math.radians(20) * k / 8)))
    a3 = a2 - math.radians(20)
    for k in range(1, 13): P.append(("in2", circ(c, r_out + (3.0 - r_out) * k / 12, a3)))
    for k in range(1, 13): P.append(("exit90", circ(c, 3.0 + (r_out - 3.0) * k / 12, a3 + math.radians(90))))   # re-enter and leave at another angle, without crossing
    for k in range(1, 9): P.append(("arm3", circ(c, r_out, a3 + math.radians(90) - math.radians(20) * k / 8)))
    return P
rows = []; extra = []
cams = [("3q front-left", 45, 6, False), ("3q front-left ortho", 45, 6, True), ("left ortho", 90, 0, True)]
for cname, yaw, pitch, ortho in cams:
    cam = Cam(yaw, pitch, ortho=ortho); region, rv3d = install(cam); ctx = ev61.Ctx(L.G, region, rv3d)
    for (jb, cb) in BONES:
        J = S.idx[jn(jb)]; c = S.idx[jn(cb)]
        for how in ("dot", "skin"):
            restore(); P0 = Pj(); D0 = Dj(); cpx = cam.px(P0[J])[0]
            press = cpx.copy() if how == "dot" else skin_pixel(cam, J, c)
            if press is None: continue
            press = np.array(press)
            # dead zone in px: ROT_DEAD * H (character heights) on the screen
            dead_px = V57.ROT_DEAD * L.R.height_world * (cam.k if ortho else cam.f / cam.dist)
            d0 = press - cpx; a0 = math.atan2(d0[1], d0[0]) if np.linalg.norm(d0) > 2 else 0.5
            path = dz_path(cpx, a0, 90.0, 3.0, dead_px)
            e = ev61.ev('LEFTMOUSE', 'PRESS', press[0], press[1], ctrl=True); name, cls, _ = ev61.dispatch(PW, ctx, e); op = ev61.make_op(cls); r_ = op.invoke(ctx, e)
            if r_ != {'RUNNING_MODAL'}: rows.append(dict(cam=cname, bone=jb, how=how, error=str(r_))); continue
            # the press moves to the first ring sample like the builder's harness (out 8 steps)
            seq = []; prevP = Pj(); prevang = 0.0
            for tag, q in path:
                op.modal(ctx, ev61.ev('MOUSEMOVE', 'NOTHING', q[0], q[1], ctrl=True))
                if op.pending: op._process(ctx)
                for _ in range(30):                                      # settle fully after EVERY sample: the pose is then the answer to the target, not a lagging iterate (the unsettled series is dominated by solver lag)
                    if op.d.pending: op._settle(ctx)
                    elif not op.d.is_tight: op._polish(ctx)
                    else: break
                P1 = Pj(); dmm = float(np.linalg.norm(P1 - prevP, axis=1).max() * 1e3); prevP = P1
                cw, _ = screen_cw(cam, P0, P1, J, c); cwo = orient_cw(cam, D0, Dj(), J)
                rr = float(np.linalg.norm(q - cpx)); seq.append(dict(tag=tag, r_px=round(rr, 1), step_mm=round(dmm, 3), cw=None if cw is None else round(cw, 2), cwo=round(cwo, 2), ang_mouse=round(math.degrees(math.atan2(q[1] - cpx[1], q[0] - cpx[0])), 1)))
            op.modal(ctx, ev61.ev('ESC', 'PRESS'))
            rows.append(dict(cam=cname, bone=jb, how=how, dead_px=round(dead_px, 1), seq=seq, esc_mm=float(np.linalg.norm(Pj() - P0, axis=1).max() * 1e3)))
        # press without move, Esc after Ctrl+Alt sweeps, on this camera
        for how in ("dot", "skin"):
            for modname, kw in (("ctrl", dict(ctrl=True)), ("alt", dict(alt=True))):
                restore(); P0 = Pj(); cpx = cam.px(P0[J])[0]; press = cpx.copy() if how == "dot" else skin_pixel(cam, J, c)
                if press is None: continue
                res = drive(ctx, np.array(press), [], **kw); extra.append(dict(test="press no move", cam=cname, bone=jb, how=how, mod=modname, mm=float(np.linalg.norm(Pj() - P0, axis=1).max() * 1e3), kind=res.get("mode")))
                restore(); P0 = Pj(); res = drive(ctx, np.array(press), sweep_events(cpx, np.array(press), 40.0), esc=True, **kw)
                extra.append(dict(test="esc", cam=cname, bone=jb, how=how, mod=modname, mm=float(np.linalg.norm(Pj() - P0, axis=1).max() * 1e3), fin=sorted(res["fin"]) if res.get("fin") else None))
                # release with sweep: one finish; count undo pushes by tool
                restore(); del undo_log[:]; res = drive(ctx, np.array(press), sweep_events(cpx, np.array(press), 40.0), **kw); extra.append(dict(test="release undo pushes by the tool", cam=cname, bone=jb, how=how, mod=modname, n=len(undo_log), msgs=list(undo_log), fin=sorted(res["fin"])))
    print("C2 camera done", cname, flush=True)
extra.append(dict(test="bl_options", v=sorted(PW.PUPPET_OT_drag.bl_options)))
dump(dict(kind=KIND, map=MAPMODE, rows=rows, extra=extra), os.path.join(OUT, "c2_%s_%s.json" % (KIND, MAPMODE)))
print("C2 DONE", flush=True)
