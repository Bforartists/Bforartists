import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from m2_common import *
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "arms_test.blend"))
from mathutils import Vector
o = bpy.data.objects["Object_4"]
def box(o):
    b=[o.matrix_world@Vector(c) for c in o.bound_box]
    return [round(min(p[i] for p in b),2) for i in range(3)], [round(max(p[i] for p in b),2) for i in range(3)]
for x in bpy.context.view_layer.objects:
    if x.type=='MESH' and x.visible_get() and (x.matrix_world.translation - o.matrix_world.translation).length<6:
        print(x.name, box(x), len(x.data.vertices), x.parent.name if x.parent else None, [c.name for c in x.users_collection])
