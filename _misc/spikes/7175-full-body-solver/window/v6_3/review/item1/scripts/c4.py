"""debug: spine / neck Ctrl turns zero. env P_KIND, P_BONE, P_CAM yaw,pitch"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, lib1
from lib1 import *
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; KIND = os.environ.get("P_KIND", "plain")
L = lib1.setup(KIND, OUT); S, V57, PW, C, R = L.S, L.V57, L.PW, L.C, L.R
import ev61
cams = [tuple(float(x) for x in c.split(",")) for c in os.environ.get("P_CAMS", "315,6;45,6;0,6").split(";")]
for b, cb in [x.split(":") for x in os.environ.get("P_BONES", "Spine1:Spine2;Neck:Head;Spine:Spine1").split(";")]:
    J = S.idx[jn(b)]; c = S.idx[jn(cb)]
    for cy in cams:
        cam = Cam(*cy); region, rv3d = install(cam); ctx = ev61.Ctx(L.G, region, rv3d)
        for how in ("skin", "dot"):
            restore(); P0 = Pj(); D0 = Dj(); cpx = cam.px(P0[J])[0]; press = skin_pixel(cam, J, c) if how == "skin" else cpx.copy()
            if press is None: print(b, cy, how, "no pixel"); continue
            res = drive(ctx, np.array(press), sweep_events(cpx, np.array(press), 30.0), ctrl=True)
            d = res["op"].d; P1 = Pj(); D1 = Dj()
            turned = [(S.names[k].split(":")[-1], round(math.degrees(math.acos(max(-1, min(1, (np.trace(D1[k] @ D0[k].T) - 1) / 2)))), 1)) for k in range(S.N) if np.trace(D1[k] @ D0[k].T) < 3 - 1e-4]
            print(b, cy, how, "kind", res["mode"], "asked_last_deg", round(d.surf_angles[-1], 1), "lever", None if d.surf.Cj is None else S.names[d.surf.Cj].split(":")[-1], "J turn", round(math.degrees(math.acos(max(-1, min(1, (np.trace(D1[J] @ D0[J].T) - 1) / 2)))), 1), "turned", turned[:8], "moved", round(float(np.linalg.norm(P1 - P0, axis=1).max() * 1e3), 1), flush=True)
