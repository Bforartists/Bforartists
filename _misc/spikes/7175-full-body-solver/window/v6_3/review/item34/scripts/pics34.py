"""REVIEW v6.3 item 4.4: REAL offscreen GPU renders (gpu.init() + GPUOffScreen in -b) of the real draw callback and of the marker sheet. -- <out> <kind> <label old|new> """
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, gpu, blf, rv, draw34h
from mathutils import Matrix
A = sys.argv[sys.argv.index("--") + 1:]; OUT, KIND, LAB = A[0], A[1], A[2]
PICS = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/review/item34/pictures")
G = rv.init(KIND, OUT); C, R, S, PW, V60 = G["C"], G["R"], G["S"], G["PW"], G["V60"]
gpu.init(); W, H = 1000, 700
area, clock, ctx, VU = draw34h.install_real(PW, G, W, H); bpy.context.window_manager.puppet_w5.show_overlay = True
off = gpu.types.GPUOffScreen(W, H); L = lambda *a: print("PIC34", *a, flush=True)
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
if os.environ.get("MRK_PRIME"): C.hover = S.names[3]; clock.t += 1; PW._draw_overlay_dummy = None
rv.autokey(False); rv.enter(); PW.tool_sync(); PW.tool_sync()
loc = [c for c in C.contacts.read() if c["kind"] == "loc"]; c0 = loc[0]; jn = c0["jn"]; a, e = c0["a"], c0["e"]; j = S.idx[jn]
def overlay(hover=None, fade_steps=0):
    def f():
        C.hover = hover; C.hover_fade.clear() if hasattr(C.hover_fade, "clear") else None; clock.t += 1.0; PW._draw_overlay()   # first draw: fade starts at 0 (new code) / 74 % (old)
        for _ in range(fade_steps): clock.t += 0.016; PW._draw_overlay()
    return f
def prime():   # old code raises KeyError at the very first draw: one hover draw first so the old overlay can draw at all
    C.hover = S.names[3]; clock.t += 1; PW._draw_overlay(); C.hover = None; C.hover_fade.get("a", {}).clear(); C._draw_err = None
with off.bind(): pass
def jxy(): return VU.location_3d_to_region_2d(None, None, C.joint_positions()[j])
# 1: inside the contact, hover on the joint with the fade at 50 %
rv.at(a + 2); PW.tool_sync(); PW.tool_sync()
def draw_inside():
    prime() if LAB == "old" else None
    C.hover = jn; C.hover_fade.get("a", {}).clear(); clock.t += 1.0; PW._draw_overlay()
    for _ in range(4): clock.t += 0.016; PW._draw_overlay()   # about 50 % of the 135 ms fade
im1 = render(draw_inside); x, y = jxy(); save(im1, "p34_%s_overlay_inside_contact_hover50" % LAB); save(crop_zoom(im1, x, y, 130, 90, 4), "p34_%s_zoom_inside_contact_hover50" % LAB)
# marker pixel colours at the joint (what the GPU really drew): the sampled pixel 4 px left of the joint centre is on the pin disc edge; the centre pixel is the disc
px = im1[int(y), int(x)][:3].tolist(); L("pixel at joint centre (inside contact, hover 50%)", px)
# 2: outside, timeless pin
rv.at(e + 4); C.toggle(jn, "PIN_LOC"); PW.tool_sync(); PW.tool_sync()
def draw_out():
    prime() if LAB == "old" else None
    C.hover = None; clock.t += 1.0; PW._draw_overlay()
im2 = render(draw_out); x, y = jxy(); save(im2, "p34_%s_overlay_outside_timeless_pin" % LAB); save(crop_zoom(im2, x, y, 130, 90, 4), "p34_%s_zoom_outside_timeless_pin" % LAB); L("pixel at joint centre (outside, timeless pin)", im2[int(y), int(x)][:3].tolist())
C.toggle(jn, "CLEAR_JOINT")
# 3: the marker sheet (the real marks() at 4 x, three backgrounds side by side by running three renders)
STATES = [("pin location", dict(loc=1, rot=None, stop=False, lrot=False), "loc"), ("pin rotation", dict(loc=None, rot=1, stop=False, lrot=False), "rot"), ("lock stop", dict(loc=None, rot=None, stop=True, lrot=False), "stop"), ("lock rotation", dict(loc=None, rot=None, stop=False, lrot=True), "lrot"),
          ("all four", dict(loc=1, rot=1, stop=True, lrot=True), None)]
def sheet(bgname):
    def f():
        blf.size(0, 20); blf.color(0, 1, 1, 1, 1); blf.position(0, 20, H - 34, 0); blf.draw(0, "DRAWN BY THE REAL marks() ON THE GPU (offscreen render), code: %s, background: %s" % (LAB, bgname))
        for ci, (nm, st, k) in enumerate(STATES):
            x0 = 130 + ci * 190
            blf.size(0, 16); blf.color(0, 1, 1, 1, 1); blf.position(0, x0 - 50, H - 90, 0); blf.draw(0, nm)
            for ri, (rn, rec_) in enumerate((("live", ()), ("recorded", ("loc", "rot", "stop", "lrot")))):
                yy = H - 190 - ri * 150
                PW.marks(x0, yy, st, 4.0, None, rec_)                                   # big
                PW.marks(x0 + 80, yy, st, 1.35, None, rec_)                             # the real size (UI scale 1)
                blf.size(0, 14); blf.color(0, 1, 1, 1, 1); blf.position(0, x0 - 50, yy - 62, 0); blf.draw(0, rn)
        blf.size(0, 14); blf.position(0, 20, 30, 0); blf.draw(0, "colours: " + "  ".join("%s=%s" % (k, tuple(round(c, 2) for c in v[:3])) for k, v in list(PW.MARK_COLORS.items())[:6]))
    return f
for bgn, bg in (("default theme view #666666", (0.4, 0.4, 0.4, 1)), ("dark #333333", (0.2, 0.2, 0.2, 1)), ("light #bbbbbb", (0.73, 0.73, 0.73, 1))):
    save(render(sheet(bgn), bg), "p34_%s_marker_sheet_%s" % (LAB, bgn.split("#")[-1][:6]))
L("done")
