# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - research spike test: the Image Editor interface of the paint layers prototype, driven by real clicks (windowed).
"""Real ``event_simulate`` mouse clicks on the new placements (the click positions were read from the screenshots of
shots3.py for the window size of the dev machine, 2560 x 1009, Image Editor on the left):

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


def layer_names(flat):
    return [L.name for L in flat.bfa_layers.layers]


def gen():
    win, ie, v3 = yield from setup_ui_window()
    build_scene()
    s = bpy.context.scene
    sd = S["space"]
    sp3 = v3.spaces.active
    sp3.region_3d.view_perspective = 'CAMERA'
    with ctx():
        bpy.ops.render.render()
    yield 0.5
    hy = top(ie) - 15
    T.check("window geometry is the one the click positions were measured for (2560 x 1009)", (win.width, win.height) == (2560, 1009),
            "%d x %d" % (win.width, win.height))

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
    yield from click(ie.x + 703, hy)
    yield 0.3
    n_active = flat.bfa_layers.active_index
    yield from click(ie.x + 630, top(ie) - 95)       # the "Render" row of the popover list
    yield 0.4
    T.check("click on the header centre popover opened it and a click on the 'Render' row changed the active layer (%d -> %d)"
            % (n_active, flat.bfa_layers.active_index), flat.bfa_layers.active_index == 0 and n_active == 1)
    yield from key('ESC')
    flat.bfa_layers.active_index = 1
    flat.bfa_layers.layers[0].select = False      # round 10: the click on the popover row selected it; Duplicate now acts on the whole selection
    yield 0.4

    # ---- 16: header menu Layer -> Duplicate Layer
    n = len(flat.bfa_layers.layers)
    yield from click(ie.x + 327, hy)
    yield 0.3
    yield from click(ie.x + 380, top(ie) - 86)       # Duplicate Layer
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
    yield from click(ie.x + 232, hy)
    yield 0.3
    yield from click(ie.x + 264, top(ie) - 46)       # New Layered
    yield 0.6
    shot("u1_new_layered_dialog.png", box=(ie.x, ie.y, ie.x + 900, top(ie)))
    yield from click(ie.x + 221, top(ie) - 211)      # the "New Image" button of the dialog
    yield 0.8
    new = [i for i in bpy.data.images if i.name not in before and not i.name.startswith(".")]
    T.check("Image > New Layered (clicked, dialog confirmed with its button): a new layered image exists and is shown",
            len(new) == 1 and stack_min.is_stack(new[0]) and sd.image == new[0], str([i.name for i in new]))
    sd.image = flat
    yield 0.5

    # ---- 13: the top-right toggle initialises the planes
    shot_before = window_pixels()[v3.y:v3.y + v3.height, v3.x:v3.x + v3.width].copy()
    T.check("no planes before the toggle", not spike.find_planes(flat.name))
    yield from click(ie.x + 1167, hy)
    yield 1.2
    planes = spike.find_planes(flat.name)
    T.check("top-right toggle (clicked) with nothing sent: the planes object exists", len(planes) == 1 and not planes[0].hide_viewport,
            str([o.name for o in planes]))
    shot_after = window_pixels()[v3.y:v3.y + v3.height, v3.x:v3.x + v3.width].copy()
    changed = float((np.abs(shot_after[..., :3] - shot_before[..., :3]).max(axis=2) > 0.05).mean())
    shot("u1_3d_after_toggle.png", area=v3)
    T.check("the 3D View in camera view changed after the toggle (%.1f%% of its pixels)" % (100 * changed), changed > 0.005)
    yield from click(ie.x + 1167, hy)
    yield 0.8
    T.check("second click hides the planes (hide_viewport), they are still there",
            all(o.hide_viewport for o in spike.find_planes(flat.name)) and not flat.bfa_paint_over.visible_in_3d)
    yield from click(ie.x + 1167, hy)
    yield 0.8
    T.check("third click shows them again", all(not o.hide_viewport for o in spike.find_planes(flat.name)) and flat.bfa_paint_over.visible_in_3d)

    # ---- 14: popover icon buttons: Send to Camera on / off. The popover stays open after a click on an icon.
    T.check("not in the camera yet", not spike.in_camera(flat))
    yield from click(ie.x + 1185, hy)        # open the Paint Over popover
    yield 0.3
    yield from click(ie.x + 700 + 385, top(ie) - 102)
    yield 0.6
    T.check("popover icon button Send to Camera (clicked): the painting is a camera background", spike.in_camera(flat))
    shot("u1_popover_camera_on.png", box=(ie.x + 700, ie.y + 300, ie.x + ie.width, top(ie)))
    yield from click(ie.x + 700 + 385, top(ie) - 102)
    yield 0.6
    T.check("clicking the pressed icon removes it again", not spike.in_camera(flat))
    yield from click(ie.x + 700 + 465, top(ie) - 102)      # planes icon: pressed -> removes the planes
    yield 0.6
    T.check("popover icon button Layers to Planes (pressed, clicked): the planes are removed", not spike.find_planes(flat.name))
    yield from click(ie.x + 700 + 465, top(ie) - 102)
    yield 0.8
    T.check("clicked again: the planes are back", len(spike.find_planes(flat.name)) == 1)
    yield from key('ESC')

    # ---- Duplicate / Merge buttons next to the list (sidebar)
    yield from click(ie.x + 1308, top(ie) - 200)     # sidebar tab "Layers"
    yield 0.6
    flat.bfa_layers.active_index = [L.name for L in flat.bfa_layers.layers].index("Paint")      # a paintable layer (not the locked Render)
    yield 0.4
    n = len(flat.bfa_layers.layers)
    shot("u1_sidebar.png", box=(ie.x + 1000, ie.y, ie.x + ie.width, top(ie)))
    yield from click(ie.x + 1275, top(ie) - 211)     # Duplicate button
    yield 0.6
    T.check("sidebar Duplicate button (clicked): one layer more (%d -> %d)" % (n, len(flat.bfa_layers.layers)), len(flat.bfa_layers.layers) == n + 1)
    shot("u1_sidebar_after_duplicate.png", box=(ie.x + 1000, ie.y, ie.x + ie.width, top(ie)))
    yield from click(ie.x + 1275, top(ie) - 230)     # Merge Down button: the copy (active) goes into the original
    yield 0.6
    T.check("sidebar Merge Down button (clicked): the copy is merged, back to %d layers (now %d)" % (n, len(flat.bfa_layers.layers)),
            len(flat.bfa_layers.layers) == n)
    undo()
    yield 0.5
    flat = bpy.data.images[fname]
    sd.image = flat
    yield 0.4

    # ---- 16: tool shelf tab "Layer": opens by a click, and shelf / menu show the same operators
    yield from click(ie.x + 11, top(ie) - 138)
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
