import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import bfa_rigging
from bfa_rigging import contract as C, refit
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "mesh__body_female_stylized.blend"))
R = json.load(open(os.path.join(W, "blend", "ref_body_female_stylized.json")))
mesh = bpy.data.objects[SUBJECTS["female"]["obj"]]
lm = {k: mesh.matrix_world @ Vector(v) for k, v in R["L"].items() if v and k in ("shoulder","elbow","wrist","hand_tip")}
with bpy.data.libraries.load(os.path.join(W, "blend", "test_part_arm.blend"), link=False) as (s, d):
    d.objects = ["Arm FKIK"]
src = d.objects[0]; c = C.read(src); v = c["variants"][0]
rest = refit.joint_rest_positions(src, v)
bones = refit.ordered_bones(src)
ids=[j["id"] for j in v["joints"]]
rl=[rest[i] for i in ids]; hint=refit.rest_hint(src,v,rest)
placed=[lm[i] for i in ids]
Fr,Fp=refit.placed_frames(rl,hint,placed)
chain=sum((b-a).length for a,b in zip(rl,rl[1:]))
poles=refit.ik_pole_masks(src,bones,rl,Fr,chain)
print("MASKS",poles)
b=src.data.bones["pole.L"]
fh=refit.fit_point(rl,Fr,Vector(b.head_local),chain,poles.get("pole.L"))
print("FIT",[ (e[0],[round(x,3) for x in e[1:]]) for e in fh])
print("normal Fp Z", [tuple(round(x,3) for x in f[3]) for f in Fp], [tuple(round(x,3) for x in f[2]) for f in Fp])
p=refit.eval_point(Fp,fh)
S,E,Wr=placed[0],placed[1],placed[2]
n=(E-S).cross(Wr-S).normalized()
print("PLANE dist mm",abs((p-S).dot(n))*1000)
