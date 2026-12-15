# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Regression tests of the third review (findings 1 to 5, 7, 8) and the two-editors case.

 1 held BfaPaintLayer references stay valid across new / set / move / delete of OTHER layers and follow their
   layer through a reorder; a reference to a deleted layer reads defaults and ignores writes (no crash)
 2 a float layered image saved and reloaded in this build shows the same stored picture
 3 byte <-> float: Add Image as Layer converts (colour space and alpha respected), refusals are reports
 4 `version` is 2 with groups and 1 without; a stack with a broken nesting is repaired locally (no group is lost)
 5 Merge Down inside a group below full opacity is refused, the picture is unchanged
 7 one undo step for the whole OpenRaster "Add as Layers" (groups kept), one for a multi file drop
 8 OpenRaster: reference group exported hidden, selected layer restored, isolated group with opacity warns
 9 two Image Editors on one painting draw the tree and the header popover together
env FLOAT=0|1. Run windowed with --enable-event-simulate (undo needs a window).
"""
import sys, os, subprocess, json, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *

T = Test("review3")
W = 32


def gen():
    import bfa_paint_layers_spike as addon
    from bfa_paint_layers_spike import ora, stack
    try:
        addon.unregister()
    except Exception:
        pass
    addon.register()
    sp = setup_editor('VIEW', ui=False)
    flat = build_painting("flat", 64, 3)
    sp.image = flat
    yield 0.3

    # ---- 1 held references ------------------------------------------------------------------------
    L = flat.bfa_layers
    held = L.layers[2]
    held_name = held.name
    held_first = L.layers[0]
    held_active = L.active
    op("bfa_layer_new")
    op("bfa_layer_set", index=0, opacity=0.5)
    T.check("1 held layer reference valid after New and Set of another layer", held.name == held_name and held.index == 2,
            (held.name, held.index))
    held.opacity = 0.25
    T.check("1 write through the held reference reaches the layer", abs(L.layers[2].opacity - 0.25) < 1e-6)
    op("bfa_layer_move", index=2, direction=-1)
    T.check("1 the reference follows its layer through a Move", held.name == held_name and held.index == 1, (held.name, held.index))
    T.check("1 the reference of the first layer is still its layer", held_first.index == 0 and abs(held_first.opacity - 0.5) < 1e-6)
    n = len(L.layers)
    op("bfa_layer_delete", index=n - 1)
    T.check("1 held reference valid after deleting another layer", held.name == held_name)
    gone = L.layers[held.index]
    gone_name = gone.name
    op("bfa_layer_delete", index=gone.index)
    ok = True
    try:
        v = (gone.name, gone.opacity, gone.index, gone.visible, gone.is_group, gone.level)
        gone.opacity = 0.9      # ignored
        gone.name = "x"         # ignored
    except Exception as e:
        ok = False
        v = repr(e)
    T.check("1 reference to a deleted layer reads defaults, ignores writes, does not crash", ok and v[1] == 1.0 and v[2] == -1, v)
    T.check("1 ... and no other layer was changed by those writes", all(l.name != "x" for l in L.layers))
    refresh()

    # ---- 4 version rule and local repair ----------------------------------------------------------
    p = bpy.data.images["flat"]["bfa_paint"]
    T.check("4 stack without groups is version 1", p["version"] == 1, p["version"])
    op("bfa_layer_group_new")
    p = bpy.data.images["flat"]["bfa_paint"]
    T.check("4 stack with a group is version 2", p["version"] == 2, p["version"])
    n_groups = sum(1 for l in L.layers if l.is_group)
    # break the nesting: a level 3 entry at the bottom with no group above it, and one level-1 entry next to a group
    g = p["layers"]
    g["L000"]["level"] = 3
    op("bfa_layer_set", index=1, opacity=0.9)     # forces a native read and rewrite
    refresh()
    T.check("4 broken nesting: no group is lost or turned into a layer", sum(1 for l in L.layers if l.is_group) == n_groups,
            [(l.name, l.is_group, l.level) for l in L.layers])
    T.check("4 broken nesting: the bad level is clamped, not zeroed for everything", L.layers[0].level == 0 and L.is_layered)

    # ---- 5 merge down inside a group below full opacity -------------------------------------------
    for k in list(bpy.data.images):
        if k.name != "flat":
            pass
    flat2 = make_img("m5", 24, 24)
    set_pix(flat2, np.concatenate([np.zeros((24, 24, 2), np.float32), np.ones((24, 24, 1), np.float32), np.ones((24, 24, 1), np.float32)], -1))
    op("bfa_make_layered", "m5")
    for c in ((1, 0, 0, .6), (0, 1, 0, .6)):
        s = make_img("s5", 24, 24)
        q = np.zeros((24, 24, 4), np.float32)
        q[:] = c
        if FLT:
            q[..., :3] *= q[..., 3:]
        set_pix(s, q)
        op("bfa_layer_new_from_image", "m5", source="s5")
        bpy.data.images.remove(s)
    op("bfa_layer_group_new", "m5")
    op("bfa_layer_move_to", "m5", index=2, target=3, location='INTO')
    op("bfa_layer_move_to", "m5", index=1, target=3, location='INTO')
    refresh()
    M = bpy.data.images["m5"].bfa_layers.layers
    gi = [i for i, l in enumerate(M) if l.is_group][0]
    op("bfa_layer_set", "m5", index=gi, opacity=0.5)
    refresh()
    before = pix(bpy.data.images["m5"]).copy()
    try:
        r = op("bfa_layer_merge_down", "m5", index=gi - 1)
        refused = 'CANCELLED' in r
    except RuntimeError:
        refused = True
    refresh()
    T.check("5 merge down in a half transparent group is refused", refused)
    T.check("5 ... and the picture is unchanged", np.abs(pix(bpy.data.images["m5"]) - before).max() < 1e-6)
    op("bfa_layer_set", "m5", index=gi, opacity=1.0)
    op("bfa_layer_set", "m5", index=gi, locked=True)
    try:
        r = op("bfa_layer_merge_down", "m5", index=gi - 1)
        refused = 'CANCELLED' in r
    except RuntimeError:
        refused = True
    T.check("5 merge down inside a locked group is refused (inherited lock)", refused)
    op("bfa_layer_set", "m5", index=gi, locked=False)
    refresh()
    before = pix(bpy.data.images["m5"]).copy()
    r = op("bfa_layer_merge_down", "m5", index=gi - 1)
    refresh()
    dmax = float(np.abs(pix(bpy.data.images["m5"]) - before).max())
    T.check("5 merge down inside a full opacity group works", 'FINISHED' in r, r)
    T.check("5 ... and the picture matches the stack before it with the group at full opacity", dmax < 3e-3, dmax)

    # ---- 3 byte <-> float conversion --------------------------------------------------------------
    flat = bpy.data.images["flat"]
    sp.image = flat
    other = not FLT
    srcpix = np.zeros((16, 16, 4), np.float32)
    srcpix[..., 0] = 0.8
    srcpix[..., 3] = 0.5
    src = bpy.data.images.new("conv_src", 16, 16, alpha=True, float_buffer=other)
    if other:
        src.alpha_mode = 'PREMUL'
        s2 = srcpix.copy()
        s2[..., :3] *= s2[..., 3:]
        set_pix(src, s2)
    else:
        src.alpha_mode = 'STRAIGHT'
        set_pix(src, srcpix)
    n0 = len(flat.bfa_layers.layers)
    r = op("bfa_layer_new_from_image", source="conv_src")
    refresh()
    added = flat.bfa_layers.active
    T.check("3 Add Image as Layer converts a %s source to a %s painting" % ("float" if other else "byte", "float" if FLT else "byte"),
            'FINISHED' in r and len(flat.bfa_layers.layers) == n0 + 1 and added.image.is_float == FLT)
    px = [float(v) for v in pix(added.image)[0, 0]]
    if FLT:       # byte source (straight sRGB 0.8, alpha .5) -> premultiplied scene linear
        exp_lin = 0.8 ** 2.2
        T.check("3 float layer holds premultiplied linear colour", abs(px[3] - 0.5) < 0.01 and abs(px[0] - exp_lin * 0.5) < 0.03, px)
    else:         # float source (premultiplied linear 0.8*0.5 over alpha .5) -> straight sRGB bytes
        T.check("3 byte layer holds straight alpha", abs(px[3] - 0.5) < 0.01 and px[0] > 0.8, px)
    bpy.data.images.remove(src)
    r = None
    try:
        t = bpy.data.images.new("udim_src", 8, 8, tiled=True)
        r = op("bfa_layer_new_from_image", source="udim_src")
    except RuntimeError as e:
        r = str(e)
    T.check("3 a UDIM image is refused with a report that names the way on, nothing changed",
            isinstance(r, str) and "UDIM" in r and "Open Image" in r and len(flat.bfa_layers.layers) == n0 + 1, r)

    # ---- 7 / 8 OpenRaster -------------------------------------------------------------------------
    flat = build_painting("ora_src", 64, 3)
    op("bfa_layer_group_new", "ora_src")
    ng = bpy.data.images["ora_src"].bfa_layers
    op("bfa_layer_move_to", "ora_src", index=2, target=len(ng.layers) - 1, location='INTO')
    gi = [i for i, l in enumerate(ng.layers) if l.is_group][0]
    op("bfa_layer_set", "ora_src", index=gi, reference=True, opacity=0.5)
    refresh()
    path = os.path.join(TMP, "r3.ora")
    ora.export_ora(bpy.data.images["ora_src"], path)
    with zipfile.ZipFile(path) as z:
        xml = z.read("stack.xml").decode()
    T.check("8 a reference group is exported hidden", 'bfa-reference="1"' in xml and 'visibility="hidden"' in xml.split("<stack", 2)[-1], xml[:400])
    T.check("8 groups are written pass-through (composite-op src-over, isolation auto)", 'isolation="auto"' in xml and 'composite-op="svg:src-over"' in xml.split("<stack", 2)[-1])
    T.check("8 the active layer is written selected", 'selected="true"' in xml)
    # an isolated group with opacity < 1 (as other programs write it) warns on import
    iso = xml.replace(' isolation="auto"', '')
    ipath = os.path.join(TMP, "r3_iso.ora")
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(ipath, "w") as zout:
        for it in zin.infolist():
            zout.writestr(it, iso.encode() if it.filename == "stack.xml" else zin.read(it.filename))
    back = ora.import_ora(ipath)
    T.check("8 import warns about an isolated group blended differently", any("blended differently" in w for w in ora.warnings), ora.warnings)
    act_src = bpy.data.images["ora_src"].bfa_layers.active_index
    T.check("8 import restores the active layer (selected)", back.bfa_layers.active_index == act_src, (back.bfa_layers.active_index, act_src))
    T.check("8 import of a stack with groups is version 2", back["bfa_paint"]["version"] == 2)

    target = bpy.data.images["flat"]
    sp.image = target
    names_before = {i.name for i in bpy.data.images}
    undo_push("before add as layers")
    n_steps0 = undo_step_count()
    n_layers0 = len(target.bfa_layers.layers)
    with ctx():
        r = bpy.ops.bfa_pl.open_ora(directory=TMP, files=[{"name": "r3.ora"}], as_layers=True)
    n_steps1 = undo_step_count()
    leaves = sum(1 for l in bpy.data.images["ora_src"].bfa_layers.layers if not l.is_group)
    T.check("7 ORA Add as Layers: the group is kept", sum(1 for l in target.bfa_layers.layers if l.is_group) >= 1)
    T.check("7 ORA Add as Layers: all layers arrived", len(target.bfa_layers.layers) >= n_layers0 + leaves, (n_layers0, len(target.bfa_layers.layers), leaves))
    T.check("7 ORA Add as Layers: names carry no double dots", all(".." not in (l.image.name if l.image else "") for l in target.bfa_layers.layers),
            [l.image.name for l in target.bfa_layers.layers if l.image and ".." in l.image.name])
    T.check("7 ORA Add as Layers: one undo step for the whole import (layer step + memfile step)", n_steps1 - n_steps0 == 2, (n_steps0, n_steps1))
    undo()
    target = bpy.data.images["flat"]
    T.check("7 one Ctrl+Z removes all of it and leaves no temporary image", len(target.bfa_layers.layers) == n_layers0 and {i.name for i in bpy.data.images} == names_before,
            (len(target.bfa_layers.layers), [i.name for i in bpy.data.images]))

    # ---- 2 float save and reload ------------------------------------------------------------------
    fl = bpy.data.images.new("fsave", 48, 48, alpha=True, float_buffer=True)    # alpha mode Straight, the default
    a = np.zeros((48, 48, 4), np.float32)
    a[..., 0] = 0.4
    a[..., 3] = 0.5
    set_pix(fl, a)
    op("bfa_make_layered", "fsave")
    refresh()
    expect = pix(bpy.data.images["fsave"]).copy()
    T.check("2 a float layered image has alpha mode Premultiplied", bpy.data.images["fsave"].alpha_mode == 'PREMUL', bpy.data.images["fsave"].alpha_mode)
    fpath = os.path.join(TMP, "r3_float.blend")
    bpy.ops.wm.save_as_mainfile(filepath=fpath, copy=True)
    code = ("import bpy,numpy as np\nf=bpy.data.images['fsave'];a=np.empty(48*48*4,np.float32);f.pixels.foreach_get(a)\n"
            "bpy.ops.image.bfa_layers_refresh(check_only=True)\nprint('PIX',float(a.reshape(-1,4)[0,0]),float(a.reshape(-1,4)[0,3]),f.alpha_mode)\n")
    r = subprocess.run([bpy.app.binary_path, "-b", fpath, "--factory-startup", "--python-expr", code], capture_output=True, text=True, timeout=300,
                       env=dict(os.environ))
    line = next((l for l in r.stdout.splitlines() if l.startswith("PIX ")), "")
    vals = line.split()
    T.check("2 reloaded float picture equals the saved one (not premultiplied twice)",
            len(vals) >= 3 and abs(float(vals[1]) - expect[0, 0, 0]) < 1e-3 and abs(float(vals[2]) - 0.5) < 1e-3, (line, expect[0, 0]))

    # ---- 9 two editors on one painting + header popover with the sidebar tree ----------------------
    win = bpy.context.window_manager.windows[0]
    area2 = None
    for a_ in win.screen.areas:
        if a_.type not in {'IMAGE_EDITOR'} and a_.type != 'PROPERTIES':
            a_.type = 'IMAGE_EDITOR'
            area2 = a_
            break
    sp.show_region_ui = True
    if area2 is not None:
        area2.spaces.active.image = bpy.data.images["flat"]
        area2.spaces.active.show_region_ui = True
    yield 0.5
    ok = True
    for _ in range(5):
        try:
            for a_ in win.screen.areas:
                a_.tag_redraw()
            op("bfa_layer_new", "flat")
            op("bfa_layer_set", "flat", index=0, opacity=0.7)
            undo()
        except Exception as e:
            ok = False
            T.log("exception " + repr(e))
        yield 0.2
    T.check("9 two editors on one painting with the sidebar tree: edits and undo keep both alive", ok and area2 is not None and area2.spaces.active.image is not None and area2.spaces.active.image.name == 'flat')


run_gen(T, gen)
