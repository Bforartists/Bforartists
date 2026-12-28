# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
Flip Root and Flip Bend of the Build Rig from Assets tool (#7201). Guards: no order of moves and flips puts two joints
on one point, a flip done twice leaves everything as it was, both sides of a mirrored pair turn together, a turned limb
leaves its socket, and Build / Apply leaves out (with a sentence) an asset whose joints are on one point while building
the others.

Run it from the repository root:
    bforartists -b --factory-startup --python-exit-code 1 \
        --python scripts/addons_core/bfa_rigging/tests/test_flip.py
"""

import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import kit_tool as kit
from kit_tool import A, Vector, bpy, check, section

from bfa_rigging import hint, mirror

STEP = Vector((-0.05, 0.0, -0.05))
FLIP = "flip_root"
BEND = "flip_bend"


def start(*limbs, x_mirror=False, centre=True):
    kit.open_body3d(centre)
    rig = kit.new_armature()
    rig.data.use_mirror_x = x_mirror
    for kind, side in limbs:
        kit.add(kind, side)
    return rig


def part(label):
    return next(p for p in A.parts() if p["label"] == label)


def flip(which):
    return (bpy.ops.bfa_rig.adjust_flip if which == FLIP else bpy.ops.bfa_rig.adjust_flip_bend)()


def move(p, i, by=STEP):
    n = p["joint_names"][i]
    A.push_history()
    A.move_anchor(p["uid"], n, p["pos"][n] + by)
    return n


def state(p):
    """everything a flip may touch, bit for bit"""
    def exact(d):
        return {k: tuple(v) for k, v in d.items()}

    return dict(pos=exact(p["pos"]), pos0=exact(p["pos0"]), moved=sorted(p["moved"]), apart=exact(p.get("apart") or {}),
                turned=bool(p.get("turned")), bend=bool(p.get("flip_bend")), attached=A.attached_words(p),
                selected=sorted(k[1] for k in A.ADJ["selected"] if k[0] == p["uid"]),
                links=sorted(map(str, A.ADJ.get("links", []))))


def near(a, b, tol=1e-5):
    """two state() results alike; Flip Bend goes through a projection, which is not exact to the last bit"""
    def close(x, y):
        return set(x) == set(y) and all((Vector(x[k]) - Vector(y[k])).length < tol for k in x)

    return (all(close(a[k], b[k]) for k in ("pos", "pos0", "apart"))
            and all(a[k] == b[k] for k in ("moved", "turned", "bend", "attached", "selected", "links")))


def shortest(p):
    """the closest two joints, as a share of the chain's length"""
    pts = [p["pos"][n] for n in p["joint_names"]]
    length = sum((b - a).length for a, b in zip(pts, pts[1:]))
    return min((a - b).length for i, a in enumerate(pts) for b in pts[i + 1:]) / length


def is_mirror(p, q):
    """q is p across the armature's middle, plus the distance a fitted pair keeps"""
    apart = p.get("apart") or {}
    rig = A.rig_of()
    return all((mirror.reflect(rig, p["pos"][n]) + apart.get(n, Vector()) - q["pos"][n]).length < 1e-5
               for n in p["joint_names"])


def on_the_same_point(label, a, b, then="build"):
    return "%s: %s and %s are on the same point. Move one of them, then %s." % (label, a, b, then)


def collapse(p, i, j):
    """the joint i dragged onto the joint j"""
    A.push_history()
    A.move_anchor(p["uid"], p["joint_names"][i], p["pos"][p["joint_names"][j]])


def alert():
    return hint.content(bpy.context)["alert"]


def rig_bones():
    ob = bpy.context.edit_object
    ob.update_from_editmode()
    return {b.name: (b.head_local.copy(), b.tail_local.copy(), b.parent.name if b.parent else None)
            for b in ob.data.bones}


def built_labels():
    return sorted(c.name for c in A.asset_colls(bpy.context.edit_object))


# --------------------------------------------------------------------------------------------- Flip Root
ORDERS = dict(end_moved=(("move", 2), FLIP), bend_first=(BEND, FLIP), root_moved=(("move", 0), FLIP),
              bend_after=(("move", 2), FLIP, BEND), all_three=(("move", 1), BEND, FLIP, BEND))


@section
def every_order():
    for kind in ("arm", "leg", "spine"):
        for order, steps in ORDERS.items():
            start((kind, None if kind == "spine" else "L"))
            p = A.current()
            names = p["joint_names"]
            for s in steps:
                if isinstance(s, tuple):
                    move(p, s[1])
                    continue
                was, marks = state(p), set(p["moved"])
                r = flip(s)
                if s == FLIP:
                    back = dict(zip(names, names[::-1]))
                    check("%s %s: the joints take each other's places" % (kind, order), r == {'FINISHED'} and all(
                        tuple(p["pos"][n]) == was["pos"][back[n]] for n in names), r=str(r))
                    check("%s %s: the marks go with the places" % (kind, order),
                          p["moved"] == {back.get(n, n) for n in marks}, was=marks, now=p["moved"])
                    check("%s %s: the proposed places go with them" % (kind, order), all(
                        tuple(p["pos0"][n]) == was["pos0"][back[n]] for n in names))
                check("%s %s: no two joints on one point after %s" % (kind, order, s),
                      shortest(p) > 0.02, share=shortest(p))


@section
def twice_is_nothing():
    for kind in ("arm", "leg", "spine"):
        start((kind, None if kind == "spine" else "L"))
        p = A.current()
        n = move(p, 2)
        A.ADJ["selected"] = {(p["uid"], n)}
        was = state(p)
        flip(FLIP)
        check("%s: the picked handle stays on its point" % kind, [tuple(p["pos"][k[1]]) for k in A.ADJ["selected"]]
              == [was["pos"][n]], selected=A.ADJ["selected"])
        flip(FLIP)
        check("%s: two Flip Roots are bit for bit nothing" % kind, state(p) == was, was=was, now=state(p))
        was = state(p)
        flip(BEND)
        check("%s: Flip Bend moves something" % kind, not near(state(p), was))
        flip(BEND)
        check("%s: two Flip Bends are nothing, no new mark" % kind, near(state(p), was), was=was, now=state(p))
    start(("arm", "L"))
    p = A.current()
    was = state(p)
    flip(BEND)
    flip(BEND)
    check("an untouched arm is untouched after two Flip Bends", state(p)["moved"] == [] and near(state(p), was),
          now=state(p))


@section
def a_bend_of_any_size():
    """one Flip Bend bends, on a small character and on a limb that is nearly straight as well"""
    for tag, size, off in (("a character of 18 mm", 0.01, None), ("an elbow 0.2 mm off the line", 1.0, 0.0002)):
        start(("arm", "L"))
        p = A.current()
        a, e, w = p["joint_names"][:3]
        if off is not None:
            p["pos"][e] = p["pos"][a].lerp(p["pos"][w], 0.5) + Vector((0, off, 0))
            p["pos0"][e] = p["pos"][e].copy()
        for k in ("pos", "pos0"):
            p[k] = {n: v * size for n, v in p[k].items()}
        was, length = p["pos"][e].copy(), (p["pos"][w] - p["pos"][a]).length
        flip(BEND)
        check("%s: the elbow changes sides" % tag, (p["pos"][e] - was).length > 1e-4 * length and p["moved"] == {e},
              by=(p["pos"][e] - was).length, moved=p["moved"])
        flip(BEND)
        check("%s: and back" % tag, (p["pos"][e] - was).length < 1e-5 * length and not p["moved"], moved=p["moved"])


@section
def undo_redo():
    for which in (FLIP, BEND):
        start(("arm", "L"), x_mirror=True)
        p, q = part("Arm.L"), part("Arm.R")
        A.select(p["uid"])
        move(p, 2)
        was = state(p), state(q)
        flip(which)
        now = state(p), state(q)
        r = bpy.ops.bfa_rig.adjust_undo()
        check("%s: undo takes back both sides" % which, r == {'FINISHED'} and near(state(p), was[0])
              and near(state(q), was[1]), was=was[0], now=state(p))
        r = bpy.ops.bfa_rig.adjust_redo()
        check("%s: redo turns both sides again" % which, r == {'FINISHED'} and near(state(p), now[0])
              and near(state(q), now[1]), was=now[0], now=state(p))


@section
def mirrored_pair():
    for kind in ("arm", "leg"):
        start((kind, "L"), x_mirror=True)
        p, q = sorted(A.pending_new(), key=lambda x: x["label"])
        A.select(p["uid"])
        move(p, 2)
        for which in (FLIP, BEND, FLIP, BEND):
            was = state(p), state(q)
            flip(which)
            check("%s, mirror on, %s: both sides change" % (kind, which),
                  not near(state(p), was[0]) and not near(state(q), was[1]))
            check("%s, mirror on, %s: the twin stays the mirror" % (kind, which), is_mirror(p, q) and is_mirror(q, p))
        n = move(p, 1)
        check("%s: a handle moved after the flips still mirrors" % kind, is_mirror(p, q) and n in q["moved"])
        A.rig_of().data.use_mirror_x = False
        for which in (FLIP, BEND):
            was = state(q)
            flip(which)
            check("%s, mirror off, %s: the twin stays" % (kind, which), near(state(q), was), now=state(q))
        A.rig_of().data.use_mirror_x = True
        # the active one was changed alone: flips with the mirror on again still undo themselves on both
        was = state(p), state(q)
        flip(FLIP)
        flip(FLIP)
        check("%s: a pair turned apart and flipped twice is as before" % kind,
              state(p) == was[0] and state(q) == was[1])


@section
def pair_beside_the_middle():
    """a model beside the armature's middle: each side is fitted to its own limb and keeps a distance from the mirror"""
    kit.open_body3d()
    kit.body().location.x = 0.1
    bpy.context.view_layer.update()
    rig = kit.new_armature()
    rig.data.use_mirror_x = True
    kit.add("arm", "L")
    if len(A.pending_new()) != 2:
        check("a pair beside the middle", False, parts=kit.labels())
        return
    p, q = A.pending_new()
    A.select(p["uid"])
    # not the same distance for every joint, or a distance under the wrong name would not show
    for i, n in enumerate(q["joint_names"]):
        q["pos"][n] += Vector((0.0, 0.0, 0.01 * i))
        q["pos0"][n] = q["pos"][n].copy()
    mirror._apart(rig, p, q)
    check("the pair keeps a distance from the mirror", max(v.length for v in p["apart"].values()) > 0.01)
    was = state(p), state(q)
    flip(FLIP)
    back = dict(zip(p["joint_names"], p["joint_names"][::-1]))
    check("both turn, and their distances with them", is_mirror(p, q) and is_mirror(q, p) and all(
        tuple(q["pos"][n]) == was[1]["pos"][back[n]] for n in q["joint_names"]))
    move(p, 1)
    check("a handle moved after it keeps the distance of its place", is_mirror(p, q))
    A.history_undo()
    flip(FLIP)
    check("twice is nothing", state(p) == was[0] and state(q) == was[1], was=was[0], now=state(p))
    rig.data.use_mirror_x = False
    flip(FLIP)
    rig.data.use_mirror_x = True
    for i in range(len(p["joint_names"])):
        n = p["joint_names"][i]
        goes = back[n]
        want = q["pos"][goes] + Vector((-0.01, 0.02, 0.01))
        move(p, i, Vector((0.01, 0.02, 0.01)))
        check("one side turned: the joint across from the %s keeps its own distance" % n,
              (q["pos"][goes] - want).length < 1e-5, now=q["pos"][goes], want=want)


@section
def mirror_to_other_side_after_a_flip():
    start(("arm", "L"))
    p = A.current()
    flip(FLIP)
    r = bpy.ops.bfa_rig.asset_mirror()
    q = mirror.twin_of(p)
    check("Mirror to Other Side of a turned arm", r == {'FINISHED'} and q is not None and bool(q.get("turned")),
          r=str(r))
    A.rig_of().data.use_mirror_x = True
    was = state(q)
    flip(FLIP)
    check("then both turn back together", not p.get("turned") and not q.get("turned") and not near(state(q), was)
          and is_mirror(p, q))


@section
def the_record_in_the_file():
    """a turned limb is turned still after saving and opening"""
    start(("arm", "L"))
    p = A.current()
    move(p, 2)
    flip(FLIP)
    was = state(p)
    path = os.path.join(kit.TMP, "turned.blend")
    T = kit.tool()
    T.sync(force=True)
    T.flush()
    bpy.ops.wm.save_as_mainfile(filepath=path)
    kit.open_file(path)
    kit.tool_on()
    T.sync(force=True)
    p = A.current()
    check("read back turned", p is not None and near(state(p), was), was=was, now=p and state(p))
    flip(FLIP)
    check("and Flip Root turns it back, the mark with it", not p.get("turned")
          and p["moved"] == {p["joint_names"][2]}, moved=p["moved"])


@section
def only_one_of_a_pair_turned():
    """the twin is built and keeps its root, or was not turned because the mirror was off: from then on the joint in
    the mirrored place follows, not the one of the same name, which is at the other end"""
    def follows_by_place(tag, p, q):
        names = p["joint_names"]
        A.select(p["uid"])
        for i in range(len(names)):
            was = state(q)["pos"]
            n = move(p, i, Vector((0.01, 0.02, 0.01)))
            goes = names[len(names) - 1 - i]
            check("%s: the joint across from the %s follows it" % (tag, n),
                  (mirror.reflect(A.rig_of(), p["pos"][n]) - q["pos"][goes]).length < 1e-5
                  and all(tuple(q["pos"][k]) == was[k] for k in names if k != goes), now=state(q)["pos"], was=was)
        flip(BEND)
        check("%s: Flip Bend leaves both limbs whole" % tag, shortest(p) > 0.1 and shortest(q) > 0.1,
              share=(shortest(p), shortest(q)))

    for kind in ("arm", "leg"):
        start((kind, "L"))
        kit.build_all()
        kit.back_to_edit()
        A.select(A.parts()[0]["uid"])
        bpy.ops.bfa_rig.asset_mirror()
        A.rig_of().data.use_mirror_x = True
        p = A.pending_new()[0]
        q = mirror.twin_of(p)
        A.select(p["uid"])
        was = state(q)
        flip(FLIP)
        check("%s: a built twin keeps its root" % kind, q["kind"] == "built" and state(q)["pos"] == was["pos"])
        follows_by_place("%s, built twin" % kind, p, q)

        start((kind, "L"), x_mirror=True)
        p, q = A.pending_new()
        A.select(p["uid"])
        A.rig_of().data.use_mirror_x = False
        flip(FLIP)
        A.rig_of().data.use_mirror_x = True
        follows_by_place("%s, turned with the mirror off" % kind, p, q)

    # both turned, one held back by the guard while the other is built: they stand alike still
    start(("arm", "L"), x_mirror=True)
    p = part("Arm.L")
    A.select(p["uid"])
    flip(FLIP)
    A.rig_of().data.use_mirror_x = False
    collapse(p, 1, 2)
    kit.build_op()
    A.rig_of().data.use_mirror_x = True
    p = part("Arm.L")
    q = mirror.twin_of(p)
    A.select(p["uid"])
    n = move(p, 1, Vector((-0.2, 0.0, 0.0)))
    check("built turned, its twin held back: joints of one name follow", q["kind"] == "built"
          and (mirror.reflect(A.rig_of(), p["pos"][n]) - q["pos"][n]).length < 1e-5, now=state(q)["pos"])


# --------------------------------------------------------------------------------------------- the socket
def on_a_spine(kind="leg"):
    """a waiting spine and a limb dropped on its left socket -> (spine, limb, socket name)"""
    kit.open_body3d()
    rig = kit.new_armature()
    lo, hi = kit.bounds()
    d = kit.definition("spine")
    st = kit.state(d, "spine", Vector((0, lo[1] - 20, lo[2] + 0.6 * (hi[2] - lo[2]))), Vector((0, 1, 0)), sockets=[])
    st["attach"] = None
    kit.drop.prepare_build(bpy.context, st)
    A.add_new(bpy.context, st, d)
    spine = A.parts()[0]
    sock = next(n for n in sorted(spine["sock_names"]) if "hip" in n and n.endswith("_L"))
    d = kit.definition(kind)
    rig.update_from_editmode()
    st = kit.state(d, kind, spine["pos"][sock] + Vector((0, -20, 0)), Vector((0, 1, 0)),
                   sockets=A.waiting_sockets(rig, d["plug"]))
    st["attach"] = None
    kit.drop.prepare_build(bpy.context, st)
    limb, _note = A.add_new(bpy.context, st, d)
    return spine, limb, sock


def follows(spine, limb, sock):
    """the joints of the limb that go along when the socket is moved"""
    was = state(limb)["pos"]
    A.push_history()
    A.move_anchor(spine["uid"], sock, spine["pos"][sock] + STEP)
    out = [n for n in limb["joint_names"] if (limb["pos"][n] - Vector(was[n])).length > 1e-4]
    A.history_undo()
    return out


@section
def leaves_its_socket():
    spine, leg, sock = on_a_spine()
    A.select(leg["uid"])
    root = leg["joint_names"][0]
    was = state(leg)
    plugged = A.attached_words(leg)
    check("plugged into the spine", "attached to" in plugged and follows(spine, leg, sock) == [root], words=plugged)
    flip(FLIP)
    words = A.attached_words(leg)
    check("turned round it is unplugged", "no socket" in words, words=words)
    check("the socket takes no joint along", follows(spine, leg, sock) == [], n=follows(spine, leg, sock))
    A.history_undo()
    check("undo plugs it in again", state(leg) == was, was=was, now=state(leg))
    A.history_redo()
    check("redo unplugs it", "no socket" in A.attached_words(leg) and follows(spine, leg, sock) == [])
    flip(FLIP)
    check("turned back: socket, link and all as before", state(leg) == was, was=was, now=state(leg))
    flip(FLIP)
    kit.build_all()
    bones = rig_bones()
    hung = [b for b, v in bones.items() if v[2] == "SOCK-hip.L"]
    check("built: nothing of the turned leg hangs from the hip socket", not hung and "SOCK-hip.L" in bones, hung=hung)
    spine, leg, sock = on_a_spine()
    kit.build_all()
    hung = [b for b, v in rig_bones().items() if v[2] == "SOCK-hip.L"]
    check("built without a flip: the leg hangs from it", bool(hung), n=len(hung))


@section
def lands_on_a_socket():
    """the far end is put on a socket first: turned round, the new root plugs in there"""
    spine, leg, sock = on_a_spine()
    A.select(leg["uid"])
    flip(FLIP)          # unplugged; its far end lies where the socket is
    far, root = leg["joint_names"][-1], leg["joint_names"][0]
    check("the far end lies on the socket", (leg["pos"][far] - spine["pos"][sock]).length < 1e-4)
    A.push_history()
    A.move_anchor(leg["uid"], root, spine["pos"][sock])
    check("a root dragged onto the socket plugs in", "attached to" in A.attached_words(leg),
          words=A.attached_words(leg))


# --------------------------------------------------------------------------------------------- built assets
@section
def built_limb():
    start(("arm", "L"))
    kit.build_all()
    kit.back_to_edit()
    p = A.parts()[0]
    A.select(p["uid"])
    check("no Flip Root on a built asset", not bpy.ops.bfa_rig.adjust_flip.poll())
    was, bones = state(p), rig_bones()
    flip(BEND)
    check("Flip Bend of a built arm waits for Apply", [x["label"] for x in A.pending()] == ["Arm.L"])
    flip(BEND)
    check("twice: nothing waits", not A.pending() and near(state(p), was), was=was, now=state(p))
    flip(BEND)
    kit.build_all()
    kit.back_to_edit()
    p = A.parts()[0]
    A.select(p["uid"])
    check("applied: the forearm moved", (rig_bones()["DEF-forearm.L"][0] - bones["DEF-forearm.L"][0]).length > 0.01)
    flip(BEND)
    kit.build_all()
    now = rig_bones()
    check("flipped and applied again: the bones are back", max((now[b][0] - bones[b][0]).length for b in bones) < 1e-4,
          far=max((now[b][0] - bones[b][0]).length for b in bones))


# --------------------------------------------------------------------------------------------- the guard
@section
def a_forearm_after_the_flips():
    """the orders that used to build a forearm of no length and no weights"""
    for steps in ((("move", 2), FLIP), (BEND, FLIP)):
        start(("arm", "L"))
        p = A.current()
        for s in steps:
            move(p, s[1]) if isinstance(s, tuple) else flip(s)
        r = kit.build_op()
        bones = rig_bones()
        head, tail, _p = bones["DEF-forearm.L"]
        mesh = kit.body()
        g = mesh.vertex_groups.get("DEF-forearm.L")
        n = 0 if g is None else sum(1 for v in mesh.data.vertices for x in v.groups
                                    if x.group == g.index and x.weight > 0.01)
        check("%s: the forearm has its length and weights" % (steps,), r == {'FINISHED'}
              and (tail - head).length > 0.05 and n > 20, length=(tail - head).length, weighted=n)


@section
def the_share_is_of_the_length():
    def chain(*xs):
        names = ["shoulder", "elbow", "wrist"]
        size = max(xs) or 1.0
        return dict(joint_names=names, pos={n: Vector((x, 0, 0)) for n, x in zip(names, xs)},
                    pos0={n: Vector((size * k, 0, 0)) for k, n in enumerate(names)})

    for size in (0.01, 1.0, 100.0):
        check("size %g: 1.8 %% of the length is one point" % size,
              A.joints_together(chain(0, size, size * 1.018)) == ("elbow", "wrist"))
        check("size %g: 2.4 %% is two" % size, A.joints_together(chain(0, size, size * 1.024)) is None)
    check("every joint on one point", A.joints_together(chain(0, 0, 0)) is not None)
    check("ends folded onto each other", A.joints_together(chain(0, 1, 0)) == ("shoulder", "wrist"))
    # a tail of 30 joints, each segment 0.9 of the one before: the last is 0.5 % of the length and is meant so
    names, at, x, step = ["joint_%d" % (i + 1) for i in range(30)], {}, 0.0, 1.0
    for n in names:
        at[n], x, step = Vector((x, 0, 0)), x + step, 0.9 * step
    tail = dict(joint_names=names, pos=dict(at), pos0=dict(at))
    check("the short end of a long tail is not one point", A.joints_together(tail) is None)
    tail["pos"]["joint_29"] = at["joint_30"].copy()
    check("two joints of it put on one point are", A.joints_together(tail) == ("joint_29", "joint_30"))
    tail["pos0"] = dict(tail["pos"])
    check("proposed on one point: refused as well", A.joints_together(tail) == ("joint_29", "joint_30"))


@section
def refused_alone():
    start(("arm", "L"))
    p = A.current()
    collapse(p, 1, 2)
    words = on_the_same_point("Arm.L", "elbow", "wrist")
    was, n, steps = state(p), len(rig_bones()), len(A.ADJ["undo"])
    check("the sentence", A.together_words(p) == words, words=A.together_words(p))
    check("the guide says it before Build is pressed", alert() == words, alert=alert())
    r = kit.build_op()
    check("Build refuses", r == {'CANCELLED'} and len(rig_bones()) == n, r=str(r))
    check("and leaves the session as it is", state(p) == was and len(A.ADJ["undo"]) == steps and A.current() is p)
    check("apply() alone says the same", kit.build_all() == words and len(rig_bones()) == n)
    A.history_undo()
    check("put right: no warning", alert() != words and not A.held_back())


@section
def refused_among_others():
    start(("arm", "L"), ("leg", "L"))
    arm, leg = A.pending_new()
    A.select(arm["uid"])
    collapse(arm, 1, 2)
    A.select(leg["uid"])
    was = state(arm)
    words = on_the_same_point("Arm.L", "elbow", "wrist")
    check("the guide names the other asset's fault", alert() == words, alert=alert())
    r = kit.build_op()
    check("the leg is built, the arm is not", r == {'FINISHED'} and built_labels() == ["Leg.L"], built=built_labels(),
          r=str(r))
    check("the build tool stays", kit.tool().build_on(bpy.context))
    kit.tool().sync(force=True)
    waiting = A.pending_new()
    check("the arm waits as it was, and is the active one", [x["label"] for x in waiting] == ["Arm.L"]
          and near(state(waiting[0]), was) and A.current() is waiting[0], parts=kit.labels())
    check("the guide still says it", alert() == words, alert=alert())
    kit.step()
    check("one Ctrl+Z: both wait again", sorted(x["label"] for x in A.pending_new()) == ["Arm.L", "Leg.L"]
          and not A.asset_colls(bpy.context.edit_object), parts=kit.labels())
    kit.step(redo=True)
    check("redo: the leg built, the arm waiting", [x["label"] for x in A.pending_new()] == ["Arm.L"],
          parts=kit.labels())
    kit.back_to_edit()
    p = A.pending_new()[0]
    A.select(p["uid"])
    move(p, 1, Vector((-0.2, 0.0, 0.0)))
    r = kit.build_op()
    check("moved apart, it builds", r == {'FINISHED'} and built_labels() == ["Arm.L", "Leg.L"], built=built_labels())


@section
def refused_twin_of_a_built_one():
    start(("arm", "L"), x_mirror=True)
    p = part("Arm.L")
    A.rig_of().data.use_mirror_x = False
    collapse(p, 1, 2)
    kit.build_op()
    check("the other side is built", built_labels() == ["Arm.R"], built=built_labels())
    p = part("Arm.L")
    t = mirror.twin_of(p)
    check("the two are twins still", t is not None and t["label"] == "Arm.R" and t["twin"] == p["uid"],
          twin=t and t["label"])


@section
def refused_adjusted_asset():
    start(("arm", "L"), ("leg", "L"))
    kit.build_all()
    kit.back_to_edit()
    arm, leg = part("Arm.L"), part("Leg.L")
    bones = rig_bones()
    A.select(leg["uid"])
    move(leg, 1, Vector((0.0, -0.03, 0.0)))
    A.select(arm["uid"])
    collapse(arm, 1, 2)
    was = state(arm)
    words = on_the_same_point("Arm.L", "elbow", "wrist", then="apply")
    check("the guide says apply for a built one", alert() == words, alert=alert())
    r = kit.build_op()
    now = rig_bones()

    def far(suffix):
        return max((now[b][0] - bones[b][0]).length for b in bones if b.startswith("DEF-") and suffix in b)

    stands = r == {'FINISHED'} and far("shin") > 0.01 and far("forearm") < 1e-6
    check("the leg is applied, the arm's bones stand", stands,
          shin=far("shin"), forearm=far("forearm"))
    kit.tool().sync(force=True)
    p = part("Arm.L")
    check("the arm's edit is still there", [x["label"] for x in A.pending()] == ["Arm.L"]
          and all((p["pos"][n] - Vector(was["pos"][n])).length < 1e-5 for n in p["joint_names"]), parts=kit.labels())
    r = bpy.ops.bfa_rig.adjust_apply(parents='REPLACE')
    check("alone it is refused", r == {'CANCELLED'}, r=str(r))


kit.main("test_flip")
