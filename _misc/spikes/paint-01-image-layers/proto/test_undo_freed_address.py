# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Fix round 9, item 1: after Ctrl+Z (and redo) a layer's image pointer must never be the flat itself.

The defect (measured, FINDINGS.md "Fix round 9"): an operator frees a layer image (Apply Transform, Auto Apply, Delete Layer, Merge
Down ...). The memfile step before it holds the flat with an ID property `image` that still carries the ADDRESS the layer image had.
On undo the read puts the flat into a temporary block first, and malloc may hand out exactly the address of the image that was just
freed: the self reference remap of the swap then rewrites that raw pointer to the flat. About 5 percent of the undos, never when a fake
user keeps the layer image alive (so every layer image here has NO fake user, only the flat has one, as in the real use).

Each scenario is run SCEN_N times (default 150) in this cycle:  user step -> operator -> Ctrl+Z -> check -> Ctrl+Shift+Z -> check ->
Ctrl+Z -> check -> a Move of a layer (it must work) -> Ctrl+Z.  "check" = no layer image is the flat, every layer has the image
(datablock name), size, pixels (hash) and placement it had in that state, the number of layers is right. Several layers deleted at once,
two layers that share a display name, and a group are in the painting.
Scenarios: apply (Apply Transform), autoapply (a Move with Auto Apply on), delete (one layer), delete_multi (three selected layers),
merge_down. env: FLOAT=0|1, N=<iterations>, SCEN=<comma list>, GOFF=1 (profile with Global Undo off, asserted).
Run: bforartists.exe --factory-startup --enable-event-simulate --python test_undo_freed_address.py"""
import sys, os, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *

GOFF = os.environ.get("GOFF") == "1"
T = Test("undo_freed_address" + ("_goff" if GOFF else ""))
N = int(os.environ.get("N", "150"))
SCEN = os.environ.get("SCEN", "apply,autoapply,delete,delete_multi,merge_down").split(",")
CW, CH = 128, 96
TAG = "p"
# name, size, offset, scale, rotation
SPEC = [("base", (CW, CH), (0, 0), 1.0, 0.0),
        ("l1", (80, 60), (10.0, 5.0), 0.8, 0.3),
        ("l2", (64, 48), (-6.0, 8.0), 1.0, 0.0),
        ("dup", (50, 40), (20.0, 10.0), 1.0, 0.0),
        ("dup", (40, 30), (30.0, 20.0), 1.0, 0.0)]


def build():
    for im in list(bpy.data.images):
        bpy.data.images.remove(im)
    flat = make_img(TAG, CW, CH)
    set_pix(flat, np.zeros((CH, CW, 4), np.float32))
    layers = {}
    for i, (name, (w, h), (ox, oy), sc, rot) in enumerate(SPEC):
        im = make_img(".%s.%s%s" % (TAG, name, "" if name != "dup" else str(i)), w, h)
        set_pix(im, random_layer(w, h, 40 + i, hole=0.2, alpha=1.0 if i == 0 else 0.9))
        if FLT:
            im.alpha_mode = 'PREMUL'
        layers["L%03d" % i] = {"image": im, "name": name, "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0,
                               "offset_x": float(ox), "offset_y": float(oy), "scale": sc, "rotation": rot}
    if FLT:
        flat.alpha_mode = 'PREMUL'
    flat["bfa_paint"] = {"version": 1, "active": 2, "count": len(SPEC), "layers": layers}
    flat.use_fake_user = True      # the flat only. A fake user on a layer image makes the failure disappear (it is not freed).
    op("bfa_layers_flatten", TAG)
    S["space"].image = flat
    flat.bfa_layers.auto_apply = False
    set_sel([3, 4])
    op("bfa_layer_group_new", TAG)          # the two layers named "dup" go into a group (entry 5)
    set_sel([])
    return flat


def snap():
    flat = bpy.data.images[TAG]
    out = []
    for l in flat.bfa_layers.layers:
        im = l.image
        out.append((l.name, im.name if im else None, tuple(im.size) if im else None,
                    hashlib.md5(pix(im).tobytes()).hexdigest()[:12] if im else None,
                    tuple(round(v, 4) for v in l.offset), round(l.scale[0], 5), round(l.scale[1], 5), round(l.rotation, 5)))
    return out


def never_flat():
    flat = bpy.data.images[TAG]
    return all(l.image is not None and l.image != flat for l in flat.bfa_layers.layers if not l.is_group)


def set_sel(idx):
    flat = bpy.data.images[TAG]
    for i, l in enumerate(flat.bfa_layers.layers):
        l.select = i in idx
    flat.bfa_layers.active_index = idx[-1] if idx else 2


def do_op(kind):
    flat = bpy.data.images[TAG]
    if kind == "apply":
        flat.bfa_layers.auto_apply = False
        return op("bfa_layer_transform_apply", TAG, index=1)
    if kind == "autoapply":
        flat.bfa_layers.auto_apply = True
        flat.bfa_layers.active_index = 1
        with ctx():
            return bpy.ops.transform.translate('EXEC_DEFAULT', True, value=(0.03, 0.0, 0.0), orient_type='GLOBAL')
    if kind == "delete":
        flat.bfa_layers.auto_apply = False
        return op("bfa_layer_delete", TAG, index=1)
    if kind == "delete_multi":
        flat.bfa_layers.auto_apply = False
        set_sel([1, 2, 3])
        with ctx():
            return bpy.ops.image.bfa_layer_key(action='DELETE')
    if kind == "merge_down":
        flat.bfa_layers.auto_apply = False
        return op("bfa_layer_merge_down", TAG, index=2)


def gen():
    sp = setup_editor('VIEW', ui=False)
    yield 0.5
    T.check("Global Undo as asked (%s)" % ("off" if GOFF else "on"), bpy.context.preferences.edit.use_global_undo == (not GOFF), bpy.context.preferences.edit.use_global_undo)
    for kind in SCEN:
        build()
        undo_push("start " + kind)
        yield 0.2
        bad = []
        rebuilt = 0
        for it in range(N):
            flat = bpy.data.images[TAG]
            if kind != "delete_multi":
                set_sel([])
                flat.bfa_layers.active_index = 2
            else:
                set_sel([1, 2, 3])
            flat.bfa_layers.auto_apply = (kind == "autoapply")
            pre = snap()
            undo_push("before %s %d" % (kind, it))
            yield 0.02
            try:
                r = do_op(kind)
            except RuntimeError as e:
                r = "ERR " + str(e).strip().splitlines()[-1]
            refresh()
            post = snap()
            ran = post != pre
            if not ran:
                bad.append((it, "operator changed nothing (%s)" % (r,)))
            undo()
            yield 0.03
            s1 = snap()
            ok1 = never_flat() and s1 == pre
            redo()
            yield 0.03
            s2 = snap()
            ok2 = never_flat() and s2 == post
            undo()
            yield 0.03
            s3 = snap()
            ok3 = never_flat() and s3 == pre
            # the next Move works
            flat = bpy.data.images[TAG]
            flat.bfa_layers.auto_apply = False
            flat.bfa_layers.active_index = 2
            for l in flat.bfa_layers.layers:
                l.select = False
            mv = None
            try:
                with ctx():
                    mv = bpy.ops.transform.translate('EXEC_DEFAULT', True, value=(0.05, 0.0, 0.0), orient_type='GLOBAL')
            except RuntimeError as e:
                mv = "ERR " + str(e).strip().splitlines()[-1]
            yield 0.02
            s4 = snap()
            ok4 = mv == {'FINISHED'} and never_flat() and s4[2][4][0] != pre[2][4][0]
            undo()
            yield 0.03
            if not (ok1 and ok2 and ok3 and ok4):
                bad.append((it, "undo ok=%s redo ok=%s undo2 ok=%s move ok=%s (move %s)  never_flat=%s" % (ok1, ok2, ok3, ok4, mv, never_flat())))
                # make the next iteration start from a sound painting
                build()
                undo_push("rebuilt after a failure")
                yield 0.1
                rebuilt += 1
        T.check("%s: %d x (operator, Ctrl+Z, redo, Ctrl+Z, Move): the layer image is never the flat, images / pixels / placement are exactly those of the state, the next Move works (%d bad)" % (kind, N, len(bad)), not bad, bad[:3])
    flat = bpy.data.images[TAG]
    T.check("no layer image of the painting is the flat at the end", never_flat())
    # fix round 9 item 6: the RUNTIME shear table is cleared when an undo starts (a shear never outlives an undo step). The test operator puts a
    # shear on layer 1 (no undo step of its own); after one undo the flat must be the plain picture again, not the sheared one.
    build()
    undo_push("shear a")
    yield 0.1
    undo_push("shear b")
    yield 0.1
    op("bfa_layer_test_shear", TAG, index=1, shear=0.45)
    refresh()
    flat = bpy.data.images[TAG]
    plain = reference_flat(flat)
    n_sheared, _m = ref_diff(pix(flat), plain)
    T.check("the test shear is drawn (%d px differ from the plain picture)" % n_sheared, n_sheared > 50)
    undo()
    yield 0.2
    refresh()
    flat = bpy.data.images[TAG]
    n_after, _m = ref_diff(pix(flat), reference_flat(flat))
    T.check("after one Ctrl+Z the runtime shear is gone: the flat is the plain picture again (%d px off)" % n_after, n_after == 0)


run_gen(T, gen)
