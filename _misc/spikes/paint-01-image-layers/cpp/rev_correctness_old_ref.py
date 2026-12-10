# NOTE: reviewer test written against the OLD brush-blend semantics. The "full flatten vs numpy model of IMB blend" lines
# are obsolete since flatten became W3C compositing (see test_blend_reference.py); rect/clip/cycle/width=0 lines still apply.
# Review test: non-uniform content, off-centre non-square rect, several blend modes vs numpy
# reference of Blender's own IMB blend functions, plus a "standard layer compositing" comparison.
import bpy, numpy as np, sys, os

W, H = 97, 61  # odd, non-square
rng = np.random.default_rng(7)
out = []

def log(*a):
    s = "RESULT " + " ".join(str(x) for x in a)
    print(s, flush=True)
    out.append(s)

def new(name, flt):
    return bpy.data.images.new(name, W, H, alpha=True, float_buffer=flt)

def setpx(img, arr):
    img.pixels.foreach_set(arr.astype(np.float32).ravel())
    img.update()

def getpx(img):
    p = np.empty(W * H * 4, dtype=np.float32)
    img.pixels.foreach_get(p)
    return p.reshape(H, W, 4)

def rand_layer(flt, alpha_mode):
    a = rng.random((H, W, 1))
    if alpha_mode == "opaque":
        a[:] = 1.0
    elif alpha_mode == "holes":
        a = np.where(rng.random((H, W, 1)) < 0.4, 0.0, a)
    rgb = rng.random((H, W, 3))
    if flt:
        return np.concatenate([rgb * a, a], axis=2)  # premultiplied for float buffers
    return np.concatenate([rgb, a], axis=2)

# ---- numpy references of IMB blend functions (Blender semantics) ----
def b_mix_byte(d, s):
    t = s[..., 3:4].astype(np.int64); mt = 255 - t
    d = d.astype(np.int64); s = s.astype(np.int64)
    tmp_rgb = mt * d[..., 3:4] * d[..., :3] + t * 255 * s[..., :3]
    tmp_a = mt * d[..., 3:4] + t * 255
    def dr(a, b):  # divide_round_i for non-negative
        return (2 * a + b) // (2 * b)
    safe = np.maximum(tmp_a, 1)
    rgb = dr(tmp_rgb, safe)
    al = dr(tmp_a, 255)
    res = np.concatenate([rgb, al], axis=-1)
    return np.where(t > 0, res, d)

def b_add_byte(d, s):
    t = s[..., 3:4].astype(np.int64); d = d.astype(np.int64); s = s.astype(np.int64)
    rgb = np.minimum((2 * (d[..., :3] * 255 + s[..., :3] * t) + 255) // 510, 255)
    res = np.concatenate([rgb, d[..., 3:4]], axis=-1)
    return np.where(t > 0, res, d)

def b_mul_byte(d, s):
    t = s[..., 3:4].astype(np.int64); mt = 255 - t; d = d.astype(np.int64); s = s.astype(np.int64)
    tmp = mt * d[..., :3] * 255 + t * d[..., :3] * s[..., :3]
    rgb = (2 * tmp + 255 * 255) // (2 * 255 * 255)
    res = np.concatenate([rgb, d[..., 3:4]], axis=-1)
    return np.where(t > 0, res, d)

def b_mix_f(d, s):
    t = s[..., 3:4]
    res = np.concatenate([(1 - t) * d[..., :3] + s[..., :3], (1 - t) * d[..., 3:4] + t], -1)
    return np.where(t != 0, res, d)

def b_add_f(d, s):
    res = np.concatenate([d[..., :3] + s[..., :3] * d[..., 3:4], d[..., 3:4]], -1)
    return np.where(s[..., 3:4] != 0, res, d)

def b_mul_f(d, s):
    t = s[..., 3:4]
    res = np.concatenate([(1 - t) * d[..., :3] + d[..., :3] * s[..., :3] * d[..., 3:4], d[..., 3:4]], -1)
    return np.where(t != 0, res, d)

REF = {(0, False): b_mix_byte, (1, False): b_add_byte, (3, False): b_mul_byte,
       (0, True): b_mix_f, (1, True): b_add_f, (3, True): b_mul_f}

def ref_flatten(layers, flt):
    if flt:
        acc = np.zeros((H, W, 4), np.float32)
        for arr, op, mode in layers:
            acc = REF[(mode, True)](acc, (arr * op).astype(np.float32))
        return acc
    acc = np.zeros((H, W, 4), np.int64)
    for arr, op, mode in layers:
        b = np.round(arr * 255).astype(np.int64)  # the byte values stored
        op256 = int(op * 256 + 0.5)
        if op256 < 256:
            b[..., 3] = (b[..., 3] * op256) >> 8
        acc = REF[(mode, False)](acc, b)
    return acc / 255.0

def build(flat, layers, flt):
    grp = {}
    for i, (arr, op, mode) in enumerate(layers):
        li = new(flat.name + ".L%d" % i, flt)
        setpx(li, arr)
        grp["L%03d" % i] = {"image": li, "visible": 1, "locked": 0, "opacity": float(op), "blend": mode,
                            "reference": 0}
    flat["bfa_paint"] = {"version": 1, "active": len(layers) - 1, "count": len(layers), "layers": grp}

for flt in (False, True):
    tag = "float" if flt else "byte"
    for combo in ([0, 0, 0], [0, 1, 3], [0, 3, 1, 0]):
        layers = [(rand_layer(flt, "holes" if i else "random"), float(rng.uniform(0.3, 1.0)), m)
                  for i, m in enumerate(combo)]
        # byte: quantise the input exactly like Blender will store it
        flat = new("flat_%s_%s" % (tag, "".join(map(str, combo))), flt)
        build(flat, layers, flt)
        if not flt:
            layers = [(np.round(a * 255) / 255.0, op, m) for a, op, m in layers]
        bpy.ops.image.bfa_layers_flatten(image=flat.name)
        got = getpx(flat)
        exp = ref_flatten(layers, flt)
        err = np.abs(got - exp).max()
        log("%s modes=%s full flatten vs numpy model of IMB blend: maxerr=%.5f %s" % (
            tag, combo, err, "PASS" if err <= (1.5 / 255 if not flt else 1e-5) else "FAIL"))

    # Off-centre non-square rectangle, sentinel noise outside, compare to full flatten
    layers = [(rand_layer(flt, "random"), 0.8, 0), (rand_layer(flt, "holes"), 0.6, 0)]
    fa = new("rectA_" + tag, flt); build(fa, layers, flt)
    fb = new("rectB_" + tag, flt); build(fb, layers, flt)
    sentinel = rng.random((H, W, 4)); setpx(fa, sentinel)
    sent = getpx(fa).copy()
    x, y, w, h = 11, 37, 53, 9
    bpy.ops.image.bfa_layers_flatten(image=fa.name, x=x, y=y, width=w, height=h)
    bpy.ops.image.bfa_layers_flatten(image=fb.name)
    A = getpx(fa); B = getpx(fb)
    mask = np.zeros((H, W), bool); mask[y:y + h, x:x + w] = True
    ins = np.abs(A[mask] - B[mask]).max()
    outs = np.abs(A[~mask] - sent[~mask]).max()
    log("%s rect x=%d y=%d w=%d h=%d: inside vs full flatten maxerr=%.5f, outside changed maxerr=%.5f %s" % (
        tag, x, y, w, h, ins, outs, "PASS" if ins < 1e-6 and outs < 1e-6 else "FAIL"))
    # rect partially outside image: clamp
    setpx(fa, sentinel); sent = getpx(fa).copy()
    bpy.ops.image.bfa_layers_flatten(image=fa.name, x=80, y=50, width=500, height=500)
    A = getpx(fa)
    mask = np.zeros((H, W), bool); mask[50:, 80:] = True
    log("%s rect clipped at the image edge: inside err=%.5f outside err=%.5f" % (
        tag, np.abs(A[mask] - B[mask]).max(), np.abs(A[~mask] - sent[~mask]).max()))

    # Semantics: one ADD / MUL layer over a transparent backdrop (bottom layer transparent area)
    for mode, name in ((1, "ADD"), (3, "MULTIPLY"), (13, "SCREEN")):
        base = np.zeros((H, W, 4)); base[:, : W // 2] = [0.5, 0.5, 0.5, 1.0] if not flt else [0.5, 0.5, 0.5, 1.0]
        top = np.zeros((H, W, 4)); top[:] = [0.8, 0.2, 0.2, 1.0]
        fs = new("sem_%s_%s" % (name, tag), flt); build(fs, [(base, 1.0, 0), (top, 1.0, mode)], flt)
        bpy.ops.image.bfa_layers_flatten(image=fs.name)
        P = getpx(fs)
        log("%s %s layer (opaque red-ish) over: opaque grey -> %s ; transparent area -> %s (Krita/PS/W3C would show the layer colour 0.8,0.2,0.2,1 there)" % (
            tag, name, np.round(P[30, 10], 3).tolist(), np.round(P[30, 80], 3).tolist()))

    # Rect with negative x via operator not possible (min 0); zero-size rect = whole image
    fz = new("zero_" + tag, flt); build(fz, [(rand_layer(flt, "random"), 1.0, 0)], flt)
    setpx(fz, np.zeros((H, W, 4)))
    bpy.ops.image.bfa_layers_flatten(image=fz.name, x=5, y=5, width=0, height=7)
    log("%s width=0 rect -> treated as whole image (changed px=%d of %d)" % (
        tag, int((np.abs(getpx(fz)).max(axis=2) > 0).sum()), W * H))

# Flat listed as its own layer + layer that is itself layered (nesting) + cycle
flt = False
a = new("cycA", flt); b = new("cycB", flt)
la = new("cycA.base", flt); setpx(la, np.tile([1, 0, 0, 1], (H, W, 1)))
a["bfa_paint"] = {"version": 1, "active": 1, "count": 2, "layers": {
    "L000": {"image": la}, "L001": {"image": b}}}
b["bfa_paint"] = {"version": 1, "active": 0, "count": 2, "layers": {
    "L000": {"image": a}, "L001": {"image": b}}}
try:
    bpy.ops.image.bfa_layers_flatten(image="cycA")
    bpy.ops.image.bfa_layers_flatten(image="cycB")
    log("cycle A<->B and B lists itself: no hang/crash; A=%s B=%s" % (
        np.round(getpx(a)[0, 0], 3).tolist(), np.round(getpx(b)[0, 0], 3).tolist()))
except Exception as e:
    log("cycle test exception", repr(e))

with open(os.environ.get("REVIEW_OUT", "rev_correctness_out.txt"), "w") as f:
    f.write("\n".join(out) + "\n")
