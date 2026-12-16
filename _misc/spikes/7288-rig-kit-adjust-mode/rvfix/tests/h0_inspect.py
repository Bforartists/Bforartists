# SPDX-License-Identifier: GPL-2.0-or-later
"""Review: print the robot tree (names, types, mesh children with bbox centres and sizes), the alien and skeleton objects, collections."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
def walk(o, d=0):
    c = bbox_centre(o) if o.type == 'MESH' else o.matrix_world.translation
    sz = ""
    if o.type == 'MESH':
        pts = [o.matrix_world @ Vector(x) for x in o.bound_box]
        lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))); hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        sz = " size %s v=%d" % (tuple(round(x, 3) for x in hi - lo), len(o.data.vertices))
    print("  " * d + "%s [%s] at %s%s" % (o.name, o.type, tuple(round(x, 3) for x in c), sz))
    for ch in sorted(o.children, key=lambda x: x.name):
        walk(ch, d + 1)
for c in bpy.data.collections:
    print("COLL", c.name, len(c.objects))
root = bpy.data.objects["Cybernetic_Arm"]
while root.parent: root = root.parent
walk(root)
for n in ("Volume173_Volume172_0", "Object_4"):
    o = bpy.data.objects[n]
    r = o
    while r.parent: r = r.parent
    walk(r)
print("selected", [o.name for o in bpy.context.selected_objects], "active", bpy.context.view_layer.objects.active)
