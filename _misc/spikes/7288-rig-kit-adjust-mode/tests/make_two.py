# SPDX-License-Identifier: GPL-2.0-or-later
"""Makes blend/two_meshes.blend: the light biped and the A-posed female body side by side (two meshes, no rigs), for the target tests of round 4 (N1, N2).
Run headless: bforartists -b --factory-startup --python make_two.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "mesh__biped_light.blend"))
light = bpy.data.objects["BIPED Light"]
others = [o for o in bpy.data.objects if o != light]
for o in others:
    bpy.data.objects.remove(o)
with bpy.data.libraries.load(os.path.join(W, "blend", "mesh__body_female_stylized.blend"), link=False) as (src, dst):
    dst.objects = ["GEO-body_female_stylized"]
fem = dst.objects[0]
bpy.context.scene.collection.objects.link(fem)
fem.parent = None
light.location = (-1.0, 0.0, 0.0)
fem.location = (0.7, 0.0, 0.0)
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(W, "blend", "two_meshes.blend"), compress=True)
print("TWO", [(o.name, [round(v, 2) for v in o.matrix_world.translation], len(o.data.vertices), [round(v, 2) for v in o.dimensions]) for o in bpy.data.objects if o.type == 'MESH'])
