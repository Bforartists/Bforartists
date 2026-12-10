"""item 1 task 2: pin (location) + lock rotation of the parent of the turned joint. Sweeps of several sizes, both mappings, world and LOCAL turn of the locked joint.
env P_KIND, P_MAP new|old, P_ANGLES "5,10,20,30", P_CAM yaw,pitch (default 28,6), P_ONLY bone names (comma)"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
import lib1
from lib1 import *
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; KIND = os.environ.get("P_KIND", "plain"); MAPMODE = os.environ.get("P_MAP", "new")
ANG = [float(x) for x in os.environ.get("P_ANGLES", "5,10,20,30").split(",")]; CAMV = [float(x) for x in os.environ.get("P_CAM", "28,6").split(",")]
L = lib1.setup(KIND, OUT); S, V57, PW, C, R = L.S, L.V57, L.PW, L.C, L.R
if MAPMODE in ("new", "old") and hasattr(V57, "SCREEN_ROT"): V57.SCREEN_ROT[0] = (MAPMODE == "new")   # P_MAP=env: leave it to the PUPPET_ROT_MAP environment variable (v6.2 code has no SCREEN_ROT)
import ev61
if os.environ.get('P_ORIENTW'): L.G['pp'].DEFAULTS['orient_w'] = float(os.environ['P_ORIENTW']); L.C.set_solver('PUPPET'); L.C.init_snap = L.C.snap_all()
BONES = {"plain": [("LeftArm", "LeftForeArm"), ("LeftForeArm", "LeftHand"), ("LeftUpLeg", "LeftLeg"), ("RightLeg", "RightFoot"), ("Spine1", "Spine2"), ("Neck", "Head")],
         "rigify": [("uarm_L", "farm_L"), ("farm_L", "hand_L"), ("thigh_L", "shin_L"), ("shin_R", "foot_R"), ("spine2", "spine3"), ("neck", "head")],
         "tentacle": [("t03", "t04"), ("t07", "t08"), ("t11", "t12")]}[KIND]
if os.environ.get("P_ONLY"): BONES = [b for b in BONES if b[0] in os.environ["P_ONLY"].split(",")]
PINJ = {"plain": "Hips", "rigify": "hips", "tentacle": None}[KIND]
def ang_of(M): return math.degrees(math.acos(max(-1, min(1, (np.trace(M) - 1) / 2))))
cam = Cam(*CAMV); region, rv3d = install(cam); ctx = ev61.Ctx(L.G, region, rv3d)
rows = []
for (jb, cb) in BONES:
    J = S.idx[jn(jb)]; c = S.idx[jn(cb)]; par = int(S.parent[J]); pinname = jn(PINJ) if PINJ else S.names[0]
    for cfg in ("pin", "pin+lock", "lock"):
        for a in ANG:
            restore(); P0 = Pj(); D0 = Dj(); cpx = cam.px(P0[J])[0]; press = skin_pixel(cam, J, c)
            if press is None: continue
            if cfg in ("pin", "pin+lock"): C.toggle(pinname, "PIN_LOC")
            if cfg in ("lock", "pin+lock"): C.toggle(S.names[par], "LOCK_ROT")
            D0 = Dj(); P0 = Pj()
            if os.environ.get("P_MOD") == "alt":       # Alt: the mouse moves `a` x 2.7 px across the bone (30 -> 80 px)
                bs = cam.px(P0[c])[0] - cpx; perp = np.array([-bs[1], bs[0]]) / max(float(np.linalg.norm(bs)), 1e-9); n_ = 20
                res = drive(ctx, np.array(press), [np.array(press) + perp * (a * 80.0 / 30.0) * k / n_ for k in range(1, n_ + 1)], alt=True)
            else: res = drive(ctx, np.array(press), sweep_events(cpx, np.array(press), a), ctrl=True)
            P1 = Pj(); D1 = Dj(); pi = S.idx[pinname]
            loc = lambda D, j: D[int(S.parent[j])].T @ D[j] if S.parent[j] >= 0 else D[j]
            row = dict(bone=jb, cfg=cfg, asked=a, pin_slip_mm=round(float(np.linalg.norm(P1[pi] - P0[pi]) * 1e3), 3), moved_mm=round(float(np.linalg.norm(P1 - P0, axis=1).max() * 1e3), 1), top=[(S.names[int(k)].split(":")[-1], round(float(v), 1)) for k, v in sorted(enumerate(np.linalg.norm(P1 - P0, axis=1) * 1e3), key=lambda t: -t[1])[:3]],
                       par=S.names[par].split(":")[-1], par_world_deg=round(ang_of(D1[par] @ D0[par].T), 2), par_local_deg=round(ang_of(loc(D1, par).T @ loc(D0, par)) if True else 0, 2), J_world_deg=round(ang_of(D1[J] @ D0[J].T), 2), J_local_deg=round(ang_of(loc(D1, J).T @ loc(D0, J)), 2))
            cw, _ = screen_cw(cam, P0, P1, J, c); row["cw_bone"] = None if cw is None else round(cw, 1); row["cw_orient"] = round(orient_cw(cam, D0, D1, J), 1)
            row["twist_J_deg"] = round(V57.twist_about_axis_deg(S, D0[J], D1[J], J), 1)
            rows.append(row)
dump(dict(kind=KIND, map=MAPMODE, rows=rows), os.path.join(OUT, "c3_%s_%s.json" % (KIND, MAPMODE)))
for r in rows: print(r)
print("C3 DONE")
