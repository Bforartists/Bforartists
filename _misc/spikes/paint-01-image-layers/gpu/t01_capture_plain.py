# Verify the capture on a plain (non layered) image first.
import sys; sys.path.insert(0, r"D:\bfa_wt\paint-spike\src\_misc\spikes\paint-01-image-layers\gpu")
from harness import *
OUT = os.path.join(TMP, "t01_out.txt"); S["out"] = OUT
W, H = 200, 120
rng = np.random.default_rng(1)
def s_setup():
    setup_editor('VIEW')
    img = make_img("plain", W, H, False)
    px = rng.random((H, W, 4)).astype(np.float32); px[..., 3] = 1
    img.pixels.foreach_set(px.ravel()); img.update()
    S["px"] = px; show(img)
def s_zoom(): zoom_one()
def s_req(): request_capture(W, H)
def s_check():
    c = S["cap"]
    log(OUT, "capture shape", None if c is None else c.shape, "region", S["region"].width, S["region"].height, "origin", image_origin(W, H))
    if c is not None and c.shape[:2] == (H, W):
        d = np.abs(c[..., :3] - S["px"][..., :3]) * 255
        log(OUT, "plain byte image: max diff (8bit units)", d.max(), "mean", d.mean())
run_steps([s_setup, s_zoom, s_zoom, s_req, s_check])
