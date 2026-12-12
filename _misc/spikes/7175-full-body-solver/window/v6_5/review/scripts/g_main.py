"""RV65: REAL offscreen GPU checks of _draw_overlay / marks() for one code dir (env PUPPET_CODE). -- <out> <label>
 1 sizes of the marks at UI scale 1.0, 1.5 and 2.0 with pixel size 2 (the m the draw really passes to marks()), against the label height
 2 blend consistency: the frame drawn straight over an opaque background vs drawn into a transparent buffer and composited (premultiplied) on the CPU: equal only if every primitive blends
 3 window-faithful renders: an sRGB (SRGB8_A8) transparent buffer like the 3D view's overlay buffer, composited in linear light over a background, like the viewport's display shader
 4 the colours a mark really shows (sampled in 3), 5 hover fade and peak contrast, 6 draw cost with 60 marks (and the fallback forced), 7 GPU state after the draw, 8 opacity, 9 Overlays off"""
import sys, os, json, math, time, types
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_5/tests/p65"))
import numpy as np, bpy, gpu, blf
import rv65 as rv, draw65
from mathutils import Matrix
A = sys.argv[sys.argv.index("--") + 1:]; OUT, LAB = A[0], A[1]
PICS = os.path.join(OUT, "png"); os.makedirs(PICS, exist_ok=True)
G = rv.init("steps", OUT); C, R, S, PW = G["C"], G["R"], G["S"], G["PW"]
RES = dict(label=LAB, code=os.environ.get("PUPPET_CODE"))
def L(*a): print("G65", *a, flush=True)
gpu.init(); W, H = 1000, 700
def ortho(w, h): return Matrix(((2 / w, 0, 0, -1), (0, 2 / h, 0, -1), (0, 0, -1, 0), (0, 0, 0, 1)))
off = gpu.types.GPUOffScreen(W, H)
_tx = gpu.types.GPUTexture((W, H), format='SRGB8_A8'); _fbs = gpu.types.GPUFrameBuffer(color_slots=(_tx,))
def _setup():
    gpu.matrix.load_matrix(Matrix.Identity(4)); gpu.matrix.load_projection_matrix(ortho(W, H)); gpu.state.blend_set('ALPHA'); gpu.state.depth_test_set('NONE')
def rd(fb): return np.array(fb.read_color(0, 0, W, H, 4, 0, 'UBYTE').to_list(), dtype=np.uint8).reshape(H, W, 4)
def render_over(fn, bg):
    with off.bind():
        fb = gpu.state.active_framebuffer_get(); fb.clear(color=bg); _setup(); fn(lambda: fb.clear(color=bg)); return rd(fb)
def render_transparent(fn):
    with off.bind():
        fb = gpu.state.active_framebuffer_get(); fb.clear(color=(0, 0, 0, 0)); _setup(); fn(lambda: fb.clear(color=(0, 0, 0, 0))); return rd(fb)
def render_srgb(fn):
    with _fbs.bind():
        _fbs.clear(color=(0, 0, 0, 0)); _setup(); fn(lambda: _fbs.clear(color=(0, 0, 0, 0))); return rd(_fbs)
def lin(c): c = np.asarray(c, float); return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
def enc(c): c = np.clip(np.asarray(c, float), 0, 1); return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)
def comp_linear(ov, bg_rgb):   # the 3D view: overlay buffer (sRGB stored, premultiplied in linear) over the scene, merged in linear light
    a = ov[..., 3:4] / 255.0; p = lin(ov[..., :3] / 255.0); b = lin(np.array(bg_rgb[:3], float)); return (enc(b * (1 - a) + p) * 255 + 0.5).astype(np.uint8)
def comp_srgb(ov, bg_rgb):     # the same in sRGB space (an RGBA8 buffer): must equal render_over when every primitive blends
    a = ov[..., 3:4] / 255.0; return np.clip(ov[..., :3] + np.array(bg_rgb[:3]) * 255.0 * (1 - a) + 0.5, 0, 255).astype(np.uint8)
def save(rgb, name):
    h, w = rgb.shape[:2]; a = np.concatenate([rgb[..., :3], np.full((h, w, 1), 255, np.uint8)], axis=2)
    img = bpy.data.images.new(name, w, h, alpha=False); img.pixels = (a.astype(np.float32) / 255.0).ravel(); img.filepath_raw = os.path.join(PICS, name + ".png"); img.file_format = 'PNG'; img.save(); bpy.data.images.remove(img)
def zoom(rgb, cx, cy, hw, hh, k=4):
    x0, x1 = int(max(cx - hw, 0)), int(min(cx + hw, W)); y0, y1 = int(max(cy - hh, 0)), int(min(cy + hh, H)); c = rgb[y0:y1, x0:x1]; return np.repeat(np.repeat(c, k, axis=0), k, axis=1)
NEW = hasattr(PW, "gizmo_opacity") or hasattr(PW, "_sdf"); wmp = bpy.context.window_manager.puppet_w5
def set_op(v):
    if hasattr(wmp, "gizmo_opacity"): wmp.gizmo_opacity = v
rv.autokey(False); rv.enter(); PW.tool_sync(); PW.tool_sync()
NM = lambda s: "mixamorig:" + s; J = lambda n: S.idx[NM(n)]
PLAN = [("LeftFoot", "PIN_LOC", False), ("RightFoot", "PIN_LOC", True), ("LeftHand", "PIN_ROT", False), ("RightHand", "PIN_ROT", True), ("LeftArm", "LOCK_JOINT", False), ("RightArm", "LOCK_JOINT", True), ("Hips", "PIN_LOC", False), ("Hips", "PIN_ROT", False), ("Hips", "LOCK_JOINT", False)]
fake = []
for jn, what, rec in PLAN:
    C.toggle(NM(jn), what)
    if rec:
        for k in {"PIN_LOC": ("loc",), "PIN_ROT": ("rot",), "LOCK_JOINT": ("stop", "lrot")}[what]: fake.append(dict(jn=NM(jn), kind=k, a=1, b=100, e=100))
C.contacts.cache_list = lambda: fake
BG = dict(dark=(0.4, 0.4, 0.4, 1.0), light=(0.85, 0.85, 0.85, 1.0), skin=(0.86, 0.66, 0.55, 1.0))
def frame(ui=1.0, ps=1.0, hover=None, drag=False, steps=24, op=1.0, ov_off=False):
    """returns fn(clear) that draws the real _draw_overlay `steps` times 16 ms apart (cleared in between), and the projection"""
    area, clock, ctx, VU = draw65.install_real(PW, G, W, H, ui_scale=ui, pixel_size=ps); wmp.show_overlay = True; set_op(op)
    if ov_off: ctx.space_data = types.SimpleNamespace(overlay=types.SimpleNamespace(show_overlays=False))
    C.hover = NM(hover) if hover else None; C.hover_sec = None; C.drag = None
    for fa in ("jfade", "fade"):
        if hasattr(C, fa): getattr(C, fa).alpha = {}; getattr(C, fa).t_last = None
    if hasattr(C, "hover_fade"): C.hover_fade.clear()
    st = {}
    def f(clear):
        if drag:
            j = J("Head"); d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j]); d.move(p0 + np.array([0.18, 0.0, 0.06])); st["d"] = d
        clock.t += 5.0; PW._draw_overlay()
        for _ in range(steps): clock.t += 0.016; clear(); PW._draw_overlay()
        if drag: C.end_drag()
    return f, VU, area
def xy(VU, n): return VU.location_3d_to_region_2d(None, None, C.joint_positions()[J(n)])
# ---- 1 sizes ----------------------------------------------------------------------------------------------------------
sizes = {}; _orig_marks = PW.marks; got = {}
def _rec_marks(*a, **k):
    if len(a) >= 6 and "m" not in got: got["m"] = a[3]
    return _orig_marks(*a, **k)
STATES = dict(pin_loc=dict(loc=1, rot=None, stop=False, lrot=False), pin_rot=dict(loc=None, rot=1, stop=False, lrot=False), lock_stop=dict(loc=None, rot=None, stop=True, lrot=False), lock_rot=dict(loc=None, rot=None, stop=False, lrot=True))
MC = getattr(PW, "MARK_COLORS")
def measure(m, kind):
    def f(clear): PW.marks(500, 350, STATES[kind], m, None, ())
    im = render_transparent(f); a = im[..., 3].astype(int); row = a[350]; on = np.where(row >= 128)[0]
    col = np.array(MC[kind + "_live"][:3]) * 255; rgbu = im[..., :3].astype(float) / np.maximum(a[..., None], 1) * 255   # un-premultiply
    core = (np.abs(rgbu - col).sum(axis=2) < 90) & (a >= 128); crow = np.where(core[350])[0]
    out = dict(outer_px=int(on.max() - on.min() + 1) if len(on) else 0, core_px=int(crow.max() - crow.min() + 1) if len(crow) else 0, area_alpha=round(float(a.sum()) / 255.0, 1))
    if kind in ("pin_rot", "lock_rot") and len(crow):
        lft = crow[crow < 500]; rgt = crow[crow > 500]
        if len(lft) and len(rgt): out["line_centre_px"] = round(float(rgt.mean() - lft.mean()), 1); out["line_core_width_px"] = int(len(lft))
    return out
for ui, ps in ((1.0, 1.0), (1.5, 1.0), (2.0, 2.0)):
    got.clear(); PW.marks = _rec_marks
    f, VU, _ = frame(ui, ps, steps=0); render_transparent(f); PW.marks = _orig_marks
    m = got.get("m"); tag = "ui%.1f_px%d" % (ui, ps); blf.size(0, 13 * max(0.8, ui)); th = blf.dimensions(0, "LeftForeArm")[1]
    sizes[tag] = dict(m=m, label_text_height_px=round(th, 1), **{k: measure(m, k) for k in STATES})
    sizes[tag]["dot_diameter_over_label_height"] = round(sizes[tag]["pin_loc"]["core_px"] / max(th, 1e-6), 2)
RES["sizes"] = sizes; L("sizes", json.dumps(sizes))
# fallback forced (new code only): the same four marks with the fan / line drawing
if hasattr(PW, "_sdf"):
    ok0 = PW._sdf["ok"]; PW._sdf["ok"] = False; err = None
    try: RES["fallback_sizes_ui1"] = {k: measure(sizes["ui1.0_px1"]["m"], k) for k in STATES}
    except Exception as e: err = repr(e)
    RES["fallback_error"] = err; PW._sdf["ok"] = ok0
# ---- 2 blend consistency, 3 window-faithful renders, 4 colours -----------------------------------------------------------
blend = {}; picks = {}
for name, kw in (("marks", {}), ("hover", dict(hover="LeftForeArm")), ("drag", dict(drag=True))):
    f, VU, _ = frame(1.0, 1.0, **kw); over = render_over(f, BG["dark"])
    f, VU, _ = frame(1.0, 1.0, **kw); tr = render_transparent(f)
    dif = np.abs(over[..., :3].astype(int) - comp_srgb(tr, BG["dark"]).astype(int)).max(axis=2)
    blend[name] = dict(max_level_diff=int(dif.max()), pixels_over_3_levels=int((dif > 3).sum()), touched=int((tr[..., 3] > 0).sum()))
    f, VU, _ = frame(1.0, 1.0, **kw); ov = render_srgb(f)
    for bgn, bg in BG.items(): save(comp_linear(ov, bg), "%s_%s_%s" % (LAB, name, bgn))   # rows bottom-up as read, as bpy image pixels expect
    rgb = comp_linear(ov, BG["dark"])
    if name == "marks":
        for n in ("Hips", "LeftHand", "RightArm", "LeftFoot", "RightFoot", "LeftArm"):
            x, y = xy(VU, n); save(zoom(rgb, x, y, 60, 45), "%s_zoom4_%s" % (LAB, n))
        for n, kind in (("LeftFoot", "pin live"), ("RightFoot", "pin recorded")):
            x, y = xy(VU, n); picks[kind] = "#%02x%02x%02x" % tuple(int(v) for v in rgb[int(round(y)), int(round(x))][:3])
        for n, kind in (("LeftArm", "lock live"), ("RightArm", "lock recorded")):
            x, y = xy(VU, n); c = rgb[int(round(y)), int(round(x)) + 3]; picks[kind + " (square, 3 px off the centre)"] = "#%02x%02x%02x" % tuple(int(v) for v in c[:3])
        x, y = xy(VU, "LeftHand"); rr = int(round(getattr(PW, "MARK_RING", 13) * sizes["ui1.0_px1"]["m"])); c = rgb[int(round(y)), int(round(x)) + rr]; picks["pin rotation ring live"] = "#%02x%02x%02x" % tuple(int(v) for v in c[:3])
    if name == "hover": x, y = xy(VU, "LeftForeArm"); save(zoom(rgb, x, y, 60, 45), "%s_zoom4_hover" % LAB); picks["hovered joint centre"] = "#%02x%02x%02x" % tuple(int(v) for v in rgb[int(round(y)), int(round(x))][:3])
    if name == "drag": x, y = xy(VU, "Head"); save(zoom(rgb, x, y, 90, 60), "%s_zoom4_drag" % LAB); picks["dragged joint centre"] = "#%02x%02x%02x" % tuple(int(v) for v in rgb[int(round(y)), int(round(x))][:3])
RES["blend_consistency"] = blend; RES["shown_colours_window_faithful"] = picks; L("blend", blend); L("picks", picks)
f, VU, _ = frame(2.0, 2.0); rgb = comp_linear(render_srgb(f), BG["dark"]); save(rgb, "%s_marks_ui2_px2_dark" % LAB); x, y = xy(VU, "Hips"); save(zoom(rgb, x, y, 90, 70, 3), "%s_zoom3_ui2_px2_Hips" % LAB)   # finding 3: HiDPI (UI scale 2, pixel size 2)
# ---- 5 hover fade / peak contrast ---------------------------------------------------------------------------------------
def to_L(rgb):
    y = lin(rgb[..., :3] / 255.0) @ np.array([0.2126, 0.7152, 0.0722]); f = np.where(y > (6 / 29) ** 3, np.cbrt(y), y / (3 * (6 / 29) ** 2) + 4 / 29); return 116 * f - 16
area, clock, ctx, VU = draw65.install_real(PW, G, W, H, ui_scale=1.0, pixel_size=1.0); wmp.show_overlay = True; set_op(1.0)
x0, y0 = xy(VU, "LeftForeArm"); win = (slice(int(y0) - 35, int(y0) + 35), slice(int(x0) - 35, int(x0) + 35))
C.hover = None
for fa in ("jfade", "fade"):
    if hasattr(C, fa): getattr(C, fa).alpha = {}; getattr(C, fa).t_last = None
if hasattr(C, "hover_fade"): C.hover_fade.clear()
seq = []
def one():
    def f(clear): PW._draw_overlay()
    return to_L(comp_linear(render_srgb(f), BG["dark"]))[win]
clock.t += 5.0; base = one()
C.hover = NM("LeftForeArm")
for k in range(30): clock.t += 0.016; seq.append(one())
C.hover = None
for k in range(30): clock.t += 0.016; seq.append(one())
dl = [float(np.abs(s_ - base).mean()) for s_ in seq]; mx = [float(np.abs(s_ - base).max()) for s_ in seq]
steps_ = [float(np.abs(seq[i] - (seq[i - 1] if i else base)).mean()) for i in range(len(seq))]
RES["hover"] = dict(mean_dL_per_frame=[round(v, 2) for v in dl], peak_mean_dL=round(max(dl), 2), peak_max_dL=round(max(mx), 1), largest_frame_step_mean_dL=round(max(steps_), 2),
                    frames_to_90pct_in=next((i + 1 for i, v in enumerate(dl[:30]) if v >= 0.9 * max(dl[:30])), None), frames_to_10pct_out=next((i + 1 for i, v in enumerate(dl[30:]) if v <= 0.1 * max(dl[:30])), None))
L("hover", {k: v for k, v in RES["hover"].items() if k != "mean_dL_per_frame"})
# ---- 6 draw cost with 60 marks ---------------------------------------------------------------------------------------
names15 = [n for n in S.names][:15]
for jn in names15:
    for wht in ("PIN_LOC", "PIN_ROT", "LOCK_STOP", "LOCK_ROT"):
        try:
            st0 = C.pins.get(jn) or {}
            key = {"PIN_LOC": "loc", "PIN_ROT": "rot", "LOCK_STOP": "stop", "LOCK_ROT": "lrot"}[wht]
            if not st0.get(key): C.toggle(jn, wht)
        except Exception as e: L("toggle", jn, wht, repr(e))
nmarks = sum(sum(1 for k in ("loc", "rot") if st.get(k) is not None) + sum(1 for k in ("stop", "lrot") if st.get(k)) for st in C.pins.values())
def cost(n=60, reps=3):
    area, clock, ctx, VU = draw65.install_real(PW, G, W, H, ui_scale=1.0); wmp.show_overlay = True; set_op(1.0); C.hover = None; out = []
    with off.bind():
        fb = gpu.state.active_framebuffer_get(); _setup()
        for _ in range(5): fb.clear(color=(0.4, 0.4, 0.4, 1)); PW._draw_overlay()
        fb.read_color(0, 0, 1, 1, 4, 0, 'UBYTE')
        for r_ in range(reps):
            t0 = time.perf_counter()
            for _ in range(n): clock.t += 0.016; fb.clear(color=(0.4, 0.4, 0.4, 1)); PW._draw_overlay()
            fb.read_color(0, 0, 1, 1, 4, 0, 'UBYTE'); out.append((time.perf_counter() - t0) * 1000.0 / n)
    return out
RES["draw_cost"] = dict(marks_on_screen=nmarks, joints=S.N, ms_per_draw=[round(v, 3) for v in cost()])
if hasattr(PW, "_sdf"):
    ok0 = PW._sdf["ok"]; PW._sdf["ok"] = False; RES["draw_cost"]["fallback_ms_per_draw"] = [round(v, 3) for v in cost()]; PW._sdf["ok"] = ok0
    RES["draw_cost"]["sdf_draw_calls_total"] = PW._sdf["n"]
L("cost", RES["draw_cost"])
# ---- 7 GPU state after the draw ---------------------------------------------------------------------------------------
with off.bind():
    _setup(); gpu.state.blend_set('MULTIPLY'); gpu.state.depth_test_set('GREATER'); gpu.state.depth_mask_set(False); gpu.state.line_width_set(3.0)
    before = dict(blend=gpu.state.blend_get(), depth=gpu.state.depth_test_get(), mask=gpu.state.depth_mask_get(), lw=gpu.state.line_width_get())
    PW._draw_overlay()
    after = dict(blend=gpu.state.blend_get(), depth=gpu.state.depth_test_get(), mask=gpu.state.depth_mask_get(), lw=gpu.state.line_width_get())
    if hasattr(PW, "_sdf_draw"):
        gpu.state.blend_set('MULTIPLY'); PW.disc(10, 10, 4, (1, 0, 0, 1)); after["blend_after_one_sdf_disc_from_MULTIPLY"] = gpu.state.blend_get()
RES["gpu_state"] = dict(before=before, after=after); L("state", RES["gpu_state"])
# ---- 8 opacity (transparent buffer: alpha sums), 9 Overlays off ---------------------------------------------------------
if hasattr(wmp, "gizmo_opacity"):
    for nm_, st_ in list(C.pins.items()):
        if nm_ not in [NM(p[0]) for p in PLAN]: C.pins.pop(nm_, None)
    sums = {}
    for op in (1.0, 0.5, 0.2, 0.0):
        f, VU, _ = frame(1.0, 1.0, hover="LeftForeArm", op=op); tr = render_transparent(f); sums[str(op)] = round(float(tr[..., 3].astype(float).sum() / 255.0), 1)
    RES["opacity_alpha_sum"] = sums; RES["opacity_ratio"] = {k: round(v / max(sums["1.0"], 1e-9), 3) for k, v in sums.items()}
    cap = {}
    orig = C.sec_draw.draw
    def capd(skin, entries, strength, *a, **k): cap.setdefault("calls", []).append((round(float(strength), 3), [(int(j), round(float(a0), 3)) for j, _, a0 in entries]))
    C.sec_draw.draw = capd
    try:
        for op in (1.0, 0.5):
            area, clock, ctx, VU = draw65.install_real(PW, G, W, H, ui_scale=1.0); set_op(op); C.hover = NM("LeftForeArm"); wmp.highlight_sections = True; C.fade.alpha = {}; C.fade.t_last = None
            for _ in range(20): clock.t += 0.016; PW._draw_sections()
        RES["section_strength_calls_last_op1_op05"] = [cap["calls"][19], cap["calls"][-1]] if len(cap.get("calls", [])) >= 21 else cap.get("calls")
    finally: C.sec_draw.draw = orig
    set_op(1.0)
f, VU, _ = frame(1.0, 1.0, hover="LeftForeArm", ov_off=True); tr = render_transparent(f); RES["view_overlays_off_touched_pixels"] = int((tr[..., 3] > 0).sum())
json.dump(RES, open(os.path.join(OUT, "g_main.json"), "w"), indent=1, default=str); L("DONE")
