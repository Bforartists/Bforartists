import sys; sys.path.insert(0, r"D:\bfa_wt\paint-spike\src\_misc\spikes\paint-01-image-layers\gpu")
from harness import *
OUT = os.path.join(TMP, "t01c_out.txt"); S["out"] = OUT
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
    r = S["region"]; S["cap"] = None
    S["want"] = (0, 0, r.width, r.height); S["area"].tag_redraw()
def s_shot():
    c = S["cap"]; ox, oy = image_origin(W, H)
    log(OUT, "handler cap inside rect", c[oy+10, ox+10], c[oy+60, ox+100], "alpha mean", c[...,3].mean())
    with ctx():
        r = bpy.ops.screen.screenshot_area(filepath=TMP + r"\t01c_shot.png")
    log(OUT, "screenshot_area", r)
def s_check():
    im = bpy.data.images.load(TMP + r"\t01c_shot.png")
    log(OUT, "shot size", im.size[:], "area", S["area"].width, S["area"].height, "region", S["region"].x, S["region"].y)
    p = pix(im)
    ox, oy = image_origin(W, H)
    r = S["region"]
    log(OUT, "origin", ox, oy)
    ref = S["px"][:6, :6, :3]
    best = None
    for y in range(oy - 80, oy + 80):
        for x in range(ox - 80, ox + 80):
            d = np.abs(p[y:y+6, x:x+6, :3] - ref).max()
            if best is None or d < best[0]: best = (float(d), x, y)
    log(OUT, "best match", best, "area xy", S["area"].x, S["area"].y)
    sub = p[oy + r.y - S["area"].y: oy + r.y - S["area"].y + H, ox + r.x - S["area"].x: ox + r.x - S["area"].x + W, :3]
    d = np.abs(sub - S["px"][..., :3]) * 255
    log(OUT, "screenshot vs image diff max", d.max(), "mean", d.mean())
run_steps([s_setup, s_zoom, s_zoom, s_req, s_shot, s_check])
