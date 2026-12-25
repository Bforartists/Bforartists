# SPDX-License-Identifier: GPL-2.0-or-later
"""Second check: which bone collections Remove takes away. An artist's own must stay, whatever its name and whether or not it is empty."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "t_finish.py")).read().split("@section\ndef status_bar")[0])


def own(name, bone=None, parent=None):
    """a collection made by the artist, in Object Mode"""
    arm = bpy.context.object.data
    c = arm.collections.new(name, parent=arm.collections_all[parent]) if parent else arm.collections.new(name)
    if bone:
        c.assign(arm.bones[bone])
    return c.name


def in_object(fn):
    bpy.ops.object.mode_set(mode='OBJECT')
    r = fn()
    bpy.ops.object.mode_set(mode='EDIT')
    tool.sync(force=True)
    return r


def first_bone(coll):
    return json.loads(bpy.context.object.data.collections_all[coll]["bfa_rigging_bones"])[0]


open_case_T = [None]
_open = open_case


def open_case(*a, **k):
    open_case_T[0] = _open(*a, **k)
    return open_case_T[0]


def more(limb, T):
    add(T, limb)
    A.ADJ["replace_parents"] = True
    A.apply(bpy.context)
    tool.sync(force=True)


@section
def last_asset():
    build(("arm.L",))
    in_object(lambda: own("Mine empty"))
    remove("Arm.L")
    check("last asset removed: the artist's empty collection made since stays", set(colls()) == {"Mine empty"} or "Mine empty" in colls(), colls=sorted(colls()))
    check("last asset removed: nothing of the kit left", not set(colls()) - {"Mine empty", "Bones"}, colls=sorted(colls()))


@section
def same_name():
    FLAT_CASE[0] = True
    build(("spine",))
    have = set(colls())
    names = [n for n in ("Controls", "FK", "IK", "Sockets", "Mechanism", "Deform") if n not in have]
    in_object(lambda: [own(n) for n in names])
    T = open_case_T[0]
    more("arm.L", T)
    remove("Arm.L")
    got = set(colls())
    check("one asset removed: the artist's own collections with the kit's names stay", set(names) <= got, made=names, gone=sorted(set(names) - got))
    remove("Spine")
    got = set(colls())
    check("then the last one: they stay too", set(names) <= got, gone=sorted(set(names) - got))


@section
def not_empty():
    build(("spine", "arm.L"))
    def f():
        b = next(b.name for b in bpy.context.object.data.bones if b.name not in json.loads(bpy.context.object.data.collections_all["Arm.L"]["bfa_rigging_bones"]))
        arm = bpy.context.object.data
        kit = [c.name for c in arm.collections_all if "bfa_rigging_made" in c]
        for n in kit:
            arm.collections_all[n].assign(arm.bones[b])
        return kit
    kit = [n for n in in_object(f) if not n.endswith((" FK", " IK"))]          # a limb's own two go with it
    remove("Arm.L")
    check("a kit collection that holds another bone stays", set(kit) <= set(colls()), kit=kit, gone=sorted(set(kit) - set(colls())))


@section
def child_inside():
    build(("spine", "arm.L"))
    kit = in_object(lambda: [c.name for c in bpy.context.object.data.collections_all if "bfa_rigging_made" in c])
    in_object(lambda: [own("Mine in " + n, parent=n) for n in kit])
    remove("Arm.L"); remove("Spine")
    left = set(colls())
    check("the artist's empty child collections and what holds them stay", {"Mine in " + n for n in kit} <= left, gone=sorted({"Mine in " + n for n in kit} - left))


@section
def before_first():
    """the artist's own, there before the first asset, with every name of the kit"""
    FLAT_CASE[0] = True
    T = open_case("simple", "flat_image")
    new_armature()
    names = ["Controls", "FK", "IK", "Sockets", "Mechanism", "Deform"]
    in_object(lambda: [own(n) for n in names])
    tool.activate(bpy.context); tool.sync(force=True)
    more("arm.L", T); more("spine", T)
    remove("Arm.L"); a = set(colls())
    remove("Spine"); b = set(colls())
    check("collections from before the first asset stay", set(names) <= a and set(names) <= b, gone=sorted(set(names) - (a & b)))


dump("t_colls.json", CHECKS)
print("RES TOTAL", sum(c["ok"] for c in CHECKS), "of", len(CHECKS))
