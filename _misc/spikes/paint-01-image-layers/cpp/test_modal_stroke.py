# Modal (event simulated) stroke timing. Run: blender --factory-startup --enable-event-simulate --python test_modal_stroke.py
# env BFA_LAYERS_STATS=1 prints flatten call counts at stroke end
import bpy, numpy as np, sys, os, time, statistics
sys.path.insert(0, r"D:\bfa_wt\paint-spike\src\_misc\spikes\paint-01-image-layers\cpp")
from common import make_img, set_color, build_stack

OUT = os.environ.get("REVIEW_OUT", r"D:\bfa_wt\paint-spike\tmp\after\modal_stroke_out.txt")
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

def big_stack(name, n, flt):
    SZ = 4096
    f = make_img(name, SZ, SZ, flt); grp = {}
    rng = np.random.default_rng(5)
    base = rng.random((SZ, SZ, 4), dtype=np.float32)
    for i in range(n):
        a = np.where(np.roll(base[..., 3:4], i * 17, axis=0) < 0.3, 0, 0.7).astype(np.float32)
        rgb = np.roll(base[..., :3], i * 31, axis=1)
        arr = np.concatenate([rgb * a if flt else rgb, a], -1).astype(np.float32)
        if i == 0: arr[..., 3] = 1.0
        li = make_img(name + ".L%d" % i, SZ, SZ, flt); li.pixels.foreach_set(arr.ravel())
        grp["L%03d" % i] = {"image": li, "visible": 1, "opacity": 0.9, "blend": 0}
    f["bfa_paint"] = {"version": 1, "active": min(2, n - 1), "count": n, "layers": grp}
    bpy.ops.image.bfa_layers_flatten(image=name)
    return f

def plain_img(name, flt):
    f = make_img(name, 4096, 4096, flt); set_color(f, [1, 1, 1, 1]); return f

def sim_stroke(n_moves, radius_diam):
    ts = bpy.context.scene.tool_settings
    ts.image_paint.brush.size = radius_diam
    ts.image_paint.unified_paint_settings.size = radius_diam
    r = S["region"]; w = S["win"]
    cx, cy = r.x + r.width // 2, r.y + r.height // 2
    ax, ay = r.width * 0.35, r.height * 0.2
    with ctx():
        bpy.ops.image.view_zoom_ratio(ratio=1.0)
    w.event_simulate(type='MOUSEMOVE', value='NOTHING', x=int(cx - ax), y=int(cy))
    w.event_simulate(type='LEFTMOUSE', value='PRESS', x=int(cx - ax), y=int(cy))
    for k in range(n_moves):
        t = (k + 1) / n_moves
        w.event_simulate(type='MOUSEMOVE', value='NOTHING', x=int(cx - ax + 2 * ax * t), y=int(cy + ay * np.sin(t * 12)))
    w.event_simulate(type='LEFTMOUSE', value='RELEASE', x=int(cx + ax), y=int(cy))
    S["t0"] = time.perf_counter(); S["await"] = True; S["seen_modal"] = False

CONFIGS = []
for flt in (False, True):
    for rad, diam in ((50, 100), (500, 1000)):
        for kind, n in (("plain", 0), ("layered", 10), ("layered", 30)):
            CONFIGS.append((flt, rad, diam, kind, n))

def setup_cfg(i):
    def f():
        flt, rad, diam, kind, n = CONFIGS[i]
        for im in [im for im in bpy.data.images if im.name != "tmp_for_editor"]:
            bpy.data.images.remove(im)
        img = plain_img("pl", flt) if kind == "plain" else big_stack("ls", n, flt)
        show(img); S["img"] = img
    f.__name__ = "setup%d" % i
    return f
def go_cfg(i):
    def f():
        flt, rad, diam, kind, n = CONFIGS[i]
        S["cfg"] = CONFIGS[i]
        print("CONFIG", "float" if flt else "byte", "radius=%dpx" % rad, kind, n, flush=True)
        sim_stroke(300, diam)
    f.__name__ = "go%d" % i
    return f
def fit_step():
    fit()
for i in range(len(CONFIGS)):
    step(setup_cfg(i)); step(fit_step); step(go_cfg(i))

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
