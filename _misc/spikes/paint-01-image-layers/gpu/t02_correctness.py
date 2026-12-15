# Is the picture right? Editor shot vs numpy composite of the stack incl. the reference layer.
import sys; sys.path.insert(0, r"D:\bfa_wt\paint-spike\src\_misc\spikes\paint-01-image-layers\gpu")
from harness import *
OUT = os.path.join(TMP, "t02_out.txt"); S["out"] = OUT
W, H = 256, 192
IMB = dict(MIX=0, ADD=1, SUB=2, MUL=3, SCREEN=13, OVERLAY=8, DIFF=18, LIGHTEN=4, DARKEN=5, HARDLIGHT=9, EXCL=19)

def make_layers(flt, seed):
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:H, 0:W]
    specs = [
        # name, blend, opacity, visible, reference, alpha pattern
        ("base", 0, 1.0, 1, 0, "opaque"),
        ("half", 0, 1.0, 1, 0, "halfalpha"),
        ("hidden", 0, 1.0, 0, 0, "opaque"),
        ("ref", 0, 1.0, 1, 1, "checker"),
        ("op50", 0, 0.5, 1, 0, "halfalpha"),
        ("add", IMB["ADD"], 0.8, 1, 0, "stripes"),
        ("mul", IMB["MUL"], 1.0, 1, 0, "stripes2"),
    ]
    out = []
    for i, (name, blend, op, vis, ref, pat) in enumerate(specs):
        col = rng.random((H, W, 3)).astype(np.float32)
        col[:, : W // 3, 0] *= 0.3   # asymmetric content
        if flt: col = col * 2.0       # HDR values above 1
        if pat == "opaque": a = np.ones((H, W), np.float32)
        elif pat == "halfalpha": a = np.where((xx // 8 + yy // 8) % 2 == 0, 0.5, 1.0).astype(np.float32) * (xx > 40)
        elif pat == "checker": a = np.where(((xx // 16) + (yy // 16)) % 2 == 0, 1.0, 0.0).astype(np.float32)
        elif pat == "stripes": a = np.where(yy % 24 < 12, 1.0, 0.25).astype(np.float32)
        else: a = np.where(xx % 32 < 20, 1.0, 0.5).astype(np.float32)
        if flt:
            px = np.concatenate([col * a[..., None], a[..., None]], -1)   # premultiplied
        else:
            col = np.clip(col, 0, 1)
            px = np.concatenate([np.round(col * 255) / 255, np.round(a[..., None] * 255) / 255], -1)  # straight, 8 bit exact
        out.append(dict(name=name, px=px.astype(np.float32), blend=blend, opacity=op, visible=vis, reference=ref))
    return out

def build(flt, name):
    flat = make_img(name, W, H, flt)
    set_color(flat, [0, 0, 0, 0])
    layers = make_layers(flt, 7 if flt else 3)
    build_stack(flat, [dict(name=l["name"], color=[0, 0, 0, 0], opacity=l["opacity"], blend=l["blend"],
                            visible=l["visible"], reference=l["reference"]) for l in layers])
    for i, l in enumerate(layers):
        li = bpy.data.images[flat["bfa_paint"]["layers"]["L%03d" % i]["image"].name]
        li.pixels.foreach_set(l["px"].ravel()); li.update()
    return flat, layers

def s_setup():
    setup_editor('VIEW'); calibrate_start()
def s_zoom(): zoom_one()
def s_calib():
    b = calibrate_finish(); log(OUT, "calibration (diff, dx, dy)", b)

cases = []
def case(flt, mode):
    name = "case_%s_%s" % ("float" if flt else "byte", mode)
    def prep():
        S["space"].mode = mode
        if "flat" not in S or S.get("flt") != flt:
            for im in [i for i in bpy.data.images if i.name.startswith("stk")]: bpy.data.images.remove(im)
            S["flat"], S["layers"] = build(flt, "stk"); S["flt"] = flt
        show(S["flat"]); zoom_one()
    def check():
        flat, layers = S["flat"], S["layers"]
        full = shot(name)
        ox, oy = image_origin(W, H)
        acc = composite(layers, flt, include_reference=True)
        exp = expected_display(acc, flt)
        acc_noref = composite(layers, flt, include_reference=False)
        exp_noref = expected_display(acc_noref, flt)
        best = None
        for dy in range(-1, 4):
            for dx in range(-1, 4):
                q = full[oy + dy: oy + dy + H, ox + dx: ox + dx + W]
                e = np.abs(q[2:-2, 2:-2] - exp[2:-2, 2:-2]).mean()
                if best is None or e < best[0]: best = (e, dx, dy, q)
        p = best[3]; log(OUT, name, "capture offset used", best[1:3])
        d = np.abs(p - exp)[2:-2, 2:-2] * 255; dn = np.abs(p - exp_noref)[2:-2, 2:-2] * 255
        log(OUT, name, "vs composite incl. reference: max %.2f mean %.4f (8bit units)" % (d.max(), d.mean()),
            "| vs flat-without-reference: max %.1f (shows the reference layer is drawn)" % dn.max())
        bad = np.argwhere(d.max(axis=2) > 3)  # interior only (2 px frame excluded: the editor draws an outline)
        log(OUT, name, "pixels off by >3:", len(bad), "of", W * H, "rows", sorted(set(bad[:,0].tolist()))[:10], "cols", sorted(set(bad[:,1].tolist()))[:10])
        if len(bad):
            y, x = bad[0]; log(OUT, name, "first bad", (y, x), "shot", p[y, x], "exp", exp[y, x], "layers", [l["px"][y, x].tolist() for l in layers[:2]])
        save_png(np.concatenate([p, np.ones((H, W, 1))], -1), TMP + "\\" + name + "_shot.png")
        save_png(np.concatenate([np.clip(exp, 0, 1), np.ones((H, W, 1))], -1), TMP + "\\" + name + "_expected.png")
    prep.__name__ = name + "_prep"; check.__name__ = name + "_check"
    cases.extend([prep, check])

for flt in (False, True):
    for mode in ('VIEW', 'PAINT'):
        case(flt, mode)

def s_hide():
    """Visibility toggle and opacity change from Python are visible at once, no CPU flatten."""
    flat = S["flat"]; layers = S["layers"]
    S["space"].mode = 'VIEW'
    flat["bfa_paint"]["layers"]["L001"]["visible"] = 0
    flat["bfa_paint"]["layers"]["L004"]["opacity"] = 0.2
    layers[1]["visible"] = 0; layers[4]["opacity"] = 0.2
    S["area"].tag_redraw()
def s_hide_check():
    full = shot("toggle"); ox, oy = image_origin(W, H); p = full[oy + 1: oy + 1 + H, ox + 1: ox + 1 + W]
    exp = expected_display(composite(S["layers"], True), True)
    d = np.abs(p - exp)[2:-2, 2:-2] * 255
    log(OUT, "float: visibility+opacity edit via custom properties, shown after redraw only: max %.2f mean %.4f" % (d.max(), d.mean()))
    # flat must NOT have been re-blended (no CPU flatten involved)
    fp = pix(S["flat"])
    log(OUT, "flat image alpha mean after the edit (flat untouched => 0.0 since never flattened):", float(fp[..., 3].mean()))

run_steps([s_setup, s_zoom, s_zoom, s_calib] + cases + [s_hide, s_hide_check])
