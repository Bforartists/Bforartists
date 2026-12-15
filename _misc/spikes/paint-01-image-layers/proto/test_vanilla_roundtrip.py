# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""A layered file that went through vanilla Blender (no add-on, no native layer code): is the stored flat picture
trusted only when it still belongs to the layers it was made from?
Steps (background mode, processes started by this script):
  1 (this build)   make a layered 64x64 painting (layer 0 red, layer 1 blue left half), save packed.
  2 (vanilla)      open it and edit, save under another name. EDIT = flat      paint the flat (what a vanilla user
                                                                      sees as THE image)
                                                          layer     paint a layer image, no pack
                                                          flatpack  paint the flat, pack
                                                          layerpack paint a layer image, pack
                                                          param     change a layer's opacity in the custom properties
  3 (this build)   open the result. Required: the flat equals the independent numpy blend of the layers AS LOADED,
                   whatever vanilla did (a flat or a layer changed behind the stack's back must not be trusted).
Vanilla exe: env BFA_VANILLA_EXE, default C:\\3D_Stuff\\build_windows_Lite_x64_vc17_Release\\bin\\blender.exe. When it does not
exist the test prints a SKIP line and counts nothing.
Run: bforartists.exe -b --factory-startup --python test_vanilla_roundtrip.py"""
import os
import subprocess
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcommon
from pcommon import Test, pix, reference_flat, ref_diff, TMP

VANILLA = os.environ.get("BFA_VANILLA_EXE", r"C:\3D_Stuff\build_windows_Lite_x64_vc17_Release\bin\blender.exe")
STEP = os.environ.get("STEP", "0")
EDIT = os.environ.get("EDIT", "flat")
BASE = os.path.join(TMP, "vanilla_base.blend")
EDITS = ("flat", "layer", "flatpack", "layerpack", "param")


def out_path(e):
    return os.path.join(TMP, "vanilla_%s.blend" % e)


def put(img, arr):
    img.pixels.foreach_set(np.ascontiguousarray(arr, np.float32).ravel())
    img.update()


if STEP == "0":
    T = Test("vanilla_roundtrip")
    if not os.path.exists(VANILLA):
        T.log("SKIP vanilla Blender not found at %s (set BFA_VANILLA_EXE); nothing checked" % VANILLA)
        sys.exit(0)
    flat = bpy.data.images.new("flat", 64, 64, alpha=True, float_buffer=pcommon.FLT)      # env FLOAT=0|1
    if pcommon.FLT:
        flat.alpha_mode = 'PREMUL'      # float buffers are premultiplied (FORMAT.md)
    a = np.zeros((64, 64, 4), np.float32)
    a[..., 0] = 1
    a[..., 3] = 1
    put(flat, a)
    bpy.ops.image.bfa_make_layered(image="flat")
    bpy.ops.image.bfa_layer_new(image="flat")
    b = np.zeros((64, 64, 4), np.float32)
    b[:, :32, 2] = 1
    b[:, :32, 3] = 1
    put(flat["bfa_paint"]["layers"]["L001"]["image"], b)
    bpy.ops.image.bfa_layers_refresh(force=True, image="flat")
    bpy.ops.wm.save_as_mainfile(filepath=BASE)
    env = dict(os.environ)
    for e in EDITS:
        env["EDIT"] = e
        env["STEP"] = "1"
        r = subprocess.run([VANILLA, "-b", "--factory-startup", "--python", __file__], env=env, capture_output=True, text=True, timeout=300)
        T.check("vanilla edit '%s' ran and saved" % e, r.returncode == 0 and os.path.exists(out_path(e)), (r.stderr or r.stdout)[-300:])
        env["STEP"] = "2"
        r = subprocess.run([bpy.app.binary_path, "-b", "--factory-startup", "--python", __file__], env=env, capture_output=True, text=True, timeout=300)
        lines = [l[len("RESULT "):] for l in r.stdout.splitlines() if l.startswith("RESULT ")]
        for l in lines:
            if l.startswith(("PASS", "FAIL")):
                T.log(l)
                T.npass += l.startswith("PASS")
                T.nfail += l.startswith("FAIL")
        T.check("reload of '%s' ran to the end" % e, r.returncode == 0 and any(l.startswith("PASS") or l.startswith("FAIL") for l in lines))
    T.done()
elif STEP == "1":
    import bpy
    bpy.ops.wm.open_mainfile(filepath=BASE)
    flat = bpy.data.images["flat"]
    lay = bpy.data.images[".flat.Layer"]
    if EDIT in ("flat", "flatpack"):
        p = pix(flat)
        p[28:36, :, :] = (0, 1, 0, 1)
        put(flat, p)
        if EDIT == "flatpack":
            flat.pack()
    elif EDIT in ("layer", "layerpack"):
        p = pix(lay)
        p[28:36, :, :] = (0, 1, 0, 1)
        put(lay, p)
        if EDIT == "layerpack":
            lay.pack()
    elif EDIT == "param":
        flat["bfa_paint"]["layers"]["L001"]["opacity"] = 0.5
    bpy.ops.wm.save_as_mainfile(filepath=out_path(EDIT))
else:
    T = Test("vanilla_roundtrip_" + EDIT)
    bpy.ops.wm.open_mainfile(filepath=out_path(EDIT))
    flat = bpy.data.images["flat"]
    n, m = ref_diff(pix(flat), reference_flat(flat, is_float=pcommon.FLT))
    T.check("vanilla '%s': the loaded flat equals the numpy blend of the loaded layers" % EDIT, n == 0, "%d px off, max %.4f" % (n, m))
    T.check("vanilla '%s': the loaded flat is not left out of date" % EDIT, 'FINISHED' not in bpy.ops.image.bfa_layers_refresh(check_only=True))
    T.done()
