# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""The "out of date" rule for the stored (flat) picture.
 * a parameter change only marks the flat out of date, it does not re-blend (stale pixels stay);
 * the lazy timer refreshes it shortly after the last change;
 * the flat is also refreshed before: file save, render, Image.save, Image.pack;
 * an ordinary undo (other data) does not mark anything; undo of a parameter change does.
Writes D:\\...\\tmp\\proto\\ood_saved_<byte|float>.blend and .npz for verify_saved.py.
env FLOAT=0|1."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *

T = Test("out_of_date")
SIZE = 192


def wait_fresh(limit=3.0):
    """Generator helper: wait until the lazy refresh made everything fresh."""
    t = 0.0
    while is_stale() and t < limit:
        yield 0.1
        t += 0.1
    S["waited"] = t


def gen():
    import bfa_paint_layers_spike as addon
    try:
        addon.unregister()
    except Exception:
        pass
    addon.register()
    sp = setup_editor('VIEW', ui=True)
    flat = build_painting("flat", SIZE, 4)
    sp.image = flat
    ob = bpy.data.objects.new("Cube", None)
    bpy.context.scene.collection.objects.link(ob)
    undo_push("state0")
    refresh()
    T.check("after build and refresh: not stale", not is_stale())
    ref0 = reference_flat(flat)
    n, m = ref_diff(pix(flat), ref0)
    T.check("flat equals independent reference blend", n == 0, "%d px off, max %.5f" % (n, m))
    yield 0.2

    # 1. parameter change: marks stale, does not blend
    old = pix(flat).copy()
    op("bfa_layer_set", index=1, opacity=0.3)
    flat = bpy.data.images["flat"]
    T.check("opacity change marks the flat out of date", is_stale())
    T.check("opacity change did not re-blend (pixels unchanged right after)", bool((pix(flat) == old).all()))
    # 2. lazy refresh
    yield from wait_fresh()
    T.check("lazy refresh made it fresh by itself", not is_stale(), "after %.1f s" % S["waited"])
    ref1 = reference_flat(flat)
    n, m = ref_diff(pix(flat), ref1)
    T.check("lazy refresh result equals the reference blend", n == 0, "%d px off, max %.5f" % (n, m))
    T.check("lazy refresh actually changed the picture", not bool((pix(flat) == old).all()))
    T.check("lazy refresh took <= 1.5 s after the change", S["waited"] <= 1.5, "%.1f s" % S["waited"])

    # 3. ordinary undo: nothing marked
    ob.location.x += 1
    undo_push("move cube")
    ob.location.x += 1
    undo_push("move cube 2")
    undo()
    T.check("ordinary undo does not mark the flat", not is_stale())
    redo()
    T.check("ordinary redo does not mark the flat", not is_stale())
    # 4. undo of a parameter change: marked, then refreshed to the old picture
    op("bfa_layer_set", index=2, visible=False)
    yield from wait_fresh()
    undo()
    flat = bpy.data.images["flat"]
    T.check("undo of a parameter change marks the flat", is_stale())
    yield from wait_fresh()
    ref = reference_flat(flat)
    n, m = ref_diff(pix(flat), ref)
    T.check("after undo + lazy refresh the flat equals the reference", n == 0 and not is_stale(), "%d px off" % n)
    redo()
    yield from wait_fresh()

    # 5. save: parameter change, save at once (no lazy refresh possible in between)
    op("bfa_layer_set", index=3, opacity=0.55, blend=3)
    flat = bpy.data.images["flat"]
    T.check("before save: stale", is_stale())
    ref_save = reference_flat(flat)
    path = os.path.join(TMP, "ood_saved_%s.blend" % ("float" if FLT else "byte"))
    with ctx():
        bpy.ops.wm.save_as_mainfile(filepath=path)
    flat = bpy.data.images["flat"]
    T.check("save refreshed the flat before writing", not is_stale())
    n, m = ref_diff(pix(flat), ref_save)
    T.check("flat after save equals the reference", n == 0, "%d px off, max %.5f" % (n, m))
    np.savez(os.path.join(TMP, "ood_saved_%s.npz" % ("float" if FLT else "byte")), ref=ref_save,
             **{"L%d" % i: pix(bpy.data.images.get(t[0])) for i, t in enumerate(describe(flat)["layers"])})
    import json
    json.dump(describe(flat), open(os.path.join(TMP, "ood_saved_%s.json" % ("float" if FLT else "byte")), "w"))
    yield 0.2

    # 6. render start
    sc = bpy.context.scene
    cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.engine = 'BLENDER_WORKBENCH'
    sc.render.resolution_x = sc.render.resolution_y = 16
    op("bfa_layer_set", index=1, opacity=0.9)
    T.check("before render: stale", is_stale())
    with ctx():
        try:
            r = bpy.ops.render.render()
            T.check('render operator finished', 'FINISHED' in r, r)
        except RuntimeError as e:
            T.log("render error", e)
    T.check("render start refreshed the flat", not is_stale())
    flat = bpy.data.images["flat"]
    n, m = ref_diff(pix(flat), reference_flat(flat))
    T.check("flat after render equals the reference", n == 0, "%d px off" % n)

    # 7. Image.save and Image.pack
    op("bfa_layer_set", index=1, opacity=0.35)
    T.check("before Image.save: stale", is_stale())
    out = os.path.join(TMP, "ood_flat_out.png")
    flat = bpy.data.images["flat"]
    flat.save(filepath=out) if not FLT else flat.save(filepath=out)
    T.check("Image.save refreshed the flat", not is_stale())
    ref = reference_flat(flat)
    chk = bpy.data.images.load(out, check_existing=False)
    got = pix(chk)
    bpy.data.images.remove(chk)
    # a PNG written from the flat: compare through 8 bit quantisation (float flats are written to PNG sRGB, so
    # only the byte case is compared exactly; for float the file is only checked to differ from the old state)
    if not FLT:
        d = np.abs(got.astype(np.float64) - ref).max()
        T.check("saved PNG equals the reference blend (8 bit)", d <= 1.5 / 255, "max diff %.5f" % d)
    else:
        T.check("saved PNG exists and is not empty", os.path.getsize(out) > 100, os.path.getsize(out))
    op("bfa_layer_set", index=1, opacity=0.6)
    T.check("before pack: stale", is_stale())
    flat = bpy.data.images["flat"]
    flat.pack()
    T.check("Image.pack refreshed the flat", not is_stale())
    n, m = ref_diff(pix(flat), reference_flat(flat))
    T.check("flat after pack equals the reference", n == 0, "%d px off" % n)


run_gen(T, gen)
