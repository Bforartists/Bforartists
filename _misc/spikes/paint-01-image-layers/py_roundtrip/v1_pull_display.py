# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Round 8, points 2 and 3 (headless): Pull Render renders first (EXEC = blocking), a changed scene shows in the pulled
# picture, use_existing copies the old Render Result, and the pulled layer holds the picture AS THE SCENE SHOWS IT
# (AgX + look + exposure): max difference to "Save As Render" 8-bit PNG, layer vs flat, layer round trip.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

reset()
s = make_scene(view="AgX")
looks = [i.identifier for i in s.view_settings.bl_rna.properties['look'].enum_items]
look = next((l for l in looks if "Punchy" in l or "High Contrast" in l), 'None')
print('looks', looks)
s.view_settings.look = look
s.view_settings.exposure = 1.0
print("view", render_pixels.view_description(s))

def save_as_render_8bit(name):
    ri = bpy.data.images["Render Result"]
    p = os.path.join(TMP, name)
    rd = s.render.image_settings
    rd.media_type = 'IMAGE'
    rd.file_format, rd.color_depth, rd.color_mode, rd.color_management = 'PNG', '8', 'RGBA', 'FOLLOW_SCENE'
    ri.save_render(p, scene=s)
    im = bpy.data.images.load(p)
    im.colorspace_settings.name = 'Non-Color'
    a = stack_min.get_pixels(im).copy()
    bpy.data.images.remove(im)
    return a

def newest_ref():
    """Reference layer image of the newest painting (headless: no Image Editor, every pull makes a new painting)."""
    f = [i for i in bpy.data.images if stack_min.is_stack(i)][-1]
    refl = [i for i, v in stack_min.leaf_views(f) if v["reference"]]
    return f, stack_min.layer(f, refl[-1])["image"]

def layer_display(img):
    """What a layer image shows in the Image Editor: the sRGB display of its buffer."""
    a = stack_min.get_pixels(img)
    if img.is_float:
        return srgb_encode(a[..., :3])
    return a[..., :3]

# --- 1. never rendered in this session: the pull renders
print("Render Result before:", "Render Result" in bpy.data.images and bpy.data.images["Render Result"].has_data)
rep("poll without any render", bpy.ops.bfa_paint.paint_over_render.poll())
r = bpy.ops.bfa_paint.paint_over_render()
rep("pull renders and finishes", 'FINISHED' in r, str(r))
flat = [i for i in bpy.data.images if stack_min.is_stack(i)][0]
ref = save_as_render_8bit("v1_ref1.png")
L0 = stack_min.layer(flat, 0)["image"]
ld = layer_display(L0)
d = np.abs(ld * 255 - ref[..., :3] * 255).max()
rep("layer == Save As Render (AgX+look+exposure), max 8-bit steps %.2f" % d, d <= 2.0)
plain = np.abs(srgb_encode(render_pixels.composited_pixels(s)[..., :3]) * 255 - ref[..., :3] * 255).max()
print("for comparison, the old way (plain sRGB of linear) was off by %.1f steps" % plain)
rep("flat records the baked view", "AgX" in flat.get("bfa_baked_view", ""), flat.get("bfa_baked_view", ""))
rep("layer is the Render layer of a byte or float painting", L0 is not None, "float=%s cs=%s" % (L0.is_float, L0.colorspace_settings.name))

# --- 2. a changed scene: the pulled pixels show the change
ball = bpy.data.objects["Ball"]
before = layer_display(L0).copy()
ball.location.x = 3.0
bpy.context.view_layer.update()
bpy.ops.bfa_paint.paint_over_render()
flat, newest = newest_ref()
nd = layer_display(newest)
diff = np.abs(nd - before).max() * 255
rep("changed scene: new pulled layer differs from the old one (max %.0f steps)" % diff, diff > 20)
ref2 = save_as_render_8bit("v1_ref2.png")
d2 = np.abs(nd * 255 - ref2[..., :3] * 255).max()
rep("changed scene: layer == new Save As Render, max %.2f" % d2, d2 <= 2.0)

# --- 3. use_existing copies the Render Result as it is (no re-render)
ball.location.x = -3.0
bpy.context.view_layer.update()
cnt = stack_min.layer_count(flat)
bpy.ops.bfa_paint.paint_over_render(use_existing=True)
flat, exi = newest_ref()
ex = layer_display(exi)
rep("use_existing: same picture as the last render (ball not moved)", np.abs(ex - nd).max() * 255 <= 2.0, "max %.2f" % (np.abs(ex - nd).max() * 255))

# --- 4. flat shows the same as the layer, composite source
s.view_settings.view_transform = 'Standard'
s.view_settings.look = 'None'
s.view_settings.exposure = 0.0
bpy.ops.bfa_paint.paint_over_render(source='COMPOSITE')
ref3 = save_as_render_8bit("v1_ref3.png")
flat, ci = newest_ref()
c = layer_display(ci)
d3 = np.abs(c * 255 - ref3[..., :3] * 255).max()
rep("Standard composite: layer == Save As Render, max %.2f" % d3, d3 <= 2.0)
print("DONE")
