# Does the stroke show in the editor WHILE painting (button still down), composited under the
# layers above the painted one? And is the flat image untouched until release, correct after?
import sys; sys.path.insert(0, r"D:\bfa_wt\paint-spike\src\_misc\spikes\paint-01-image-layers\gpu")
from harness import *
OUT = os.path.join(TMP, "t12_out.txt"); S["out"] = OUT
W, H = 512, 384
def s_setup():
    setup_editor('PAINT'); calibrate_start()
    ts = bpy.context.scene.tool_settings
    ts.image_paint.mode = 'IMAGE'
def s_tool():
    with ctx():
        bpy.ops.wm.tool_set_by_id(name="builtin.brush")
        bpy.ops.brush.asset_activate(asset_library_type='ESSENTIALS', asset_library_identifier="",
                                     relative_asset_identifier="brushes/essentials_brushes-mesh_texture.blend/Brush/Paint Hard")
    ts = bpy.context.scene.tool_settings
    br = ts.image_paint.brush
    br.color = (1.0, 0.0, 0.0); br.size = 30; br.strength = 1.0
    ts.image_paint.unified_paint_settings.size = 30
    S["calib"] = calibrate_finish(); log(OUT, "calibration", S["calib"], "brush", br.name)
def s_build():
    flt = S.get("flt", False)
    flat = make_img("ms", W, H, flt); set_color(flat, [0, 0, 0, 0])
    build_stack(flat, [dict(name="paper", color=[0.9, 0.9, 0.9, 1.0]),
                       dict(name="paint", color=[0, 0, 0, 0]),
                       dict(name="refabove", color=[0.1, 0.3, 0.9, 0.5] if not flt else [0.05, 0.15, 0.45, 0.5], opacity=1.0, reference=1)])
    flat["bfa_paint"]["active"] = 1
    bpy.ops.image.bfa_layers_flatten(image="ms")   # a real stack starts with a valid flat
    S["flat"] = flat; show(flat)
    with ctx(): bpy.ops.image.view_zoom_ratio(ratio=1.0)
def pos(ix, iy):
    r = S["region"]; ox, oy = image_origin(W, H); dx, dy = S["calib"][1], S["calib"][2]
    return r.x + ox + dx + ix, r.y + oy + dy + iy
def s_press():
    w = S["win"]; x, y = pos(100, 150)
    w.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y)
    w.event_simulate(type='LEFTMOUSE', value='PRESS', x=x, y=y)
    for k in range(1, 40):
        x, y = pos(100 + k * 8, 150 + int(60 * np.sin(k / 6.0)))
        w.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y)
def s_mid_check():
    layer = bpy.data.images["ms.paint"]
    lp = pix(layer)
    painted = int((lp[..., 3] > 0.5).sum())
    flatp = pix(S["flat"])
    log(OUT, "mid-stroke: painted pixels in layer image", painted, "| flat alpha sum (0 = flat not re-blended per dab):", float(flatp[..., 3].sum()))
    full = shot("ms_mid"); ox, oy = image_origin(W, H)
    p = full[oy + 1: oy + 1 + H, ox + 1: ox + 1 + W]
    layers = [dict(px=pix(bpy.data.images["ms.paper"]), blend=0, opacity=1.0), dict(px=lp, blend=0, opacity=1.0),
              dict(px=pix(bpy.data.images["ms.refabove"]), blend=0, opacity=1.0)]
    exp = expected_display(composite(layers, False), False)
    d = np.abs(p - exp)[2:-2, 2:-2] * 255
    # where the stroke is, the picture must be red-ish under the 50% blue reference layer
    m = lp[..., 3] > 0.99
    log(OUT, "mid-stroke pixels with diff > 3/255:", int((d.max(axis=2) > 3).sum()), "of", d.shape[0] * d.shape[1])
    log(OUT, "mid-stroke editor vs composite(paper,paint incl. stroke,reference): max %.2f mean %.4f; stroke pixel colour in editor %s (expected %s)" % (
        d.max(), d.mean(), p[m][:1].tolist(), exp[m][:1].tolist()))
    save_png(np.concatenate([p, np.ones((H, W, 1))], -1), TMP + "\\ms_mid_crop.png")
def s_release():
    w = S["win"]; x, y = pos(100 + 39 * 8, 150 + int(60 * np.sin(39 / 6.0)))
    w.event_simulate(type='LEFTMOUSE', value='RELEASE', x=x, y=y)
def s_after():
    flatp = pix(S["flat"])
    layers = [dict(px=pix(bpy.data.images["ms.paper"]), blend=0, opacity=1.0), dict(px=pix(bpy.data.images["ms.paint"]), blend=0, opacity=1.0)]
    exp = composite(layers, False)
    # CPU flat is straight alpha bytes: composite() gives premult; compare premultiplied
    got = flatp.copy(); got[..., :3] *= got[..., 3:4]
    d = np.abs(got - exp) * 255
    log(OUT, "after release: painted px", int((pix(bpy.data.images["ms.paint"])[..., 3] > 0.5).sum()))
    log(OUT, "after release: flat vs composite(non-reference layers) max %.2f mean %.5f; flat alpha mean %.3f" % (d.max(), d.mean(), flatp[..., 3].mean()))
run_steps([s_setup, lambda: zoom_one(), lambda: zoom_one(), s_tool, s_build, lambda: zoom_one(), lambda: zoom_one(), s_press, lambda: None, lambda: None, s_mid_check, s_release, lambda: None, lambda: None, s_after], interval=1.0)
