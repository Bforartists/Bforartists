# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Picture: camera planes seen from a second camera on the side
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from mathutils import Vector

reset()
s = make_scene()
bpy.ops.render.render()
bpy.ops.bfa_paint.paint_over_render()
flat = [i for i in bpy.data.images if stack_min.is_stack(i)][0]
h, w = 270, 480
def frame(color, fill):
    a = np.zeros((h, w, 4), np.float32)
    a[:, :] = np.array(fill, np.float32)
    a[:14, :] = a[-14:, :] = a[:, :14] = a[:, -14:] = color
    return a
tl.set_pixels(stack_min.layer(flat, 1)["image"], frame((1, 0.1, 0.1, 1), (0.25, 0, 0, 0.25)))
tl.add_layer(flat, "Green", frame((0.1, 1, 0.1, 1), (0, 0.25, 0, 0.25)))
tl.add_layer(flat, "Blue", frame((0.2, 0.4, 1, 1), (0, 0, 0.3, 0.3)))
bpy.ops.bfa_paint.layers_to_camera_planes(image_name=flat.name, near=1.5, far=5.5, bias=0.0)
# camera marker
bpy.ops.mesh.primitive_cone_add(radius1=0.5, depth=0.9, location=(0, -7.5, 0.5), rotation=(-math.pi / 2, 0, 0))
mk = bpy.context.object
mm = bpy.data.materials.new("mk"); mm.use_nodes = True
mm.node_tree.nodes.clear()
em = mm.node_tree.nodes.new('ShaderNodeEmission'); em.inputs[0].default_value = (1, 1, 1, 1)
o = mm.node_tree.nodes.new('ShaderNodeOutputMaterial'); mm.node_tree.links.new(em.outputs[0], o.inputs[0])
mk.data.materials.append(mm)
cd = bpy.data.cameras.new("Side")
side = bpy.data.objects.new("Side", cd)
s.collection.objects.link(side)
side.location = (8, -11, 5)
tc = side.constraints.new('TRACK_TO'); tc.track_axis = 'TRACK_NEGATIVE_Z'; tc.up_axis = 'UP_Y'
tgt = bpy.data.objects.new("T", None); s.collection.objects.link(tgt); tgt.location = (0, -3.0, 0.0); tc.target = tgt
cd.lens = 28
s.camera = side
s.world.color = (0.05, 0.05, 0.07)
s.render.filter_size = 1.5
s.render.image_settings.file_format = 'PNG'; s.render.image_settings.color_depth = '8'
s.render.filepath = os.path.join(HERE, "pictures", "camera_planes_side_view.png")
bpy.ops.render.render(write_still=True)
