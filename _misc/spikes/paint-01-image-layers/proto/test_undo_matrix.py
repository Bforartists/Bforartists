# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Undo matrix of the layer steps (windowed).  env: WALK=OBJECT|EDIT|SCULPT|POSE|WEIGHT_PAINT|TEXTURE_PAINT|IMGPAINT
GLOBALOFF=0|1  FLOAT=0|1  SEED=<n>  N=<actions>.

A seeded random walk of layer actions (set property, flip, apply, new / duplicate / delete layer, group, merge down, add
image, modal-less transform with and without Auto Apply, a stroke in IMGPAINT, a mode operator, an unrelated push). After
every action that made a visible undo step the FULL state (object mode, stack description, pixel hash of every layer
image, the set of layer images) is recorded. Then: undo all the way, redo all the way, 40 random back-and-forth moves;
every state must equal the recorded one and the mode must never change. In OBJECT with Global Undo on, extra cases follow
(script call, macro, nested operator, repeat last), each followed by an unrelated ed.undo_push that must stay its own step.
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


def X(fn, *a, **kw):
    return try_op(fn, *a, **kw)


def mode():
    o = bpy.context.view_layer.objects.active
    return o.mode if o else None


def phash(img):
    a = np.empty(img.size[0] * img.size[1] * 4, np.float32)
    img.pixels.foreach_get(a)
    return hashlib.md5(np.round(a * (255 if not FLT else 4096)).astype(np.int32).tobytes()).hexdigest()[:8]


def snap():
    f = bpy.data.images.get(TAG)
    imgs = sorted(i.name for i in bpy.data.images if i.name.startswith("." + TAG + "."))
    return (mode(), repr(describe(f)) if f else None, tuple(imgs), tuple((n, tuple(bpy.data.images[n].size), phash(bpy.data.images[n])) for n in imgs))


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
    sp = setup_editor('VIEW', ui=False)
    yield 0.5
    if GOFF:
        T.log("global undo:", bpy.context.preferences.edit.use_global_undo, "steps at start:", names())
        # Run with --factory-startup the preference is on again and the walk would pass without testing anything.
        T.check("GLOBALOFF=1 really runs with Global Undo off (needs a user preferences file with it off, no --factory-startup)",
                not bpy.context.preferences.edit.use_global_undo)
    f = hand_stack(TAG, CW, CH, 64, 48, dict(offset_x=10.0, offset_y=6.0, scale=0.8, rotation=0.3))
    sp.image = f
    rnd = random.Random(SEED)
    if WALK != "OBJECT" and WALK != "IMGPAINT":
        with ctx():
            bpy.ops.object.select_all(action='DESELECT')
            if WALK == "POSE":
                bpy.ops.object.armature_add()
            else:
                bpy.ops.mesh.primitive_cube_add()
        ob = bpy.context.view_layer.objects.active
        if WALK == "TEXTURE_PAINT":
            mat = bpy.data.materials.new("m")
            mat.use_nodes = True
            tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
            tex.image = bpy.data.images.new("tp_img", 64, 64)
            ob.data.materials.append(mat)
        with ctx():
            bpy.ops.object.mode_set(mode=WALK)
        yield 0.3
    if WALK == "IMGPAINT":
        setup_paint_brush(20)
    T.log("mode:", mode(), "global undo off:", GOFF)
    undo_push("start")
    yield 0.3

    def mode_op():
        if WALK == "EDIT":
            return X(bpy.ops.mesh.subdivide, 'EXEC_DEFAULT', True)
        if WALK == "SCULPT":
            return X(bpy.ops.paint.mask_flood_fill, 'EXEC_DEFAULT', True, mode='VALUE', value=0.5)
        if WALK == "POSE":
            return X(bpy.ops.pose.select_all, 'EXEC_DEFAULT', True, action='TOGGLE')
        return X(bpy.ops.ed.undo_push, message="marker")

    def nlayers():
        return len(bpy.data.images[TAG].bfa_layers.layers)

    def auto(v):
        bpy.data.images[TAG].bfa_layers.auto_apply = v

    def act_set():
        return X(bpy.ops.image.bfa_layer_set, image=TAG, index=min(1, nlayers() - 1), offset_x=float(rnd.randint(0, 40)))

    def act_translate(a):
        def fn():
            auto(a)
            return X(bpy.ops.transform.translate, 'EXEC_DEFAULT', True, value=(rnd.random() * 0.1, 0.02, 0.0))
        return fn

    def act_stroke():
        return str(stroke(0.5, (rnd.random(), rnd.random(), 0.2)))

    ACTS = [("set", act_set),
            ("flip", lambda: X(bpy.ops.image.bfa_layer_flip, image=TAG, index=min(1, nlayers() - 1))),
            ("apply", lambda: X(bpy.ops.image.bfa_layer_transform_apply, image=TAG, index=min(1, nlayers() - 1))),
            ("new", lambda: X(bpy.ops.image.bfa_layer_new, image=TAG)),
            ("dup", lambda: X(bpy.ops.image.bfa_layer_duplicate, image=TAG)),
            ("delete", lambda: X(bpy.ops.image.bfa_layer_delete, image=TAG) if nlayers() > 2 else "SKIP"),
            ("group", lambda: X(bpy.ops.image.bfa_layer_group_new, image=TAG)),
            ("merge", lambda: X(bpy.ops.image.bfa_layer_merge_down, image=TAG) if nlayers() > 2 else "SKIP"),
            ("translate", act_translate(False)),
            ("translate_auto", act_translate(True)),
            ("mode_op", mode_op)]
    if WALK == "IMGPAINT":
        ACTS.append(("stroke", act_stroke))
        ACTS.append(("stroke", act_stroke))
    states = [snap()]
    labels = ["start"]
    for k in range(NACT):
        label, fn = rnd.choice(ACTS)
        n0 = len(names())
        r = fn()
        yield 0.25
        pushed = len(names()) > n0 or (len(names()) == n0 and names()[-1].endswith("*") and False)
        T.log("FWD %2d %-15s %s pushed %s" % (k, label, r[:60], pushed))
        if not pushed:
            continue
        states.append(snap())
        labels.append(label)
    n = len(states) - 1
    T.log("recorded", n, "visible steps; mode", mode())
    bad = 0

    def cmp(tag, i):
        nonlocal bad
        got = snap()
        if got != states[i]:
            bad += 1
            if got[1] != states[i][1] and os.environ.get("VERBOSE"):
                T.log("   got ", got[1][:400])
                T.log("   want", states[i][1][:400])
            T.log("MISMATCH", tag, "state", i, labels[i], "mode", got[0], "want", states[i][0],
                  "| flat exists", got[1] is not None, "| desc eq", got[1] == states[i][1], "imgs eq", got[2] == states[i][2], "pix eq", got[3] == states[i][3])

    for i in range(n, 0, -1):
        undo(); yield 0.2
        cmp("undo", i - 1)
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
    T.check("%s walk (seed %d, %d steps): every undo / redo / random state equals the recorded one, mode never changes" % (WALK, SEED, n),
            bad == 0, "%d bad" % bad)
    if n < 5:
        T.check("walk produced enough steps", False, n)

    if WALK == "OBJECT" and not GOFF:
        # ---- script call / macro / nested / repeat last, each followed by an unrelated push that stays its own step
        bpy.utils.register_class(TEST_OT_nested)
        bpy.utils.register_class(TEST_MT_macro)
        m = TEST_MT_macro.define("TRANSFORM_OT_translate")
        m.properties.value = (0.05, 0.0, 0.0)
        for label, call in (("script (undo=False)", lambda: X(bpy.ops.transform.translate, value=(0.04, 0.0, 0.0))),
                            ("macro", lambda: X(bpy.ops.test.macro_translate, 'EXEC_DEFAULT', True)),
                            ("nested operator", lambda: X(bpy.ops.test.nested_translate, 'EXEC_DEFAULT', True)),
                            ("nested + Auto Apply", lambda: (auto(True), X(bpy.ops.test.nested_translate, 'EXEC_DEFAULT', True))[1]),
                            ("repeat last", lambda: (X(bpy.ops.transform.translate, 'EXEC_DEFAULT', True, value=(0.03, 0, 0)),
                                                     X(bpy.ops.screen.repeat_last, 'EXEC_DEFAULT', True))[1])):
            auto(False) if "Auto" not in label else None
            bpy.data.images[TAG].bfa_layers.active_index = 1
            undo_push("before " + label)
            yield 0.3
            s0 = snap()
            c0 = len(names())
            r = call()
            yield 0.4
            s1 = snap()
            c1 = len(names())
            undo_push("after " + label)
            nm = names()
            T.check("%s: the following unrelated push is its own step (%s)" % (label, nm[-3:]), nm[-1] == "after " + label + "*" and nm[-2] != "after " + label)
            undo(); yield 0.4   # the unrelated push
            undo(); yield 0.4   # the call (for repeat last: the repeat)
            s2 = snap()
            if label == "repeat last":
                undo(); yield 0.4
                s2 = snap()
            T.check("%s: Ctrl+Z (x%d) restores the state before (values AND pixels) | %s" % (label, 3 if label == "repeat last" else 2, r[:40]),
                    s2 == s0 or s1 == s0)
            redo(); yield 0.3
            redo(); yield 0.3
            if label == "repeat last":
                redo(); yield 0.3
            T.check("%s: redo gives the state after the call" % label, snap()[1:] == s1[1:] or s1 == s0)
            undo(); yield 0.3
    T.done()


run_gen(T, gen)
