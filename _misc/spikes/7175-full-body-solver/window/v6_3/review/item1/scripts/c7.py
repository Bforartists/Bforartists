"""zoom test of the Ctrl dead zone: character fills 0.75 / 2.25 / 4.5 of the view height; dot and skin presses, 30 deg clockwise sweep at radius 40 px and 90 px. env P_KIND, P_MAP"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, lib1
from lib1 import *
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; KIND = os.environ.get("P_KIND", "plain"); MAPMODE = os.environ.get("P_MAP", "new")
L = lib1.setup(KIND, OUT); S, V57, PW, C, R = L.S, L.V57, L.PW, L.C, L.R
if MAPMODE in ("new", "old") and hasattr(V57, "SCREEN_ROT"): V57.SCREEN_ROT[0] = (MAPMODE == "new")   # P_MAP=env: leave it to the PUPPET_ROT_MAP environment variable (v6.2 code has no SCREEN_ROT)
import ev61
BONES = {"plain": [("LeftArm", "LeftForeArm"), ("LeftForeArm", "LeftHand"), ("LeftUpLeg", "LeftLeg")], "rigify": [("uarm_L", "farm_L"), ("farm_L", "hand_L"), ("thigh_L", "shin_L")], "tentacle": [("t03", "t04"), ("t07", "t08")]}[KIND]
rows = []
for fill in (0.75, 2.25, 4.5):
    cam = Cam(45, 6, fill=fill); region, rv3d = install(cam); ctx = ev61.Ctx(L.G, region, rv3d)
    for jb, cb in BONES:
        J = S.idx[jn(jb)]; c = S.idx[jn(cb)]
        for how in ("dot", "skin"):
            for rmin in (40.0, 90.0):
                restore(); P0 = Pj(); D0 = Dj(); cpx = cam.px(P0[J])[0]
                press = cpx.copy() if how == "dot" else skin_pixel(cam, J, c, avoid_px=24.0)
                if press is None: continue
                press = np.array(press); res = drive(ctx, press, sweep_events(cpx, press, 30.0, r_min=rmin), ctrl=True)
                if "error" in res: continue
                P1 = Pj(); D1 = Dj(); cw, bl = screen_cw(cam, P0, P1, J, c)
                g = res["op"].d.surf
                rows.append(dict(fill=fill, bone=jb, how=how, r_px=rmin, dead_m=None if g is None or getattr(g, "dead", None) is None else round(float(g.dead), 4), v63_dead_m=round(V57.ROT_DEAD * R.height_world, 4), cw_bone=None if cw is None else round(cw, 1), cw_orient=round(orient_cw(cam, D0, D1, J), 1), moved_mm=round(float(np.linalg.norm(P1 - P0, axis=1).max() * 1e3), 1)))
dump(dict(rows=rows), os.path.join(OUT, "c7_%s_%s.json" % (KIND, MAPMODE)))
for r in rows: print(r)
