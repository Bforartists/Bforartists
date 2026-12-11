# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Layer groups (FORMAT.md v1.3): the data model, every layer operator on a stack with groups (undo and redo
restore exactly), group opacity / visibility in the flat picture against the independent numpy reference, the
older reader logic (a flat list of the leaf layers in the right order), the tree move (the drop of the layer
tree), the RNA properties of a group, an OpenRaster round trip with groups, and a file saved with groups opened
in vanilla Blender. env FLOAT=0|1.
Run: bforartists.exe --factory-startup --enable-event-simulate --python test_groups.py"""
import sys, os, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *

T = Test("groups")
SIZE = 64
VANILLA = os.environ.get("BFA_VANILLA_EXE", r"C:\3D_Stuff\build_windows_Lite_x64_vc17_Release\bin\blender.exe")


def stack_view(flat):
    """[(name, group, level)] bottom first, through the RNA collection."""
    return [(l.name, l.is_group, l.level) for l in flat.bfa_layers.layers]


def old_reader_leaves(flat):
    """What a reader from before groups does: count, L%03d keys, the `image` pointer of each (null = empty slot,
    skipped): the layer images in stack order."""
    p = flat["bfa_paint"]
    out = []
    for i in range(p["count"]):
        g = p["layers"]["L%03d" % i]
        im = g["image"]                       # must exist for every entry, a group stores a null pointer
        if im is not None:
            out.append(im.name)
    return out


def refdiff(flat):
    refresh()
    n, m = ref_diff(pix(flat), reference_flat(flat))
    return n, m


def check_op(label, fn):
    """Run fn, require FINISHED + a change, undo and redo restore the state exactly."""
    before = state()
    try:
        r = fn()
    except RuntimeError as ex:
        T.check(label + ": runs", False, str(ex).strip().splitlines()[-1])
        return None
    if 'FINISHED' not in r:
        T.check(label + ": runs", False, r)
        return None
    after = state()
    T.check(label + ": changes something", bool(diff_states(after, before)))
    undo()
    e = diff_states(state(), before)
    T.check(label + ": undo restores exactly", not e, e)
    redo()
    e = diff_states(state(), after)
    T.check(label + ": redo restores exactly", not e, e)
    return after


def gen():
    import bfa_paint_layers_spike as addon
    from bfa_paint_layers_spike import ora
    try:
        addon.unregister()
    except Exception:
        pass
    addon.register()
    sp = setup_editor('VIEW', ui=True)
    flat = build_painting("flat", SIZE, 4)          # Background, <src_img>, Layer, <src_img.001>... bottom first
    sp.image = flat
    undo_push("state0")
    yield 0.3
    names = [t[1] for t in describe(flat)["layers"]]
    T.check("painting built: 4 layers, no group yet", len(names) == 4 and not any(t[11] for t in describe(flat)["layers"]), names)

    # ---- add a group, move two layers into it ------------------------------------------------------------
    op("bfa_layer_set", index=2, make_active=True)
    r = check_op("new group above the active layer", lambda: op("bfa_layer_group_new"))
    flat = bpy.data.images["flat"]
    sv = stack_view(flat)
    T.check("the new group is at index 3 (above the active layer), empty", sv[3][1] and sv[3][2] == 0 and len(sv) == 5, sv)
    T.check("the new group is the active entry", flat.bfa_layers.active_index == 3)
    # layers 1 and 2 into the group (the drop of the tree does exactly this)
    check_op("move layer 2 into the group", lambda: op("bfa_layer_move_to", index=2, target=3, location='INTO'))
    flat = bpy.data.images["flat"]
    sv = stack_view(flat)
    T.check("after the move the child has level 1 and the group follows it", sv[2][2] == 1 and sv[3][1] and sv[3][2] == 0, sv)
    op("bfa_layer_move_to", index=1, target=3, location='INTO')
    flat = bpy.data.images["flat"]
    sv = stack_view(flat)
    T.check("two children in the group, the second on top (levels 0,1,1,0,0)", [s_[2] for s_ in sv] == [0, 1, 1, 0, 0] and sv[3][1], sv)
    T.check("an older reader sees the leaf layers in order (group = empty slot)",
            old_reader_leaves(flat) == [t[0] for t in describe(flat)["layers"] if t[0] is not None],
            old_reader_leaves(flat))
    T.check("the group stores a null image pointer (older readers need the key)", "image" in flat["bfa_paint"]["layers"]["L002"] or "image" in flat["bfa_paint"]["layers"]["L001"])
    n, m = refdiff(flat)
    T.check("flat of a stack with a group equals the numpy reference", n == 0, "%d px off, max %.4f" % (n, m))
    yield 0.1

    # ---- group opacity / visibility ----------------------------------------------------------------------
    gi = next(i for i, s in enumerate(stack_view(flat)) if s[1])
    full = pix(flat).copy()
    flat.bfa_layers.layers[gi].opacity = 0.5
    undo_push("group opacity")
    n, m = refdiff(flat)
    half = pix(flat).copy()
    T.check("group opacity 0.5: flat equals the numpy reference (opacity multiplied into the children)", n == 0, "%d px off, max %.4f" % (n, m))
    T.check("group opacity 0.5: the picture changed", float(np.abs(half - full).max()) > 0.01, float(np.abs(half - full).max()))
    flat.bfa_layers.layers[gi].visible = False
    undo_push("group hidden")
    n, m = refdiff(flat)
    T.check("hidden group: flat equals the numpy reference", n == 0, "%d px off, max %.4f" % (n, m))
    flat.bfa_layers.layers[gi].visible = True
    flat.bfa_layers.layers[gi].opacity = 1.0
    undo_push("group back")
    n, m = refdiff(flat)
    T.check("group back to visible/1.0: flat equals the first picture", float(np.abs(pix(flat) - full).max()) < 1e-6 and n == 0)
    flat.bfa_layers.layers[gi].opacity = 0.5
    undo_push("group opacity again")
    st = state()
    yield 0.1

    # ---- every operator on a stack with a group ----------------------------------------------------------
    flat = bpy.data.images["flat"]
    gi = next(i for i, s in enumerate(stack_view(flat)) if s[1])
    op("bfa_layer_set", index=gi, make_active=True)
    check_op("new layer with the group active: goes inside it", lambda: op("bfa_layer_new"))
    flat = bpy.data.images["flat"]
    T.check("new layer inside the active group has level 1 (3 children now)", sum(1 for s in stack_view(flat) if s[2] == 1) == 3, stack_view(flat))
    undo()                                           # back to the state before (keeps the test state simple)
    yield 0.1
    flat = bpy.data.images["flat"]
    gi = next(i for i, s in enumerate(stack_view(flat)) if s[1])
    check_op("duplicate the group", lambda: op("bfa_layer_duplicate", index=gi))
    flat = bpy.data.images["flat"]
    sv = stack_view(flat)
    undo()
    flat = bpy.data.images["flat"]
    T.check("duplicate of a group with 2 children makes 3 entries", len(sv) == len(stack_view(flat)) + 3, "%d vs %d" % (len(sv), len(stack_view(flat))))
    try:
        r = op("bfa_layer_merge_down", index=2)
        refused = 'FINISHED' not in r
    except RuntimeError:
        refused = True
    gop = bpy.data.images["flat"].bfa_layers.layers[gi].opacity
    T.check("merge down inside a group below full opacity is refused (pass-through opacity cannot be baked)", refused or gop >= 1.0, gop)
    op("bfa_layer_set", index=gi, opacity=1.0)
    check_op("merge down two layers inside the group (group at full opacity)", lambda: op("bfa_layer_merge_down", index=2))
    flat = bpy.data.images["flat"]
    try:
        r = op("bfa_layer_merge_down", index=gi)
        T.check("merge down of a group is refused", 'FINISHED' not in r)
    except RuntimeError:
        T.check("merge down of a group is refused", True)
    sv = stack_view(flat)
    below_group = next((i for i, s in enumerate(sv) if s[1]), None)
    try:
        r = op("bfa_layer_merge_down", index=0 if sv[0][2] else below_group + 1)
        refused = 'FINISHED' not in r
    except RuntimeError:
        refused = True
    T.check("merge down across a group border is refused", refused)
    flat = bpy.data.images["flat"]
    kids = [i for i, s_ in enumerate(stack_view(flat)) if s_[2] == 1]
    T.check("after the merge the group has one child", len(kids) == 1, stack_view(flat))
    check_op("move the bottom layer up over the group", lambda: op("bfa_layer_move", index=0, direction=1))
    flat = bpy.data.images["flat"]
    sv = stack_view(flat)
    gi = next(i for i, s in enumerate(sv) if s[1])
    check_op("move the group up/down among its siblings", lambda: op("bfa_layer_move", index=gi, direction=1))
    flat = bpy.data.images["flat"]
    gi = next(i for i, s in enumerate(stack_view(flat)) if s[1])
    imgs_before = sorted(im.name for im in bpy.data.images)
    check_op("delete the group with its children", lambda: op("bfa_layer_delete", index=gi))
    flat = bpy.data.images["flat"]
    # (check_op undid and redid: the group is gone now)
    T.check("delete of a group removes its layer images too (the group's child)", len([n for n in imgs_before if n.startswith(".flat.")]) -
            len([im for im in bpy.data.images if im.name.startswith(".flat.")]) == 1)
    T.check("after the delete no group is left", not any(s[1] for s in stack_view(flat)), stack_view(flat))
    yield 0.1

    # ---- node_move rules ---------------------------------------------------------------------------------
    undo()                                           # bring the group back
    flat = bpy.data.images["flat"]
    sv = stack_view(flat)
    gi = next(i for i, s in enumerate(sv) if s[1])
    try:
        kid = next(i for i, s_ in enumerate(sv) if s_[2] == 1)
        r = op("bfa_layer_move_to", index=gi, target=kid, location='ABOVE')
        T.check("group above its own child is refused", 'FINISHED' not in r)
    except RuntimeError:
        T.check("group above its own child is refused", True)
    try:
        r = op("bfa_layer_move_to", index=0, target=gi, location='INTO')
        T.check("a layer moves into a group", 'FINISHED' in r)
    except RuntimeError as ex:
        T.check("a layer moves into a group", False, str(ex).strip().splitlines()[-1])
    try:
        leaf = next(i for i, s_ in enumerate(stack_view(bpy.data.images["flat"])) if not s_[1] and i != 0)
        r = op("bfa_layer_move_to", index=0, target=leaf, location='INTO')
        T.check("moving into a layer (not a group) is refused", 'FINISHED' not in r)
    except RuntimeError:
        T.check("moving into a layer (not a group) is refused", True)
    yield 0.1

    # ---- a file saved with groups opened in vanilla Blender ------------------------------------------------
    flat = bpy.data.images["flat"]
    path = os.path.join(TMP, "groups_saved.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    leaf_names = [t[0] for t in describe(flat)["layers"] if t[0]]
    flat_pix_sum = float(pix(flat).sum())
    if os.path.exists(VANILLA):
        code = ("import bpy,sys;f=bpy.data.images['flat'];p=f['bfa_paint'];"
                "names=[p['layers']['L%03d'%i]['image'].name for i in range(p['count']) if p['layers']['L%03d'%i]['image']];"
                "import numpy as np;a=np.empty(f.size[0]*f.size[1]*4,np.float32);f.pixels.foreach_get(a);"
                "print('VAN',repr(names),float(a.sum()),f.size[0],[bpy.data.images[n].size[0] for n in names]);")
        r = subprocess.run([VANILLA, "-b", path, "--factory-startup", "--python-expr", code], capture_output=True, text=True, timeout=300)
        line = next((l for l in r.stdout.splitlines() if l.startswith("VAN ")), "")
        T.check("vanilla Blender opens the file with groups: flat and every layer image are there and the flat pixel sum is equal (byte and float: a float flat is stored premultiplied with alpha mode Premultiplied, so a reload does not multiply twice)",
                bool(line) and all(n in line for n in leaf_names) and abs(float(line.split("]")[1].split()[0]) - flat_pix_sum) / max(flat_pix_sum, 1) < 1e-3,
                line or (r.stderr or r.stdout)[-300:])
    else:
        T.log("SKIP vanilla Blender not found at %s" % VANILLA)

    # ---- OpenRaster round trip with groups ---------------------------------------------------------------
    flat = bpy.data.images["flat"]
    refresh()
    ora_path = os.path.join(TMP, "groups.ora")
    ora.export_ora(flat, ora_path)
    import zipfile
    xml = zipfile.ZipFile(ora_path).read("stack.xml").decode()
    T.check("ORA: the group is a nested <stack> element", xml.count("<stack") >= 2, xml[:200])
    back = ora.import_ora(ora_path, name="from_ora", float_buffer=FLT)
    sv0, sv1 = stack_view(flat), stack_view(back)
    T.check("ORA: same structure after the round trip (group flag and levels)", [(s[1], s[2]) for s in sv0] == [(s[1], s[2]) for s in sv1], "%s vs %s" % (sv0, sv1))
    g0 = next(l for l in flat.bfa_layers.layers if l.is_group)
    g1 = next(l for l in back.bfa_layers.layers if l.is_group)
    T.check("ORA: group opacity and name survive", abs(g0.opacity - g1.opacity) < 1e-3 and g0.name == g1.name, (g0.opacity, g1.opacity, g0.name, g1.name))
    refresh()
    n, m = ref_diff(pix(back), reference_flat(back))
    T.check("ORA: the imported stack's flat equals its numpy reference", n == 0, "%d px off, max %.4f" % (n, m))
    a, b = pix(flat), pix(back)
    T.check("ORA: imported picture is close to the original (8 bit PNG rounding)", float(np.abs(a - b).max()) < 0.02, float(np.abs(a - b).max()))


run_gen(T, gen)
