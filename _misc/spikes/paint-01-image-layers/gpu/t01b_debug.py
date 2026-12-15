import sys; sys.path.insert(0, r"D:\bfa_wt\paint-spike\src\_misc\spikes\paint-01-image-layers\gpu")
from harness import *
OUT = os.path.join(TMP, "t01b_out.txt"); S["out"] = OUT
W, H = 200, 120
rng = np.random.default_rng(1)
def s_setup():
    setup_editor('VIEW')
    img = make_img("plain", W, H, False)
    px = rng.random((H, W, 4)).astype(np.float32); px[..., 3] = 1
    img.pixels.foreach_set(px.ravel()); img.update()
    S["px"] = px; show(img)
def s_zoom(): zoom_one()
def s_req():
    r = S["region"]
    S["cap"] = None
    S["want"] = (0, 0, r.width, r.height)
    S["area"].tag_redraw()
def s_check():
    c = S["cap"]
    log(OUT, "viewport", S.get("vp"))
    log(OUT, "whole region", c.shape, c.min(), c.max(), c.mean(), "region xy", S["region"].x, S["region"].y, "win", S["win"].width, S["win"].height)
    save_png(c, TMP + r"\t01b_cap.png")
    # find the image: search for best match of first row
    px = S["px"]
    ref = px[:8, :8, :3]
    best = None
    for y in range(0, c.shape[0] - 8):
        for x in range(0, c.shape[1] - 8, 1):
            d = np.abs(c[y:y+8, x:x+8, :3] - ref).max()
            if best is None or d < best[0]: best = (d, x, y)
    log(OUT, "best match", best, "expected", image_origin(W, H))
    # try flipped
    ref2 = px[::-1][:8, :8, :3]
    best = None
    for y in range(0, c.shape[0] - 8):
        for x in range(0, c.shape[1] - 8, 1):
            d = np.abs(c[y:y+8, x:x+8, :3] - ref2).max()
            if best is None or d < best[0]: best = (d, x, y)
    log(OUT, "best match flipped", best)
run_steps([s_setup, s_zoom, s_zoom, s_req, s_check])
