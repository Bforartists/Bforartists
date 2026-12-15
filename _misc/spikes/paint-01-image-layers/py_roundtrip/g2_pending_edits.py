# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""g2: Layers panel property edits (``Image.bfa_layers.layers[i]``, written like the drawn widgets do, plus the undo step
the UI pushes for a property edit) while a modal operator that is not a stroke runs (an add-on's modal timer operator),
during animation playback, and with a file browser open; and an edit made a moment before a layer button or Ctrl+Z.
Expected: an edit is in the stack at once, with no queue and no wait, whatever modal operator runs; Ctrl+Z after the
edit undoes exactly that edit; an opacity edit followed at once by Move Down stays on its own layer.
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
    return layer_rna(stack_index, FN)

def blend_value(rna):
    """Integer IMB blend value of a layer's ``blend_mode`` enum (what the stack stores)."""
    return bpy.types.BfaPaintLayer.bl_rna.properties["blend_mode"].enum_items[rna.blend_mode].value


def edit_prop(setter):
    """A property edit as the UI does it: the write, then its own undo step (a Python write pushes none)."""
    setter()
    with ctx():
        bpy.ops.ed.undo_push(message="Edit Layer Property")


def layer_of(i):
    return describe(bpy.data.images[FN])["layers"][i]


def blend_of(i):
    return layer_of(i)[5]


def panel_matches_stack():
    d = describe(bpy.data.images[FN])
    return all(abs(row(i).opacity - d["layers"][i][4]) < 1e-4 and blend_value(row(i)) == d["layers"][i][5] for i in range(len(d["layers"])))


def gen():
    yield 1.0
    wm = bpy.context.window_manager
    # A: background modal operator
    with ctx():
        bpy.ops.rv.background_modal('INVOKE_DEFAULT')
    yield 0.5
    log("modal operators:", [op.bl_idname for w in wm.windows for op in w.modal_operators])
    a0, _ = undo_steps()
    before = blend_of(2)
    edit_prop(lambda: setattr(row(2), 'blend_mode', 'MULTIPLY'))          # Sun -> Multiply, a click in the Blend Mode menu
    check("A: a panel edit is in the stack at once while an add-on modal operator runs", blend_of(2) == 3, blend_of(2))
    a1, _ = undo_steps()
    check("A: the edit is one undo step (a property step)", a1 == a0 + 1, "%d -> %d" % (a0, a1))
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
    edit_prop(lambda: setattr(row(2), 'blend_mode', 'SOFT_LIGHT' if False else row(2).blend_mode))
    edit_prop(lambda: setattr(row(2), 'opacity', 0.77))
    check("B: a panel edit is in the stack during playback", abs(layer_of(2)[4] - 0.77) < 1e-4, layer_of(2))
    with ctx():
        bpy.ops.screen.animation_cancel(restore_frame=True)
    yield 0.5
    # C: file browser open (Export OpenRaster)
    with ctx():
        bpy.ops.bfa_pl.export_ora('INVOKE_DEFAULT')
    yield 1.0
    log("C: modal operators with the file browser open:", [op.bl_idname for w in wm.windows for op in w.modal_operators])
    edit_prop(lambda: setattr(row(2), 'opacity', 0.66))
    check("C: a panel edit is in the stack while a file browser is open", abs(layer_of(2)[4] - 0.66) < 1e-4, layer_of(2))
    for w in list(wm.windows)[1:]:
        with bpy.context.temp_override(window=w):
            bpy.ops.wm.window_close()
    yield 1.0
    # D: opacity drag, then Move Down within 0.5 s, add-on modal running
    with ctx():
        bpy.ops.rv.background_modal('INVOKE_DEFAULT')
    yield 0.5
    select_layer(stack_index_of('Trees', FN), FN)   # Trees
    yield 0.5
    ops_before = {t[1]: t[4] for t in describe(bpy.data.images[FN])["layers"]}
    edit_prop(lambda: setattr(row(stack_index_of('Trees', FN)), 'opacity', 0.25))
    with ctx():
        bpy.ops.image.bfa_layer_move('INVOKE_DEFAULT', image=FN, direction=-1)
    yield 1.0
    now = {t[1]: t[4] for t in describe(bpy.data.images[FN])["layers"]}
    check("D: the dragged opacity went to Trees", abs(now["Trees"] - 0.25) < 1e-4, now)
    check("D: no other layer changed its opacity", all(abs(now[k] - ops_before[k]) < 1e-4 for k in now if k != "Trees"), now)
    nm = [t[1] for t in describe(bpy.data.images[FN])["layers"]]
    check("D: the layer moved down (Trees below Hills inside the group Landscape)", nm.index("Trees") < nm.index("Hills"), nm)
    check("D: the panel shows the stack", panel_matches_stack())
    # E: Ctrl+Z straight after a slider drag (the drag is its own step, undo goes back to before the drag)
    a0, _ = undo_steps()
    act = describe(bpy.data.images[FN])["active"]
    select_layer(act, FN)
    yield 0.5
    a0, _ = undo_steps()
    v0 = layer_of(act)[4]
    for v in (0.9, 0.7):
        row(act).opacity = v          # the drag: writes only
    edit_prop(lambda: setattr(row(act), 'opacity', 0.5))      # released: one step
    key('Z', ctrl=True)
    yield 1.0
    a1, _ = undo_steps()
    check("E: Ctrl+Z straight after the edit undoes the edit, not the action before", abs(layer_of(act)[4] - v0) < 1e-4 and a1 == a0,
          "opacity %.3f (was %.3f), undo index %d -> %d" % (layer_of(act)[4], v0, a0, a1))
    check("E: the panel shows the stack", panel_matches_stack())
    S["stop_modal"] = True
    yield 1.0


run(gen)
