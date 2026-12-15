# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - research spike test: the Image Editor interface of the paint layers prototype, driven by real clicks (windowed).
"""Real ``event_simulate`` mouse clicks on the new placements (the click positions were read from the screenshots of
shots3.py for the window size of the dev machine, 2560 x 1009, Image Editor on the left). Round 12: the click positions now come from
the rectangles of the buttons (`image.bfa_ui_rects`, found by label / property / tooltip) and, for the entries of a popup menu that has no
region of an area, from fixed offsets to the button that opened it (the popup opens at the button); the test passes at 1920 px:

- header centre: the layer popover opens and a click on a row changes the active layer
- header menu "Layer": opens, a click on Duplicate Layer makes a copy (one undo step), Merge Down is in it
- Image menu: "New Layered" is above "New"; a click opens the New Image dialog with Layered on, a click on its New Image button creates it
- the top-right toggle initialises the planes from nothing (a plane object exists, the 3D View changes), a second click
  hides them, a third shows them
- the popover icon buttons (Send to Camera): click sends, click again removes
- the Duplicate / Merge Down buttons next to the layer list (sidebar)
- tool shelf tab "Layer" opens (a click on the tab strip); the menu and shelf are drawn from the same entry lists (a code fact, only the Pull / Send wording is asserted)
Not clicked: the file browser of Open / Import (the operator is called with a file path instead: marked as such below), the
Remove entries and the other menu items.

    bforartists.exe --factory-startup --enable-event-simulate --python u1_interface.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui_common import *      # noqa: E402,F401,F403
from ui_common import spike  # noqa: E402
from bl_ui import bfa_image_layers_hooks as hooks      # noqa: E402

T = Test("u1_interface")


def top(ie):
    return ie.y + ie.height


def hb(ie, region='HEADER', label=None, prop=None, tip=None, nth=0, contains=None):
    """Centre (x, y) of a button of a region, found by its rectangle. `contains`: substring of the tooltip label."""
    rects = button_rects(ie, region)
    if isinstance(label, tuple):
        hits = [r for r in rects if r.label in label]
        r = hits[nth] if len(hits) > nth else None
    elif contains is not None:
        hits = [r for r in rects if contains in r.tip or contains in r.label]
        r = hits[nth] if len(hits) > nth else None
    else:
        r = find_rect(rects, label=label, prop=prop, tip=tip, nth=nth)
    if r is None:
        T.check("button found by rectangle in the %s region: label=%r prop=%r tip=%r contains=%r" % (region, label, prop, tip, contains), False,
                [str(x) for x in rects][:40])
        raise RuntimeError("button not found")
    return r.cx, r.cy


def layer_names(flat):
    return [L.name for L in flat.bfa_layers.layers]


def gen():
    win, ie, v3 = yield from setup_ui_window(factor=0.8)
    build_scene()
    s = bpy.context.scene
    sd = S["space"]
    sp3 = v3.spaces.active
    sp3.region_3d.view_perspective = 'CAMERA'
    with ctx():
        bpy.ops.render.render()
    yield 0.5
    hy = top(ie) - 15
    T.log("INFO window %d x %d, Image Editor %d x %d (click positions come from button rectangles)" % (win.width, win.height, ie.width, ie.height))

    # ---- the slots are filled while the add-ons are registered
    T.check("hook slots are filled by the add-ons", not hooks.is_empty())

    # ---- a painting to work on (Pull Render into no image)
    sd.image = None
    over(bpy.ops.bfa_paint.paint_over_render, source='COMBINED')
    flat = sd.image
    fname = flat.name
    T.check("Pull Render with no image made a layered image", stack_min.is_stack(flat))
    sd.mode = 'PAINT'
    a = np.zeros((270, 480, 4), np.float32)
    a[60:140, 60:220] = (0.2, 0.0, 0.8, 1.0)
    tl.paint_layer(flat, 1, a)
    yield 0.8

    # ---- 12: layer popover in the header centre
    px, py = hb(ie, label='Paint', nth=1)       # the layer popover (second 'Paint': the first is the mode selector)
    yield from click(px, py)
    yield 0.3
    n_active = flat.bfa_layers.active_index
    yield from click(px - 73, py - 80)       # the "Render" row of the popover list (the popover opens at its button)
    yield 0.4
    T.check("click on the header centre popover opened it and a click on the 'Render' row changed the active layer (%d -> %d)"
            % (n_active, flat.bfa_layers.active_index), flat.bfa_layers.active_index == 0 and n_active == 1)
    yield from key('ESC')
    flat.bfa_layers.active_index = 1
    flat.bfa_layers.layers[0].select = False      # round 10: the click on the popover row selected it; Duplicate now acts on the whole selection
    yield 0.4

    # ---- 16: header menu Layer -> Duplicate Layer
    n = len(flat.bfa_layers.layers)
    mx, my = hb(ie, label='Layer')
    yield from click(mx, my)
    yield 0.3
    yield from click(mx + 53, my - 71)       # Duplicate Layer (a menu opens at its button)
    yield 0.6
    T.check("Layer menu > Duplicate Layer (clicked): one layer more (%d -> %d)" % (n, len(flat.bfa_layers.layers)),
            len(flat.bfa_layers.layers) == n + 1)
    undo()
    yield 0.5
    flat = bpy.data.images[fname]       # an undo step reloads the datablocks
    sd.image = flat
    T.check("one Ctrl+Z removes the copy", len(flat.bfa_layers.layers) == n)

    # ---- 7: Image menu, New Layered above New; click opens the dialog, Enter creates a layered image
    from bfa_paint_layers_spike import ui as lui
    before = set(i.name for i in bpy.data.images)
    mx, my = hb(ie, label=('Image', '* Image'))
    yield from click(mx, my)
    yield 0.3
    nx, ny = mx + 32, my - 31
    yield from click(nx, ny)       # New Layered
    yield 0.6
    shot("u1_new_layered_dialog.png", box=(ie.x, ie.y, ie.x + 900, top(ie)))
    yield from click(nx - 43, ny - 165)      # the "New Image" button of the dialog (it opens at the mouse)
    yield 0.8
    new = [i for i in bpy.data.images if i.name not in before and not i.name.startswith(".")]
    T.check("Image > New Layered (clicked, dialog confirmed with its button): a new layered image exists and is shown",
            len(new) == 1 and stack_min.is_stack(new[0]) and sd.image == new[0], str([i.name for i in new]))
    sd.image = flat
    yield 0.5

    # ---- 13: the top-right toggle initialises the planes
    shot_before = window_pixels()[v3.y:v3.y + v3.height, v3.x:v3.x + v3.width].copy()
    T.check("no planes before the toggle", not spike.find_planes(flat.name))
    tx, ty = hb(ie, label='Show Painting in 3D')
    yield from click(tx, ty)
    yield 1.2
    planes = spike.find_planes(flat.name)
    T.check("top-right toggle (clicked) with nothing sent: the planes object exists", len(planes) == 1 and not planes[0].hide_viewport,
            str([o.name for o in planes]))
    shot_after = window_pixels()[v3.y:v3.y + v3.height, v3.x:v3.x + v3.width].copy()
    changed = float((np.abs(shot_after[..., :3] - shot_before[..., :3]).max(axis=2) > 0.05).mean())
    shot("u1_3d_after_toggle.png", area=v3)
    T.check("the 3D View in camera view changed after the toggle (%.1f%% of its pixels)" % (100 * changed), changed > 0.005)
    yield from click(tx, ty)
    yield 0.8
    T.check("second click hides the planes (hide_viewport), they are still there",
            all(o.hide_viewport for o in spike.find_planes(flat.name)) and not flat.bfa_paint_over.visible_in_3d)
    yield from click(tx, ty)
    yield 0.8
    T.check("third click shows them again", all(not o.hide_viewport for o in spike.find_planes(flat.name)) and flat.bfa_paint_over.visible_in_3d)

    # ---- 14: popover icon buttons: Send to Camera on / off. The popover stays open after a click on an icon.
    T.check("not in the camera yet", not spike.in_camera(flat))
    ox_, oy_ = hb(ie, label='Paint Over')
    yield from click(ox_, oy_)        # open the Paint Over popover
    yield 0.3
    yield from click(ox_ - 100, oy_ - 87)
    yield 0.6
    T.check("popover icon button Send to Camera (clicked): the painting is a camera background", spike.in_camera(flat))
    shot("u1_popover_camera_on.png", box=(ox_ - 500, oy_ - 700, ox_ + 300, oy_ + 20))
    yield from click(ox_ - 100, oy_ - 87)
    yield 0.6
    T.check("clicking the pressed icon removes it again", not spike.in_camera(flat))
    yield from click(ox_ - 20, oy_ - 87)      # planes icon: pressed -> removes the planes
    yield 0.6
    T.check("popover icon button Layers to Planes (pressed, clicked): the planes are removed", not spike.find_planes(flat.name))
    yield from click(ox_ - 20, oy_ - 87)
    yield 0.8
    T.check("clicked again: the planes are back", len(spike.find_planes(flat.name)) == 1)
    yield from key('ESC')

    # ---- Duplicate / Merge buttons next to the list (sidebar)
    sx, sy = hb(ie, 'UI', label='Layers', prop='active_panel_category')
    yield from click(sx, sy)     # sidebar tab "Layers"
    yield 0.6
    flat.bfa_layers.active_index = [L.name for L in flat.bfa_layers.layers].index("Paint")      # a paintable layer (not the locked Render)
    yield 0.4
    for L in flat.bfa_layers.layers:
        L.select = False        # round 10: Duplicate acts on the selection; the earlier clicks may have left rows selected
    flat.bfa_layers.active_index = flat.bfa_layers.active_index
    yield 0.3
    n = len(flat.bfa_layers.layers)
    shot("u1_sidebar.png", box=(ie.x + ie.width - 600, ie.y, ie.x + ie.width, top(ie)))
    dx_, dy_ = hb(ie, 'UI', contains='Duplicate')
    yield from click(dx_, dy_)     # Duplicate button
    yield 0.6
    T.check("sidebar Duplicate button (clicked): one layer more (%d -> %d)" % (n, len(flat.bfa_layers.layers)), len(flat.bfa_layers.layers) == n + 1)
    shot("u1_sidebar_after_duplicate.png", box=(ie.x + ie.width - 600, ie.y, ie.x + ie.width, top(ie)))
    mx_, my_ = hb(ie, 'UI', contains='Merge Paint Layer Down')
    yield from click(mx_, my_)     # Merge Down button: the copy (active) goes into the original
    yield 0.6
    T.check("sidebar Merge Down button (clicked): the copy is merged, back to %d layers (now %d)" % (n, len(flat.bfa_layers.layers)),
            len(flat.bfa_layers.layers) == n)
    undo()
    yield 0.5
    flat = bpy.data.images[fname]
    sd.image = flat
    yield 0.4

    # ---- 16: tool shelf tab "Layer": opens by a click, and shelf / menu show the same operators
    lx, ly = hb(ie, 'TOOLS', label='Layer', prop='active_panel_category')
    yield from click(lx, ly)
    yield 0.6
    shot("u1_shelf_layer_tab.png", box=(ie.x, ie.y, ie.x + 500, top(ie)))
    tr = next(r for r in ie.regions if r.type == 'TOOLS')
    T.check("tool shelf has the tab 'Layer' and no 'Paint Over' tab", getattr(bpy.types, "IMAGE_PT_bfa_layer_shelf").bl_category == "Layer"
            and all(c.bl_category != "Paint Over" for c in bpy.types.Panel.__subclasses__() if hasattr(c, "bl_category")
                    and getattr(c, "bl_space_type", "") == 'IMAGE_EDITOR' and getattr(c, "bl_region_type", "") == 'TOOLS'))
    from bfa_paint_roundtrip_spike import toolshelf
    T.check("From 3D / Back to 3D: the wording table lists Pull Render, Pull Composite, Pull Viewport, Refresh Render",
            [e.text for e in toolshelf.from_3d_entries()] == ["Pull Render", "Pull Composite", "Pull Viewport", "Refresh Render"])

    # The three REAL surfaces draw into a recording layout; the operators they draw for "From 3D" are compared.
    class _Any:
        def __getattr__(self, name):
            return _Any()

        def __setattr__(self, name, value):
            pass

        def __call__(self, *a, **k):
            return _Any()

    class RecLayout:
        tear_off_width = 0.0

        def __init__(self):
            self.ops = []

        def operator(self, idname, text="", icon='NONE', **kw):
            self.ops.append((idname, text))
            return _Any()

        def column(self, **kw):
            return self

        def row(self, **kw):
            return self

        def __setattr__(self, name, value):
            if name == "ops":
                object.__setattr__(self, name, value)

        def __getattr__(self, name):
            return lambda *a, **k: self

    pkg = __import__("bfa_paint_roundtrip_spike")
    from bfa_paint_roundtrip_spike import ui as pui
    from bfa_paint_layers_spike import ui as lui
    ids = [e.idname for e in toolshelf.from_3d_entries()] if hasattr(toolshelf.from_3d_entries()[0], "idname") else None
    menu_l = RecLayout()
    with ctx():
        pui.layer_menu_paint_over(menu_l, bpy.context)
    shelf_l = RecLayout()

    class _FakeSelf:
        layout = shelf_l
    with ctx():
        bpy.types.IMAGE_PT_bfa_paint_over_from3d.draw(_FakeSelf, bpy.context)
    pop_l = RecLayout()
    with ctx():
        pui.draw_popover_body(pop_l, bpy.context)
    n = len(toolshelf.from_3d_entries())
    menu_ids = [o[0] for o in menu_l.ops][:n]
    shelf_ids = [o[0] for o in shelf_l.ops][:n]
    T.check("From 3D: menu and tool shelf draw the same operators in the same order (recorded from the real draw functions; the popover has no From 3D group)",
            len(menu_ids) == n and menu_ids == shelf_ids, "%s | %s" % (menu_ids, shelf_ids))
    with ctx():
        to3d = [e for e in toolshelf.to_3d_entries(bpy.context)]
    m = len(to3d)
    shelf2 = RecLayout()

    class _FakeSelf2:
        layout = shelf2
    with ctx():
        bpy.types.IMAGE_PT_bfa_paint_over_to3d.draw(_FakeSelf2, bpy.context)
    menu_to = [o[0] for o in menu_l.ops][n:n + m]
    shelf_to = [o[0] for o in shelf2.ops][:m]
    pop_to = [o[0] for o in pop_l.ops][:m]
    T.check("Back to 3D: menu, tool shelf and popover draw the same operators in the same order",
            m > 0 and menu_to == shelf_to == pop_to, "%s | %s | %s" % (menu_to, shelf_to, pop_to))

    # ---- Image > Open of an .ora (operator call with a file path: the file browser is not clicked)
    from bfa_paint_layers_spike import ora
    path = os.path.join(TMP, "u1_open.ora")
    ora.export_ora(flat, path)
    before = set(i.name for i in bpy.data.images)
    with ctx():
        bpy.ops.bfa_pl.open_ora('EXEC_DEFAULT', directory=os.path.dirname(path) + os.sep, files=[{"name": os.path.basename(path)}])
    yield 0.5
    new = [i for i in bpy.data.images if i.name not in before and stack_min.is_stack(i)]
    T.check("OPERATOR CALL bfa_pl.open_ora on an .ora file: opens it as a layered image and shows it", len(new) == 1 and sd.image == new[0],
            str([i.name for i in new]))
    # ---- add-ons off: the slots are empty again
    layers_addon.unregister()
    spike.unregister()
    T.check("add-ons off: every hook slot is empty", hooks.is_empty())
    yield 0.3
    shot("u1_addons_off_header.png", box=(ie.x, top(ie) - 30, ie.x + ie.width, top(ie)))


run_gen(T, gen)
