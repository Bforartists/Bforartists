import bpy,sys,os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rt_common import *
objs=import_any(MIX + r"\Ch29_nonPBR.fbx")
for o in bpy.data.objects: print(o.name,o.type,tuple(round(x,3) for x in o.scale),tuple(round(x,3) for x in o.rotation_euler),o.parent.name if o.parent else None, tuple(round(x,3) for x in o.dimensions))
m=[o for o in bpy.data.objects if o.type=='MESH'][0]
print("modifiers",[x.type for x in m.modifiers],[g.name for g in m.vertex_groups][:3],len(m.vertex_groups))
