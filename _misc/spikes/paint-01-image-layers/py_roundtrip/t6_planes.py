# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Item 6: Layers to Camera Planes (reference left out, scaled camera, exponential bias, render checks)
# Geometry Nodes is the default method; the per-plane object checks below need one object per layer, so they run
# with method='DRIVERS' (the option in Adjust Last Operation). The GN planes are measured in r1 (corners, depths,
# renders, camera switch), the default itself is asserted right here.
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

def make_stack(s, npaint=3, border=False):
    """Render layer (reference) + npaint paint layers. border: each layer gets a thin colour border."""
    bpy.ops.render.render()
    bpy.ops.bfa_paint.paint_over_render()
    flat = [i for i in bpy.data.images if stack_min.is_stack(i)][0]
    w, h = flat.size
    cols = [(1, 0, 0, 1), (0, 0.8, 0, 1), (0, 0.2, 1, 1), (1, 1, 0, 1), (1, 0, 1, 1), (0, 1, 1, 1), (1, .5, 0, 1), (.5, 0, 1, 1)]
    for k in range(npaint):
        a = np.zeros((h, w, 4), np.float32)
        if border:
            m = 4 + 10 * k
            a[m:m + 4, m:w - m] = cols[k]; a[h - m - 4:h - m, m:w - m] = cols[k]
            a[m:h - m, m:m + 4] = cols[k]; a[m:h - m, w - m - 4:w - m] = cols[k]
            if k == 1:
                a[h // 2 - 20:h // 2 + 20, w // 2 - 30:w // 2 + 30] = (0, 0.4, 0, 0.5)   # half transparent patch
        else:
            a[h // 5:h // 2, w // 10:w // 3] = cols[k]
        if k == 0:
            tl.set_pixels(stack_min.layer(flat, 1)["image"], a)
        else:
            tl.add_layer(flat, "P%d" % k, a)
    tl.flatten(flat)
    return flat

def corner_check(label, s, flat):
    bpy.context.view_layer.update()
    worst = 0.0
    planes = spike.find_planes(flat.name)
    for ob in planes:
        for c, e in zip([ob.matrix_world @ Vector(v) for v in ((-.5, -.5, 0), (.5, -.5, 0), (.5, .5, 0), (-.5, .5, 0))], [(0, 0), (1, 0), (1, 1), (0, 1)]):
            p = world_to_camera_view(s, s.camera, c)
            worst = max(worst, abs(p.x - e[0]), abs(p.y - e[1]))
    rep("%s: %d planes, corners on frame corners (view_frame based)" % (label, len(planes)), worst < 1e-4 and len(planes) > 0, "worst dev %.2e" % worst)

def render_check(label, s, flat, near=1.5, far=5.5, bias=0.0):
    """Render-based check independent of view_frame: planes over the scene vs flat over scene."""
    s.render.filter_size = 0.01
    bpy.data.objects["Plane"].location.z = -40     # wide planes would otherwise cut through the floor
    bpy.ops.bfa_paint.layers_to_camera_planes(image_name=flat.name, near=near, far=far, bias=bias, method='DRIVERS')
    pl = spike.find_planes(flat.name)
    for o in pl: o.hide_render = True
    bg = render_file_array(s, "bg")
    for o in pl: o.hide_render = False
    out = render_file_array(s, "pl")
    fl = stack_min.get_pixels(flat)                       # paint only (premultiplied)
    exp = fl[..., :3] + bg[..., :3] * (1 - fl[..., 3:4])
    d = np.abs(out[..., :3] - exp)
    h, w = d.shape[:2]
    edge = np.zeros((h, w), bool); edge[:3] = edge[-3:] = True; edge[:, :3] = edge[:, -3:] = True
    rep("%s: planes render == flat over scene" % label, d.max() < 2e-3, "max %.4f, border strip max %.4f, mean %.2e" % (d.max(), d[edge].max(), d.mean()))
    return out

# the default method is Geometry Nodes: one object, one quad per paint layer
reset(); s = make_scene(); flat = make_stack(s, 3)
bpy.ops.bfa_paint.layers_to_camera_planes(image_name=flat.name, near=1.5, far=5.5, bias=0.0)
pl = spike.find_planes(flat.name)
rep("default method is Geometry Nodes: one object", spike.DEFAULT_METHOD == 'NODES' and len(pl) == 1 and pl[0].get(spike.planes_drivers.PLANE_METHOD) == 'NODES' and any(m.type == 'NODES' for m in pl[0].modifiers))
from rcommon import plane_quads
rep("default method: 3 paint quads, reference left out", len(plane_quads(flat, s)) == 3, str(len(plane_quads(flat, s))))
bpy.ops.bfa_paint.camera_planes_remove(image_name=flat.name)

cases = [("35mm 16:9", dict(w=480, h=270, lens=35), {}),
         ("85mm 16:9", dict(w=480, h=270, lens=85), {}),
         ("50mm 4:3", dict(w=400, h=300, lens=50), {}),
         ("portrait 270x480 AUTO fit", dict(w=270, h=480, lens=50), {}),
         ("ortho 16:9", dict(w=480, h=270, ortho=True), {}),
         ("ortho portrait", dict(w=270, h=480, ortho=True), {}),
         ("shift .2/-.1 vertical fit", dict(w=480, h=270, lens=50), dict(shift_x=0.2, shift_y=-0.1, sensor_fit='VERTICAL')),
         ("persp camera scale 2", dict(w=480, h=270, lens=50), dict(scale=2)),
         ("ortho camera scale 2", dict(w=480, h=270, ortho=True), dict(scale=2)),
         ("persp portrait + shift + scale 2", dict(w=270, h=480, lens=35), dict(scale=2, shift_x=-0.15, shift_y=0.1))]
for label, kw, mods in cases:
    reset()
    s = make_scene(**kw)
    cd = s.camera.data
    for k, v in mods.items():
        if k == 'scale': s.camera.scale = (v, v, v)
        else: setattr(cd, k, v)
    flat = make_stack(s, 3, border=True)
    bpy.ops.bfa_paint.layers_to_camera_planes(image_name=flat.name, near=1.5, far=5.5, bias=0.0, method='DRIVERS')
    pl = spike.find_planes(flat.name)
    rep("%s: reference layer has no plane (3 paint planes)" % label, len(pl) == 3 and not any("Render" in o.name for o in pl))
    corner_check(label, s, flat)
    bpy.context.view_layer.update()
    ds = sorted(world_to_camera_view(s, s.camera, o.matrix_world.translation).z for o in pl)
    if mods.get('scale'):
        # distance in world units along the camera axis
        inv = s.camera.matrix_world.normalized().inverted()
        zs = sorted(-(inv @ o.matrix_world.translation).z for o in pl)
        rep("%s: distances along the camera axis equal Near/Far spread (1.5, 3.5, 5.5), not scaled" % label, np.allclose(zs, [1.5, 3.5, 5.5], atol=1e-3), str(np.round(zs, 3).tolist()))
    render_check(label, s, flat)

# include_reference option
reset(); s = make_scene(); flat = make_stack(s, 2)
bpy.ops.bfa_paint.layers_to_camera_planes(image_name=flat.name, near=1, far=5, bias=0, include_reference=True, method='DRIVERS')
rep("include_reference=True adds the reference plane", len(spike.find_planes(flat.name)) == 3)
bpy.ops.bfa_paint.layers_to_camera_planes(image_name=flat.name, near=1, far=5, bias=0, include_reference=False, method='DRIVERS')
rep("re-run without it removes it again", len(spike.find_planes(flat.name)) == 2)

# bias spacing, 4 and 8 layers
def dist(s, flat):
    bpy.context.view_layer.update()
    pl = spike.find_planes(flat.name)
    return sorted(world_to_camera_view(s, s.camera, ob.matrix_world.translation).z for ob in pl), pl
for n in (4, 8):
    reset(); s = make_scene(); flat = make_stack(s, n)
    near, far = 1.0, 9.0
    res = {}
    for bias in (-1.0, 0.0, 1.0, -0.5, 0.5):
        bpy.ops.bfa_paint.layers_to_camera_planes(image_name=flat.name, near=near, far=far, bias=bias, method='DRIVERS')
        got, pl = dist(s, flat)
        res[bias] = got
        gaps = np.diff(got)
        print("  n=%d bias %+.1f distances %s" % (n, bias, np.round(got, 3).tolist()))
        print("          gaps %s  ratios %s" % (np.round(gaps, 3).tolist(), np.round(gaps[1:] / gaps[:-1], 4).tolist()))
        rep("n=%d bias %+.1f: %d planes, nearest %.3f farthest %.3f" % (n, bias, len(pl), got[0], got[-1]), len(pl) == n and abs(got[0] - near) < 1e-4 and abs(got[-1] - far) < 1e-4)
    geo = [near * (far / near) ** (k / (n - 1)) for k in range(n)]
    rep("n=%d bias -1 is geometric near*(far/near)^u" % n, np.allclose(res[-1.0], geo, atol=1e-4))
    g = np.diff(res[-1.0]); rep("n=%d bias -1 gap ratios constant and >1 (bunched at camera)" % n, np.allclose(g[1:] / g[:-1], (far / near) ** (1 / (n - 1)), atol=1e-3))
    g = np.diff(res[1.0]); rep("n=%d bias +1 gap ratios constant and <1 (bunched at Far)" % n, np.allclose(g[1:] / g[:-1], (near / far) ** (1 / (n - 1)), atol=1e-3))
    mir = [near + far - d for d in res[-1.0][::-1]]
    rep("n=%d bias +1 is the mirror image of -1" % n, np.allclose(res[1.0], mir, atol=1e-4))
    rep("n=%d bias 0 even" % n, np.allclose(np.diff(res[0.0]), (far - near) / (n - 1), atol=1e-4))
    rep("n=%d bias -0.5 lies between even and geometric" % n, all(res[0.0][k] >= res[-0.5][k] - 1e-6 >= res[-1.0][k] - 2e-6 for k in range(n)))
    names = [ob.name for ob in sorted(spike.find_planes(flat.name), key=lambda o: world_to_camera_view(s, s.camera, o.matrix_world.translation).z)]
    rep("n=%d top layer nearest" % n, names[0].endswith("P%d Plane" % (n - 1)) or n == 1, names[0])
    # a=0 edge: near == far
    bpy.ops.bfa_paint.layers_to_camera_planes(image_name=flat.name, near=3.0, far=3.0, bias=0.7, method='DRIVERS')
    got, _ = dist(s, flat); rep("n=%d near==far works (a=0)" % n, np.allclose(got, 3.0, atol=1e-4))

# re-run, hide, remove
rep("no duplicates after many calls", len([o for o in bpy.data.objects if o.get(spike.PLANE_PROP)]) == 8)
bpy.ops.image.bfa_layer_set(image=flat.name, index=3, visible=False)
bpy.ops.bfa_paint.layers_to_camera_planes(image_name=flat.name, near=1.0, far=9.0, bias=0.0, method='DRIVERS')
rep("hidden layer has no plane", len(spike.find_planes(flat.name)) == 7)
bpy.ops.bfa_paint.camera_planes_remove(image_name=flat.name)
rep("remove deletes planes", len(spike.find_planes(flat.name)) == 0)

# painting later updates the plane without re-running
reset(); s = make_scene(); flat = make_stack(s, 2, border=True)
s.render.filter_size = 0.01
bpy.ops.bfa_paint.layers_to_camera_planes(image_name=flat.name, near=2, far=6, bias=0, method='DRIVERS')
P = stack_min.layer(flat, 1)["image"]
art = stack_min.get_pixels(P).copy(); art[30:70, 60:100] = (1, 1, 0, 1)
tl.paint_layer(flat, 1, art)
out2 = render_file_array(s, "planes2")
rep("painting the layer later updates the plane", np.abs(out2[35:65, 65:95, :3] - (1, 1, 0)).max() < 0.01)
