# Reviewer regression test (adapted: expectations after the second round of fixes)
# Review windowed test (quits itself). env REVIEW_OUT=<file>
import bpy, numpy as np, sys, os, time, statistics
sys.path.insert(0, r"D:\bfa_wt\paint-spike\src\_misc\spikes\paint-01-image-layers\cpp")
from common import make_img, set_color, build_stack

OUT = os.environ.get("REVIEW_OUT", r"D:\bfa_wt\paint-spike\tmp\after\rev_undo_out.txt")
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


def undo_time(tag):
    with ctx():
        bpy.ops.ed.undo_push(message="b")
    stroke(pts_zigzag(10))
    tu = []; tr = []
    for _ in range(3):
        with ctx():
            t = time.perf_counter(); bpy.ops.ed.undo(); tu.append((time.perf_counter() - t) * 1000)
            t = time.perf_counter(); bpy.ops.ed.redo(); tr.append((time.perf_counter() - t) * 1000)
    log("8 %s: undo ms %s redo ms %s" % (tag, [round(x) for x in tu], [round(x) for x in tr]))

@step
def u_a():
    p = make_img("plain4k", 4096, 4096, False); set_color(p, [1, 1, 1, 1]); show(p)
@step
def u_b():
    fit()
@step
def u_c():
    undo_time("plain 4K, no layered image in file")
    f = make_img("big30", 4096, 4096, False)
    build_stack(f, [dict(name="L%d" % i, color=[0.03 * i, 0.5, 0.5, 1.0 if i == 0 else 0.6], opacity=0.8) for i in range(30)])
    bpy.ops.image.bfa_layers_flatten(image="big30")
@step
def u_d():
    undo_time("plain 4K, unrelated 4K 30-layer image also in file")
    show(bpy.data.images["big30"])
@step
def u_e():
    fit()
@step
def u_f():
    big = bpy.data.images["big30"]
    L = lambda i: bpy.data.images[big["bfa_paint"]["layers"]["L%03d" % i]["image"].name]
    with ctx():
        bpy.ops.ed.undo_push(message="b30")
    fb = pix(big).copy(); lb = pix(L(29)).copy()
    r, ms = stroke(pts_zigzag(10))
    fa = pix(big).copy()
    with ctx():
        t = time.perf_counter(); bpy.ops.ed.undo(); tu = (time.perf_counter() - t) * 1000
    big = bpy.data.images["big30"]
    ok_u = changed(pix(big), fb) == 0 and changed(pix(L(29)), lb) == 0
    with ctx():
        t = time.perf_counter(); bpy.ops.ed.redo(); tr = (time.perf_counter() - t) * 1000
    big = bpy.data.images["big30"]
    ok_r = changed(pix(big), fa) == 0
    log("9 stroke on the 4K 30-layer stack itself: stroke %.0f ms, undo %.0f ms (flat+layer restored: %s), redo %.0f ms (flat restored: %s)" % (ms, tu, ok_u, tr, ok_r))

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
