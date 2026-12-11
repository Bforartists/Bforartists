# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Dropping an .ora file on the Image Editor: bfa_pl.open_ora (the file handler's import operator), called the way the
drop calls it (directory + files), once as 'open as layered image' and once as 'add as layers' to a layered image.
The drop popup itself (invoke) is not driven here. env FLOAT=0|1."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *

T = Test("ora_drop")


def gen():
    import bfa_paint_layers_spike as addon
    from bfa_paint_layers_spike import ora
    try:
        addon.unregister()
    except Exception:
        pass
    addon.register()
    sp = setup_editor('VIEW', ui=False)
    flat = build_painting("flat", 64, 3)
    op("bfa_layer_group_new")
    op("bfa_layer_move_to", index=2, target=3, location='INTO')
    refresh()
    path = os.path.join(TMP, "drop.ora")
    ora.export_ora(bpy.data.images["flat"], path)
    n_src = len(bpy.data.images["flat"].bfa_layers.layers)
    plain = make_img("plain", 64, 64)
    sp.image = plain
    undo_push("before drop")
    yield 0.3
    with ctx():
        r = bpy.ops.bfa_pl.open_ora(directory=TMP, files=[{"name": "drop.ora"}])
    img = sp.image
    T.check("drop on an image: .ora opens as a layered image, shown in the editor", 'FINISHED' in r and img.bfa_layers.is_layered and img.name != "plain", img.name)
    T.check("groups survive the drop", any(l.is_group for l in img.bfa_layers.layers), [(l.name, l.is_group) for l in img.bfa_layers.layers])
    target = bpy.data.images["flat"]
    sp.image = target
    n0 = len(target.bfa_layers.layers)
    with ctx():
        r = bpy.ops.bfa_pl.open_ora(directory=TMP, files=[{"name": "drop.ora"}], as_layers=True)
    leaves = len(img.bfa_layers.layers)      # layers and groups: the groups are kept
    T.check("add as layers: the file's layers and groups are appended to the stack", 'FINISHED' in r and len(target.bfa_layers.layers) == n0 + leaves, "%d -> %d (+%d expected)" % (n0, len(target.bfa_layers.layers), leaves))
    T.check("no temporary images left", not any(i.name.startswith("drop") and i is not img and not i.name.startswith(".") for i in bpy.data.images if i.name.startswith("drop.") ) , [i.name for i in bpy.data.images])


run_gen(T, gen)
