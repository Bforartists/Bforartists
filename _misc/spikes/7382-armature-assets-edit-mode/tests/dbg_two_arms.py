import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import bfa_rigging
from bfa_rigging import drop, contract as C, refit
from mathutils import Vector, Matrix
def load(f, n):
    with bpy.data.libraries.load(os.path.join(W, "library", "live", f), link=False) as (s, d):
        d.objects = [n]
    return d.objects[0]
t = load("torso_simple.blend", "Torso simple"); ct = C.read(t)
tj = [j["id"] for j in ct["variants"][0]["joints"]]
lm = {k: Vector(p) for k, p in zip(tj, [(0, 0, 0.93), (0, 0, 1.05), (0, 0, 1.2), (0, 0, 1.33), (0, 0, 1.5)])}
rep = refit.build_armature_part(ct, ct["variants"][0]["id"], t, lm, side="C", name="R", frame=Matrix.Identity(4))
rig = bpy.data.objects[rep["armature"]]
a = load("hand_arm.blend", "Hand arm"); ca = C.read(a); va = ca["variants"][0]
for side, sock in (("L", "shoulder_sock.L"), ("R", "shoulder_sock.R")):
    sp = rig.matrix_world @ rig.data.bones[sock].head_local
    s = 1 if side == "L" else -1
    lmk = {j["id"]: sp + Vector((s * x, y, z)) for j, (x, y, z) in zip(va["joints"], [(0, 0, 0), (0.27, 0.01, 0), (0.52, 0, 0), (0.62, 0, 0)])}
    r = refit.build_armature_part(ca, va["id"], a, lmk, armature=rig, socket_bone=sock, side=side)
    print("ARM", side, r["part_collection"], r["suffix"], sorted(n for n in r["bones"])[:4])
