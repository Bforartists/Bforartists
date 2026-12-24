import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
from bfa_rigging import contract as C, refit
from mathutils import Vector
with bpy.data.libraries.load(os.path.join(W,"library","live","rigify_leg.blend"),link=False) as (s,d): d.objects=["Rigify leg"]
src=d.objects[0]; c=C.read(src); v=c["variants"][0]
refs=refit.outside_refs(src); print("REFS",refs["constraints"])
c["builder"]["payload"]["outside"]="remove"
t=bpy.data.objects.new("T",bpy.data.armatures.new("T")); bpy.context.scene.collection.objects.link(t)
lm={"hip":Vector((0.09,0,0.9)),"knee":Vector((0.09,-0.01,0.5)),"ankle":Vector((0.096,-0.006,0.085)),"toe_tip":Vector((0.098,-0.19,0.02))}
refit.build_armature_part(c,v["id"],src,lm,side="L",name="X",armature=t)
have={(p.name,cn.name) for p in t.pose.bones for cn in p.constraints}
nm={b.name for b in src.data.bones}
for (b,cn,st) in refs["constraints"]:
    print("REMAIN?", b, cn, st, any(h[1]==cn and h[0].startswith(b.split('.')[0]) for h in have))
