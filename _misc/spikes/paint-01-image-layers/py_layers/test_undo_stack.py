# Item 7 part 2: global undo with a real layer stack (needs the add-on). Bisects what makes layer pixels vanish.
import os, sys
import numpy as np
import bpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import load_addon
load_addon.load()
from bfa_paint_layers_spike import stack, ops

N = 16


def pat(seed):
    a = np.random.default_rng(seed).random((N, N, 4), dtype=np.float32); a[..., 3] = 1
    return a


def mk(variant):
    """variant keys: float, pack (pack layers), sync (mirror built), alpha (alpha_mode set by add-on)."""
    f = bpy.data.images.new("U", N, N, alpha=True, float_buffer=variant.get("float", False))
    stack.make_layered(f)
    exp = {}
    for i in range(3):
        L = stack.layer(f, 0) if i == 0 else stack.add_layer(f, "L%d" % i)
        stack.set_pixels(L.image, pat(i)); exp[L.image.name] = pat(i)
    if variant.get("pack"):
        stack.pack_all(f)
    if variant.get("file"):
        for L in stack.layers(f):
            im = L.image
            im.filepath_raw = os.path.join(r"D:\bfa_wt\paint-spike\tmp\py_layers", "us_%s.%s" % (im.name, "exr" if im.is_float else "png"))
            im.file_format = 'OPEN_EXR' if im.is_float else 'PNG'
            im.save()
    if variant.get("sync"):
        ops._state["flat"] = f.name; ops._state["sig"] = None; ops.sync(force=True)
    return f, exp


def verdict(exp):
    out = []
    for n, a in exp.items():
        im = bpy.data.images.get(n)
        if im is None:
            out.append("gone"); continue
        b = np.empty(N * N * 4, np.float32); im.pixels.foreach_get(b); b = b.reshape(N, N, 4)
        out.append("kept" if np.allclose(a, b, atol=3e-3) else "BLACK" if np.allclose(b[..., :3], 0) else "changed")
    return out


ACTIONS = {
    "unrelated image created": lambda: bpy.data.images.new("unrelated", 4, 4),
    "opacity edit (custom prop)": lambda: stack.layer(bpy.data.images["U"], 1).set(opacity=0.5),
    "bfa_pl.new operator": lambda: bpy.ops.bfa_pl.new(),
}
VARIANTS = [
    ("unpacked byte, no mirror", {}),
    ("unpacked byte, mirror built", {"sync": True}),
    ("unpacked float", {"float": True}),
    ("packed byte (clean)", {"pack": True}),
    ("packed float (clean)", {"pack": True, "float": True}),
    ("saved to external files byte", {"file": True}),
    ("saved to external files float", {"file": True, "float": True}),
]
print("APP", bpy.app.version_string)
for vn, v in VARIANTS:
    res = []
    for an, act in ACTIONS.items():
        bpy.ops.wm.read_homefile(use_empty=True)
        f, exp = mk(v)
        ops._state["flat"] = f.name
        bpy.ops.ed.undo_push(message="base")
        act()
        bpy.ops.ed.undo_push(message=an)
        bpy.ops.ed.undo()
        res.append((an, verdict(exp)))
    print("UNDOSTACK> %-32s" % vn, "; ".join("%s: %s" % (a, ",".join(r)) for a, r in res), flush=True)
