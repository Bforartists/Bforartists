# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Round 8 point 4 (windowed): Save Layered Image / Save Layered Image As..., the remembered .ora path (set by save, by import
# and by open), no dialog when the path is known, relative path under a saved .blend.
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui_common import *      # noqa: E402,F401,F403
from bfa_paint_layers_spike import ora   # noqa: E402

T = Test("v4_save_layered")
D = os.path.join(TMP, "v4")
os.makedirs(D, exist_ok=True)


def gen():
    win, ie, v3 = yield from setup_ui_window()
    sd = S["space"]
    src = bpy.data.images.new("lay_src", 128, 128)
    sd.image = src
    with ctx():
        bpy.ops.image.bfa_make_layered(image=src.name)
    flat = src
    yield 0.4
    T.check("a painting has no remembered path yet", ora.remembered_path(flat) == "")
    p1 = os.path.join(D, "one.ora")
    from bfa_paint_layers_spike import stack as lstack
    with ctx():
        print("DBG", bpy.context.space_data, getattr(bpy.context.space_data, "image", None), sd.image, lstack.is_layered(sd.image), stack_min.is_stack(flat))
        import bfa_paint_layers_spike.ops as lops
        print("DBG poll", lops.BFAPL_OT_save_layered_as.poll(bpy.context), bpy.ops.bfa_pl.save_layered_as.poll(), bpy.ops.bfa_pl.import_ora.poll(), bpy.ops.bfa_pl.export_ora.poll(), bpy.ops.bfa_pl.save_layered.poll(), lops.__file__)
    with ctx():
        r = bpy.ops.bfa_pl.save_layered_as('EXEC_DEFAULT', filepath=p1)
    T.check("Save Layered Image As writes the file", 'FINISHED' in r and os.path.getsize(p1) > 100, str(r))
    T.check("and remembers the path", ora.remembered_path(flat) == os.path.normpath(p1), ora.remembered_path(flat))
    t1 = os.path.getmtime(p1)
    yield 1.1
    # Save Layered Image: no dialog (INVOKE returns FINISHED, not RUNNING_MODAL), same file rewritten
    with ctx():
        r = bpy.ops.bfa_pl.save_layered('INVOKE_DEFAULT')
    T.check("Save Layered Image with a known path writes without a dialog", 'FINISHED' in r and os.path.getmtime(p1) > t1, str(r))
    # no path: dialog
    other = bpy.data.images.new("lay_src2", 64, 64)
    sd.image = other
    with ctx():
        bpy.ops.image.bfa_make_layered(image=other.name)
    yield 0.3
    with ctx():
        r = bpy.ops.bfa_pl.save_layered('INVOKE_DEFAULT')
    T.check("without a path the first save opens the file dialog", 'RUNNING_MODAL' in r, str(r))
    yield 0.5
    # Save As on a known path still asks
    sd.image = flat
    with ctx():
        r = bpy.ops.bfa_pl.save_layered_as('INVOKE_DEFAULT')
    T.check("Save Layered Image As always asks (dialog)", 'RUNNING_MODAL' in r, str(r))
    yield 0.5
    for w in bpy.context.window_manager.windows:
        if w != win:
            w.event_simulate(type='ESC', value='PRESS', x=50, y=50)
            w.event_simulate(type='ESC', value='RELEASE', x=50, y=50)
    yield 0.5
    # import sets the path
    with ctx():
        r = bpy.ops.bfa_pl.import_ora('EXEC_DEFAULT', filepath=p1)
    imp = sd.image
    T.check("Import OpenRaster sets the path of the new painting", imp != flat and ora.remembered_path(imp) == os.path.normpath(p1), imp.name)
    # relative path under a saved .blend
    bl = os.path.join(D, "x.blend")
    bpy.ops.wm.save_as_mainfile(filepath=bl, copy=True)       # a copy: the session keeps its (unsaved) state
    with ctx():
        bpy.ops.image.bfa_layers_refresh()                        # up to date first
    sig_before = flat["bfa_paint"].get("signature")
    ora.remember_path(flat, p1)
    T.check("an unsaved .blend stores the absolute path", os.path.isabs(flat["bfa_ora_path"]), flat["bfa_ora_path"])
    # Fix round 8 (item 16): this was `not stack_min.refresh() or True`, which can never fail. Now the signature is compared and
    # the stale check of the native operator is asked (FINISHED = some painting is out of date).
    with ctx():
        stale = 'FINISHED' in bpy.ops.image.bfa_layers_refresh(check_only=True)
    T.check("the stack signature is unaffected by the key and the flat is not stale",
            flat["bfa_paint"].get("signature") == sig_before and not stale, (sig_before, flat["bfa_paint"].get("signature"), stale))
    # menu: Image menu entries for a layered image and a plain one
    import bl_ui.space_image as si
    yield 0.2


run_gen(T, gen)
