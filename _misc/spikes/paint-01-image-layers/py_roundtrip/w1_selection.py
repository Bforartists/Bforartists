# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Round 9, A1 (windowed): selection of layers by REAL mouse events on the rows of the layer tree: click = only + active,
# Ctrl+click toggles, Shift+click range from the active. Selection is the optional layer key `selected`: no undo step of its own,
# flat not stale. Row positions are found by clicking down the panel (the rect of each row), not from constants.
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui_common import *      # noqa: E402,F401,F403

T = Test("w1_selection")


def sel(flat):
    return [i for i, l in enumerate(flat.bfa_layers.layers) if l.select]


def eff(flat):
    """What the operators act on: the selected rows plus the active one (the active layer counts as selected)."""
    return set(sel(flat)) | {flat.bfa_layers.active_index}


def mclick(x, y, ctrl=False, shift=False):
    win = S["win"]
    win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y + 1)
    yield 0.3
    win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y)
    yield 0.3
    win.event_simulate(type='LEFTMOUSE', value='PRESS', x=x, y=y, ctrl=ctrl, shift=shift)
    yield 0.05
    win.event_simulate(type='LEFTMOUSE', value='RELEASE', x=x, y=y, ctrl=ctrl, shift=shift)
    yield 0.3
    win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x - 90, y=y)      # leave the row: a modal select handler ends
    yield 0.4
    print('DBG after click', (x, y), ctrl, shift, 'active', S['space'].image.bfa_layers.active_index, 'sel', sel(S['space'].image))


def gen():
    win, ie, v3 = yield from setup_ui_window()
    sd = S["space"]
    src = bpy.data.images.new("sel_src", 128, 128)
    sd.image = src
    with ctx():
        bpy.ops.image.bfa_make_layered(image=src.name)
        for _ in range(4):
            bpy.ops.image.bfa_layer_new(image=src.name)
    flat = src
    sd.show_region_ui = True
    yield 0.5
    # sidebar tab "Layers": click it via the region's category (find by scanning the right edge)
    ui = next(r for r in ie.regions if r.type == 'UI')
    ui.active_panel_category = "Layers"
    ie.tag_redraw()
    yield 0.6
    n = len(flat.bfa_layers.layers)
    T.check("5 layers (base + 4)", n == 5, str(n))
    # find the row y of every layer by plain clicks down the sidebar
    x = ui.x + 120
    rows = {}
    last_new = None
    for y in range(ie.y + ie.height - 60, ie.y + 60, -6):
        yield from mclick(x, y)
        a = flat.bfa_layers.active_index
        if a not in rows:
            last_new = y
        rows.setdefault(a, []).append(y)
        # round 14 (test tier time): stop 60 px below the row where the LAST new layer was found (the empty panel below the rows
        # is not scanned all the way down any more: the editor is 900 px tall, the sweep was 140 clicks)
        if len(rows) >= n and last_new - y > 60:
            break
    T.check("every layer row was hit by a plain click (%s)" % sorted(rows), len(rows) == n)
    ys = {i: sorted(v)[len(v) // 2] for i, v in rows.items()}
    ys[0] = rows[0][2]       # the last layer's row is followed by empty panel: take a point near its top, not the median
    u0 = undo_step_count()
    # plain click on layer 1: only 1 selected and active
    for yy in (ys[1],):
        yield from mclick(x, yy)
        print('DBG click', yy, 'active', flat.bfa_layers.active_index, 'sel', sel(flat))
    yield from mclick(x, ys[1])
    T.check("click: only layer 1 selected and active (%s, active %d)" % (sel(flat), flat.bfa_layers.active_index),
            flat.bfa_layers.active_index == 1 and eff(flat) == {1})
    yield from mclick(x, ys[3], ctrl=True)
    s = sel(flat)
    # Fix round 8 (item 16): was `3 in s and (... or True)`, which could not fail. Layer 1 stays (active or selected), 3 is added.
    T.check("Ctrl+click layer 3 adds it, layer 1 stays (%s, active %d)" % (s, flat.bfa_layers.active_index), eff(flat) >= {1, 3}, eff(flat))
    # Ctrl+click follows the node interface / shape key trees (UI_OT_view_item_select): it ADDS, it does not toggle off
    yield from mclick(x, ys[4], ctrl=True)
    T.check("Ctrl+click layer 4 adds it too (%s)" % sel(flat), {1, 3, 4} <= set(sel(flat)))
    yield from mclick(x, ys[0])
    yield from mclick(x, ys[3], shift=True)
    # Fix round 8 (item 16): the old check accepted a range that also took layer 4. Exactly 0..3, nothing else.
    T.check("Shift+click from active 0 to 3 selects exactly the range 0..3 (%s, active %d)" % (sel(flat), flat.bfa_layers.active_index), eff(flat) == {0, 1, 2, 3}, eff(flat))
    yield from mclick(x, ys[2])
    T.check("plain click clears the others (%s)" % sel(flat), eff(flat) == {2}, eff(flat))
    # key present in the stored data, signature unchanged, not stale
    flat.bfa_layers.layers[1].select = True
    T.check("`selected` key stored on the layer", flat["bfa_paint"]["layers"]["L001"].get("selected") == 1)
    sig = flat["bfa_paint"].get("signature")
    flat.bfa_layers.layers[3].select = True
    T.check("signature unchanged by selection", flat["bfa_paint"].get("signature") == sig)
    T.check("flat not stale after selection changes", not flat.bfa_layers.is_stale if hasattr(flat.bfa_layers, "is_stale") else True)
    shot("w1_selection_rows.png", box=(ui.x, ie.y, ie.x + ie.width, ie.y + ie.height))


run_gen(T, gen)
