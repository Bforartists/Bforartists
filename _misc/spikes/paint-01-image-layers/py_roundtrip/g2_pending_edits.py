# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""g2: Layers panel edits while a modal operator that is not a stroke runs (an add-on's modal timer operator, the
kind many add-ons keep running), during animation playback, and with a file browser open; and an edit made a moment
before a layer button or Ctrl+Z.
Expected: an edit reaches the stack at once whatever modal operator runs (only a running stroke makes the native
operators refuse), Ctrl+Z after the edit undoes exactly that edit, an opacity drag followed within 0.5 s by Move Down
stays on its own layer, and the panel never disagrees with the stack afterwards.
Run: run_repro.sh g2_pending_edits"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvcommon import *

start("g2_pending_edits")
FN = "Matte_01"


class RV_OT_background_modal(bpy.types.Operator):
    """Stands for any add-on that keeps a modal operator running (screencast, auto-save helpers ...)."""
    bl_idname = "rv.background_modal"
    bl_label = "Background Modal"
    _timer = None

    def modal(self, context, event):
        if S.get("stop_modal"):
            context.window_manager.event_timer_remove(self._timer)
            return {'FINISHED'}
        return {'PASS_THROUGH'}

    def invoke(self, context, event):
        self._timer = context.window_manager.event_timer_add(0.5, window=context.window)
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}


bpy.utils.register_class(RV_OT_background_modal)


def row(stack_index):
    return next(r for r in bpy.context.window_manager.bfa_pl_items if r.stack_index == stack_index)


def layer_of(i):
    return describe(bpy.data.images[FN])["layers"][i]


def blend_of(i):
    return layer_of(i)[5]


def panel_matches_stack():
    d = describe(bpy.data.images[FN])
    return all(abs(row(i).opacity - d["layers"][i][4]) < 1e-4 and int(row(i).blend) == d["layers"][i][5] for i in range(len(d["layers"])))


def gen():
    from bfa_paint_layers_spike import ops as pops
    yield 1.0
    wm = bpy.context.window_manager
    # A: background modal operator
    with ctx():
        bpy.ops.rv.background_modal('INVOKE_DEFAULT')
    yield 0.5
    log("modal operators:", [op.bl_idname for w in wm.windows for op in w.modal_operators])
    a0, _ = undo_steps()
    before = blend_of(2)
    row(2).blend = '3'          # Sun -> Multiply, a click in the Blend Mode menu
    yield 0.3
    check("A: a panel edit reaches the stack within 0.3 s while an add-on modal operator runs", blend_of(2) == 3, blend_of(2))
    check("A: nothing stays queued", not pops._state["pending"], pops._state["pending"])
    a1, _ = undo_steps()
    check("A: the edit is one undo step (two stack entries: layer operation step + memfile step)", a1 == a0 + 2, "%d -> %d" % (a0, a1))
    key('Z', ctrl=True)
    yield 1.0
    a2, lines = undo_steps()
    check("A: Ctrl+Z undoes that edit (and only that)", a2 == a0 and blend_of(2) == before, "undo index %d -> %d, stack blend %s (was %s)" % (a1, a2, blend_of(2), before))
    check("A: the panel shows the stack after the undo", panel_matches_stack())
    key('Z', ctrl=True, shift=True)
    yield 0.5
    check("A: redo brings the edit back, panel and stack agree", blend_of(2) == 3 and panel_matches_stack())
    S["stop_modal"] = True
    yield 1.5
    S["stop_modal"] = False
    # B: animation playback
    with ctx():
        bpy.ops.screen.animation_play()
    yield 0.5
    log("B: modal operators during playback:", [op.bl_idname for w in wm.windows for op in w.modal_operators])
    row(2).blend = '4'
    yield 0.3
    check("B: a panel edit reaches the stack during playback", blend_of(2) == 4, blend_of(2))
    with ctx():
        bpy.ops.screen.animation_cancel(restore_frame=True)
    yield 0.5
    # C: file browser open (Export OpenRaster)
    with ctx():
        bpy.ops.bfa_pl.export_ora('INVOKE_DEFAULT')
    yield 1.0
    log("C: modal operators with the file browser open:", [op.bl_idname for w in wm.windows for op in w.modal_operators])
    row(2).blend = '5'
    yield 0.3
    check("C: a panel edit reaches the stack while a file browser is open", blend_of(2) == 5, blend_of(2))
    for w in list(wm.windows)[1:]:
        with bpy.context.temp_override(window=w):
            bpy.ops.wm.window_close()
    yield 1.0
    check("C: nothing is queued after the file browser closed", not pops._state["pending"], pops._state["pending"])
    # D: opacity drag, then Move Down within 0.5 s, add-on modal running
    with ctx():
        bpy.ops.rv.background_modal('INVOKE_DEFAULT')
    yield 0.5
    wm.bfa_pl_index = next(i for i, r in enumerate(wm.bfa_pl_items) if r.stack_index == 4)   # Trees
    yield 0.5
    ops_before = {t[1]: t[4] for t in describe(bpy.data.images[FN])["layers"]}
    row(4).opacity = 0.25
    yield 0.1
    with ctx():
        bpy.ops.bfa_pl.layer_action('INVOKE_DEFAULT', action='MOVE_DOWN', image=FN)
    yield 1.0
    now = {t[1]: t[4] for t in describe(bpy.data.images[FN])["layers"]}
    check("D: the dragged opacity went to Trees", abs(now["Trees"] - 0.25) < 1e-4, now)
    check("D: no other layer changed its opacity", all(abs(now[k] - ops_before[k]) < 1e-4 for k in now if k != "Trees"), now)
    check("D: the layer moved down (Trees below Glow)", [t[1] for t in describe(bpy.data.images[FN])["layers"]].index("Trees") <
          [t[1] for t in describe(bpy.data.images[FN])["layers"]].index("Glow"))
    check("D: the panel shows the stack", panel_matches_stack())
    # E: Ctrl+Z straight after a slider drag (the drag is its own step, undo goes back to before the drag)
    a0, _ = undo_steps()
    act = describe(bpy.data.images[FN])["active"]
    wm.bfa_pl_index = next(i for i, r in enumerate(wm.bfa_pl_items) if r.stack_index == act)
    yield 0.5
    a0, _ = undo_steps()
    v0 = layer_of(act)[4]
    for v in (0.9, 0.7, 0.5):
        row(act).opacity = v
    key('Z', ctrl=True)
    yield 1.0
    a1, _ = undo_steps()
    check("E: Ctrl+Z straight after a drag undoes the drag, not the action before", abs(layer_of(act)[4] - v0) < 1e-4 and a1 == a0,
          "opacity %.3f (was %.3f), undo index %d -> %d" % (layer_of(act)[4], v0, a0, a1))
    check("E: the panel shows the stack", panel_matches_stack())
    S["stop_modal"] = True
    yield 1.0


run(gen)
