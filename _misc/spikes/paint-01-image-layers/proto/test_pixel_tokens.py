# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Pixel tokens: a change of pixels that does not go through a layer operator marks the stored flat out of date,
and the flat refreshes by itself afterwards (the lazy refresh, requested by the Image Editor when an image changed).
Windowed (the editor must be open: its change notifier asks for the refresh). The test never calls refresh, it
polls `check_only` and compares the stored flat with the numpy blend of the layers.
 1 a Python pixel write into a layer image            -> stale at once, current within 3 s, equals the numpy blend
 2 a Python pixel write into the FLAT itself           -> stale at once, current within 3 s, flat is the blend again
 3 a layer image deleted (batch_remove + the editor told) -> current within 3 s, equals the numpy blend (layer skipped)
 4 a stack parameter written as a custom property      -> stale at once (no notifier exists for it, the test then
                                                          refreshes with the operator and checks the result)
env FLOAT=0|1. Run with --enable-event-simulate."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *

T = Test("pixel_tokens")


def matches_reference(flat):
    n, m = ref_diff(pix(flat), reference_flat(flat))
    return n == 0, "%d px off, max %.5f" % (n, m)


def gen():
    sp = setup_editor('VIEW')
    flat = build_painting("flat", 96, 3)
    sp.image = flat
    yield 0.5
    refresh()
    yield 0.3
    T.check("start: the flat is current", not is_stale())
    names = [describe(flat)["layers"][i][0] for i in range(3)]

    # 1. pixel write into a layer image
    set_pix(bpy.data.images[names[1]], random_layer(96, 96, 21, hole=0.5))
    T.check("1: a pixel write into a layer image marks the flat stale at once", is_stale())
    ok = yield from wait_not_stale(3.0)
    T.check("1: the flat is current again by itself (lazy refresh)", ok)
    T.check("1: and equals the numpy blend of the layers (no refresh call)", *matches_reference(flat))

    # 2. pixel write into the flat itself
    set_pix(flat, np.zeros((96, 96, 4), np.float32))
    T.check("2: a pixel write into the flat itself marks it stale at once", is_stale())
    ok = yield from wait_not_stale(3.0)
    T.check("2: the flat is current again by itself", ok)
    T.check("2: and the flat is the blend of the layers again", *matches_reference(flat))

    # 3. a layer image deleted from Blender File. The Outliner deletes with batch_remove and then sends NC_ID | NA_REMOVED,
    # which the Image Editor's listener turns into the same refresh request as any image change. A script's
    # batch_remove sends no notifier at all, so the test sends the one a pixel write into some unrelated image
    # sends (NC_IMAGE | ND_DISPLAY). The NC_ID path itself is only read, not exercised.
    bpy.data.batch_remove([bpy.data.images[names[1]]])
    other = make_img("unrelated", 8, 8)
    set_pix(other, np.zeros((8, 8, 4), np.float32))
    ok = yield from wait_not_stale(3.0)
    T.check("3: a deleted layer image: the flat is current again by itself", ok)
    T.check("3: and equals the numpy blend of the remaining layers", *matches_reference(flat))

    # 4. a parameter written as a custom property: detected, refreshed on demand
    flat["bfa_paint"]["layers"]["L002"]["opacity"] = 0.25
    T.check("4: a stack parameter written by a script marks the flat stale", is_stale())
    refresh()
    T.check("4: after the refresh operator the flat is current and equals the numpy blend", not is_stale() and matches_reference(flat)[0],
            matches_reference(flat)[1])


run_gen(T, gen)
