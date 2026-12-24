import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
from mathutils import Vector
for name,bones in (("rv_wing",None),("rv_hindleg",None)):
    with bpy.data.libraries.load(os.path.join(W,"rv","blend","rv_parts.blend"),link=False) as (s,d): d.objects=[name]
    o=d.objects[0]
    for b in o.data.bones:
        if b.parent and b.use_deform:
            d1=Vector(b.parent.tail_local)-Vector(b.parent.head_local); d2=Vector(b.tail_local)-Vector(b.head_local)
            print("TURN",name,b.name,round(math.degrees(d1.angle(d2)),1),round(b.length,3),"gap",round((Vector(b.head_local)-Vector(b.parent.tail_local)).length,3))
