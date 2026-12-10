import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, lib1
from lib1 import *
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; KIND = os.environ.get("P_KIND", "plain")
L = lib1.setup(KIND, OUT); S, V57, PW, C, R = L.S, L.V57, L.PW, L.C, L.R
import ev61
cams = [tuple(float(x) for x in c.split(",")) for c in os.environ.get("P_CAMS", "45,6;0,6;40,35").split(";")]
for b, cb in [x.split(":") for x in os.environ.get("P_BONES", "Neck:Head").split(";")]:
    J = S.idx[jn(b)]; c = S.idx[jn(cb)]
    for cy in cams:
        cam = Cam(*cy); region, rv3d = install(cam); ctx = ev61.Ctx(L.G, region, rv3d)
        for how in ("skin", "dot"):
            for sgn in (1, -1):
                restore(); P0 = Pj(); D0 = Dj(); cpx = cam.px(P0[J])[0]; press = skin_pixel(cam, J, c) if how == "skin" else cpx.copy()
                if press is None: print(b, cy, how, "no pixel"); continue
                press = np.array(press); bs = cam.px(P0[c])[0] - cpx; perp = np.array([-bs[1], bs[0]]) / np.linalg.norm(bs)
                res = drive(ctx, press, [press + perp * sgn * 80.0 * k / 20 for k in range(1, 21)], alt=True)
                d = res["op"].d; D1 = Dj(); g = d.surf
                if g is None: print(b, cy, how, sgn, 'NOT a surface drag; d.jd', S.names[d.jd], 'press', press, 'joint px', cpx); continue
                tw = V57.twist_about_axis_deg(S, D0[J], D1[J], J)
                print(b, cy, how, sgn, "kind", res["mode"], "asked", [round(a, 1) for a in d.surf_angles[-3:]], "twist J", round(tw, 1), "twist lever(about J axis)", round(V57.twist_about_axis_deg(S, D0[J], D1[g.Cj], J), 1) if g.Cj is not None else None, "lever", None if g.Cj is None else S.names[g.Cj].split(":")[-1], "rho", round(float(np.linalg.norm(g.a0 - (g.a0 @ g.axis) * g.axis)), 4), "TWIST_RHO_MIN*H", round(V57.TWIST_RHO_MIN * g.H, 4), "cosv", round(float(g.axis @ g.view), 2), "turned", [(S.names[k].split(":")[-1], round(math.degrees(math.acos(max(-1, min(1, (np.trace(D1[k] @ D0[k].T) - 1) / 2)))), 1)) for k in range(S.N) if np.trace(D1[k] @ D0[k].T) < 3 - 1e-4][:6], "moved", round(float(np.linalg.norm(Pj() - P0, axis=1).max() * 1e3), 1), flush=True)
