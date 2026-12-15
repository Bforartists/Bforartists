"""Shared helpers for the GPU layer drawing tests: editor setup, display capture, numpy reference.
Run scripts with: bforartists.exe --factory-startup --enable-event-simulate [--gpu-backend opengl] --python <script>
"""
import bpy, gpu, numpy as np, sys, os, time
sys.path.insert(0, r"D:\bfa_wt\paint-spike\src\_misc\spikes\paint-01-image-layers\cpp")
from common import make_img, set_color, build_stack

TMP = r"D:\bfa_wt\paint-spike\tmp\gpu"
S = {}

def log(out, *a):
    s = " ".join(str(x) for x in a)
    print("RESULT", s, flush=True)
    with open(out, "a") as f:
        f.write(s + "\n")

def ctx():
    return bpy.context.temp_override(window=S["win"], area=S["area"], region=S["region"])

def setup_editor(mode='VIEW'):
    sc = bpy.context.scene
    S['splash_closed'] = False
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.look = 'None'
    sc.view_settings.exposure = 0.0
    sc.view_settings.gamma = 1.0
    sc.display_settings.display_device = 'sRGB'
    win = bpy.context.window_manager.windows[0]
    area = next(a for a in win.screen.areas if a.type == 'VIEW_3D')
    area.type = 'IMAGE_EDITOR'
    sp = area.spaces.active
    sp.mode = mode
    sp.cursor_location = (-5000.0, -5000.0)   # round 2: View mode of a layered image draws the 2D cursor; park it off screen
    region = next(r for r in area.regions if r.type == 'WINDOW')
    S.update(win=win, area=area, space=sp, region=region)
    sp.show_region_toolbar = False
    sp.show_region_header = False
    sp.show_region_ui = False
    S["cap"] = None
    S["want"] = None
    def cb():
        w = S.get("want")
        if w is None:
            return
        x, y, ww, hh = w
        fb = gpu.state.active_framebuffer_get()
        S['vp'] = fb.viewport_get()
        buf = fb.read_color(x, y, ww, hh, 4, 0, 'FLOAT')
        S["cap"] = np.array(buf.to_list(), dtype=np.float32) if False else np.asarray(buf, dtype=np.float32).reshape(hh, ww, 4).copy()
        S["want"] = None
    S["handle"] = bpy.types.SpaceImageEditor.draw_handler_add(cb, (), 'WINDOW', 'POST_PIXEL')

def show(img):
    S["space"].image = img

def zoom_one():
    with ctx():
        bpy.ops.image.view_zoom_ratio(ratio=1.0)
        S["area"].tag_redraw()

def image_origin(w, h):
    """Region pixel position of image pixel (0,0) at zoom 1 (image centred)."""
    r = S["region"]
    ox = int(round(S["region"].view2d.view_to_region(0, 0, clip=False)[0]))
    oy = int(round(S["region"].view2d.view_to_region(0, 0, clip=False)[1]))
    return ox, oy

def request_capture(w, h):
    ox, oy = image_origin(w, h)
    r = S["region"]
    S["cap"] = None
    S["want"] = (r.x + ox, r.y + oy, w, h)
    S["area"].tag_redraw()

# ---- numpy reference ----------------------------------------------------------------------
def _blend(mode, cb, cs):
    if mode == 1: return cb + cs
    if mode == 2: return cb - cs
    if mode == 3: return cb * cs
    if mode == 4: return np.maximum(cb, cs)
    if mode == 5: return np.minimum(cb, cs)
    if mode == 18: return np.abs(cb - cs)
    cb = np.clip(cb, 0, 1); cs = np.clip(cs, 0, 1)
    if mode == 13: return cb + cs - cb * cs
    if mode == 8: return np.where(cb <= 0.5, 2 * cb * cs, cs + (2 * cb - 1) - cs * (2 * cb - 1))
    if mode == 9: return np.where(cs <= 0.5, 2 * cb * cs, cb + (2 * cs - 1) - cb * (2 * cs - 1))
    if mode == 19: return cb + cs - 2 * cb * cs
    return cs

def composite(layers, is_float, include_reference=True):
    """layers: list of dict(pixels HxWx4 float64 as stored: float premult, byte straight 0..1;
    opacity, blend, visible, reference). Returns premultiplied acc HxWx4 (encoded space for bytes)."""
    h, w = layers[0]["px"].shape[:2]
    acc = np.zeros((h, w, 4))
    for l in layers:
        if not l.get("visible", 1) or l.get("opacity", 1.0) <= 0: continue
        if l.get("reference", 0) and not include_reference: continue
        px = l["px"].astype(np.float64); a = px[..., 3:4]; op = l.get("opacity", 1.0)
        if is_float:
            cs = np.where(a > 0, px[..., :3] / np.maximum(a, 1e-30), 0)
        else:
            cs = px[..., :3]
        as_ = a * op; ps = cs * as_
        ab = acc[..., 3:4]; p = acc[..., :3]
        if l.get("blend", 0) == 0:
            newp = ps + (1 - as_) * p
        else:
            cb = np.where(ab > 0, p / np.maximum(ab, 1e-30), 0)
            B = _blend(l["blend"], cb, cs)
            mixp = ps + (1 - as_) * p
            newp = np.where(ab > 0, (1 - as_) * p + (1 - ab) * ps + as_ * ab * B, mixp)
        acc = np.concatenate([newp, as_ + ab - as_ * ab], -1)
    return acc

def srgb_oetf(c):
    c = np.clip(c, 0, None)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)

def srgb_eotf(c):
    c = np.clip(c, 0, None)
    return np.where(c <= 0.04045, c / 12.92, np.power((c + 0.055) / 1.055, 2.4))

def expected_display(acc, is_float):
    """What the editor shows over black (RGB display, Standard view transform)."""
    a = acc[..., 3:4]
    if is_float:
        lin = acc[..., :3]                        # premultiplied linear
    else:
        enc = np.where(a > 0, acc[..., :3] / np.maximum(a, 1e-30), 0)
        lin = srgb_eotf(enc) * a
    return np.clip(srgb_oetf(lin), 0, 1)

def pix(img):
    p = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
    img.pixels.foreach_get(p)
    return p.reshape(img.size[1], img.size[0], 4)

def run_steps(steps, interval=0.4, on_done=None):
    state = {"i": 0}
    def tick():
        if not S.get("splash_done"):
            S["splash_done"] = True
            w = bpy.context.window_manager.windows[0]
            w.event_simulate(type='MOUSEMOVE', value='NOTHING', x=5, y=5)
            w.event_simulate(type='ESC', value='PRESS', x=5, y=5)
            w.event_simulate(type='ESC', value='RELEASE', x=5, y=5)
            return 1.0
        i = state["i"]; state["i"] += 1
        if i >= len(steps):
            if on_done: on_done()
            bpy.ops.wm.quit_blender(); return None
        try:
            r = steps[i]()
            if isinstance(r, (int, float)): return r
        except Exception as e:
            import traceback
            print("EXCEPTION", steps[i].__name__, traceback.format_exc(), flush=True)
            log(S.get("out", os.path.join(TMP, "exc.txt")), "EXCEPTION", steps[i].__name__, repr(e))
        return interval
    bpy.app.timers.register(tick, first_interval=1.0)

def save_png(arr, path):
    h, w = arr.shape[:2]
    im = bpy.data.images.new("_savetmp", w, h, alpha=True)
    im.pixels.foreach_set(np.clip(arr, 0, 1).astype(np.float32).ravel())
    im.filepath_raw = path; im.file_format = 'PNG'; im.save()
    bpy.data.images.remove(im)

def shot(name="shot"):
    """Capture the Image Editor area to a PNG with screen.screenshot_area and return it as HxWx3
    (bottom-up rows, 0..1 raw bytes)."""
    path = TMP + "\\" + name + ".png"
    with ctx():
        bpy.ops.screen.screenshot_area(filepath=path)
    im = bpy.data.images.load(path)
    p = pix(im)[..., :3].copy()
    bpy.data.images.remove(im)
    return p

def calibrate_start(w=64, h=48):
    img = make_img("_calib", w, h, False)
    rng = np.random.default_rng(99)
    px = rng.random((h, w, 4)).astype(np.float32); px[..., 3] = 1
    img.pixels.foreach_set(px.ravel()); img.update()
    S["calib_px"] = px; S["calib_wh"] = (w, h)
    show(img)

def calibrate_finish():
    p = shot("calib")
    w, h = S["calib_wh"]
    ox, oy = image_origin(w, h)
    ref = S["calib_px"][:6, :6, :3]
    best = None
    for y in range(oy - 8, oy + 8):
        for x in range(ox - 8, ox + 8):
            d = np.abs(p[y:y+6, x:x+6, :3] - ref).max()
            if best is None or d < best[0]: best = (float(d), x - ox, y - oy)
    S["org_delta"] = (best[1], best[2])
    S["calib_err"] = best[0]
    return best

def crop(p, w, h):
    ox, oy = image_origin(w, h)
    dx, dy = S.get("org_delta", (0, 0))
    return p[oy + dy: oy + dy + h, ox + dx: ox + dx + w]
