# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Undo matrix of the layer steps (windowed).  env: WALK=OBJECT|EDIT|SCULPT|POSE|WEIGHT_PAINT|TEXTURE_PAINT|IMGPAINT
GLOBALOFF=0|1  FLOAT=0|1  SEED=<n>  N=<actions>.

A seeded random walk of layer actions (set property, flip, apply, new / duplicate / delete layer, group, merge down, add
image, modal-less transform with and without Auto Apply, a stroke in IMGPAINT, a mode operator, an unrelated push). After
every action that made a visible undo step the FULL state (object mode, stack description, pixel hash of every layer
image, the set of layer images) is recorded. Then: undo all the way, redo all the way, 40 random back-and-forth moves;
every state must equal the recorded one and the mode must never change. One more undo past the bottom must change
nothing, and the redo that follows must work (Global Undo off included: Ctrl+Z at the bottom does nothing, like plain
Blender). The state covers a SECOND painting ("v", one RNA slider edit on it is part of the walk) and every 3D object.
The walk also has a Move of the cube through the 3D View (a real operator in another editor), a redo-panel repeat
(`ed.undo_redo` after changing the value of the last layer Move) and, in the strokes mode, brush strokes.
In OBJECT with Global Undo on, cases follow (script call, macro, nested operator, nested + Auto Apply, repeat last), each
followed by (a) an `ed.undo_push` and (b) a cube Move through the 3D View; each must keep its own step, the call itself
must have changed the state, and the number of visible steps it made is asserted (script / macro: 1, nested: 2, the
inner layer step and the outer operator's, repeat last: 2).
"""
import sys, os, random, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pcommon import *


def hand_stack(tag, fw, fh, tw, th, tf=None, seed=5):
    """flat `tag` with an opaque base and a top layer (tw x th) with alpha pattern and transform tf."""
    flat = make_img(tag, fw, fh)
    set_pix(flat, np.zeros((fh, fw, 4), np.float32))
    base = make_img(".%s.base" % tag, fw, fh)
    top = make_img(".%s.top" % tag, tw, th)
    rng = np.random.default_rng(seed)
    b = np.round(rng.random((fh, fw, 4)) * 255) / 255
    b[..., 3] = 1
    set_pix(base, b.astype(np.float32))
    yy, xx = np.mgrid[0:th, 0:tw]
    t = np.zeros((th, tw, 4), np.float32)
    t[..., 0] = xx / tw
    t[..., 1] = yy / th
    t[..., 2] = 0.5
    t[..., 3] = 1
    t[: th // 3, : tw // 3, 3] = 0.0
    if FLT:
        t[..., :3] *= t[..., 3:4]
    set_pix(top, t)
    if FLT:
        flat.alpha_mode = base.alpha_mode = top.alpha_mode = 'PREMUL'
    g = {"image": top, "name": "top", "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0}
    g.update(tf or {})
    flat["bfa_paint"] = {"version": 1, "active": 1, "count": 2, "layers": {
        "L000": {"image": base, "name": "base", "visible": 1, "opacity": 1.0, "blend": 0, "locked": 0, "reference": 0},
        "L001": g}}
    flat.use_fake_user = True
    bpy.ops.image.bfa_layers_flatten(image=tag)
    return flat




def setup_two(mode='VIEW'):
    """The Image Editor in the Properties area, the 3D View stays (a real operator can run in another editor)."""
    win = bpy.context.window_manager.windows[0]
    v3d = next(a for a in win.screen.areas if a.type == 'VIEW_3D')
    area = next(a for a in win.screen.areas if a.type == 'PROPERTIES')
    area.type = 'IMAGE_EDITOR'
    sp = area.spaces.active
    sp.mode = mode
    sp.cursor_location = (-5000.0, -5000.0)
    S.update(win=win, area=area, space=sp, region=next(r for r in area.regions if r.type == 'WINDOW'))
    S.update(v3d=v3d, v3d_region=next(r for r in v3d.regions if r.type == 'WINDOW'))
    return sp


def ctx3d():
    return bpy.context.temp_override(window=S["win"], area=S["v3d"], region=S["v3d_region"])


def names():
    path = os.environ["BFA_LAYERS_LOG"]
    with ctx():
        bpy.ops.image.bfa_undo_dump(tag="names", filepath=path)
    lines = open(path).read().splitlines()
    start = max(i for i, l in enumerate(lines) if l.startswith("UNDODUMP"))
    return [l.split(" name=")[-1] + ("*" if " active=1 " in l else "") for l in lines[start + 1:]
            if l.startswith("UNDOSTEP") and " skip=0 " in l]


def try_op(fn, *a, **kw):
    try:
        with ctx():
            return str(fn(*a, **kw))
    except Exception as e:
        return "ERR " + str(e).strip().splitlines()[-1]


WALK = os.environ.get("WALK", "OBJECT")
GOFF = os.environ.get("GLOBALOFF", "0") == "1"
SEED = int(os.environ.get("SEED", "1"))
NACT = int(os.environ.get("N", "22"))
T = Test("undo_matrix_%s%s_s%d" % (WALK, "_goff" if GOFF else "", SEED))
CW, CH = 128, 96
TAG = "w"
TAG2 = "v"


def X(fn, *a, **kw):
    return try_op(fn, *a, **kw)


def dump_steps(last=40):
    path = os.environ["BFA_LAYERS_LOG"]
    with ctx():
        bpy.ops.image.bfa_undo_dump(tag="dump", filepath=path)
    lines = open(path).read().splitlines()
    start = max(i for i, l in enumerate(lines) if l.startswith("UNDODUMP"))
    return [l.replace("UNDOSTEP ", "") for l in lines[start + 1:] if l.startswith("UNDOSTEP")][-last:]


def depth():
    """Number of visible undo steps up to and including the active one (steps that can be redone are not counted)."""
    nm = names()
    return next((i + 1 for i, n in enumerate(nm) if n.endswith("*")), len(nm))


def X3(fn, *a, **kw):
    try:
        with ctx3d():
            return str(fn(*a, **kw))
    except Exception as e:
        return "ERR " + str(e).strip().splitlines()[-1]


def mode():
    o = bpy.context.view_layer.objects.active
    return o.mode if o else None


def phash(img):
    a = np.empty(img.size[0] * img.size[1] * 4, np.float32)
    img.pixels.foreach_get(a)
    return hashlib.md5(np.round(a * (255 if not FLT else 4096)).astype(np.int32).tobytes()).hexdigest()[:8]


def painting(tag):
    f = bpy.data.images.get(tag)
    imgs = sorted(i.name for i in bpy.data.images if i.name.startswith("." + tag + "."))
    return (repr(describe(f)) if f else None, tuple(imgs),
            tuple((n, tuple(bpy.data.images[n].size), phash(bpy.data.images[n]), bpy.data.images[n].colorspace_settings.name,
                   bpy.data.images[n].alpha_mode, bpy.data.images[n].use_generated_float) for n in imgs))


def objects_state():
    return tuple((o.name, tuple(round(v, 4) for v in o.location), o.mode) for o in bpy.data.objects)


def snap():
    """Mode, both paintings (description, layer images, pixels) and every 3D object."""
    return (mode(), painting(TAG), painting(TAG2), objects_state())


class TEST_OT_nested(bpy.types.Operator):
    bl_idname = "test.nested_translate"
    bl_label = "Nested Translate"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        bpy.ops.transform.translate(value=(0.05, 0.0, 0.0))
        return {'FINISHED'}


class TEST_MT_macro(bpy.types.Macro):
    bl_idname = "test.macro_translate"
    bl_label = "Macro Translate"
    bl_options = {'REGISTER'}


def gen():
    import bfa_paint_layers_spike as addon
    try:
        addon.unregister()
    except Exception:
        pass
    addon.register()
    # GLOBALOFF: Global Undo is off from the start (the runner uses a user preferences file with it off, no --factory-startup),
    # so the undo stack has no "Original" memfile step: switching it off in a running session leaves that step in
    # the stack, a mixed state by design of Blender.
    sp = setup_two('VIEW')
    # the default limit (32 steps) drops the oldest steps while the cases run and would hide step counts
    bpy.context.preferences.edit.undo_steps = 200
    yield 0.5
    if GOFF:
        T.log("global undo:", bpy.context.preferences.edit.use_global_undo, "steps at start:", names())
        # Run with --factory-startup the preference is on again and the walk would pass without testing anything.
        T.check("GLOBALOFF=1 really runs with Global Undo off (needs a user preferences file with it off, no --factory-startup)",
                not bpy.context.preferences.edit.use_global_undo)
    f = hand_stack(TAG, CW, CH, 64, 48, dict(offset_x=10.0, offset_y=6.0, scale=0.8, rotation=0.3))
    hand_stack(TAG2, 64, 48, 32, 24, dict(offset_x=4.0, offset_y=3.0), seed=9)
    sp.image = f
    rnd = random.Random(SEED)
    # one RNA slider edit on the second painting, as the UI does it (a write and its undo push), before any mode is entered
    bpy.data.images[TAG2].bfa_layers.layers[1].opacity = 0.35
    undo_push("slider v (set-up)")
    yield 0.2
    if WALK == "POSE":
        with ctx3d():
            bpy.ops.object.select_all(action='DESELECT')
            bpy.ops.object.armature_add()
    else:
        with ctx3d():
            if not bpy.data.objects.get("Cube"):
                bpy.ops.mesh.primitive_cube_add()
    ob = bpy.context.view_layer.objects.active
    if WALK == "TEXTURE_PAINT":
        mat = bpy.data.materials.new("m")
        mat.use_nodes = True
        tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.new("tp_img", 64, 64)
        ob.data.materials.append(mat)
    if WALK not in ("OBJECT", "IMGPAINT"):
        with ctx3d():
            bpy.ops.object.mode_set(mode=WALK)
        yield 0.3
    if WALK == "IMGPAINT":
        setup_paint_brush(20)
    T.log("mode:", mode(), "global undo off:", GOFF)
    undo_push("start")
    yield 0.3

    def mode_op():
        if WALK == "EDIT":
            return X3(bpy.ops.mesh.subdivide, 'EXEC_DEFAULT', True)
        if WALK == "SCULPT":
            return X3(bpy.ops.paint.mask_flood_fill, 'EXEC_DEFAULT', True, mode='VALUE', value=0.5)
        if WALK == "POSE":
            return X3(bpy.ops.pose.select_all, 'EXEC_DEFAULT', True, action='TOGGLE')
        if WALK == "OBJECT" and GOFF:
            # Global Undo off in Object Mode: no object operator and no property edit is undoable in plain Blender, so the walk
            # has none (the layer steps are the only steps)
            return X(bpy.ops.ed.undo_push, message="marker")
        if WALK == "OBJECT":
            # a real operator in another editor: a Move of the cube through the 3D View
            return X3(bpy.ops.transform.translate, 'EXEC_DEFAULT', True, value=(round(rnd.random(), 2), 0.0, 0.0))
        return X(bpy.ops.ed.undo_push, message="marker")

    def nlayers():
        return len(bpy.data.images[TAG].bfa_layers.layers)

    def auto(v):
        bpy.context.scene.bfa_layer_auto_apply = v

    def act_set():
        return X(bpy.ops.image.bfa_layer_set, image=TAG, index=min(1, nlayers() - 1), offset_x=float(rnd.randint(0, 40)))

    def act_translate(a):
        def fn():
            auto(a)
            return X(bpy.ops.transform.translate, 'EXEC_DEFAULT', True, value=(rnd.random() * 0.1, 0.02, 0.0))
        return fn

    def act_redo_panel():
        # a layer Move, then the redo panel's repeat with another value: ONE visible step with the new value
        auto(False)
        r = X(bpy.ops.transform.translate, 'EXEC_DEFAULT', True, value=(0.03, 0.0, 0.0))
        if "FINISHED" not in r:
            return r
        bpy.context.window_manager.operators[-1].properties.value = (round(rnd.random() * 0.1, 3), 0.0, 0.0)
        return "move " + r + " redo " + X(bpy.ops.ed.undo_redo, 'EXEC_DEFAULT', True)

    def act_slider2():
        # the second painting: one RNA slider edit and its undo push, as the UI does it
        bpy.data.images[TAG2].bfa_layers.layers[1].opacity = round(0.1 + 0.8 * rnd.random(), 2)
        return X(bpy.ops.ed.undo_push, message="slider v")

    def act_stroke():
        return str(stroke(0.5, (rnd.random(), rnd.random(), 0.2)))

    def pick_sel(count):
        """Select `count` - 1 random entries besides the active one (RNA, the key `selected`, no undo step of its own). The active
        layer is NOT changed here: `active` is part of the compared state, and a write without an undo step would be restored
        by the operator's undo (the layer step stores the description from the moment the operator ran). `selected` is not part
        of the compared state (the selection tests are in test_layer_selection_ops.py)."""
        im = bpy.data.images[TAG]
        L = im.bfa_layers.layers
        act = im.bfa_layers.active_index
        others = [i for i in range(len(L)) if i != act]
        idx = set(rnd.sample(others, min(count - 1, len(others))))
        for i, l in enumerate(L):
            l.select = i in idx
        return sorted(idx | {act})

    def sel_op(fn, count=2, leaves_only=False):
        """Round 10: an operator on a selection (no explicit index), the selection made right before it."""
        def run():
            L = bpy.data.images[TAG].bfa_layers.layers
            if leaves_only and sum(1 for l in L if not l.is_group) < 3:
                return "SKIP"
            pick_sel(count)
            return fn()
        return run

    ACTS = [("set", act_set),
            ("flip", lambda: X(bpy.ops.image.bfa_layer_flip, image=TAG, index=min(1, nlayers() - 1))),
            ("apply", lambda: X(bpy.ops.image.bfa_layer_transform_apply, image=TAG, index=min(1, nlayers() - 1))),
            ("new", lambda: X(bpy.ops.image.bfa_layer_new, image=TAG)),
            ("dup", lambda: X(bpy.ops.image.bfa_layer_duplicate, image=TAG)),
            ("delete", lambda: X(bpy.ops.image.bfa_layer_delete, image=TAG) if nlayers() > 2 else "SKIP"),
            ("group", lambda: X(bpy.ops.image.bfa_layer_group_new, image=TAG)),
            ("merge", lambda: X(bpy.ops.image.bfa_layer_merge_down, image=TAG) if nlayers() > 2 else "SKIP"),
            # round 10: operators on a selection of layers
            ("multi_delete", sel_op(lambda: X(bpy.ops.image.bfa_layer_delete, image=TAG) if nlayers() > 3 else "SKIP", 2)),
            ("multi_dup", sel_op(lambda: X(bpy.ops.image.bfa_layer_duplicate, image=TAG), 2)),
            ("group_sel", sel_op(lambda: X(bpy.ops.image.bfa_layer_group_new, image=TAG), 2)),
            ("merge_sel", sel_op(lambda: X(bpy.ops.image.bfa_layer_merge_selected, image=TAG), 2, True)),
            ("multi_move", sel_op(lambda: X(bpy.ops.image.bfa_layer_move, image=TAG, direction=rnd.choice((-1, 1))), 2)),
            # round 11: transforms and placement operators on a selection of layers
            ("multi_translate", sel_op(lambda: (auto(False), X(bpy.ops.transform.translate, 'EXEC_DEFAULT', True, value=(rnd.random() * 0.1, 0.02, 0.0)))[1], 3)),
            ("multi_rotate", sel_op(lambda: (auto(False), X(bpy.ops.transform.rotate, 'EXEC_DEFAULT', True, value=0.1 + rnd.random() * 0.3, orient_axis='Z'))[1], 3)),
            ("multi_scale", sel_op(lambda: (auto(False), X(bpy.ops.transform.resize, 'EXEC_DEFAULT', True, value=(1.2, 1.2, 1.2)))[1], 3)),
            # round 14: a Global (canvas axes) non-uniform scale of one layer and of a selection: a result that fits stays a plain placement, one that does not
            # is baked (runtime shear only, nothing sheared is ever stored, FORMAT.md "Shear is never stored"; fix round 9: into the box of the parallelogram)
            ("global_scale", lambda: (auto(False), X(bpy.ops.transform.resize, 'EXEC_DEFAULT', True, value=(1.0 + rnd.random() * 0.5, 0.7 + rnd.random() * 0.3, 1.0), constraint_axis=(True, True, False), orient_type='GLOBAL'))[1]),
            ("multi_global_scale", sel_op(lambda: (auto(False), X(bpy.ops.transform.resize, 'EXEC_DEFAULT', True, value=(1.0 + rnd.random() * 0.5, 1.0, 1.0), constraint_axis=(True, False, False), orient_type='GLOBAL'))[1], 3)),
            ("multi_apply", sel_op(lambda: X(bpy.ops.image.bfa_layer_transform_apply, image=TAG), 3)),
            ("multi_fit", sel_op(lambda: X(bpy.ops.image.bfa_layer_fit, image=TAG, mode='FILL'), 3)),
            ("multi_flip", sel_op(lambda: X(bpy.ops.image.bfa_layer_flip, image=TAG), 2)),
            ("translate", act_translate(False)),
            ("translate_auto", act_translate(True)),
            ("redo_panel", act_redo_panel),
            ("mode_op", mode_op)]
    if WALK in ("OBJECT", "IMGPAINT") and not GOFF:
        # Only where a memfile step follows: in Edit / Sculpt / Pose ... Mode plain Blender loses the edit of a property of
        # ANOTHER datablock on undo (measured with a Scene property in the review: it is back at the old value after the
        # second undo), so there the slider edit on painting "v" is made once in the set-up, before the mode is entered.
        ACTS.append(("slider_v", act_slider2))
    if WALK == "IMGPAINT":
        ACTS.append(("stroke", act_stroke))
        ACTS.append(("stroke", act_stroke))
    skip = set(os.environ.get("SKIP", "").split(",")) - {""}
    ACTS = [a for a in ACTS if a[0] not in skip]       # SKIP=flip,redo_panel : bisect a failing walk
    states = [snap()]
    labels = ["start"]
    bad_steps = 0
    seq = [x for x in os.environ.get("SEQ", "").split(",") if x]     # SEQ=set,mode_op,apply : a fixed list instead of a random walk
    amap = dict(ACTS)
    for k in range(len(seq) if seq else NACT):
        label, fn = (seq[k], amap[seq[k]]) if seq else rnd.choice(ACTS)
        n0 = depth()
        s_before = states[-1]
        r = fn()
        yield 0.25
        grown = depth() - n0
        changed = snap() != s_before
        T.log("FWD %2d %-15s %s visible steps +%d changed %s" % (k, label, r[:60], grown, changed))
        if grown > 0:
            # one visible step per action (the very first one with Global Undo off also makes the "Original" base step)
            if grown != 1 and not (grown == 2 and len(states) == 1 and GOFF):
                bad_steps += 1
                T.log("   !! %s made %d visible steps" % (label, grown))
            states.append(snap())
            labels.append(label)
        elif changed and label not in ("redo_panel",):
            bad_steps += 1
            T.log("   !! %s changed the state without a visible undo step" % label)
    n = len(states) - 1
    T.log("recorded", n, "visible steps; mode", mode())
    if os.environ.get("VERBOSE"):
        for l in dump_steps():
            T.log("   STEP", l)
    T.check("every action that changed the state made exactly one visible undo step", bad_steps == 0, "%d wrong" % bad_steps)
    bad = 0

    def cmp(tag, i):
        nonlocal bad
        got = snap()
        if got != states[i]:
            bad += 1
            parts = ["mode", "w", "v", "objects"]
            T.log("MISMATCH", tag, "state", i, labels[i], "differs in:", [parts[j] for j in range(4) if got[j] != states[i][j]])
            for j in (1, 2):
                if got[j] != states[i][j]:
                    T.log("   %s: description %s, layer images %s, pixels %s" % (parts[j], got[j][0] == states[i][j][0], got[j][1] == states[i][j][1], got[j][2] == states[i][j][2]))
                    if got[j][2] != states[i][j][2]:
                        gd = {x[0]: x for x in got[j][2]}
                        for x in states[i][j][2]:
                            if gd.get(x[0]) != x:
                                T.log("     image %s: want %s got %s" % (x[0], x[1:], (gd.get(x[0]) or ("missing",))[1:]))
                    if got[j][0] != states[i][j][0] and os.environ.get("VERBOSE"):
                        T.log("     got ", got[j][0][:300])
                        T.log("     want", states[i][j][0][:300])

    for i in range(n, 0, -1):
        undo(); yield 0.2
        cmp("undo", i - 1)
    if GOFF and WALK != "EDIT":
        # (Edit Mode with Global Undo off: its own undo type exists, below its first step plain Blender goes to the
        # "Original" memfile of the file load, not our business.)
        # one more Ctrl+Z past the bottom: nothing may change (plain Blender: Ctrl+Z at the bottom does nothing). With
        # Global Undo on the step below is the "Original" memfile step of the file load: a legitimate target in plain
        # Blender too (the file as loaded), so this is only asserted with Global Undo off.
        try:
            undo()
        except RuntimeError:
            pass
        yield 0.3
        cmp("past the bottom", 0)
    for i in range(1, n + 1):
        redo(); yield 0.2
        cmp("redo", i)
    pos = n
    for j in range(40):
        if pos > 0 and (pos == n or rnd.random() < 0.5):
            undo(); pos -= 1
        else:
            redo(); pos += 1
        yield 0.2
        cmp("random", pos)
    T.check("%s walk (seed %d, %d steps): every undo / redo / random state equals the recorded one (mode, both paintings, objects), "
            "and (Global Undo off) one Ctrl+Z past the bottom changes nothing" % (WALK, SEED, n), bad == 0, "%d bad" % bad)
    if n < 5:
        T.check("walk produced enough steps", False, n)

    if WALK == "OBJECT" and not GOFF:
        # ---- script call / macro / nested / repeat last, each followed by (a) ed.undo_push and (b) a cube Move
        bpy.utils.register_class(TEST_OT_nested)
        bpy.utils.register_class(TEST_MT_macro)
        m = TEST_MT_macro.define("TRANSFORM_OT_translate")
        m.properties.value = (0.05, 0.0, 0.0)
        cases = (("script (undo=False)", 1, lambda: X(bpy.ops.transform.translate, value=(0.04, 0.0, 0.0))),
                 ("macro", 1, lambda: X(bpy.ops.test.macro_translate, 'EXEC_DEFAULT', True)),
                 ("nested operator", 2, lambda: X(bpy.ops.test.nested_translate, 'EXEC_DEFAULT', True)),
                 ("nested + Auto Apply", 2, lambda: (auto(True), X(bpy.ops.test.nested_translate, 'EXEC_DEFAULT', True))[1]),
                 ("repeat last", 2, lambda: (X(bpy.ops.transform.translate, 'EXEC_DEFAULT', True, value=(0.03, 0, 0)),
                                             X(bpy.ops.screen.repeat_last, 'EXEC_DEFAULT', True))[1]))
        for follow in ("undo_push", "cube move"):
            for label, expect, call in cases:
                tag = "%s / %s" % (label, follow)
                auto(False) if "Auto" not in label else None
                # a layer, never a group (round 10: the walk makes groups more often, and a group cannot be transformed)
                bpy.data.images[TAG].bfa_layers.active_index = next(i for i, l in enumerate(bpy.data.images[TAG].bfa_layers.layers) if not l.is_group)
                undo_push("before " + label)
                yield 0.3
                s0 = snap()
                c0 = depth()
                r = call()
                yield 0.4
                s1 = snap()
                c1 = depth()
                T.log("CASE", tag, "call result", r[:30], "depth", c0, "->", c1, names()[-5:])
                T.check("%s: the call changed the layer (%s)" % (tag, r[:40]), s1 != s0)
                T.check("%s: the call made exactly %d visible step(s)" % (tag, expect), c1 - c0 == expect, "%d" % (c1 - c0))
                if follow == "undo_push":
                    undo_push("after " + label)
                else:
                    X3(bpy.ops.transform.translate, 'EXEC_DEFAULT', True, value=(0.5, 0.0, 0.0))
                yield 0.3
                s2 = snap()
                nm = names()
                T.check("%s: the following %s is its own visible step (%s)" % (tag, follow, nm[-2:]), depth() == c1 + 1)
                undo(); yield 0.4   # only the following step
                T.check("%s: one Ctrl+Z undoes only the following step, the layer change stays" % tag, snap() == s1, "")
                for _ in range(expect):
                    undo(); yield 0.4
                T.check("%s: Ctrl+Z x%d more restores the state before the call (values AND pixels)" % (tag, expect), snap() == s0)
                for _ in range(expect):
                    redo(); yield 0.3
                T.check("%s: redo gives the state after the call, redo of the following step gives its state" % tag, snap() == s1)
                redo(); yield 0.3
                T.check("%s: redo of the following step" % tag, snap() == s2)
                undo(); yield 0.3
    T.done()


run_gen(T, gen)
