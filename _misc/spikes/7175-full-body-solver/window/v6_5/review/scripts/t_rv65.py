"""RV65 (finding 4): the theme colours still reach the pixels on the patch: the hover halo follows object_selected, the dragged joint's halo AND the drag line follow
object_active (the builder's t65 counted the dragged dot core, 47 px; the drag line itself is not drawn in its harness because target_draw is only set by the modal). -- <out>  env PUPPET_CODE"""
import sys, os, json
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_5/tests/p65"))
import numpy as np, bpy, gpu, rv65 as rv, draw65
from mathutils import Matrix
OUT = sys.argv[sys.argv.index("--") + 1]
G = rv.init("steps", OUT); C, R, S, PW = G["C"], G["R"], G["S"], G["PW"]; res = {}
gpu.init(); W, H = 1000, 700; off = gpu.types.GPUOffScreen(W, H)
def render(fn):
    with off.bind():
        fb = gpu.state.active_framebuffer_get(); fb.clear(color=(0.4, 0.4, 0.4, 1)); gpu.matrix.load_matrix(Matrix.Identity(4)); gpu.matrix.load_projection_matrix(Matrix(((2 / W, 0, 0, -1), (0, 2 / H, 0, -1), (0, 0, -1, 0), (0, 0, 0, 1)))); gpu.state.blend_set('ALPHA'); fn(fb); return np.array(fb.read_color(0, 0, W, H, 4, 0, 'UBYTE').to_list(), dtype=np.uint8).reshape(H, W, 4)[..., :3].astype(int)
rv.autokey(False); rv.enter(); PW.tool_sync(); PW.tool_sync(); NM = lambda s: "mixamorig:" + s
area, clock, ctx, VU = draw65.install_real(PW, G, W, H, 1.0); th = bpy.context.preferences.themes[0].view_3d; sel0 = tuple(th.object_selected); act0 = tuple(th.object_active)
def green(im, x, y, r): w = im[int(y) - r:int(y) + r, int(x) - r:int(x) + r]; return int(((w[..., 1] - w[..., 0] > 25) & (w[..., 1] - w[..., 2] > 25)).sum())
def hover_img():
    C.hover = NM("LeftForeArm"); C.jfade.alpha = {}; C.jfade.t_last = None
    def f(fb):
        clock.t += 5; PW._draw_overlay()
        for _ in range(30): clock.t += 0.016; fb.clear(color=(0.4, 0.4, 0.4, 1)); PW._draw_overlay()
    return render(f)
x, y = VU.location_3d_to_region_2d(None, None, C.joint_positions()[S.idx[NM("LeftForeArm")]])
a = hover_img(); th.object_selected = (0.0, 1.0, 0.0); b = hover_img(); th.object_selected = sel0
res["hover_halo_green_px_default_theme"] = green(a, x, y, 14); res["hover_halo_green_px_green_theme"] = green(b, x, y, 14); res["hover_core_pixel"] = b[int(y), int(x)].tolist()
j = S.idx[NM("Head")]; th.object_active = (0.0, 1.0, 0.0); C.hover = None
d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j]); tgt = p0 + np.array([0.18, 0.0, 0.06]); d.move(tgt); d.target_draw = tgt   # the modal sets target_draw; here by hand so the line is drawn
def f(fb): clock.t += 0.016; PW._draw_overlay()
im = render(f); C.end_drag(); th.object_active = act0
hx, hy = VU.location_3d_to_region_2d(None, None, C.joint_positions()[j]); tx, ty = VU.location_3d_to_region_2d(None, None, tgt - R.to_world(d.offP[j]))
res["drag_green_px_whole_image"] = int(((im[..., 1] - im[..., 0] > 25) & (im[..., 1] - im[..., 2] > 25)).sum()); res["drag_green_px_at_dragged_joint"] = green(im, hx, hy, 14); res["drag_green_px_at_cross"] = green(im, tx, ty, 14)
res["pass"] = res["hover_halo_green_px_green_theme"] > 100 and res["hover_halo_green_px_default_theme"] == 0 and res["drag_green_px_at_dragged_joint"] > 100 and res["drag_green_px_whole_image"] > res["drag_green_px_at_dragged_joint"] + 40
json.dump(res, open(os.path.join(OUT, "t_rv65.json"), "w"), indent=1); print("TRV65", res, flush=True)
