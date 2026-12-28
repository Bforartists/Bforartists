# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
The Build Rig from Assets tool and its session (#7201). Guards: assets wait for Build and survive saving and loading;
Build, Cancel and Remove leave the scene as it was where they should, also when a build fails halfway; undo and redo
over them; a hand-made armature's root bone takes the first limb; the status bar names Build, Remove and Flip only while
they apply; the same limb twice gets numbered names; every operator can be reached with the sidebar hidden.

Run it from the repository root:
    bforartists -b --factory-startup --python-exit-code 1 \
        --python scripts/addons_core/bfa_rigging/tests/test_tool_session.py
"""

import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit_tool as kit
from kit_tool import A, bpy, check, drop, section

from bfa_rigging import adjust_ui, keep, mirror, restore

THREE = ("spine", "arm.L", "leg.L")


def add(limb):
    return kit.add(*limb.split("."))


def start(limbs=THREE):
    kit.open_body3d()
    rig = kit.new_armature()
    for limb in limbs:
        add(limb)
    return rig


def move_one():
    p = A.pending_new()[-1]
    n = p["joint_names"][1]
    A.push_history()
    A.move_anchor(p["uid"], n, p["pos"][n] + kit.Vector((0.013, 0.0, 0.021)))


@section
def build_on_the_body():
    kit.open_body3d()
    rig = kit.new_armature()
    check("add: edit mode, starter", bpy.context.mode == 'EDIT_ARMATURE' and len(rig.data.edit_bones) == 1)
    check("tool active", kit.tool().tool_on(bpy.context), tool=kit.tool()._tool_idname(bpy.context.workspace))
    check("session open", A.ADJ.get("rig") == rig.name, adj=A.ADJ.get("rig"))
    check("starter is no socket", A.root_bone_socket(rig) is None)
    for limb in ("arm.L", "leg.L", "spine"):
        add(limb) if "." in limb else kit.add(limb)
    check("3d drops", len(A.pending_new()) >= 3, parts=kit.labels())
    check("shelf entries", len(adjust_ui.entries(bpy.context)) > 3, n=len(adjust_ui.entries(bpy.context)))
    before = kit.points()
    words = kit.build_all()
    rig = bpy.context.edit_object
    built_ok = rig is not None and len(A.asset_colls(rig)) >= 3 and not A.pending_new()
    check("3d build", built_ok, words=words, bones=rig and len(rig.data.edit_bones))
    check("nothing moved at build", kit.moved(before, kit.points()) < 2e-5, mm=kit.moved(before, kit.points()) * 1000)


@section
def hand_made():
    """an armature made by hand (one root bone), no asset yet: its root bone is the first socket; with a mesh skinned
    to it and without"""
    for skinned in (True, False):
        kit.open_body3d()
        arm = bpy.data.armatures.new("Hand")
        ob = bpy.data.objects.new("Hand", arm)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        for o in bpy.context.view_layer.objects:
            o.select_set(o == ob)
        bpy.ops.object.mode_set(mode='EDIT')
        eb = arm.edit_bones.new("root")
        eb.head, eb.tail = (0, 0, 0), (0, 0, 0.3)
        if skinned:
            for o in bpy.context.scene.objects:
                if o.type == 'MESH':
                    o.modifiers.new("Armature", 'ARMATURE').object = ob
        kit.tool_on()
        tag = "skinned" if skinned else "unskinned"
        check("%s: root offered" % tag, A.root_bone_socket(ob) == "root")
        kit.add("arm", "L")
        words = kit.build_all()
        rig = bpy.context.edit_object
        roots = [b.name for b in rig.data.edit_bones if b.parent is None]
        mine = [c for c in rig.data.collections_all if "bfa_rigging_bones" in c]
        names = set(json.loads(mine[0]["bfa_rigging_bones"]))
        bones = rig.data.edit_bones
        parent = {n: bones[n].parent.name if bones[n].parent else None for n in names}
        tops = sorted("%s<-%s" % (n, parent[n]) for n in names if parent[n] not in names)
        chain = [t for t in tops if t.endswith("<-root")]
        hangs = bool(tops) and len(chain) == len(tops)
        check("%s: hangs on root" % tag, hangs, tops=tops, roots=roots[:6], words=words)


@section
def save_load():
    start()
    move_one()
    kit.tool().sync()
    was = kit.waiting()
    rig = bpy.context.edit_object
    check("record written", keep.KEY in rig, size=len(rig.get(keep.KEY, "")), dirty=bpy.data.is_dirty)
    move_one()          # the timer has not stored this one: saving does
    was = kit.waiting()
    path = os.path.join(kit.TMP, "keep.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.wm.open_mainfile(filepath=path)
    check("session gone at load", not A.ADJ)
    kit.tool().sync(force=True)
    if not kit.tool().tool_on(bpy.context):
        kit.tool().activate(bpy.context)
    kit.tool().sync(force=True)
    other = [x for x in kit.waiting() if x not in was][:1]
    check("loaded as saved", kit.waiting() == was, n=len(A.pending()), was=len(was), diff=other)
    r = kit.build_op()
    kit.back_to_edit()
    colls = len(A.asset_colls(bpy.context.edit_object))
    check("loaded assets build", r == {'FINISHED'} and colls == len(was), r=str(r), colls=colls)
    check("record gone after Build", keep.KEY not in bpy.context.edit_object)


@section
def undo_build():
    start()
    move_one()
    kit.tool().sync()
    was = kit.waiting()
    before = kit.shot()
    r = kit.build_op()
    check("built", r == {'FINISHED'}, r=str(r))
    built = kit.shot()
    kit.step()
    check("Ctrl+Z: scene as before", not kit.diff(before, kit.shot()), d=kit.diff(before, kit.shot())[:6])
    check("Ctrl+Z: waiting assets and handles back", kit.waiting() == was, n=len(A.pending()))
    kit.step(True)
    d = kit.diff(built, kit.shot())
    check("Ctrl+Shift+Z: built, nothing waits", not d and not A.pending(), d=d[:6], n=len(A.pending()))
    for _ in range(3):
        kit.step()
    check("three more undos, no crash", True)


def agree():
    """what is stored on the armature, the session and the built assets say the same"""
    rig = bpy.context.edit_object
    bones = {b.name for b in rig.data.edit_bones}
    colls = A.asset_colls(rig)
    whole = all(set(json.loads(c["bfa_rigging_bones"])) <= bones for c in colls)
    return whole and keep.count(rig) == len(A.pending())


@section
def undo_five_times():
    """Build, and Remove of a built asset, taken back and done again five times"""
    def active():
        return kit.tool()._tool_idname(bpy.context.workspace)

    def rounds(tag, before, after, was, tools):
        for i in range(5):
            kit.step()
            d = kit.diff(before, kit.shot())
            check("%s: undo %d" % (tag, i + 1), not d and kit.waiting() == was and agree() and active() == tools[0],
                  d=d[:6], n=len(A.pending()), tool=active())
            kit.step(True)
            d = kit.diff(after, kit.shot())
            check("%s: redo %d" % (tag, i + 1), not d and not A.pending() and agree() and active() == tools[1],
                  d=d[:6], n=len(A.pending()), tool=active())

    start()
    was, before = kit.waiting(), kit.shot()
    kit.build_op()
    check("Build stays in Edit Mode, the Tweak tool is active", bpy.context.mode == 'EDIT_ARMATURE'
          and active() == "builtin.select", mode=bpy.context.mode, tool=active())
    rounds("Build", before, kit.shot(), was, (kit.tool().TOOL_ID, "builtin.select"))
    kit.back_to_edit()
    kit.tool().sync(force=True)
    A.select(next(p["uid"] for p in A.parts() if p["label"] == "Arm.L"))
    before = kit.shot()
    bpy.ops.bfa_rig.asset_remove()
    check("Remove takes the active asset", "Arm.L" not in bpy.context.edit_object.data.collections_all)
    rounds("Remove", before, kit.shot(), [], (kit.tool().TOOL_ID,) * 2)


@section
def flips_stored():
    start()
    kit.tool().sync()
    for op, label in ((bpy.ops.bfa_rig.adjust_flip, "Arm.L"), (bpy.ops.bfa_rig.adjust_flip_bend, "Leg.L")):
        A.select(next(p["uid"] for p in A.parts() if p["label"] == label))
        was = kit.waiting()
        op()
        kit.tool().sync()
        now = kit.waiting()
        kit.forget()
        kit.tool().sync(force=True)
        check("%s: flipped and read back flipped" % label, now != was and kit.waiting() == now)


@section
def other_armatures():
    """assets wait on their own armature: another one, and a new one with the name of a deleted one, take nothing"""
    rig = start()
    other = bpy.data.objects.new("Other", bpy.data.armatures.new("Other"))
    bpy.context.scene.collection.objects.link(other)
    kit.tool().ensure(bpy.context, other)
    kit.tool().sync(force=True)
    check("another armature: nothing stored, no Build", keep.KEY not in other and A.ADJ["rig"] == rig.name
          and not bpy.ops.bfa_rig.adjust_apply.poll(), rig=A.ADJ["rig"])
    bpy.ops.bfa_rig.asset_goto()
    rig.name = "Renamed"
    kit.tool().sync()
    check("renamed: they still wait", A.rig_of() == rig and len(A.pending()) == 3, rig=A.ADJ.get("rig"))
    bpy.ops.object.mode_set(mode='OBJECT')
    kit.tool().sync()
    bpy.data.objects.remove(rig)
    new = kit.new_armature(tooled=False)
    new.name = "Renamed"
    check("deleted: a new armature of that name is not theirs", A.rig_of() is None)
    kit.tool_on()
    check("deleted: a new armature of that name starts empty", not A.pending() and keep.KEY not in new,
          n=len(A.pending()))


@section
def off_and_on():
    """turning the add-on off keeps what waits in the file, also what changed last, and harms no file opened then"""
    def active(mode):
        return bpy.context.workspace.tools.from_space_view3d_mode(mode, create=True).idname

    start()
    move_one()          # the timer has not run since
    was = kit.waiting()
    objects = active('OBJECT')
    kit.bfa_rigging.unregister()
    check("off: the Tweak tool is active", active('EDIT_ARMATURE') == "builtin.select", tool=active('EDIT_ARMATURE'))
    path = os.path.join(kit.TMP, "off.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.wm.open_mainfile(filepath=path)
    for m in ('OBJECT', 'POSE', 'EDIT'):
        bpy.ops.object.mode_set(mode=m)
    check("off: the tool of Object Mode is the artist's", active('OBJECT') == objects, tool=active('OBJECT'))
    kit.bfa_rigging.register()
    kit.tool_on()
    check("on again: they wait as they were left", kit.waiting() == was, n=len(A.pending()))
    check("on again: they build", kit.build_op() == {'FINISHED'})


@section
def shown_where():
    """in Armature Edit Mode only; the handle keys, the shelf and the settings of the drag with the tool"""
    T = kit.tool()
    start()
    keys = [(k[0], k[1]["type"]) for k in T.BFA_RIG_WT_asset.bl_keymap]
    handle_keys = [("tool_press", 'LEFTMOUSE'), ("tool_grab", 'G'), ("tool_key", 'X'), ("tool_key", 'F'),
                   ("tool_key", 'ESC'), ("tool_key", 'Z')]
    check("the handle keys", all(("bfa_rig." + op, key) in keys for op, key in handle_keys), keys=keys)
    check("every key names a registered operator",
          all(hasattr(bpy.types, "BFA_RIG_OT_" + op.split(".")[1]) for op, _key in keys))
    screen = bpy.context.window_manager.keyconfigs.addon.keymaps.get("Screen")
    undo = [(k.ctrl, k.shift, k.properties.action) for k in screen.keymap_items if k.idname == "bfa_rig.tool_key"]
    check("Ctrl Z and Ctrl Shift Z over the whole screen", sorted(undo) == [(1, 0, 'UNDO'), (1, 1, 'REDO')], keys=undo)
    shelf_type = bpy.types.VIEW3D_AST_bfa_rig_parts
    bpy.ops.object.mode_set(mode='OBJECT')
    check("not in Object Mode", not shelf_type.poll(bpy.context))
    bpy.ops.object.mode_set(mode='EDIT')
    check("the armature asset shelf in Armature Edit Mode", shelf_type.poll(bpy.context))
    panel = adjust_ui.VIEW3D_PT_bfa_rig_asset
    log = []
    panel.draw(type("P", (), {"layout": Layout(log)})(), bpy.context)
    props = {a[0] for n, a, _t in log if n == "prop"}
    check("sidebar: the settings of the drag",
          panel.poll(bpy.context) and {"bfa_rig_adj_gizmo", "bfa_rig_adj_mode", "bfa_rig_variant",
                                       "bfa_rig_flip_root", "bfa_rig_max_radius"} <= props, props=sorted(props))
    shelf = adjust_ui.VIEW3D_PT_bfa_rig_tools_build
    check("tool shelf: Armature Edit Mode", getattr(shelf, "bl_context", "") == "armature_edit")
    A.select(None)
    check("sidebar: the settings stay with no asset selected", panel.poll(bpy.context))
    hooks = []
    for m in ('EDIT', 'OBJECT', 'POSE'):
        bpy.ops.object.mode_set(mode=m)
        for fn in bpy.types.VIEW3D_HT_header.mode_hooks:
            fn(Layout(hooks), bpy.context)
        if m != 'EDIT':
            check("%s Mode: no sidebar panel, no toggle" % m.title(), not panel.poll(bpy.context)
                  and not bpy.ops.bfa_rig.tool_toggle.poll() and not T.tool_on(bpy.context))
    check("header button: once, in Edit Mode", [n for n, _a, _t in hooks] == ["operator"], seen=hooks)


@section
def undo_from_a_pushed_step():
    """an undo step of the file's own before the drops: the Build operator, undo, redo, and two undos more"""
    kit.open_body3d()
    kit.new_armature()
    bpy.ops.ed.undo_push(message="start")
    kit.add("spine")
    kit.add("arm", "L")
    r = kit.build_op()

    def built():
        return [len(A.asset_colls(o)) for o in bpy.data.objects if o.type == 'ARMATURE']
    check("pushed step: built", r == {'FINISHED'} and built() == [2], r=str(r), colls=built())
    with bpy.context.temp_override(window=bpy.context.window_manager.windows[0]):
        bpy.ops.ed.undo()
        kit.tool()._resume()
        check("pushed step: undo takes the build away", built() in ([0], []), colls=built())
        can = bpy.ops.ed.redo.poll()
        check("pushed step: redo offered", can)
        if can:
            bpy.ops.ed.redo()
            kit.tool()._resume()
            check("pushed step: redo builds again", built() == [2], colls=built())
        for _ in range(2):
            bpy.ops.ed.undo()
            kit.tool()._resume()
            bpy.context.view_layer.update()
    check("pushed step: two more undos, no crash", True)


def failing(after):
    """make the Build raise after `after` assets were built"""
    real = drop._build_from_state
    count = [0]

    def boom(*a, **k):
        rep = real(*a, **k)
        count[0] += 1
        if count[0] >= after:
            raise KeyError("test failure")
        return rep
    drop._build_from_state = boom
    return lambda: setattr(drop, "_build_from_state", real)


@section
def failed_build():
    for after in (1, 2, 3):
        start()
        move_one()
        kit.tool().sync()
        was = kit.waiting()
        before = kit.shot()
        undo = failing(after)
        try:
            r = kit.build_op()
            kit.back_to_edit()
        except RuntimeError as ex:
            r = str(ex)[:120]
        finally:
            undo()
        kit.tool().sync(force=True)
        check("fail at asset %d: one sentence" % after, "nothing was changed" in str(r), r=str(r))
        d = kit.diff(before, kit.shot())
        check("fail at asset %d: scene as before" % after, not d, d=d[:6])
        check("fail at asset %d: still waiting" % after, kit.waiting() == was, n=len(A.pending()))
        for _ in range(3):
            kit.step()
        for _ in range(3):
            kit.step(True)
        check("fail at asset %d: undo and redo, no crash" % after, True, n=len(A.pending()))


@section
def remove_all():
    for tag, limbs in (("three assets", THREE), ("one arm", ("arm.L",))):
        kit.open_body3d()
        kit.new_armature()
        for limb in limbs:
            kit.add(*limb.split(".")) if "." in limb else kit.add(limb)
        kit.tool().sync()
        before = kit.shot()
        kit.build_op()
        kit.back_to_edit()
        kit.tool().sync(force=True)
        order = [p["uid"] for p in A.parts() if p["kind"] == "built"]
        check("%s: built before removing" % tag, len(order) == len(limbs), built=len(order))
        while any(p["kind"] == "built" for p in A.parts()):
            A.select([p["uid"] for p in A.parts() if p["kind"] == "built"][-1])
            bpy.ops.bfa_rig.asset_remove()
        after = kit.shot()
        d = kit.diff(before, after)
        check("%s: remove all leaves nothing" % tag, not d, d=d[:10], built=len(order))
        for _ in range(4):
            kit.step()
        check("%s: undo over Remove, no crash" % tag, True)


class Layout:
    """takes every call a draw function makes and records the words and the properties"""

    def __init__(self, log):
        self.log = log

    def __getattr__(self, name):
        def call(*a, **k):
            self.log.append((name, [x for x in a if isinstance(x, str)], k.get("text")))
            return Layout(self.log)
        return call


def status_words():
    log = []

    class Header:
        layout = Layout(log)
    kit.tool()._status_hints(Header(), bpy.context)
    check("the bar shows the messages too", "template_reports_banner" in [n for n, _a, _t in log])
    return [t for n, _a, t in log if n == "label"]


@section
def status_bar():
    kit.open_body3d()
    kit.new_armature()
    w = status_words()
    named = {"Build", "Apply", "Build / Apply", "Remove asset", "Flip root end"} & set(w)
    check("nothing waits: no Build, Remove or Flip key", not named, words=w)
    kit.add("arm", "L")
    w = status_words()
    check("one waits: Build, Remove and Flip named", {"Build", "Remove asset", "Flip root end"} <= set(w), words=w)
    kit.build_all()
    kit.tool().sync(force=True)
    w = status_words()
    check("built, nothing waits: no Build, no Flip", not {"Build", "Apply", "Flip root end"} & set(w), words=w)
    A.select(A.parts()[0]["uid"])
    p = A.current()
    n = p["joint_names"][1]
    A.push_history()
    A.move_anchor(p["uid"], n, p["pos"][n] + kit.Vector((0.02, 0, 0.02)))
    check("a built asset changed: Apply", "Apply" in status_words(), words=status_words())


def built(limbs):
    kit.open_body3d()
    kit.new_armature()
    for limb in limbs:
        kit.add(*limb.split(".")) if "." in limb else kit.add(limb)
    kit.build_all()
    kit.tool().sync(force=True)


def remove(name):
    mirror.remove_built(bpy.context, bpy.context.edit_object, [name])
    kit.tool().sync(force=True)


@section
def remove_one():
    cases = (("Arm.L", ("spine", "leg.L")), ("Leg.L", ("spine", "arm.L")), ("Arm.L", ("leg.L",)),
             ("Arm.L", ("spine",)), ("Leg.L", ("spine",)))
    for gone, kept in cases:
        built(kept)
        want = kit.collections()
        built(kept + (gone[0].lower() + gone[1:],))
        remove(gone)
        got = kit.collections()
        check("remove %s keeping %s: collections as never built" % (gone, "+".join(kept)), got == want,
              extra=sorted(set(got) - set(want)), missing=sorted(set(want) - set(got)))


@section
def earlier_version():
    """a rig without the record Remove goes back to (built by an earlier version of the add-on)"""
    built(THREE)
    rig = bpy.context.edit_object
    del rig.data[restore.BASE]
    for n in ("Leg.L", "Arm.L", "Spine"):
        remove(n)
    rig = bpy.context.edit_object
    left = kit.collections()
    tags = sorted(k for k in rig.data.keys() if k.startswith("bfa_rig") and k != "bfa_rigging_starter")
    check("earlier version, last asset removed: no empty collection, no kit property", not left and not tags,
          colls=sorted(left), props=tags)


@section
def artists_collection():
    """an empty collection and a collection of the artist's own stay"""
    built(("spine", "arm.L"))
    bpy.ops.object.mode_set(mode='OBJECT')
    arm = bpy.context.object.data
    arm.collections.new("Mine empty")
    mine = arm.collections.new("Mine")
    bone = json.loads(arm.collections_all["Arm.L"]["bfa_rigging_bones"])[0]
    mine.assign(arm.bones[bone])
    bpy.ops.object.mode_set(mode='EDIT')
    remove("Arm.L")
    colls = kit.collections()
    check("the artist's collections stay", {"Mine", "Mine empty"} <= set(colls), colls=sorted(colls))


@section
def numbered_names():
    kit.open_body3d()
    rig = kit.new_armature()
    rig.data.use_mirror_x = False
    for _ in range(3):
        kit.add("leg", "L")
    want = ["Leg.L", "Leg.L.001", "Leg.L.002"]
    got = [p["label"] for p in A.pending_new()]
    check("the same limb three times: numbered as the program numbers data", got == want, labels=got)
    kit.build_all()
    colls = sorted(c.name for c in A.asset_colls(bpy.context.edit_object))
    check("what is built carries the same names", colls == want, colls=colls)


@section
def one_modifier():
    """a Build binds the mesh with one Armature modifier before the Subdivision modifier"""
    kit.open_body3d()
    built(THREE)
    body = kit.body()
    kinds = [m.type for m in body.modifiers]
    check("bound: one Armature modifier, before the Subdivision modifier", kinds == ['ARMATURE', 'SUBSURF'],
          modifiers=kinds)
    check("bound: groups for the deform bones", bool(body.vertex_groups) and body.parent is not None)


@section
def undo_handle_steps():
    """Remove and Cancel of waiting assets come back by the handle history's own operators"""
    start()
    n = len(A.pending())
    bpy.ops.bfa_rig.asset_remove()
    check("removed", len(A.pending()) == n - 1, n=len(A.pending()))
    bpy.ops.bfa_rig.adjust_undo()
    check("Undo Handle Step brings it back", len(A.pending()) == n, n=len(A.pending()))
    bpy.ops.bfa_rig.adjust_redo()
    check("Redo Handle Step removes it again", len(A.pending()) == n - 1, n=len(A.pending()))
    bpy.ops.bfa_rig.adjust_cancel()
    check("cancelled", not A.pending())
    bpy.ops.bfa_rig.adjust_undo()
    check("cancel undone", len(A.pending()) == n - 1, n=len(A.pending()))


class Ops:
    """a layout that only notes the operators it is given, and their icons"""

    def __init__(self, seen):
        self.seen = seen

    def operator(self, idname, **kw):
        self.seen[idname] = kw.get("icon") or kw.get("icon_value")
        return type("P", (), {})()

    def row(self, **_kw):
        return self

    def separator(self, **_kw):
        pass

    def label(self, **_kw):
        pass


def shelf_ops():
    seen = {}
    panel = adjust_ui.VIEW3D_PT_bfa_rig_tools_build
    seen["bfa_rig.tool_toggle"] = adjust_ui.activator(bpy.context, False)[0][2]
    for e in panel.shown(None, bpy.context):
        if e is not None:
            seen[e[0]] = e[2]
    return seen


def menu_ops():
    seen = {}
    adjust_ui.draw_menu(Ops(seen), bpy.context)
    return seen


@section
def reachable():
    """every operator of the tool that a button stands for is in the tool shelf and the Armature menu, with an icon"""
    all_of = {"tool_toggle", "adjust_apply", "adjust_cancel", "adjust_undo", "adjust_redo", "adjust_flip",
              "adjust_flip_bend", "asset_adjust", "asset_remove"}
    start()
    for place, ops in (("shelf", shelf_ops()), ("menu", menu_ops())):
        missing = sorted(n for n in all_of if "bfa_rig." + n not in ops)
        check("%s: every operator" % place, not missing, missing=missing)
        check("%s: every button has an icon" % place, all(ops.values()), ops=ops)
        unknown = [n for n in ops if not hasattr(bpy.types, "BFA_RIG_OT_" + n.split(".")[1])]
        check("%s: no button without its operator" % place, not unknown, unknown=unknown)
    other = bpy.data.objects.new("Other", bpy.data.armatures.new("Other"))
    bpy.context.scene.collection.objects.link(other)
    kit.tool().ensure(bpy.context, other)
    kit.tool().sync(force=True)
    for place, ops in (("shelf", shelf_ops()), ("menu", menu_ops())):
        check("%s: on another armature the way to the waiting assets" % place,
              "bfa_rig.asset_goto" in ops and "bfa_rig.adjust_apply" not in ops, ops=sorted(ops))
    bpy.ops.bfa_rig.asset_goto()
    check("Go to Armature goes there", bpy.context.edit_object.name == A.ADJ.get("rig"), rig=A.ADJ.get("rig"))


@section
def flips_without_tool_settings():
    kit.open_body3d()
    kit.new_armature()
    kit.add("leg", "L")
    seen = []

    class Menu:
        def operator(self, idname, **kw):
            seen.append(idname)
            return type("P", (), {})()

        def separator(self):
            pass
    adjust_ui.draw_menu(Menu(), bpy.context)
    check("Flip Root and Flip Bend are in the Armature menu (the tool settings can be hidden)",
          {"bfa_rig.adjust_flip", "bfa_rig.adjust_flip_bend"} <= set(seen), entries=seen)


kit.main("test_tool_session")
