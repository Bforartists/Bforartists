# SPDX-License-Identifier: GPL-2.0-or-later
"""Review: lists the objects of a few subject mesh files (name, type, world bounding box, vertex count). Read only."""
import bpy, sys
from mathutils import Vector
for f in sys.argv[sys.argv.index("--") + 1:]:
    bpy.ops.wm.open_mainfile(filepath=f)
    print("FILE", f)
    for o in bpy.data.objects:
        if o.type == 'MESH':
            pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
            lo = [round(min(p[i] for p in pts), 3) for i in range(3)]
            hi = [round(max(p[i] for p in pts), 3) for i in range(3)]
            print("  ", o.name, o.type, "verts", len(o.data.vertices), "lo", lo, "hi", hi, "parent", o.parent.name if o.parent else None)
        else:
            print("  ", o.name, o.type)
