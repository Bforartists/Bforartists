import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, lib1
from lib1 import *
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; KIND = os.environ.get("P_KIND", "plain")
L = lib1.setup(KIND, OUT); S, V57, PW, C, R = L.S, L.V57, L.PW, L.C, L.R
import ev61
print("object matrix_world", [list(r) for r in R.ob.matrix_world] if hasattr(R, "ob") else None)
cam = Cam(315, 6); region, rv3d = install(cam); ctx = ev61.Ctx(L.G, region, rv3d)
J = S.idx[jn("Spine1")]; c = S.idx[jn("Spine2")]
restore(); P0 = Pj(); cpx = cam.px(P0[J])[0]; press = np.array(skin_pixel(cam, J, c))
res = drive(ctx, press, sweep_events(cpx, press, 30.0)[:2], ctrl=True, keep_open=True); op = res["op"]; g = op.d.surf
piv = V57._pivot_on_plane(g); print("Jpos", g.Jpos, "P0", g.P0, "eye", g.eye, "view", g.view)
print("offP J", op.d.offP[J], "to_world(offP)", R.to_world(op.d.offP[J]), "off_solver", op.off_solver)
# pixel of the tool's pivot: shift back by the offset used for the mouse points, project with the camera
p_rig = piv - op.off_solver; print("pivot px (tool)", cam.px(p_rig)[0], "joint px", cpx, "press", press, "bone px", cam.px(P0[c])[0])
print("pivot-J (solver)", piv - g.Jpos, "dist J-P0 along view", float((g.Jpos - g.P0) @ g.view))
print("dead px", V57.ROT_DEAD * g.H * cam.f / cam.dist)
