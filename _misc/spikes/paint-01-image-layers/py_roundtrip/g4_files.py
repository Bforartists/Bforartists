# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""g4: save, reload, undo after reload, first stroke after save / load, switch the shown image, close the Image
Editor area during a pending refresh, delete a layer image and the flat from "Blender File" (bpy.data.batch_remove +
undo push, which is what the Outliner delete does), strokes and Ctrl+Z after that, save and reload with a missing layer.
After every change the test waits for the NATIVE lazy refresh only (no refresh call) and compares the stored flat
with a numpy blend of the layers.
Run: run_repro.sh g4_files"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvcommon import *

start("g4_files")
FN = "Matte_01"
BL = os.path.join(OUT, "rv_c.blend")


def timed_refresh():
    t = time.perf_counter()
    with ctx():
        bpy.ops.image.bfa_layers_refresh(force=True, image=FN)
    return time.perf_counter() - t


def gen():
    yield 1.0
    sp = S["space"]
    sp.mode = 'PAINT'
    setup_brush(40, (1, 0, 1))
    with ctx():
        bpy.ops.image.view_all(fit_view=True)
    yield 0.5
    log("whole refresh of the demo (1920x1080, 6 layers): %.3f s" % timed_refresh())
    # first stroke before any save: does it mark the flat stale?
    yield from stroke_gen(0.2, 0.5)
    log("stale right after stroke 1 (no save yet):", stale())
    ok = yield from wait_fresh()
    check("a stroke: the stored flat is current again by itself", ok)
    with ctx():
        bpy.ops.wm.save_as_mainfile(filepath=BL)
    yield 0.5
    check("right after a save the flat is not out of date", not stale())
    yield from stroke_gen(0.2, 0.4)
    st_after_save = stale()
    log("stale right after first stroke after save:", st_after_save)
    ok = yield from wait_fresh()
    check("first stroke after a save: the flat is current again by itself", ok)
    ref_check(bpy.data.images[FN], "first stroke after save")
    yield from stroke_gen(0.2, 0.3)
    log("stale right after second stroke after save:", stale())
    yield from wait_fresh()
    with ctx():
        bpy.ops.wm.save_mainfile()
    yield 0.5
    # reload (File > Revert)
    with ctx():
        bpy.ops.wm.revert_mainfile()
    yield 1.5
    find_editor()
    sp = S["space"]
    log("after revert: editor image", sp.image.name if sp.image else None, "mode", sp.mode, "stale", stale())
    check("after a reload the stored flat is trusted (not out of date)", not stale())
    ref_check(bpy.data.images[FN], "after revert")
    a0, lines = undo_steps()
    log("undo steps after revert:", len(lines), "active", a0)
    setup_brush(40, (1, 1, 0))
    before = snapshot([FN])
    yield from stroke_gen(0.2, 0.6)
    log("stale right after first stroke after load:", stale())
    ok = yield from wait_fresh()
    check("first stroke after a load: the flat is current again by itself", ok)
    ref_check(bpy.data.images[FN], "first stroke after load")
    key('Z', ctrl=True)
    yield 1.0
    e = diff(snapshot([FN]), before)
    check("Ctrl+Z after reload removes exactly the stroke", not e, e)
    ref_check(bpy.data.images[FN], "Ctrl+Z after reload, +1 s")
    key('Z', ctrl=True, shift=True)
    yield 1.0
    # switch the shown image to a plain one and back, paint on the plain one
    plain = bpy.data.images.new("plain", 256, 256)
    sp.image = plain
    yield 0.3
    yield from stroke_gen(0.2, 0.5)
    yield 0.5
    sp.image = bpy.data.images[FN]
    yield 0.5
    # close the Image Editor area while a refresh is pending
    yield from stroke_gen(0.3, 0.5)
    area = S["area"]
    with bpy.context.temp_override(window=S["win"], area=area):
        r = bpy.ops.screen.area_close()
    log("area close:", r)
    yield 1.5
    log("after closing the editor: stale", stale() if find_editor() else "(no editor)")
    # open an Image Editor again (split the 3D View)
    a3 = max((a for a in S["win"].screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width)
    a3.type = 'IMAGE_EDITOR'
    a3.spaces.active.image = bpy.data.images[FN]
    a3.spaces.active.mode = 'PAINT'
    yield 0.8
    find_editor()
    with ctx():
        bpy.ops.image.view_all(fit_view=True)
    yield 0.3
    with ctx():
        log("stale with the new editor:", 'FINISHED' in bpy.ops.image.bfa_layers_refresh(check_only=True))
    ref_check(bpy.data.images[FN], "after closing / reopening the editor")
    # delete the ACTIVE layer image from Blender File view, then paint, Ctrl+Z
    d = describe(bpy.data.images[FN])
    act_img = d["layers"][d["active"]][0]
    log("deleting active layer image", act_img)
    bpy.data.batch_remove([bpy.data.images[act_img]])
    with ctx():
        bpy.ops.ed.undo_push(message="Delete")
    # the Outliner sends NC_ID | NA_REMOVED after batch_remove; a script sends nothing, a pixel write into an unrelated image sends the image notifier
    other = bpy.data.images.new("unrelated", 8, 8)
    other.pixels.foreach_set([0.0] * (8 * 8 * 4))
    ok = yield from wait_fresh()
    check("a layer image deleted from Blender File: the flat is refreshed by itself", ok)
    log("stack after delete:", describe(bpy.data.images[FN]), "stale", stale())
    yield from stroke_gen(0.2, 0.5)
    yield 0.8
    log("after stroke with the active layer image gone: top step", undo_steps()[1][undo_steps()[0]])
    ref_check(bpy.data.images[FN], "after deleting the active layer image")
    with ctx():
        r = bpy.ops.image.bfa_layer_new('INVOKE_DEFAULT', True, image=FN)
    log("new layer with an empty slot in the stack:", r)
    yield 0.5
    with ctx():
        try:
            r = bpy.ops.image.bfa_layer_merge_down('INVOKE_DEFAULT', True, image=FN, index=d["active"] + 1)
        except RuntimeError as e:
            r = str(e).strip().splitlines()[-1]
    log("merge down onto the empty slot:", r)
    yield 0.5
    with ctx():
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "rv_c_missing.blend"))
    yield 0.5
    for _ in range(4):
        key('Z', ctrl=True)
        yield 0.6
    log("after 4x Ctrl+Z:", describe(bpy.data.images.get(FN)), "image back:", act_img in bpy.data.images)
    yield 1.0
    ref_check(bpy.data.images[FN], "after undoing the delete")
    # delete the flat while shown, paint, Ctrl+Z
    bpy.data.batch_remove([bpy.data.images[FN]])
    with ctx():
        bpy.ops.ed.undo_push(message="Delete flat")
    yield 0.8
    log("flat deleted; layer images left:", sorted(i.name for i in bpy.data.images if i.name.startswith(".")))
    yield from stroke_gen(0.2, 0.5)
    yield 0.5
    key('Z', ctrl=True)
    yield 1.0
    log("after Ctrl+Z of the flat delete:", FN in bpy.data.images, describe(bpy.data.images.get(FN)))
    yield 1.0
    if FN in bpy.data.images:
        ref_check(bpy.data.images[FN], "after undoing the flat delete")
    # reload the file saved with a missing layer
    with ctx():
        bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "rv_c_missing.blend"))
    yield 1.5
    find_editor()
    log("file with missing layer: stack", describe(bpy.data.images.get(FN)), "stale", stale())
    check("file with a missing layer image loads and its flat is not stale", not stale())
    ref_check(bpy.data.images[FN], "file with a missing layer, loaded")
    yield from stroke_gen(0.2, 0.5)
    yield 1.0
    log("images:", sorted(i.name for i in bpy.data.images))


run(gen)
