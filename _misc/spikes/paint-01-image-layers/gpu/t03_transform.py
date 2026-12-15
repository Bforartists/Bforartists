# GPU-only layer transform keys: offset_x/offset_y, rotation (scale checked by size).
import sys; sys.path.insert(0, r"D:\bfa_wt\paint-spike\src\_misc\spikes\paint-01-image-layers\gpu")
from harness import *
OUT = os.path.join(TMP, "t03_out.txt"); S["out"] = OUT
W, H = 256, 192
rng = np.random.default_rng(11)
def mk(name, w, h, px):
    im = make_img(name, w, h, False); im.pixels.foreach_set(px.ravel().astype(np.float32)); im.update(); return im
def rnd(w, h):
    p = np.round(rng.random((h, w, 4)) * 255) / 255; p[..., 3] = 1; return p
def s_setup():
    setup_editor('VIEW'); calibrate_start()
def s_calib():
    log(OUT, "calibration", calibrate_finish())
    flat = make_img("tf", W, H, False); set_color(flat, [0, 0, 0, 1])
    S["base"] = rnd(W, H); S["top"] = rnd(128, 128); S["top"][:, :, :3] = np.round(np.stack([np.tile(np.linspace(0, 1, 128), (128, 1)), np.tile(np.linspace(0, 1, 128)[:, None], (1, 128)), np.zeros((128, 128))], -1) * 255) / 255
    b = mk("tf.base", W, H, S["base"]); t = mk("tf.top", 128, 128, S["top"])
    flat["bfa_paint"] = {"version": 1, "active": 1, "count": 2, "layers": {
        "L000": {"image": b, "visible": 1, "opacity": 1.0, "blend": 0},
        "L001": {"image": t, "visible": 1, "opacity": 1.0, "blend": 0}}}
    S["flat"] = flat; show(flat); zoom_one()
def grab(name):
    full = shot(name); ox, oy = image_origin(W, H)
    return full[oy + 1: oy + 1 + H, ox + 1: ox + 1 + W]
def expect(top, ox, oy):
    e = S["base"][..., :3].copy()
    h, w = top.shape[:2]
    for y in range(h):
        yy = y + oy
        if 0 <= yy < H:
            x0 = max(0, ox); x1 = min(W, ox + w)
            if x1 > x0: e[yy, x0:x1] = top[y, x0 - ox: x1 - ox, :3]
    return e
def check(name, e, p):
    d = np.abs(p - e)[2:-2, 2:-2] * 255
    log(OUT, name, "max %.2f mean %.4f (8bit units), pixels >3: %d" % (d.max(), d.mean(), int((d.max(axis=2) > 3).sum())))
def s_zero_set():
    g = S["flat"]["bfa_paint"]["layers"]["L001"]; g["offset_x"] = 0; g["offset_y"] = 0; S["area"].tag_redraw()
def s_zero_chk(): check("offset (0,0), 128x128 layer", expect(S["top"], 0, 0), grab("tf_zero"))
def s_off_set():
    g = S["flat"]["bfa_paint"]["layers"]["L001"]; g["offset_x"] = 17; g["offset_y"] = -9; S["area"].tag_redraw()
def s_off_chk():
    p = grab("tf_off"); e = expect(S["top"], 17, -9)
    check("offset (17,-9)", e, p)
    save_png(np.concatenate([p, np.ones((H, W, 1))], -1), TMP + "\\tf_off_crop.png")
    save_png(np.concatenate([e, np.ones((H, W, 1))], -1), TMP + "\\tf_off_exp.png")
def s_rot_set():
    g = S["flat"]["bfa_paint"]["layers"]["L001"]; g["offset_x"] = 40; g["offset_y"] = 30; g["rotation"] = float(np.pi / 2); S["area"].tag_redraw()
def s_rot_chk():
    p = grab("tf_rot")
    save_png(np.concatenate([p, np.ones((H, W, 1))], -1), TMP + "\\tf_rot_crop.png")
    # positive rotation is counter-clockwise on screen (verified by eye on a red/green gradient); with row 0 at the bottom that equals np.rot90(k=3)
    for k in (3,):
        check("rotation +90deg (CCW, y up) + offset (40,30) vs np.rot90 k=%d" % k, expect(np.rot90(S["top"], k), 40, 30), p)
def s_scale_set():
    g = S["flat"]["bfa_paint"]["layers"]["L001"]; g["offset_x"] = 0; g["offset_y"] = 0; g["rotation"] = 0.0; g["scale"] = 0.5; S["area"].tag_redraw()
def s_scale_chk():
    p = grab("tf_scale")
    # scale 0.5 about the layer centre (64,64): occupies x,y in [32,96); expect base outside, a smooth shrink inside
    e = S["base"][..., :3]
    out = np.abs(p - e)[2:-2, 2:-2].max(axis=2) * 255
    inside = np.zeros((H, W), bool); inside[32:96, 32:96] = True
    log(OUT, "scale 0.5: outside the 64x64 box max diff %.2f; inside differs from base in %d of %d px" % (out[~inside[2:-2, 2:-2]].max(), int((out[inside[2:-2, 2:-2]] > 3).sum()), 64 * 64))
    save_png(np.concatenate([p, np.ones((H, W, 1))], -1), TMP + "\\tf_scale_shot.png")
run_steps([s_setup, lambda: zoom_one(), lambda: zoom_one(), s_calib, lambda: zoom_one(), s_zero_set, s_zero_chk, s_off_set, s_off_chk, s_rot_set, s_rot_chk, s_scale_set, s_scale_chk])
