# W3C compositing reference (source-over + separable blend) vs the C++ flatten, random content with holes.
import bpy, numpy as np, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import make_img
W, H = 97, 61
rng = np.random.default_rng(11)
res = []

def B(mode, cb, cs):
    if mode == 1: return cb + cs   # ADAPTED (blend clamp defect fix): add/subtract no longer clamp
    if mode == 2: return cb - cs
    if mode == 3: return cb * cs
    if mode == 4: return np.maximum(cb, cs)
    if mode == 5: return np.minimum(cb, cs)
    if mode == 13: return cb + cs - cb * cs
    if mode == 8: return np.where(cb <= 0.5, 2 * cb * cs, cs + (2 * cb - 1) - cs * (2 * cb - 1))
    if mode == 9: return np.where(cs <= 0.5, 2 * cb * cs, cb + (2 * cs - 1) - cb * (2 * cs - 1))
    if mode == 18: return np.abs(cb - cs)
    if mode == 19: return cb + cs - 2 * cb * cs
    return cs

def ref(layers, flt):
    acc = np.zeros((H, W, 4))  # premultiplied
    for arr, op, mode in layers:
        a = arr[..., 3:4]; c = arr[..., :3]
        if flt:  # arr premultiplied rgb
            cs = np.where(a > 0, c / np.maximum(a, 1e-12), 0); ps = c * op
        else:
            cs = c; ps = c * a * op
        as_ = a * op
        ab = acc[..., 3:4]; pb = acc[..., :3]
        if mode in (0,) or mode not in (1,2,3,4,5,8,9,13,18,19):
            pr = ps + (1 - as_) * pb
        else:
            cb = np.where(ab > 0, pb / np.maximum(ab, 1e-12), 0)
            if mode in (8, 9, 13, 19):   # ADAPTED: only these need operands in 0..1
                cb = np.clip(cb, 0, 1); cs_b = np.clip(cs, 0, 1)
            else:
                cs_b = cs
            pr = (1 - as_) * pb + (1 - ab) * ps + as_ * ab * B(mode, cb, cs_b)
        ar = as_ + ab - as_ * ab
        acc = np.concatenate([pr, ar], -1)
    if flt:
        return acc
    out = np.where(acc[..., 3:4] > 0, acc[..., :3] / np.maximum(acc[..., 3:4], 1e-12), 0)
    out = np.clip(out, 0, 1)   # ADAPTED: the byte store clamps; the accumulator itself is unclamped
    return np.concatenate([out, acc[..., 3:4]], -1)

def rand_layer(flt):
    a = rng.random((H, W, 1)); a = np.where(rng.random((H, W, 1)) < 0.35, 0, a)
    a = np.where(rng.random((H, W, 1)) < 0.2, 1, a)
    rgb = rng.random((H, W, 3))
    return np.concatenate([rgb * a if flt else rgb, a], -1)

def getpx(img):
    p = np.empty(W * H * 4, np.float32); img.pixels.foreach_get(p); return p.reshape(H, W, 4)

n = 0
for flt in (False, True):
    for mode in (0, 1, 2, 3, 4, 5, 8, 9, 13, 18, 19, 20):  # 20 (HUE) unimplemented -> composites as MIX
        n += 1
        layers = [(rand_layer(flt), 1.0, 0), (rand_layer(flt), float(rng.uniform(.4, 1)), mode), (rand_layer(flt), float(rng.uniform(.4, 1)), 0), (rand_layer(flt), float(rng.uniform(.4, 1)), mode)]
        flat = make_img("fl%d" % n, W, H, flt); grp = {}
        q = []
        for i, (arr, op, m) in enumerate(layers):
            li = make_img("fl%d.%d" % (n, i), W, H, flt)
            li.pixels.foreach_set(arr.astype(np.float32).ravel()); li.update()
            q.append((getpx(li).astype(np.float64), op, m))  # what Blender really stored
            grp["L%03d" % i] = {"image": li, "visible": 1, "locked": 0, "opacity": float(op), "blend": m, "reference": 0}
        flat["bfa_paint"] = {"version": 1, "active": 3, "count": 4, "layers": grp}
        bpy.ops.image.bfa_layers_flatten(image=flat.name)
        got = getpx(flat); exp = ref(q, flt)
        err = np.abs(got - exp).max(); tol = 1.01 / 255 if not flt else 3e-5
        res.append(("%s mode=%d" % ("float" if flt else "byte", mode), err <= tol, err))
        # rectangle equals full flatten inside
        sent = rng.random((H, W, 4)).astype(np.float32); flat.pixels.foreach_set(sent.ravel()); flat.update()
        s0 = getpx(flat).copy()
        bpy.ops.image.bfa_layers_flatten(image=flat.name, x=11, y=7, width=40, height=30)
        r = getpx(flat)
        inside = np.abs(r[7:37, 11:51] - got[7:37, 11:51]).max()
        m = np.ones((H, W), bool); m[7:37, 11:51] = False
        outside = np.abs(r[m] - s0[m]).max()
        res.append(("%s mode=%d rect" % ("float" if flt else "byte", mode), inside < 1e-6 and outside < 1e-6, max(inside, outside)))

# the reviewer's semantic check: ADD/MUL/SCREEN layer over a transparent area shows the layer colour
for flt in (False, True):
    for mode, name in ((1, "ADD"), (3, "MULTIPLY"), (13, "SCREEN")):
        f = make_img("sem%s%d" % (name, flt), W, H, flt)
        base = np.zeros((H, W, 4)); base[:, :W // 2] = [.5, .5, .5, 1]
        top = np.tile([.8, .2, .2, 1.0], (H, W, 1))
        ls = []
        for i, arr in enumerate((base, top)):
            li = make_img("sem%s%d.%d" % (name, flt, i), W, H, flt); li.pixels.foreach_set(arr.astype(np.float32).ravel()); li.update(); ls.append(li)
        f["bfa_paint"] = {"version": 1, "active": 1, "count": 2, "layers": {"L000": {"image": ls[0], "blend": 0}, "L001": {"image": ls[1], "blend": mode}}}
        bpy.ops.image.bfa_layers_flatten(image=f.name)
        p = getpx(f)[30, 80]
        res.append(("%s %s over transparent shows layer colour" % ("float" if flt else "byte", name), np.abs(p - [.8, .2, .2, 1]).max() < 0.01, p.tolist()))
for name, ok, e in res:
    print("RESULT %-55s %s %s" % (name, "PASS" if ok else "FAIL", e))
print("RESULT SUMMARY %d/%d pass" % (sum(1 for r in res if r[1]), len(res)))
