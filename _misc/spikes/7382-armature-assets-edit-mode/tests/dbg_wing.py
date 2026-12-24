import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import bfa_rigging
from bfa_rigging import contract as C, refit
from mathutils import Vector
with bpy.data.libraries.load(os.path.join(W, "rv", "blend", "rv_parts.blend"), link=False) as (s, d):
    d.objects = ["rv_wing"]
src = d.objects[0]
joints=[("shoulder", "DEF-wing_inner.L", "head"), ("wrist", "DEF-wing_inner.L", "tail"), ("tip", "DEF-wing_outer.L", "tail")]
rest=[Vector(src.data.bones[b].head_local if e=="head" else src.data.bones[b].tail_local) for i,b,e in joints]
hint=None
Fr=refit.seg_frames(rest, refit.chain_normal(rest, Vector((0,0,1)))[0])
chain=sum((b-a).length for a,b in zip(rest,rest[1:]))
for b in src.data.bones:
    fh=refit.fit_point(rest,Fr,Vector(b.head_local),chain); ft=refit.fit_point(rest,Fr,Vector(b.tail_local),chain)
    print("DOM",b.name,[ (e[0],round(e[4],2)) for e in fh],[(e[0],round(e[4],2)) for e in ft], "parent", b.parent.name if b.parent else None)
