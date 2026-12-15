# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Item 5: Show in Camera
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

reset()
s = make_scene()
bpy.ops.render.render()
bpy.ops.bfa_paint.paint_over_render()
flat = [i for i in bpy.data.images if stack_min.is_stack(i)][0]
P = stack_min.layer(flat, 1)["image"]
art = np.zeros((270, 480, 4), np.float32); art[50:100, 50:150] = (1, 0, 0, 1)
tl.paint_layer(flat, 1, art)           # like a stroke: the flat is refreshed by the add-on, not by the test
cd = s.camera.data
print("before: show_background_images", cd.show_background_images, "n", len(cd.background_images))
for _ in range(2):
    r = bpy.ops.bfa_paint.show_in_camera(image_name=flat.name, opacity=0.6)
cd = s.camera.data
bgs = list(cd.background_images)
rep("one background image after two calls", len(bgs) == 1)
b = bgs[0]
rep("settings read back", b.image == flat and b.display_depth == 'FRONT' and abs(b.alpha - 0.6) < 1e-6 and cd.show_background_images and b.show_background_image,
    "image=%s depth=%s alpha=%.2f frame_method=%s" % (b.image.name, b.display_depth, b.alpha, b.frame_method))
rep("flat holds the paint alone", np.array_equal(stack_min.get_pixels(flat), art))
# change paint and call again: opacity update + image refreshed
bpy.ops.bfa_paint.show_in_camera(image_name=flat.name, opacity=0.3)
rep("second call updates opacity, still one entry", len(cd.background_images) == 1 and abs(cd.background_images[0].alpha - 0.3) < 1e-6)
print("GPU texture state: Image.has_data", flat.has_data, "bindcode", flat.bindcode if hasattr(flat, "bindcode") else "n/a", "is_dirty", flat.is_dirty)
# a second, unrelated background image and a second painting must survive the remove
other = bpy.data.images.new("other_bg", 8, 8)
ob = cd.background_images.new(); ob.source = 'IMAGE'; ob.image = other
bpy.ops.render.render(); bpy.ops.bfa_paint.paint_over_render()
flat2 = [i for i in bpy.data.images if stack_min.is_stack(i) and i != flat][0]
bpy.ops.bfa_paint.show_in_camera(image_name=flat2.name, opacity=0.5)
print("entries before remove:", [b.image.name for b in cd.background_images])
bpy.ops.bfa_paint.show_in_camera_remove(image_name=flat.name)
left = [b.image.name for b in cd.background_images]
rep("remove takes only this painting's entry", sorted(left) == sorted(["other_bg", flat2.name]), str(left))
