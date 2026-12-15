# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Background mode, no Python add-on: save keeps layers and the flat (the native SAVE_PRE packs), and a
stale flat in a file is detected on load.
 1. native operators build a painting, layer pixels written by Python, save_as_mainfile, reload in a
    second process: every layer image and the flat are packed and hold the pixels.
 2. the stack is changed (opacity, by a property write) without refreshing the flat and written with bpy.data.libraries.write,
    which has no save hook: after load the stored signature does not match, the flat is re-blended.
 3. control: the same without the change: the flat is trusted (not stale, pixels as stored).
Run:  bforartists.exe -b --factory-startup --python test_save_no_addon.py   (it starts the reload processes)
env FLOAT=0|1.
"""
import bpy, numpy as np, os, sys, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcommon
from pcommon import FLT, Test, pix, reference_flat, ref_diff, describe, TMP

STEP = os.environ.get("STEP", "0")
TAG = "float" if FLT else "byte"
P1 = os.path.join(TMP, "save_no_addon_%s.blend" % TAG)
P2 = os.path.join(TMP, "stale_flat_%s.blend" % TAG)
P3 = os.path.join(TMP, "fresh_flat_%s.blend" % TAG)
P4 = os.path.join(TMP, "repacked_flat_%s.blend" % TAG)
NPZ = os.path.join(TMP, "save_no_addon_%s.npz" % TAG)


def stale():
    return 'FINISHED' in bpy.ops.image.bfa_layers_refresh(check_only=True)


def make(opacity_after_write=None):
    flat = bpy.data.images.new("flat", 64, 48, alpha=True, float_buffer=FLT)
    if FLT:
        flat.alpha_mode = 'PREMUL'      # as the Paint Over code does: float buffers are premultiplied
    flat.pixels.foreach_set(pcommon.gradient(64, 48).ravel())
    bpy.ops.image.bfa_make_layered(image="flat")
    bpy.ops.image.bfa_layer_new(image="flat")
    bpy.ops.image.bfa_layer_new(image="flat")
    names = [flat["bfa_paint"]["layers"]["L%03d" % i]["image"].name for i in range(3)]
    pcommon.set_pix(bpy.data.images[names[1]], pcommon.random_layer(64, 48, 11))
    pcommon.set_pix(bpy.data.images[names[2]], pcommon.random_layer(64, 48, 12, hole=0.7))
    bpy.ops.image.bfa_layer_set(image="flat", index=2, opacity=0.6)
    bpy.ops.image.bfa_layers_refresh(force=True, image="flat")
    return flat, names


if STEP == "0":
    T = Test("save_no_addon")
    flat, names = make()
    px = [pix(bpy.data.images[n]).copy() for n in names]
    fl = pix(flat).copy()
    np.savez(NPZ, a=px[0], b=px[1], c=px[2], flat=fl)
    T.check("before saving: nothing is packed (generated images)",
            not any(bpy.data.images[n].packed_file for n in names) and flat.packed_file is None)
    bpy.ops.wm.save_as_mainfile(filepath=P1)
    T.check("after the native save callback: flat and layers are packed",
            flat.packed_file is not None and all(bpy.data.images[n].packed_file is not None for n in names),
            str([bpy.data.images[n].packed_file is not None for n in names]))
    # stale: change a parameter by Python property write (no refresh), then libraries.write (no hook)
    bpy.ops.image.bfa_layers_pack(image="flat")
    flat["bfa_paint"]["layers"]["L001"]["opacity"] = 0.25     # a script edit: nothing refreshes by itself here
    T.check("stack changed by a script: the flat is stale", stale())
    ids = set(bpy.data.images)
    bpy.data.libraries.write(P2, ids, fake_user=True)
    # control: refresh, pack, write
    bpy.ops.image.bfa_layers_refresh()
    bpy.ops.image.bfa_layers_pack(image="flat")
    bpy.data.libraries.write(P3, set(bpy.data.images), fake_user=True)
    exp_fresh = pix(flat).copy()
    flat_ref_new = reference_flat(flat)
    np.savez(NPZ + "2.npz", fresh=exp_fresh, ref=flat_ref_new)
    # a flat that was packed, then changed by an operator (background mode refreshes at once, so the
    # buffer is current but the packed copy is old) and written without a pack
    bpy.ops.image.bfa_layer_set(image="flat", index=1, opacity=0.8)
    bpy.ops.image.bfa_layers_pack(image="flat")
    bpy.ops.image.bfa_layer_set(image="flat", index=1, visible=False)
    T.check("operator in background mode refreshes at once (not stale)", not stale())
    ref_hidden = reference_flat(flat)
    bpy.data.libraries.write(P4, set(bpy.data.images), fake_user=True)
    np.savez(NPZ + "4.npz", ref=ref_hidden)
    env = dict(os.environ)
    for step in ("1", "2", "3", "4"):
        env["STEP"] = step
        r = subprocess.run([bpy.app.binary_path, "-b", "--factory-startup", "--python", __file__],
                           env=env, capture_output=True, text=True, timeout=300)
        # The child prints its checks as "RESULT PASS ..." / "RESULT FAIL ..." / "RESULT SUMMARY ...".
        lines = [l[len("RESULT "):] for l in r.stdout.splitlines() if l.startswith("RESULT ")]
        passed = [l for l in lines if l.startswith("PASS")]
        failed = [l for l in lines if l.startswith("FAIL")]
        for l in passed + failed:
            T.log(l)                       # keep the child's lines in this log
        T.npass += len(passed)
        T.nfail += len(failed)
        # the step itself must have run to its end: exit code 0, a SUMMARY line, at least one check
        T.check("sub-process step %s ran to the end (exit %d, %d checks, %d failed)" % (step, r.returncode, len(passed) + len(failed), len(failed)),
                r.returncode == 0 and any(l.startswith("SUMMARY") for l in lines) and len(passed) > 0 and not failed,
                r.stderr[-300:] if r.returncode else "")
    T.done()
    sys.exit(0)

T = Test("save_no_addon_step" + STEP)
d = np.load(NPZ)
if STEP == "1":
    bpy.ops.wm.open_mainfile(filepath=P1)
    flat = bpy.data.images["flat"]
    names = [flat["bfa_paint"]["layers"]["L%03d" % i]["image"].name for i in range(3)]
    T.check("reload: three layers and the flat exist", len(names) == 3 and flat is not None)
    for k, n in enumerate(names):
        got = pix(bpy.data.images[n])
        T.check("reload: layer %d pixels equal what was painted" % k, bool((got == d["abc"[k]]).all()),
                "max diff %.6f" % float(np.abs(got - d["abc"[k]]).max()))
    T.check("reload: flat equals the saved flat", bool((pix(flat) == d["flat"]).all()),
            "max diff %.3e" % float(np.abs(pix(flat) - d["flat"]).max()))
    n, m = ref_diff(pix(flat), reference_flat(flat))
    T.check("reload: flat equals the independent reference blend", n == 0, "%d px off, max %.5f" % (n, m))
    T.check("reload: the saved flat is trusted (not stale)", not stale())
elif STEP == "2":
    bpy.ops.wm.open_mainfile(filepath=P2)
    flat = bpy.data.images["flat"]
    e = np.load(NPZ + "2.npz")
    T.check("libraries.write file: opacity 0.25 is in the stack",
            abs(describe(flat)["layers"][1][4] - 0.25) < 1e-6)
    n, m = ref_diff(pix(flat), reference_flat(flat))
    T.check("stale flat in a loaded file was re-blended (equals the reference)", n == 0, "%d px off, max %.5f" % (n, m))
    T.check("loaded flat is not stale", not stale())
    # and it is NOT the old picture (control that the old one would have failed)
    T.check("... and differs from the picture saved before the change",
            not bool((pix(flat) == d["flat"]).all()))
elif STEP == "4":
    bpy.ops.wm.open_mainfile(filepath=P4)
    flat = bpy.data.images["flat"]
    n, m = ref_diff(pix(flat), reference_flat(flat))
    T.check("flat written without a pack after a change: re-blended on load (equals the reference)", n == 0,
            "%d px off, max %.5f" % (n, m))
    T.check("... and not stale", not stale())
else:
    bpy.ops.wm.open_mainfile(filepath=P3)
    flat = bpy.data.images["flat"]
    e = np.load(NPZ + "2.npz")
    T.check("matching flat is trusted: not stale, pixels as stored", not stale() and bool((pix(flat) == e["fresh"]).all()))
T.done()
