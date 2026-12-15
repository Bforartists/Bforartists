# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Items 1 and 2: render pixels, colour, Paint Over Render, Refresh Render Layer
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

reset()
s = make_scene(view="Standard")
bpy.ops.render.render()
ri = bpy.data.images["Render Result"]
print("Render Result .pixels len:", len(ri.pixels), "size:", tuple(ri.size), "has_data:", ri.has_data)

# way 1: save_render EXR
a = render_pixels.composited_pixels(s)          # route A: save_render, single layer EXR
ind = render_file_array(s, "t1_independent")   # route B: independent render + write_still EXR (re-renders)
bpy.ops.render.render()
a = render_pixels.composited_pixels(s)
rep("save_render EXR == independent write_still EXR", np.abs(a - ind).max() <= 1e-6, "max diff %.3g" % np.abs(a - ind).max())
cp = render_pixels.combined_pixels(s)
rep("multilayer Combined pass reader == composited (no compositing nodes)", cp is not None and np.abs(a - cp).max() <= 1e-6, "max diff %.3g" % (np.abs(a - cp).max() if cp is not None else -1))
print("EXR route shape", a.shape, "max rgb", a[..., :3].max(), "alpha min", a[..., 3].min())
rep("values above 1 survive EXR", a[..., :3].max() > 4.9, "max=%.3f" % a[..., :3].max())

# way 2: PNG 8 bit, Standard view transform
p = os.path.join(TMP, "r8.png")
rd = s.render.image_settings
rd.file_format, rd.color_depth, rd.color_mode = 'PNG', '8', 'RGBA'
ri.save_render(p, scene=s)
pi = bpy.data.images.load(p)
print("PNG loaded: float", pi.is_float, "colorspace", pi.colorspace_settings.name)
b = stack_min.get_pixels(pi).copy()
print("PNG pixels() max", b[..., :3].max())
# pixels() of an sRGB byte image gives display-referred (encoded) values or linear? compare to both
enc = srgb_encode(a[..., :3])
lin = np.clip(a[..., :3], 0, 1)
print("  PNG vs sRGB-encoded EXR: max abs diff %.4f mean %.5f" % (np.abs(b[..., :3] - enc).max(), np.abs(b[..., :3] - enc).mean()))
print("  PNG vs clipped linear EXR: max abs diff %.4f mean %.5f" % (np.abs(b[..., :3] - lin).max(), np.abs(b[..., :3] - lin).mean()))
bright = a[..., 0] > 1.0
print("  bright (>1.0) pixels:", int(bright.sum()), "EXR red there", a[..., 0][bright].mean(), "PNG red", b[..., 0][bright].mean())

# AgX view transform: PNG gets the view transform baked in
s.view_settings.view_transform = 'AgX'
p2 = os.path.join(TMP, "r8agx.png")
ri.save_render(p2, scene=s)
pa = bpy.data.images.load(p2)
c = stack_min.get_pixels(pa)
print("AgX PNG max", c[..., :3].max(), "centre bright px", c[135, 100], "EXR", a[135, 100])
s.view_settings.view_transform = 'Standard'

# Paint Over Render operator
bpy.ops.bfa_paint.paint_over_render()
flat = [i for i in bpy.data.images if stack_min.is_stack(i)][0]
print("flat", flat.name, "props", dict(flat["bfa_scene"] and {k: flat[k] for k in ("bfa_scene", "bfa_camera", "bfa_frame")}))
st = flat["bfa_paint"]
print("count", st["count"], "active", st["active"], [(k, v["name"], v["locked"], v["reference"], v["image"].name) for k, v in st["layers"].items()])
L0, L1 = stack_min.layer(flat, 0), stack_min.layer(flat, 1)
l0 = stack_min.get_pixels(L0["image"])
d = np.abs(l0 - a).max()
# round 8: the layer holds the picture as the scene shows it (display-referred), not the raw scene-linear values
ab = render_pixels.bake_display(s, a)
d = np.abs(l0 - ab).max()
rep("layer 0 equals the independent render EXR baked through the scene's view", np.abs(render_pixels.bake_display(s, ind) - ab).max() <= 1e-6 and d <= 1e-6, "max diff %.3g" % d)
rep("paint layer transparent", stack_min.get_pixels(L1["image"]).max() == 0.0)
rep("flat transparent (reference left out)", stack_min.get_pixels(flat).max() == 0.0)
print("layer float:", L0["image"].is_float, "cs", L0["image"].colorspace_settings.name, "alpha_mode", L0["image"].alpha_mode)

# "shown through the same view transform": save both through the scene's AgX, compare
# round 8: the layer was pulled under the Standard view, so it equals the render saved through Standard (the AgX case is v1_pull_display.py)
s.view_settings.view_transform = 'Standard'
q1 = os.path.join(TMP, "v_render.png"); q2 = os.path.join(TMP, "v_layer.png")
ri.save_render(q1, scene=s); L0["image"].save_render(q2, scene=s)
i1, i2 = bpy.data.images.load(q1), bpy.data.images.load(q2)
# round 8: the layer is display-referred, so it is shown WITHOUT the view transform (the Image Editor does that for a
# float layer): its sRGB encoding must equal the render saved through AgX (what the 3D View / Render Result showed).
i1.colorspace_settings.name = 'Non-Color'
dd = np.abs(stack_min.get_pixels(i1)[..., :3] - srgb_encode(stack_min.get_pixels(L0["image"])[..., :3])).max()
rep("layer shown with the display transform only == render saved through the scene view (8 bit)", dd <= 2 / 255 + 1e-6, "max diff %.5f" % dd)
s.view_settings.view_transform = 'Standard'

# Item 2: refresh. paint something, change scene, re-render, refresh
arr = np.zeros((270, 480, 4), np.float32); arr[50:100, 50:150] = (1, 0, 0, 1)
tl.set_pixels(L1["image"], arr)
paint_before = stack_min.get_pixels(L1["image"]).copy()
tl.flatten(flat)
flat_before = stack_min.get_pixels(flat).copy()
bpy.data.objects["Sun"].data.energy = 0.5
bpy.data.materials["Bright"].node_tree.nodes["Emission"].inputs[0].default_value = (0.1, 1.0, 0.1, 1.0)
bpy.ops.render.render()
new = render_pixels.composited_pixels(s)
rep("scene change changed the render", np.abs(new - a).max() > 0.1, "max diff %.3f" % np.abs(new - a).max())
r = bpy.ops.bfa_paint.refresh_render_layer(image_name=flat.name)
print("refresh ->", r)
L0, L1 = stack_min.layer(flat, 0), stack_min.layer(flat, 1)      # native operators replaced the layer: old views are stale
l0n = stack_min.get_pixels(L0["image"])
rep("reference layer now equals new render (baked)", np.abs(l0n - render_pixels.bake_display(s, new)).max() <= 1e-6, "max diff %.3g" % np.abs(l0n - render_pixels.bake_display(s, new)).max())
rep("paint layer untouched", np.array_equal(stack_min.get_pixels(L1["image"]), paint_before))
rep("flat unchanged by refresh (compared with flat captured BEFORE)", np.array_equal(stack_min.get_pixels(flat), flat_before))
print("refresh scene prop", flat["bfa_scene"])
# refresh must use the stored scene, or refuse
s2 = bpy.data.scenes.new("Other"); s2.camera = s.camera
bpy.context.window.scene = s2 if bpy.context.window else s2
try:
    bpy.ops.render.render(scene="Other")
except Exception as e:
    print("render of Other failed", e)
print("last rendered scene:", render_pixels.last_rendered_scene)
try:
    r = bpy.ops.bfa_paint.refresh_render_layer(image_name=flat.name)
    rep("refresh refuses when another scene rendered last", False, str(r))
except RuntimeError as e:
    rep("refresh refuses when another scene rendered last (the button is disabled by its poll now)", "last render was of scene" in str(e) or "Render scene" in str(e), str(e).strip()[:90])

