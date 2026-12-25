# SPDX-License-Identifier: GPL-2.0-or-later
"""The finishing points, headless: Remove leaves no empty collection of the kit (one asset, the last one, a rig of an earlier version), the status bar names only keys that do
something, the entries and the sidebar draw without the mirror toggle.  run_bfa.sh - tests/t_finish.py  -> results/t_finish.json"""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "t_tool.py")).read().split("@section")[0])
from bfa_rigging import mirror, restore


class Layout:
    """takes every call a draw function makes and records the words and the properties"""

    def __init__(self, log):
        self.log = log

    def __getattr__(self, name):
        def call(*a, **k):
            self.log.append((name, [x for x in a if isinstance(x, str)], k.get("text")))
            return Layout(self.log)
        return call


class Header:
    def __init__(self):
        self.log = []
        self.layout = Layout(self.log)


def status_words():
    h = Header()
    tool._status_hints(h, bpy.context)
    return [t for n, _a, t in h.log if n == "label"]


def colls():
    bpy.ops.object.mode_set(mode='OBJECT')
    out = {c.name: (len(c.bones), len(c.children)) for c in bpy.context.object.data.collections_all}
    bpy.ops.object.mode_set(mode='EDIT')
    return out


def build(limbs):
    FLAT_CASE[0] = True
    T = open_case("simple", "flat_image")
    new_armature()
    tool.activate(bpy.context); tool.sync(force=True)
    for l in limbs:
        add(T, l)
    A.ADJ["replace_parents"] = True
    A.apply(bpy.context)
    tool.sync(force=True)


def remove(name):
    mirror.remove_built(bpy.context, bpy.context.edit_object, [name])
    tool.sync(force=True)


@section
def status_bar():
    FLAT_CASE[0] = True
    T = open_case("simple", "flat_image")
    new_armature()
    tool.activate(bpy.context); tool.sync(force=True)
    w = status_words()
    check("nothing waits: no Build, Remove or Flip key", not {"Build", "Apply", "Build / Apply", "Remove asset", "Flip root end"} & set(w), words=w)
    add(T, "arm.L")
    w = status_words()
    check("one waits: Build, Remove and Flip named", {"Build", "Remove asset", "Flip root end"} <= set(w), words=w)
    A.ADJ["replace_parents"] = True
    A.apply(bpy.context); tool.sync(force=True)
    w = status_words()
    check("built, nothing waits: no Build, no Flip", not {"Build", "Apply", "Flip root end"} & set(w), words=w)
    A.select(A.parts()[0]["uid"])
    p = A.current()
    n = p["joint_names"][1]
    A.push_history()
    A.move_anchor(p["uid"], n, p["pos"][n] + Vector((0.02, 0, 0.02)))
    check("a built asset changed: Apply", "Apply" in status_words(), words=status_words())


@section
def remove_one():
    for gone, kept in (("Arm.L", ("spine", "leg.L")), ("Leg.L", ("spine", "arm.L")), ("Arm.L", ("leg.L",)), ("Arm.L", ("spine",)), ("Leg.L", ("spine",))):
        build(kept)
        want = colls()
        build(kept + (gone[0].lower() + gone[1:],))
        remove(gone)
        got = colls()
        check("remove %s keeping %s: collections as never built" % (gone, "+".join(kept)), got == want, extra=sorted(set(got) - set(want)), missing=sorted(set(want) - set(got)))


@section
def earlier_version():
    """a rig without the record Remove goes back to (built by an earlier version of the add-on)"""
    build(("spine", "arm.L", "leg.L"))
    rig = bpy.context.edit_object
    del rig.data[restore.BASE]
    for n in ("Leg.L", "Arm.L", "Spine"):
        remove(n)
    rig = bpy.context.edit_object
    left = colls()
    tags = sorted(k for k in rig.data.keys() if k.startswith("bfa_rig") and k != "bfa_rigging_starter")
    check("earlier version, last asset removed: no empty collection, no kit property", not left and not tags, colls=sorted(left), props=tags)


@section
def artists_collection():
    """an empty collection and a collection of the artist's own stay"""
    build(("spine", "arm.L"))
    bpy.ops.object.mode_set(mode='OBJECT')
    arm = bpy.context.object.data
    arm.collections.new("Mine empty")
    mine = arm.collections.new("Mine")
    bone = json.loads(arm.collections_all["Arm.L"]["bfa_rigging_bones"])[0]
    mine.assign(arm.bones[bone])
    bpy.ops.object.mode_set(mode='EDIT')
    remove("Arm.L")
    check("the artist's collections stay", {"Mine", "Mine empty"} <= set(colls()), colls=sorted(colls()))


@section
def one_mirror():
    build(("arm.L",))
    for fn in (adjust_ui.draw_tool_properties,):
        log = []
        fn(Layout(log), bpy.context)
        check("%s: no mirror toggle of the tool's own" % fn.__name__, not [x for x in log if "use_mirror_x" in x[1]], n=len(log))
    src = open(adjust_ui.__file__, encoding="utf-8").read()
    check("no use_mirror_x drawn anywhere in the tool's interface", '"use_mirror_x"' not in src)
    import bl_ui.space_view3d as sv
    check("no mirror hook asked for", "tools_with_own_mirror" not in open(entry.__file__, encoding="utf-8").read())


dump("t_finish.json", CHECKS)
print("RES TOTAL", sum(c["ok"] for c in CHECKS), "of", len(CHECKS))
