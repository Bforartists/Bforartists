# Reviewer regression test (adapted: expectations after the second round of fixes)
# Review windowed test (quits itself). env REVIEW_OUT=<file>
import bpy, numpy as np, sys, os, time, statistics
sys.path.insert(0, r"D:\bfa_wt\paint-spike\src\_misc\spikes\paint-01-image-layers\cpp")
from common import make_img, set_color, build_stack

OUT = os.environ.get("REVIEW_OUT", r"D:\bfa_wt\paint-spike\tmp\after\rev_fill_out.txt")
def log(*a):
    s = "RESULT " + " ".join(str(x) for x in a)
    print(s, flush=True)
    with open(OUT, "a") as f:
        f.write(s + "\n")

def pix(img):
    p = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
    img.pixels.foreach_get(p)
    return p.reshape(img.size[1], img.size[0], 4)

def changed(a, b):
    return int((np.abs(a - b).max(axis=2) > 1e-4).sum())

S = {"step": 0}
def ctx():
    return bpy.context.temp_override(window=S["win"], area=S["area"], region=S["region"])

def pts_zigzag(n, u0=0.2, u1=0.8, vc=0.5, amp=0.25):
    v2d = S["region"].view2d
    out = []
    for i in range(n):
        t = i / max(n - 1, 1)
        out.append(v2d.view_to_region(u0 + (u1 - u0) * t, vc + amp * np.sin(t * 20.0), clip=False))
    return out

def pts_uv(uvs):
    v2d = S["region"].view2d
    return [v2d.view_to_region(u, v, clip=False) for u, v in uvs]

def stroke(pts):
    elems = [{"name": "", "is_start": i == 0, "location": (0, 0, 0), "mouse": p, "mouse_event": p,
              "pressure": 1.0, "size": 20.0, "time": i * 0.01, "x_tilt": 0.0, "y_tilt": 0.0}
             for i, p in enumerate(pts)]
    with ctx():
        t = time.perf_counter()
        r = bpy.ops.paint.image_paint(stroke=elems)
        return r, (time.perf_counter() - t) * 1000

def show(img):
    S["space"].image = img

def fit():
    with ctx():
        bpy.ops.image.view_all(fit_view=True)

def reflatten_copy(flat):
    """Full re-flatten result without disturbing the current flat: copy pixels, flatten, read, restore."""
    cur = pix(flat).copy()
    bpy.ops.image.bfa_layers_flatten(image=flat.name)
    full = pix(flat).copy()
    flat.pixels.foreach_set(cur.ravel()); flat.update()
    return full

def L(flat, i):
    return bpy.data.images[flat["bfa_paint"]["layers"]["L%03d" % i]["image"].name]


steps = []
def step(f):
    steps.append(f); return f


@step
def s_setup():

    ts = bpy.context.scene.tool_settings
    ts.image_paint.mode = 'IMAGE'
    win = bpy.context.window_manager.windows[0]
    area = next(a for a in win.screen.areas if a.type == 'VIEW_3D')
    area.type = 'IMAGE_EDITOR'
    sp = area.spaces.active
    sp.image = make_img("tmp_for_editor", 8, 8, False)
    sp.mode = 'PAINT'
    S.update(win=win, area=area, space=sp, region=next(r for r in area.regions if r.type == 'WINDOW'))
    with ctx():
        bpy.ops.wm.tool_set_by_id(name="builtin.brush")
        bpy.ops.brush.asset_activate(asset_library_type='ESSENTIALS', asset_library_identifier="",
                                     relative_asset_identifier="brushes/essentials_brushes-mesh_texture.blend/Brush/Paint Hard")
    br = ts.image_paint.brush
    br.color = (1.0, 0.0, 0.0); br.size = 40; br.strength = 1.0
    log("brush", br.name)



@step
def f_a():
    f = make_img("fl", 300, 200, False)
    build_stack(f, [dict(name="base", color=[0.2, 0.4, 0.6, 1]), dict(name="paint", color=[0, 0, 0, 0]),
                    dict(name="top", color=[0, 1, 0, 1], opacity=0.3)])
    f["bfa_paint"]["active"] = 1
    bpy.ops.image.bfa_layers_flatten(image="fl")
    show(f)
    ts = bpy.context.scene.tool_settings
    with ctx():
        r = bpy.ops.brush.asset_activate(asset_library_type='ESSENTIALS', asset_library_identifier="",
                                         relative_asset_identifier="brushes/essentials_brushes-mesh_texture.blend/Brush/Fill")
    br = ts.image_paint.brush
    log("fill brush", r, br.name, br.image_brush_type)
    br.color = (1, 1, 0)
@step
def f_b():
    fit()
@step
def f_c():
    f = bpy.data.images["fl"]; lay = bpy.data.images["fl.paint"]
    for grad in (False, True):
        br = bpy.context.scene.tool_settings.image_paint.brush
        try:
            br.color_type = "GRADIENT" if grad else "COLOR"
        except Exception as e:
            log("cannot set use_gradient", repr(e)); continue
        with ctx():
            bpy.ops.ed.undo_push(message='pre fill')
        f = bpy.data.images['fl']; lay = bpy.data.images['fl.paint']
        lb = pix(lay).copy(); fb = pix(f).copy()
        r, ms = stroke(pts_uv([(0.3, 0.3), (0.5, 0.6), (0.7, 0.7)]))
        fa = pix(f).copy()
        c = (changed(pix(lay), lb), changed(fa, fb), changed(fa, reflatten_copy(f)))
        log("%s: %s layer changed=%d flat changed=%d flat differs from full re-flatten px=%d (%.1f ms) -> %s" % (
            ("gradient" if grad else "bucket fill", r) + c + (ms, "PASS" if c[0] > 0 and c[0] == c[1] and c[2] == 0 else "FAIL")))
        with ctx():
            bpy.ops.ed.undo()
        f = bpy.data.images["fl"]; lay = bpy.data.images["fl.paint"]
        log("  after undo: layer vs before=%d flat vs before=%d" % (changed(pix(lay), lb), changed(pix(f), fb)))

@step
def f_d():
    # locked active layer: fill must be refused, flat untouched
    f = bpy.data.images["fl"]
    f["bfa_paint"]["layers"]["L001"]["locked"] = 1
    for grad in (False, True):
        br = bpy.context.scene.tool_settings.image_paint.brush
        br.color_type = "GRADIENT" if grad else "COLOR"
        fb = pix(f).copy(); lb = pix(bpy.data.images["fl.paint"]).copy()
        stroke(pts_uv([(0.3, 0.3), (0.5, 0.6), (0.7, 0.7)]))
        c = (changed(pix(f), fb), changed(pix(bpy.data.images["fl.paint"]), lb))
        log("locked layer %s refused: flat changed=%d layer changed=%d -> %s" % (("gradient" if grad else "bucket fill",) + c + ("PASS" if c == (0, 0) else "FAIL",)))

def phase():
    i = S["step"]; S["step"] += 1
    if i >= len(steps):
        bpy.ops.wm.quit_blender(); return None
    try:
        steps[i]()
    except Exception as e:
        import traceback
        log("EXCEPTION in", steps[i].__name__, repr(e), traceback.format_exc().replace("\n", " | "))
    return 0.4

bpy.app.timers.register(phase, first_interval=1.0)
