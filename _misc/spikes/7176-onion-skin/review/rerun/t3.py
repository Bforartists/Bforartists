import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
rig, ch = load_size("M")
sc=bpy.context.scene
for i in range(3):
    bpy.ops.mesh.primitive_monkey_add(location=(5 + i, 0, 0)); m=bpy.context.active_object
    m.modifiers.new("s",'SUBSURF').levels=3
print("objects", len(sc.objects), [o.name for o in sc.objects if not o.name.startswith('WGT')])
dg=bpy.context.evaluated_depsgraph_get()
print("monkey verts", len(bpy.data.objects['Suzanne'].evaluated_get(dg).data.vertices))
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, location=(0,0,-4)); env=bpy.context.active_object
pb=rig.pose.bones["foot_ik.L"]; con=pb.constraints.new('COPY_LOCATION'); con.target=env; con.influence=1.0
dg=bpy.context.evaluated_depsgraph_get()
print("real ids Objects", len([i for i in dg.ids if isinstance(i,bpy.types.Object)]))
s2=bpy.data.scenes.new("x"); s2.collection.objects.link(rig); s2.collection.objects.link(ch)
s2.frame_set(10)
dg2=s2.view_layers[0].depsgraph
print("hidden ids", [i.name for i in dg2.ids if isinstance(i,bpy.types.Object)], len(list(dg2.ids)))
print("hidden all ids", sorted(set(type(i).__name__ for i in dg2.ids)))
print("foot_ik.L loc in hidden", rig.evaluated_get(dg2).pose.bones["foot_ik.L"].matrix.translation)
