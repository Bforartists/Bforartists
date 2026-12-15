# Reviewer regression test (adapted: expectations after the second round of fixes)
# Review windowed test (quits itself). env REVIEW_OUT=<file>
import bpy, numpy as np, sys, os, time, statistics
sys.path.insert(0, r"D:\bfa_wt\paint-spike\src\_misc\spikes\paint-01-image-layers\cpp")
from common import make_img, set_color, build_stack

OUT = os.environ.get("REVIEW_OUT", r"D:\bfa_wt\paint-spike\tmp\after\rev_stroke_out.txt")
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

# ---- 1. hidden active layer ----
@step
def s_hidden_a():
    f = make_img("hid", 512, 512, False)
    build_stack(f, [dict(name="base", color=[0.2, 0.4, 0.6, 1]), dict(name="paint", color=[0, 0, 0, 0], visible=0)])
    bpy.ops.image.bfa_layers_flatten(image=f.name)
    show(f); S["f"] = f
@step
def s_hidden_b():
    fit()
@step
def s_hidden_c():
    f = S["f"]; lb = pix(L(f, 1)).copy(); fb = pix(f).copy()
    stroke(pts_zigzag(30))
    c1, c2 = changed(pix(L(f, 1)), lb), changed(pix(f), fb)
    log("1 hidden active layer refused: layer changed px=%d, flat changed px=%d -> %s" % (c1, c2, "PASS" if c1 == 0 and c2 == 0 else "FAIL"))

# ---- 2. locked active layer: stroke falls through to the flat ----
@step
def s_lock_a():
    f = make_img("lck", 512, 512, False)
    build_stack(f, [dict(name="base", color=[0.2, 0.4, 0.6, 1]), dict(name="paint", color=[0, 0, 0, 0], locked=1)])
    bpy.ops.image.bfa_layers_flatten(image=f.name)
    show(f); S["f"] = f
@step
def s_lock_b():
    fit()
    with ctx():
        bpy.ops.ed.undo_push(message="lock base")
@step
def s_lock_c():
    f = S["f"]; l0 = pix(L(f, 0)).copy(); l1 = pix(L(f, 1)).copy(); fb = pix(f).copy()
    stroke(pts_zigzag(30))
    fa = pix(f).copy()
    cs = (changed(pix(L(f, 0)), l0), changed(pix(L(f, 1)), l1), changed(fa, fb))
    log("2 locked active layer refused: base changed=%d paint changed=%d FLAT changed=%d -> %s" % (cs + ("PASS" if cs == (0, 0, 0) else "FAIL",)))

# ---- 3. two stacks share one layer image ----
@step
def s_share_a():
    f1 = make_img("sh1", 512, 512, False); f2 = make_img("sh2", 512, 512, False)
    build_stack(f1, [dict(name="base", color=[0.2, 0.4, 0.6, 1]), dict(name="paint", color=[0, 0, 0, 0])])
    shared = L(f1, 1)
    b2 = make_img("sh2.base", 512, 512, False); set_color(b2, [0.9, 0.9, 0.9, 1])
    f2["bfa_paint"] = {"version": 1, "active": 1, "count": 2, "layers": {
        "L000": {"image": b2}, "L001": {"image": shared}}}
    bpy.ops.image.bfa_layers_flatten(image="sh1"); bpy.ops.image.bfa_layers_flatten(image="sh2")
    show(f1); S["f"] = f1
@step
def s_share_b():
    fit()
@step
def s_share_c():
    f2 = bpy.data.images["sh2"]
    stroke(pts_zigzag(30))
    d = changed(pix(f2), reflatten_copy(f2))
    log("3 shared layer: other stack's flat differs from its full re-flatten by px=%d -> %s" % (d, "PASS" if d == 0 else "FAIL"))

# ---- 4. float flat stroke + 5. tile wrap at a corner ----
@step
def s_float_a():
    f = make_img("flt", 512, 384, True)
    build_stack(f, [dict(name="base", color=[0.2, 0.4, 0.6, 1]), dict(name="paint", color=[0, 0, 0, 0]),
                    dict(name="top", color=[0, 0.5, 0, 0.5], opacity=0.7)])
    f["bfa_paint"]["active"] = 1
    bpy.ops.image.bfa_layers_flatten(image=f.name)
    show(f); S["f"] = f
@step
def s_float_b():
    fit()
@step
def s_float_c():
    f = S["f"]; fb = pix(f).copy()
    r, ms = stroke(pts_zigzag(30))
    fa = pix(f).copy()
    log("4 float non-square: flat changed=%d, differs from full re-flatten px=%d maxdiff=%.6f" % (
        changed(fa, fb), changed(fa, reflatten_copy(f)), np.abs(fa - reflatten_copy(f)).max()))
    ip = bpy.context.scene.tool_settings.image_paint
    ip.tile_x = True; ip.tile_y = True
    fb = pix(f).copy()
    r, ms = stroke(pts_uv([(0.005 + 0.002 * i, 0.995 - 0.002 * i) for i in range(5)]))
    fa = pix(f).copy()
    full = reflatten_copy(f)
    rows = np.where(np.abs(fa - fb).max(axis=(1, 2)) > 1e-4)[0]; cols = np.where(np.abs(fa - fb).max(axis=(0, 2)) > 1e-4)[0]
    log("5 wrap X+Y at corner: flat changed=%d rows %s..%s cols %s..%s; differs from full re-flatten px=%d; stroke %.1f ms" % (
        changed(fa, fb), rows.min() if len(rows) else None, rows.max() if len(rows) else None,
        cols.min() if len(cols) else None, cols.max() if len(cols) else None, changed(fa, full), ms))
    ip.tile_x = False; ip.tile_y = False

# ---- 6. memfile undo of a stack property change ----
@step
def s_mem_a():
    f = make_img("mem", 256, 256, False)
    build_stack(f, [dict(name="base", color=[0.2, 0.4, 0.6, 1]), dict(name="top", color=[1, 0, 0, 1], opacity=0.5)])
    bpy.ops.image.bfa_layers_flatten(image=f.name)
    with ctx():
        bpy.ops.ed.undo_push(message="opacity 0.5")
    f["bfa_paint"]["layers"]["L001"]["opacity"] = 1.0
    bpy.ops.image.bfa_layers_flatten(image=f.name)
    with ctx():
        bpy.ops.ed.undo_push(message="opacity 1.0")
@step
def s_mem_b():
    with ctx():
        bpy.ops.ed.undo()
    f = bpy.data.images["mem"]
    op = f["bfa_paint"]["layers"]["L001"]["opacity"]
    a = pix(f)[5, 5]; b = reflatten_copy(f)[5, 5]
    log("6 memfile undo of opacity change: opacity now %.2f, flat px=%s, full re-flatten px=%s -> %s" % (
        op, np.round(a, 3).tolist(), np.round(b, 3).tolist(), "PASS" if np.abs(a - b).max() < 1e-3 and abs(op - 0.5) < 1e-6 else "FAIL"))

# ---- 7. timing: 4K, 10 layers with real alpha content vs transparent; per-dab draw cost ----
def big_stack(name, alpha):
    f = make_img(name, 4096, 4096, False)
    build_stack(f, [dict(name="L%d" % i, color=[0.1 * i, 0.5, 0.5, 1.0 if i == 0 else alpha], opacity=0.8) for i in range(10)])
    f["bfa_paint"]["active"] = 2
    bpy.ops.image.bfa_layers_flatten(image=name)
    return f

@step
def s_t_a():
    for im in [i for i in bpy.data.images if i.name not in ("tmp_for_editor",)]:
        bpy.data.images.remove(im)
    S["f"] = big_stack("bigT", 0.0); show(S["f"])
@step
def s_t_b():
    fit()
@step
def s_t_c():
    ts = [stroke(pts_zigzag(300))[1] for _ in range(3)]
    log("7a 4K 10 layers, layers 1..9 fully transparent (author's setup): 300-pt exec stroke ms", [round(t) for t in ts])
    for im in [i for i in bpy.data.images if i.name not in ("tmp_for_editor",)]:
        bpy.data.images.remove(im)
    S["f"] = big_stack("bigC", 0.6); show(S["f"])
@step
def s_t_d():
    fit()
@step
def s_t_e():
    ts = [stroke(pts_zigzag(300))[1] for _ in range(3)]
    log("7b 4K 10 layers, every layer alpha 0.6 content: 300-pt exec stroke ms", [round(t) for t in ts])
    # per-dab: region flatten + window redraw (GPU partial upload of flat + draw)
    name = S["f"].name
    def draw():
        with ctx():
            bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=1)
    for _ in range(3):
        draw()
    for sz in (256, 1024):
        d0, d1, fl = [], [], []
        for k in range(12):
            t = time.perf_counter(); draw(); d0.append((time.perf_counter() - t) * 1000)
            x = 512 + (k * 211) % (4096 - sz - 600); y = 700 + (k * 137) % (4096 - sz - 900)
            t = time.perf_counter(); bpy.ops.image.bfa_layers_flatten(image=name, x=x, y=y, width=sz, height=sz)
            fl.append((time.perf_counter() - t) * 1000)
            t = time.perf_counter(); draw(); d1.append((time.perf_counter() - t) * 1000)
        log("7c 4K 10 layers region %d: flatten op median %.2f ms; window redraw without change %.2f ms, after flatten %.2f ms" % (
            sz, statistics.median(fl), statistics.median(d0), statistics.median(d1)))
    # undo cost: one stroke then undo/redo timing
    with ctx():
        bpy.ops.ed.undo_push(message="before")
    stroke(pts_zigzag(10))
    with ctx():
        t = time.perf_counter(); bpy.ops.ed.undo(); tu = (time.perf_counter() - t) * 1000
        t = time.perf_counter(); bpy.ops.ed.redo(); tr = (time.perf_counter() - t) * 1000
    log("7d 4K 10 layers: ed.undo %.0f ms, ed.redo %.0f ms " % (tu, tr))
    plain = make_img("plain4k", 4096, 4096, False); set_color(plain, [1, 1, 1, 1]); show(plain); S["f"] = plain
@step
def s_t_f():
    fit()
@step
def s_t_g():
    with ctx():
        bpy.ops.ed.undo_push(message="before plain")
    stroke(pts_zigzag(10))
    with ctx():
        t = time.perf_counter(); bpy.ops.ed.undo(); tu = (time.perf_counter() - t) * 1000
        t = time.perf_counter(); bpy.ops.ed.redo(); tr = (time.perf_counter() - t) * 1000
    log("7e plain 4K image in the same file as the layered one: ed.undo %.0f ms, ed.redo %.0f ms" % (tu, tr))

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
