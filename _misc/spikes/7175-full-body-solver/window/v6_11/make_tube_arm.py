"""make_tube_arm.py - headless: builds the bendy tube arm test file. A plain tube, three bones (upper arm, forearm, hand), the two long ones bendy (16 segments).
Standing upright from a base so the automatic puppet map reads it as a chain. Own work, nothing imported."""
import bpy, bmesh, sys, math
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
R, RINGS, SEG, Z0, Z1 = 0.055, 64, 20, 0.10, 1.12
me = bpy.data.meshes.new("GEO tube arm"); bm = bmesh.new(); rings = []
for i in range(RINGS + 1):
    z = Z0 + (Z1 - Z0) * i / RINGS; r = R * (1.0 - 0.25 * i / RINGS) * (1.0 if z < 0.95 else 1.15)
    rings.append([bm.verts.new((r * math.cos(2 * math.pi * k / SEG), r * math.sin(2 * math.pi * k / SEG), z)) for k in range(SEG)])
for a, b in zip(rings, rings[1:]):
    for k in range(SEG): bm.faces.new((a[k], a[(k + 1) % SEG], b[(k + 1) % SEG], b[k]))
bm.faces.new(reversed(rings[0])); bm.faces.new(rings[-1]); bm.to_mesh(me); bm.free()
ob = bpy.data.objects.new("GEO tube arm", me); sc.collection.objects.link(ob)
for p in me.polygons: p.use_smooth = True
ad = bpy.data.armatures.new("PLAIN ARMATURE ARM"); arm = bpy.data.objects.new("PLAIN ARMATURE ARM", ad); sc.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode='EDIT'); prev = None
for name, a, b in (("upper_arm", 0.10, 0.52), ("forearm", 0.52, 0.94), ("hand", 0.94, 1.12)):
    e = ad.edit_bones.new(name); e.head = (0, 0, a); e.tail = (0, 0, b); e.roll = 0
    if prev: e.parent = prev; e.use_connect = True
    if name != "hand": e.bbone_segments = 16
    prev = e
bpy.ops.object.mode_set(mode='OBJECT'); ad.display_type = 'BBONE'
ob.select_set(True); arm.select_set(True); bpy.context.view_layer.objects.active = arm; bpy.ops.object.parent_set(type='ARMATURE_AUTO')
sc.frame_start = 1; sc.frame_end = 60
bpy.ops.wm.save_as_mainfile(filepath=sys.argv[sys.argv.index("--") + 1]); print("TA| saved", len(me.vertices), "verts", [m.type for m in ob.modifiers], [g.name for g in ob.vertex_groups])
