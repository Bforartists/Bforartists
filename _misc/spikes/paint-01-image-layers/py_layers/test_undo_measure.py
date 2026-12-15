# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Item 7 (measure, not fix): which image states lose their Python-written pixels in a global undo?
# NOTE: expected values come from the source arrays; reading an image back before the undo (gp()) changes the outcome!
# Plain bpy only (no add-on needed), so it runs in Bforartists and in vanilla Blender:
#   bforartists.exe --factory-startup -b --python test_undo_measure.py
#   blender.exe     --factory-startup -b --python test_undo_measure.py
import os, sys
import numpy as np
import bpy

TMP = r"D:\bfa_wt\paint-spike\tmp\py_layers"
os.makedirs(TMP, exist_ok=True)
N = 16


def pat(seed):
    a = np.random.default_rng(seed).random((N, N, 4), dtype=np.float32)
    a[..., 3] = 1
    return a


def gp(im):
    a = np.empty(N * N * 4, np.float32)
    im.pixels.foreach_get(a)
    return a.reshape(N, N, 4)


def sp(im, a):
    im.pixels.foreach_set(np.ascontiguousarray(a).ravel())
    im.update()


HOLDER = None


def keep(im, how):
    """How the image is kept alive: fake user, an ID property pointer on a holder image (the layer-stack
    case), or a material texture node."""
    global HOLDER
    if how == "fake":
        im.use_fake_user = True
    elif how == "idprop":
        if HOLDER is None or bpy.data.images.get("holder") is None:
            HOLDER = bpy.data.images.new("holder", 4, 4); HOLDER.use_fake_user = True
        HOLDER[im.name] = im
    elif how == "material":
        if bpy.data.materials.get("m") is None:
            m = bpy.data.materials.new("m"); m.use_fake_user = True; m.use_nodes = True
        m = bpy.data.materials["m"]
        n = m.node_tree.nodes.new("ShaderNodeTexImage"); n.image = im


def build(how="fake"):
    """One image per state, name -> expected pixels."""
    global HOLDER
    HOLDER = None
    exp = {}
    for fl in (False, True):
        t = "float" if fl else "byte"
        mk = lambda n: bpy.data.images.new(n, N, N, alpha=True, float_buffer=fl)
        # 1 generated, painted from Python, never packed (what stroke-painted layers are before a save)
        im = mk("gen_unpacked_%s" % t); keep(im, how); sp(im, pat(1)); exp[im.name] = pat(1)
        # 2 generated, painted, packed (clean)
        im = mk("packed_clean_%s" % t); keep(im, how); sp(im, pat(2)); im.pack(); exp[im.name] = pat(2)
        # 3 packed, then painted again (dirty since pack)
        im = mk("packed_dirty_%s" % t); keep(im, how); sp(im, pat(3)); im.pack(); sp(im, pat(4)); exp[im.name] = pat(4)
        # 4 saved to an external file, then painted again in memory (unsaved edit)
        im = mk("file_dirty_%s" % t); keep(im, how); sp(im, pat(5))
        im.filepath_raw = os.path.join(TMP, "um_%s.%s" % (t, "exr" if fl else "png"))
        im.file_format = 'OPEN_EXR' if fl else 'PNG'
        im.save(); sp(im, pat(6)); exp[im.name] = pat(6)
        # 5 external file, untouched since save (clean)
        im = mk("file_clean_%s" % t); keep(im, how); sp(im, pat(7))
        im.filepath_raw = os.path.join(TMP, "um2_%s.%s" % (t, "exr" if fl else "png"))
        im.file_format = 'OPEN_EXR' if fl else 'PNG'
        im.save(); exp[im.name] = pat(7)
    return exp


def verdict(exp):
    out = {}
    for n, a in exp.items():
        im = bpy.data.images.get(n)
        if im is None:
            out[n] = "image gone"
            continue
        b = gp(im)
        out[n] = "kept" if np.allclose(a, b, atol=3e-3) else ("black" if np.allclose(b[..., :3], 0) else "changed")
    return out


CASES = {
    "create an unrelated image": lambda: bpy.data.images.new("unrelated", 4, 4),
    "edit a custom property on an image": lambda: bpy.data.images["gen_unpacked_byte"].__setitem__("x", 1),
    "change an unrelated scene value": lambda: setattr(bpy.context.scene, "frame_current", 7),
}
if hasattr(bpy.types, "WM_OT_context_toggle"):
    pass

print("APP", bpy.app.version_string, flush=True)
rows = {}
HOW = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "fake"
print("UNDO> images are kept alive by:", HOW)
for case, fn in CASES.items():
    bpy.ops.wm.read_homefile(use_empty=True)
    exp = build(HOW)
    bpy.ops.ed.undo_push(message="base")
    fn()
    bpy.ops.ed.undo_push(message=case)
    try:
        bpy.ops.ed.undo()
    except RuntimeError as e:
        print("UNDO failed", case, str(e).strip().splitlines()[-1])
        continue
    rows[case] = verdict(exp)
    print("UNDO> after undo of '%s':" % case, flush=True)
    for n, v in rows[case].items():
        print("UNDO>   %-24s %s" % (n, v), flush=True)
# redo then undo again: are pixels back after redo?
bpy.ops.wm.read_homefile(use_empty=True)
exp = build(HOW)
bpy.ops.ed.undo_push(message="base")
bpy.data.images.new("unrelated", 4, 4)
bpy.ops.ed.undo_push(message="new")
bpy.ops.ed.undo(); bpy.ops.ed.redo()
print("UNDO> after undo + redo:", {n: v for n, v in verdict(exp).items() if v != "kept"} or "all kept", flush=True)
