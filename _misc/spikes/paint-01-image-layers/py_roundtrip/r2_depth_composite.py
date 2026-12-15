# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Depth composite (Z Combine chain in the compositor) vs camera planes of the same painting.
# Run: bforartists -b --factory-startup --python r2_depth_composite.py   (R2_ENGINE=CYCLES in a Blender with Cycles)
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rcommon                                     # noqa: E402
from rcommon import *                              # noqa: E402,F401,F403

ENGINE = os.environ.get("R2_ENGINE", "BLENDER_EEVEE")
rcommon.ROBUST = ENGINE == 'CYCLES'


def scene_with_paint(depths=(9.0, 5.0)):
    reset()
    s = make_scene()
    s.render.engine = ENGINE
    s.render.filter_size = 0.01
    if ENGINE == 'CYCLES':
        s.cycles.samples = 64
        s.cycles.use_denoising = False
    bpy.data.objects["Plane"].location.z = -2.0
    bpy.ops.render.render()
    bpy.ops.bfa_paint.paint_over_render()
    flat = [i for i in bpy.data.images if stack_min.is_stack(i)][0]
    w, h = flat.size
    back = np.zeros((h, w, 4), np.float32)
    back[60:200, 80:400] = (0.0, 0.5, 0.5, 0.5)            # translucent cyan across cube and sphere, premultiplied
    front = np.zeros((h, w, 4), np.float32)
    front[100:230, 300:380] = (1.0, 0.0, 0.0, 1.0)         # opaque red over the sphere
    tl.set_pixels(stack_min.layer(flat, 1)["image"], back)
    tl.add_layer(flat, "Front", front)
    tl.flatten(flat)
    spike.sync.set_layer_depth(flat, 1, depths[0])
    spike.sync.set_layer_depth(flat, 2, depths[1])
    return s, flat


def planes_reference(s, flat):
    bpy.ops.bfa_paint.layers_to_camera_planes(image_name=flat.name, near=1, far=10, bias=0, method='NODES')
    ref = render_file_array(s, "r2_planes")
    bpy.ops.bfa_paint.camera_planes_remove(image_name=flat.name)
    return ref


def zcomp(s, flat, name, aa=True):
    bpy.ops.bfa_paint.composite_over_render(image_name=flat.name, by_depth=True)
    for n in s.compositing_node_group.nodes:
        if n.bl_idname == 'CompositorNodeZcombine':
            n.inputs["Anti-Alias"].default_value = aa
    return render_file_array(s, name)


def info(label, ok, extra=""):
    """Reported, never fails the run: a measurement, not a requirement."""
    print("INFO %s %s %s" % ("(within bounds)" if ok else "(outside bounds)", label, extra), flush=True)


# Cycles output is noisy at 64 samples: the pixel statistics are informative there, not a pass criterion.
hard = check if ENGINE != 'CYCLES' else info


def stats(a, b):
    d = np.abs(a[..., :3] - b[..., :3]).max(-1)
    return d, dict(max=float(d.max()), mean=float(d.mean()), n05=int((d > 0.05).sum()), n20=int((d > 0.2).sum()),
                   frac05=float((d > 0.05).mean()))


def save_png(arr, name):
    im = bpy.data.images.new(name, arr.shape[1], arr.shape[0])
    rgb = np.clip(srgb_encode(arr[..., :3]), 0, 1)
    im.pixels.foreach_set(np.concatenate([rgb, np.ones(arr.shape[:2] + (1,), np.float32)], -1).reshape(-1))
    im.filepath_raw = os.path.join(HERE, "pictures", name + ".png")
    im.file_format = 'PNG'
    im.save()


if __name__ == "__main__":
    s, flat = scene_with_paint()
    plain = render_file_array(s, "r2_plain")             # scene without any paint
    ref = planes_reference(s, flat)
    # depths 9 (behind the objects at ~7) and 5 (in front)
    out = {}
    for aa in (False, True):
        if bpy.ops.bfa_paint.composite_remove.poll():
            bpy.ops.bfa_paint.composite_remove()
        out[aa] = zcomp(s, flat, "r2_z_%s" % aa, aa)
        d, st = stats(out[aa], ref)
        # edge pixels = where the scene Depth changes sharply: compare against the plain render's gradient
        gy, gx = np.gradient(plain[..., :3].mean(-1))
        edge = (np.abs(gx) + np.abs(gy)) > 0.15
        edge = edge | np.roll(edge, 1, 0) | np.roll(edge, -1, 0) | np.roll(edge, 1, 1) | np.roll(edge, -1, 1)
        (hard if not aa else info)("%s depth composite (Z Combine, anti-alias %s) vs planes render" % (ENGINE[:5], "on" if aa else "off"),
              st["mean"] < 2e-3 and st["frac05"] < 0.01,
              "max %.3f, mean %.2e, pixels >0.05: %d (%.3f%%), >0.2: %d; of those on scene edges: %d" %
              (st["max"], st["mean"], st["n05"], 100 * st["frac05"], st["n20"], int(((d > 0.05) & edge).sum())))
    # Normal film filter (1.5 px): colour edges are anti-aliased, the Depth pass is not.
    for filt in (1.5,):
        s.render.filter_size = filt
        if bpy.ops.bfa_paint.composite_remove.poll():
            bpy.ops.bfa_paint.composite_remove()
        bpy.ops.bfa_paint.layers_to_camera_planes(image_name=flat.name, near=1, far=10, bias=0, method='NODES')
        ref2 = render_file_array(s, "r2_planes_f")
        bpy.ops.bfa_paint.camera_planes_remove(image_name=flat.name)
        for aa in (False, True):
            if bpy.ops.bfa_paint.composite_remove.poll():
                bpy.ops.bfa_paint.composite_remove()
            o_f = zcomp(s, flat, "r2_zf_%s" % aa, aa)
            d, st = stats(o_f, ref2)
            (hard if not aa else info)("%s filter %.1f px, anti-alias %s: edge quality vs planes (<2%% pixels off)" % (ENGINE[:5], filt, "on" if aa else "off"),
                  st["frac05"] < 0.02, "max %.3f, mean %.2e, pixels >0.05: %d (%.3f%%), >0.2: %d" % (st["max"], st["mean"], st["n05"], 100 * st["frac05"], st["n20"]))
            save_png(np.repeat(np.clip(d * 4, 0, 1)[..., None], 3, -1), "%s_depth_composite_filter15_aa%s_error_x4" % (ENGINE[:5].lower(), aa))
        s.render.filter_size = 0.01
        if bpy.ops.bfa_paint.composite_remove.poll():
            bpy.ops.bfa_paint.composite_remove()
        out[True] = zcomp(s, flat, "r2_z_again", False)
    # behind-objects semantics: where the depth-9 layer is over the cube (nearer than the cube? no: behind it)
    cube = (slice(40, 100), slice(50, 180))           # screen area of the bright cube
    o = out[True]
    check("%s layer at depth 9 hides behind the cube, depth 5 shows over the sphere" % ENGINE[:5],
          np.allclose(o[cube + (slice(0, 3),)].mean((0, 1)), plain[cube + (slice(0, 3),)].mean((0, 1)), atol=0.05)
          and o[150, 340, 0] > 0.9 and o[150, 340, 1] < 0.1,
          "cube region mean %s vs plain %s, sphere pixel %s" % (o[cube + (slice(0, 3),)].mean((0, 1)).round(2),
                                                           plain[cube + (slice(0, 3),)].mean((0, 1)).round(2), o[150, 340, :3].round(2)))
    # same depth source: change a layer depth and both ways follow
    spike.sync.set_layer_depth(flat, 2, 8.5)      # red now behind the sphere (sphere at ~7)
    flat.update_tag()
    bpy.context.view_layer.update()
    o2 = render_file_array(s, "r2_z_moved")
    check("%s one source: changing the layer's depth moves it behind the sphere in the depth composite" % ENGINE[:5],
          o2[150, 340, 0] < 0.9 or abs(o2[150, 340, :3] - plain[150, 340, :3]).max() < 0.3, "pixel %s" % o2[150, 340, :3].round(2))
    # remove restores the plain render
    bpy.ops.bfa_paint.composite_remove()
    back = render_file_array(s, "r2_removed")
    check("%s Remove from Compositor restores the plain render" % ENGINE[:5], np.abs(back - plain).max() < 1e-4, "max %.2e" % np.abs(back - plain).max())
    for nm, a in (("depth_planes_reference", ref), ("depth_composite_aa", out[True]), ("depth_composite_noaa", out[False])):
        save_png(a, "%s_%s" % (ENGINE[:5].lower(), nm))
    d, st = stats(out[True], ref)
    save_png(np.repeat(np.clip(d * 4, 0, 1)[..., None], 3, -1), "%s_depth_composite_error_x4" % ENGINE[:5].lower())
    finish("r2")
