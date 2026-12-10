"""Does the stored (flat) picture match what the editor draws on the GPU?
For every case a two layer stack is built (opaque base + a transformed top layer), the editor shows the
stack (GPU path), the screen is captured; then the stack is flattened natively, the flat's pixels are copied
into a PLAIN image (no stack, ordinary drawing), that is shown and captured the same way. The two captures
go through the same colour management, so any difference comes from the flatten or the GPU compositing.
Cases: moved (integer, fractional), scaled down/up, rotated, other size, combined, with Mix and Multiply.
env FLOAT=0|1. Run with --enable-event-simulate. Result thresholds are printed with the numbers."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *
import harness as H

T = Test("flatten_vs_gpu")
W, HH = 256, 192
H.S = S  # share the window/area state


def rnd(w, h, seed):
    rng = np.random.default_rng(seed)
    p = np.round(rng.random((h, w, 4)) * 255) / 255
    p[..., 3] = 1
    return p.astype(np.float32)


def top_pattern(w, h):
    x = np.tile(np.linspace(0, 1, w), (h, 1))
    y = np.tile(np.linspace(0, 1, h)[:, None], (1, w))
    a = np.round(np.clip(0.35 + 0.65 * np.sin(x * 9) ** 2, 0, 1) * 255) / 255   # varying alpha: premult filtering matters
    c = np.stack([x, y, 1 - x, a], -1).astype(np.float32)
    if FLT:
        c[..., :3] *= c[..., 3:4]
    return c


def to_storage(px):
    """Opaque base: straight == premultiplied."""
    return px


CASES = [
    ("integer offset (17,-9)", dict(offset_x=17, offset_y=-9), (128, 128), 0),
    ("fractional offset (10.5,3.25)", dict(offset_x=10.5, offset_y=3.25), (128, 128), 0),
    ("scale 0.5", dict(scale=0.5), (128, 128), 0),
    ("scale 1.7", dict(scale=1.7), (96, 96), 0),
    ("rotation 30 deg", dict(rotation=0.5236), (128, 128), 0),
    ("rotation 90 deg + offset (40,30)", dict(offset_x=40, offset_y=30, rotation=1.5708), (128, 128), 0),
    ("other size 64x48 (no transform)", dict(), (64, 48), 0),
    ("other size 300x40 (wider than flat)", dict(offset_x=-20), (300, 40), 0),
    ("combined: scale 0.8, rot -20 deg, offset (-12.5, 7), size 100x70", dict(scale=0.8, rotation=-0.349, offset_x=-12.5, offset_y=7), (100, 70), 0),
    ("rotation 30 deg, Multiply", dict(rotation=0.5236), (128, 128), 3),
    ("scale 0.5 offset (3.5,0), Add", dict(scale=0.5, offset_x=3.5), (128, 128), 1),
]


def grab(name):
    full = H.shot(name)
    ox, oy = H.image_origin(W, HH)
    dx, dy = S.get("org_delta", (0, 0))
    return full[oy + dy: oy + dy + HH, ox + dx: ox + dx + W]


def gen():
    H.setup_editor('VIEW')   # draw handler and colour settings of the harness (replaces our editor state)
    H.calibrate_start()
    yield 0.5
    H.zoom_one(); yield 0.4
    H.zoom_one(); yield 0.4
    T.log("calibration", H.calibrate_finish())
    for ci, (label, tf, (tw, th), blend) in enumerate(CASES):
        flat = make_img("fs%d" % ci, W, HH)
        set_pix(flat, np.zeros((HH, W, 4), np.float32))
        base = make_img(".fs%d.base" % ci, W, HH)
        top = make_img(".fs%d.top" % ci, tw, th)
        set_pix(base, rnd(W, HH, ci))
        set_pix(top, top_pattern(tw, th))
        if FLT:
            flat.alpha_mode = base.alpha_mode = top.alpha_mode = 'PREMUL'
        g = {"image": top, "name": "top", "visible": 1, "opacity": 0.85, "blend": blend, "locked": 0, "reference": 0}
        g.update(tf)
        flat["bfa_paint"] = {"version": 1, "active": 1, "count": 2, "layers": {
            "L000": {"image": base, "name": "base", "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0},
            "L001": g}}
        flat.use_fake_user = True
        H.show(flat); H.zoom_one()
        yield 0.5
        shot_gpu = grab("fg%d" % ci)
        op("bfa_layers_flatten", flat.name)
        copy = make_img("fc%d" % ci, W, HH)
        set_pix(copy, pix(flat))
        if FLT:
            copy.alpha_mode = 'PREMUL'
        H.show(copy); H.zoom_one()
        yield 0.5
        shot_flat = grab("ff%d" % ci)
        d = np.abs(shot_gpu - shot_flat) * 255
        dm = d.max(axis=2)
        inner = dm[3:-3, 3:-3]
        bad = int((inner > 3).sum())
        T.log("case %-62s max %.1f  mean %.4f  px>3/255: %d of %d  (px>8: %d)" % (
            label + (" [%s]" % ("float" if FLT else "byte")), inner.max(), inner.mean(), bad, inner.size, int((inner > 8).sum())))
        # also: the flat differs from the untransformed picture, i.e. the transform really reached the flat
        base_only = pix(base)
        moved = int((np.abs(pix(flat) - base_only).max(axis=2) > 3 / 255).sum())
        # Edge pixels of rotated/scaled layers can differ by a whole pixel step (coverage decision), so the
        # criterion is the mean (<=1/255) and the share of pixels off by more than 24/255 (<=0.5%).
        big = int((inner > 24).sum())
        T.check("%s: GPU drawing and flatten agree (mean <= 1/255, <= 0.5%% of px off by > 24/255)" % label,
                inner.mean() <= 1.0 and big <= 0.005 * inner.size,
                "max %.1f mean %.4f px>3: %d px>24: %d" % (inner.max(), inner.mean(), bad, big))
        # tight criterion: away from the edges of the layer (a 2 px band around its outline is excluded: a
        # coverage decision there can differ by one pixel) every pixel agrees within 2/255
        cov = (np.abs(pix(flat) - base_only).max(axis=2) > 0)
        def shift_or(m, k, fn):
            out = m.copy()
            for dy in range(-k, k + 1):
                for dx in range(-k, k + 1):
                    out = fn(out, np.roll(np.roll(m, dy, 0), dx, 1))
            return out
        near_edge = shift_or(cov, 2, np.logical_or) & ~shift_or(cov, 2, np.logical_and)
        keep = ~near_edge[3:-3, 3:-3]
        worst = float(inner[keep].max()) if keep.any() else 0.0
        T.check("%s: interior (2 px band at the layer outline excluded) agrees within 2/255" % label, worst <= 2.0,
                "worst %.1f/255 over %d px, %d px excluded" % (worst, int(keep.sum()), int((~keep).sum())))
        T.check("%s: flat contains the layer" % label, moved > 100, "%d px differ from the base alone" % moved)


run_gen(T, gen)
