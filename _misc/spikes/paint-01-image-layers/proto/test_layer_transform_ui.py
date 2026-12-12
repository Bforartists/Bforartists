# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Where the layer transform operators live in the UI, drawn for real: the tool settings header of the Transform Layer
tool, the sidebar Layers panel with its Transform sub-panel, the layer menu (Layer Specials) and the tool shelf panel
"Layer Transform". Every one is drawn in the window (a Python error in a draw function ends in the console log:
run_all.sh greps the log of this test for "Traceback" and prints a FAIL line), screenshots go to
D:\\bfa_wt\\paint-spike\\tmp_xform\\shots\\ui_*.png.
Real mouse events: the Apply Transform button of the TOOL SETTINGS HEADER is found in a screenshot (its green check
icon inside the header region) and clicked with event_simulate: the layer is baked (identity, canvas size) and it is one
user undo step. The sidebar sub-panel buttons and the tool shelf buttons are NOT clicked, only drawn; the layer menu is
only opened. The sidebar / tool shelf tab cannot be switched from Python: the panels are re-registered in the open tab,
like test_tree_ui.py does. env FLOAT=0|1. Run windowed with --window-geometry 0 0 1600 900."""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *
sys.path.insert(0, PL + r"\py_roundtrip")

T = Test("layer_transform_ui")
SHOTS = r"D:\bfa_wt\paint-spike\tmp_xform\shots"
os.makedirs(SHOTS, exist_ok=True)


def shot_window(name):
    path = os.path.join(SHOTS, name + ".png")
    with ctx():
        bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=2)
        bpy.ops.screen.screenshot(filepath=path)
    return path


def reregister(cls, category):
    bpy.utils.unregister_class(cls)
    cls.bl_category = category
    bpy.utils.register_class(cls)


def gen():
    import bfa_paint_layers_spike as addon
    import bfa_paint_roundtrip_spike as spike
    for a in (addon, spike):
        try:
            a.unregister()
        except Exception:
            pass
        a.register()
    from bfa_paint_layers_spike import ui as lui
    from bfa_paint_roundtrip_spike import toolshelf
    sp = setup_editor('VIEW', ui=True)
    sp.show_region_toolbar = True
    sp.show_region_tool_header = True
    try:
        sp.show_toolshelf_tabs = True
    except AttributeError:
        pass
    reregister(bpy.types.IMAGE_PT_bfapl_layers, "Tool")
    reregister(bpy.types.IMAGE_PT_bfapl_layers_transform, "Tool")
    reregister(bpy.types.IMAGE_PT_bfa_layer_transform_shelf, "Tools")
    flat = build_painting("ui_flat", 256, 3)
    sp.image = flat
    op("bfa_layer_set", _flat="ui_flat", index=1, offset_x=20, offset_y=-10, scale=0.6, rotation=0.4)
    undo_push("ui start")
    with ctx():
        bpy.ops.wm.tool_set_by_id(name="builtin.layer_transform")
        bpy.ops.image.view_all(fit_view=True)
    yield 1.0
    # layer 1 is the active one after the select
    flat.bfa_layers.active_index = 1
    yield 0.8
    shot_window("ui_1_tool_settings_and_sidebar")
    T.log("INFO shot ui_1: tool settings header with Offset X/Y, Scale, Rotation, Apply, Clear; sidebar Layers with the Transform sub-panel")
    with ctx():
        poll_ok = bpy.types.IMAGE_PT_bfapl_layers_transform.poll(bpy.context)
    T.check("the Transform sub-panel poll is true for a layer", poll_ok)
    # ---- the layer menu with the transform entries (Layer Specials), as a popup
    with ctx():
        bpy.ops.wm.call_menu(name="BFAPL_MT_layer_specials")
    yield 0.6
    shot_window("ui_2_layer_menu")
    S["win"].event_simulate(type='ESC', value='PRESS', x=5, y=5)
    S["win"].event_simulate(type='ESC', value='RELEASE', x=5, y=5)
    yield 0.4
    # ---- a REAL click on the Apply Transform button of the tool settings header
    path = shot_window("ui_3_before_click")
    im = bpy.data.images.load(path)
    a = pix(im)[..., :3].copy()
    bpy.data.images.remove(im)
    hdr = next(r for r in S["area"].regions if r.type == 'TOOL_HEADER')
    sub = a[hdr.y:hdr.y + hdr.height, hdr.x:hdr.x + hdr.width]
    green = (sub[..., 1] > 0.6) & (sub[..., 0] < 0.45) & (sub[..., 2] < 0.45)
    ys, xs = np.nonzero(green)
    T.check("the green check of Apply Transform is found in the tool settings header (%d px)" % len(xs), len(xs) > 10)
    if len(xs) > 10:
        x, y = hdr.x + float(xs.mean()), hdr.y + float(ys.mean())
        n0 = undo_pos_active()
        S["win"].event_simulate(type='MOUSEMOVE', value='NOTHING', x=int(x), y=int(y))
        yield 0.3
        S["win"].event_simulate(type='LEFTMOUSE', value='PRESS', x=int(x), y=int(y))
        yield 0.1
        S["win"].event_simulate(type='LEFTMOUSE', value='RELEASE', x=int(x), y=int(y))
        yield 0.6
        v = bpy.data.images["ui_flat"].bfa_layers.layers[1]
        T.check("the click on Apply Transform baked the layer (identity)", abs(v.scale[0] - 1) < 1e-6 and abs(v.scale[1] - 1) < 1e-6 and abs(v.rotation) < 1e-6 and abs(v.offset[0]) < 1e-6, (tuple(v.scale), v.rotation, tuple(v.offset)))
        d = undo_pos_active() - n0
        T.check("the click is one user visible undo step (a layer step that is skipped + the memfile step)", d == 2, d)
        undo()
        yield 0.4
        T.check("undo brings the transform back", abs(bpy.data.images["ui_flat"].bfa_layers.layers[1].scale[0] - 0.6) < 1e-6)
    shot_window("ui_4_tool_shelf_and_tools")


def undo_pos_active():
    path = os.environ["BFA_LAYERS_LOG"]
    with ctx():
        bpy.ops.image.bfa_undo_dump(tag="pos", filepath=path)
    lines = open(path).read().splitlines()
    start = max(i for i, l in enumerate(lines) if l.startswith("UNDODUMP"))
    steps = [l for l in lines[start + 1:] if l.startswith("UNDOSTEP")]
    act = [i for i, l in enumerate(steps) if " active=1 " in l]
    return act[0] if act else -1


run_gen(T, gen)
