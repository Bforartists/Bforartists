# SPDX-License-Identifier: GPL-2.0-or-later
"""Review, headless: objects of the open file (type, vertices, shells/open edges, selection, modifiers, transform)."""
import bpy, sys, os
sys.dont_write_bytecode = True
W = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "work")
sys.path.insert(0, W)
from bfa_rigging import proxy as P
print("FILE", os.path.basename(bpy.data.filepath))
for o in bpy.context.scene.objects:
    info = ""
    if o.type == 'MESH':
        h = P.mesh_health(o.data)
        info = "verts=%d open_edges=%d shells=%d" % (len(o.data.vertices), h[0], h[1])
    print("OBJ", repr(o.name), o.type, info, "sel=%s" % o.select_get(), "active=%s" % (bpy.context.view_layer.objects.active == o),
          "mods=%s" % [m.type for m in o.modifiers], "loc=" + str(tuple(round(x, 3) for x in o.location)),
          "rot=" + str(tuple(round(x, 3) for x in o.rotation_euler)), "scale=" + str(tuple(round(x, 3) for x in o.scale)),
          "dims=" + str(tuple(round(x, 3) for x in o.dimensions)), "hidden=%s" % o.hide_get(), "hide_select=%s" % o.hide_select)
