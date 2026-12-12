"""V65: REAL offscreen GPU renders (gpu.init() + GPUOffScreen in -b) of the real _draw_overlay / marks(): before (PUPPET_CODE = v6_4 code) and after (v6_5 code). -- <out> <kind> <label old|new>
Writes PNGs to tests/out/p65_pics/<label>/ ; compose65.py puts old (left) and new (right) side by side into pictures/"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, gpu, blf, rv65 as rv, draw65
from mathutils import Matrix
A = sys.argv[sys.argv.index("--") + 1:]; OUT, KIND, LAB = A[0], A[1], A[2]
PICS = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_5/tests/out/p65_pics/") + LAB; os.makedirs(PICS, exist_ok=True)
G = rv.init(KIND, OUT); C, R, S, PW = G["C"], G["R"], G["S"], G["PW"]
gpu.init(); W, H = 1000, 700; L = lambda *a: print("PIC65", *a, flush=True)
off = gpu.types.GPUOffScreen(W, H)
def ortho(w, h): return Matrix(((2 / w, 0, 0, -1), (0, 2 / h, 0, -1), (0, 0, -1, 0), (0, 0, 0, 1)))
def render(fn, bg=(0.4, 0.4, 0.4, 1.0)):
    with off.bind():
        fb = gpu.state.active_framebuffer_get(); fb.clear(color=bg)
        with gpu.matrix.push_pop():
            gpu.matrix.load_matrix(Matrix.Identity(4)); gpu.matrix.load_projection_matrix(ortho(W, H)); gpu.state.blend_set('ALPHA'); gpu.state.depth_test_set('NONE'); fn(); gpu.state.blend_set('NONE')
        buf = fb.read_color(0, 0, W, H, 4, 0, 'UBYTE')
    return np.array(buf.to_list(), dtype=np.uint8).reshape(H, W, 4)
def save(arr, name):
    img = bpy.data.images.new(name, arr.shape[1], arr.shape[0], alpha=True); img.pixels = (arr.astype(np.float32) / 255.0).ravel(); img.filepath_raw = os.path.join(PICS, name + ".png"); img.file_format = 'PNG'; img.save(); bpy.data.images.remove(img); L("saved", name)
def crop_zoom(arr, cx, cy, hw, hh, k):
    x0, x1 = int(max(cx - hw, 0)), int(min(cx + hw, W)); y0, y1 = int(max(cy - hh, 0)), int(min(cy + hh, H)); c = arr[y0:y1, x0:x1]; return np.repeat(np.repeat(c, k, axis=0), k, axis=1)
rv.autokey(False); rv.enter(); PW.tool_sync(); PW.tool_sync()
NM = lambda s: "mixamorig:" + s
# the marks: live pin location, recorded pin location, live rotation ring, recorded rotation ring, live lock, recorded lock, hover, drag
PLAN = [("LeftFoot", "PIN_LOC", False), ("RightFoot", "PIN_LOC", True), ("LeftHand", "PIN_ROT", False), ("RightHand", "PIN_ROT", True), ("LeftArm", "LOCK_JOINT", False), ("RightArm", "LOCK_JOINT", True), ("Hips", "PIN_LOC", False), ("Hips", "PIN_ROT", False), ("Hips", "LOCK_JOINT", False)]
fake = []
for jn, what, rec in PLAN:
    C.toggle(NM(jn), what)
    if rec:
        for k in {"PIN_LOC": ("loc",), "PIN_ROT": ("rot",), "LOCK_JOINT": ("stop", "lrot")}[what]: fake.append(dict(jn=NM(jn), kind=k, a=1, b=100, e=100))
C.contacts.cache_list = lambda: fake
J = lambda n: S.idx[NM(n)]
def go(ui, name, hover=None, drag=False, opacity=None, bg=(0.4, 0.4, 0.4, 1.0), steps=24):
    area, clock, ctx, VU = draw65.install_real(PW, G, W, H, ui_scale=ui); wmp = bpy.context.window_manager.puppet_w5; wmp.show_overlay = True
    if opacity is not None and hasattr(wmp, "gizmo_opacity"): wmp.gizmo_opacity = opacity
    C.hover = NM(hover) if hover else None; C.hover_sec = None; C.drag = None
    d = None
    if drag:
        j = J("Head"); d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j]); d.move(p0 + np.array([0.18, 0.0, 0.06]))
    def f():
        fb = gpu.state.active_framebuffer_get(); clock.t += 5.0; PW._draw_overlay()
        for _ in range(steps): clock.t += 0.016; fb.clear(color=bg); PW._draw_overlay()   # one frame per fade step, cleared in between (the fade steps must not pile up in the picture)
    img = render(f, bg)
    if d is not None: C.end_drag()
    return img, VU
for ui in (1.0, 1.5):
    tag = "ui%s" % str(ui).replace(".", "_")
    im, VU = go(ui, "marks", hover=None); save(im, "%s_marks" % tag)
    xy = lambda n: VU.location_3d_to_region_2d(None, None, C.joint_positions()[J(n)])
    # 4x crops: the joint with all marks (Hips: live pin + ring + lock joint), and the left foot (live pin) / right foot (recorded pin); two ui sizes = two crops sets
    for n in ("Hips", "LeftHand", "RightArm"):
        x, y = xy(n); save(crop_zoom(im, x, y, 60, 45, 4), "%s_zoom4_%s" % (tag, n))
    imh, _ = go(ui, "hover", hover="LeftForeArm"); save(imh, "%s_hover" % tag); x, y = xy("LeftForeArm"); save(crop_zoom(imh, x, y, 60, 45, 4), "%s_zoom4_hover" % tag)
    imd, _ = go(ui, "drag", drag=True); save(imd, "%s_drag" % tag); x, y = xy("Head"); save(crop_zoom(imd, x, y, 90, 60, 4), "%s_zoom4_drag" % tag)
if LAB == "new":
    for op in (1.0, 0.5, 0.2):
        im, VU = go(1.0, "op", hover="LeftForeArm", opacity=op); save(im, "opacity_%02d" % int(op * 100))
    wmp = bpy.context.window_manager.puppet_w5; wmp.gizmo_opacity = 1.0
# the marker sheet: the real marks() at 4x and at the real size, live and recorded
STATES = [("pin location", dict(loc=1, rot=None, stop=False, lrot=False)), ("pin rotation", dict(loc=None, rot=1, stop=False, lrot=False)), ("lock stop", dict(loc=None, rot=None, stop=True, lrot=False)), ("lock rotation", dict(loc=None, rot=None, stop=False, lrot=True)), ("all four", dict(loc=1, rot=1, stop=True, lrot=True))]
def sheet():
    for ci, (nm, st) in enumerate(STATES):
        x0 = 130 + ci * 190; blf.size(0, 16); blf.color(0, 1, 1, 1, 1); blf.position(0, x0 - 50, H - 90, 0); blf.draw(0, nm)
        for ri, (rn, rec_) in enumerate((("live", ()), ("recorded", ("loc", "rot", "stop", "lrot")))):
            yy = H - 190 - ri * 150; PW.marks(x0, yy, st, 4.0, None, rec_); PW.marks(x0 + 80, yy, st, 1.35, None, rec_)
            blf.size(0, 14); blf.color(0, 1, 1, 1, 1); blf.position(0, x0 - 50, yy - 62, 0); blf.draw(0, rn)
if hasattr(PW, "_OP"): PW._OP[0] = 1.0
save(render(sheet), "marker_sheet")
L("done")
