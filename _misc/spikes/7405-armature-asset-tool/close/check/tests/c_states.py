# SPDX-License-Identifier: GPL-2.0-or-later
"""Review of #7405, closing round: do the asset states (tints, legend, list) say the truth after save, edit, undo, reload, and what does saving twice do. Headless.
run_bfa.sh - tests/c_states.py"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv = sys.argv[:sys.argv.index("--")] + ["--", "zzz"] if "--" in sys.argv else sys.argv + ["--", "zzz"]
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "c_testdrop.py")).read().split("for n, fn in CASES.items():")[0])


def st(rig=None):
    return [(e["name"], e["state"], len(e["bones"])) for e in states.entries(rig or bpy.context.edit_object)]


def save(name=None):
    if name:
        P.PE["c"]["name"] = name
    r = bpy.ops.bfa_rig.part_mark()
    if P.active():
        P.end_session(bpy.context, quiet=True)
    return list(r)


def sel(names):
    for b in bpy.context.edit_object.data.edit_bones:
        b.select = b.select_head = b.select_tail = b.name in names
    bpy.context.edit_object.data.edit_bones.active = bpy.context.edit_object.data.edit_bones.get(names[0]) if names else None


OTHER = (("other", (0, 0, 0), (0, 0, 0.3)), ("other2", (0, 0, 0.3), (0, 0, 0.6)))


@case
def whole_states():
    fresh(); own(); check("nothing yet", st() == [], got=st())
    details(); check("open: editing", [s for _n, s, _b in st()] == ["editing"], got=st())
    save(); check("whole armature saved", [s for _n, s, _b in st()] == ["saved"], got=st())
    b = bpy.context.edit_object.data.edit_bones["c"]; b.tail.x += 0.05
    check("moved: changed", [s for _n, s, _b in st()] == ["changed"], got=st())
    b.tail.x -= 0.05
    check("moved back: saved", [s for _n, s, _b in st()] == ["saved"], got=st())
    b.roll = 0.7
    check("only the roll changed: changed", [s for _n, s, _b in st()] == ["changed"], got=st())
    b.roll = 0.0


@case
def subset_states():
    fresh(); own(extra=OTHER); details(); r = save("Limb")
    rig = bpy.context.edit_object
    check("some bones saved, on the source again", rig is not None and rig.name == "Own" and [s for _n, s, _b in st()] == ["saved"], ret=r, got=st(), rig=rig and rig.name)
    asset = next(o for o in bpy.data.objects if o.asset_data)
    sel(["a"]); e = states.selected_entry(bpy.context); check("a bone of it: Edit Asset", e is not None and not e["whole"], e=e and e["name"])
    sel(["a", "other"]); check("a bone beside it too: no Edit Asset", states.selected_entry(bpy.context) is None)
    sel(["other"]); check("a bone of none: Edit Asset cannot run on another asset", not bpy.ops.bfa_rig.part_edit.poll() or states.selected_entry(bpy.context) is not None, poll=bpy.ops.bfa_rig.part_edit.poll())
    check("the armature keeps its name, the asset gets the one typed", rig.name == "Own" and asset.name == "Limb", rig=rig.name, asset=asset.name)
    rig.name = "Own"
    # reload
    path = os.path.join(W, "tmp", "c_states.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    bpy.ops.wm.open_mainfile(filepath=path)
    check("after reload: saved", [s for _n, s, _b in st(bpy.data.objects["Own"])] == ["saved"], got=st(bpy.data.objects["Own"]))
    rig = bpy.data.objects["Own"]; bpy.context.view_layer.objects.active = rig
    if rig.mode != 'EDIT':
        bpy.ops.object.mode_set(mode='EDIT')
    tool.activate(bpy.context, tool.MAKE_ID)
    # the asset object goes
    asset = next(o for o in bpy.data.objects if o.asset_data)
    asset.asset_clear()
    check("asset mark cleared by hand: not 'saved'", [s for _n, s, _b in st()] != ["saved"], got=st())
    asset.asset_mark(); asset.asset_data.tags.new("bfa_rig_part")
    bpy.data.objects.remove(asset)
    check("asset deleted by hand: not 'saved'", [s for _n, s, _b in st()] != ["saved"], got=st())


@case
def rename_and_resave():
    fresh(); own(extra=OTHER); details(); save("Limb")
    print("OBJ", [(o.name, bool(o.asset_data)) for o in bpy.data.objects])
    old = next(o for o in bpy.data.objects if o.asset_data)
    old.name = "Kept by me"
    # an unrelated armature asset takes the old name
    arm = bpy.data.armatures.new("X"); was = states.records(bpy.context.edit_object)[0]["target"]; mine = bpy.data.objects.new(was, arm); bpy.context.scene.collection.objects.link(mine); mine.asset_mark(); mine["precious"] = 1
    check("another asset has the name now", mine.name == was, got=mine.name)
    sel(["a", "b", "c"]); print("edit", bpy.ops.bfa_rig.part_edit()); save("Limb")
    check("saving again does not delete an armature that is not its copy", any("precious" in o for o in bpy.data.objects), objects=[o.name for o in bpy.data.objects if o.type == 'ARMATURE'])


@case
def resave_twice():
    fresh(); own(extra=OTHER); details(); save("Limb"); sel(["a", "b", "c"]); bpy.ops.bfa_rig.part_edit(); save("Limb")
    arms = [o.name for o in bpy.data.objects if o.asset_data]
    check("saved twice: one asset", arms == ["Limb"], arms=arms, got=st())
    # renamed in the details and saved
    sel(["a", "b", "c"]); bpy.ops.bfa_rig.part_edit(); save("Limb two")
    check("renamed and saved: state", [s for _n, s, _b in st()] == ["saved"], got=st(), arms=[o.name for o in bpy.data.objects if o.asset_data])


@case
def failed_resave():
    """the copy cannot be saved: the asset saved before must still be there"""
    fresh(); own(extra=OTHER); details(); save("Limb"); sel(["a", "b", "c"]); bpy.ops.bfa_rig.part_edit()
    keep = P._mark_dropped_copy
    P._mark_dropped_copy = lambda *a: (False, ["test: refused"])
    try:
        print(P.mark_as_part(bpy.context))
    finally:
        P._mark_dropped_copy = keep
    check("a save that fails keeps the asset saved before", any(o.asset_data for o in bpy.data.objects), arms=[o.name for o in bpy.data.objects if o.type == 'ARMATURE'])


@case
def reparent_and_modes():
    fresh(); own(extra=OTHER); details(); save("Limb"); rig = bpy.context.edit_object
    for _ in range(5):
        bpy.ops.object.mode_set(mode='OBJECT'); bpy.ops.object.mode_set(mode='EDIT')
    check("in and out of Edit Mode: still saved", [s for _n, s, _b in st()] == ["saved"], got=st())
    bpy.ops.object.mode_set(mode='OBJECT'); check("read in Object Mode: saved", [s for _n, s, _b in st(rig)] == ["saved"], got=st(rig)); bpy.ops.object.mode_set(mode='EDIT')
    b = rig.data.edit_bones["c"]; b.use_connect = False; b.parent = None
    check("parent taken away: changed", [s for _n, s, _b in st()] == ["changed"], got=st())


@case
def draft_only():
    """a draft of some bones is not the contract of the whole armature"""
    fresh(); own(extra=OTHER); details(); bpy.ops.bfa_rig.part_done()
    sel(["other"])
    check("draft kept, a bone of none: Edit Asset off", [s for _n, s, _b in st()] == ["changed"] and not bpy.ops.bfa_rig.part_edit.poll(), got=st(), poll=bpy.ops.bfa_rig.part_edit.poll())
    sel(["a"]); bpy.ops.bfa_rig.part_edit()
    check("a bone of it opens the draft on its bones", P.active() and P.PE["subset"] == {"a", "b", "c"}, subset=P.active() and P.PE["subset"])


@case
def renamed_bone():
    fresh(); own(extra=OTHER); details(); save("Limb")
    bpy.context.edit_object.data.edit_bones["b"].name = "elbow"
    sel(["a"]); print("RENAMED", st(), "poll", bpy.ops.bfa_rig.part_edit.poll())
    e = states.selected_entry(bpy.context)
    bpy.ops.bfa_rig.part_edit()
    lost = [j for j in P.PE["c"]["variants"][0]["joints"] if j["bone"] not in bpy.context.edit_object.data.bones] if P.active() else None
    check("a renamed bone: said, no error", e is not None and e["state"] == "changed", lost=lost, err=P.validate()[0] if P.active() else None)


@case
def later_other_file():
    """a test left by another tool, then another file with an armature of the same name"""
    fresh(); own(); details()
    path = os.path.join(W, "tmp", "c_other.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
    print("still", P.active())
    if not P.active():
        details()
    P.PE["c"]["name"] = "Asset of file one"
    bpy.ops.bfa_rig.part_test()
    testdrop.end(bpy.context, reopen=False)
    check("left by another tool: kept for later", bool(testdrop.LATER))
    bpy.ops.wm.open_mainfile(filepath=path)
    check("another file: nothing of the last file is reopened", not testdrop.LATER, later=testdrop.LATER.get("name"))


@case
def cost():
    fresh(); own()
    rig = bpy.context.edit_object
    for n in (1, 10, 40):
        rig.data.pop(states.KEY, None)
        for i in range(n):
            names = []
            prev = None
            for k in range(6):
                nm = "x%d_%d" % (i, k)
                e = rig.data.edit_bones.get(nm) or rig.data.edit_bones.new(nm)
                e.head, e.tail = (i * 0.1, 0, k * 0.1), (i * 0.1, 0, k * 0.1 + 0.1)
                names.append(nm)
            c = states.C.new_contract("A%d" % i); c["variants"][0]["joints"] = [dict(id="j%d" % k, label="J", bone=names[k], end="head") for k in range(6)]
            o = bpy.data.objects.new("A%d_%d" % (n, i), bpy.data.armatures.new("A")); o.asset_mark()
            states.note_saved(rig, names, c, o.name)
        t = time.perf_counter()
        for _ in range(50):
            states.entries(rig)
        check("%d assets on record, all saved" % n, [s for _n, s, _b in st(rig)] == ["saved"] * n)
        print("COST entries() with %d assets of 6 bones: %.3f ms" % (n, (time.perf_counter() - t) * 20))


for n, fn in CASES.items():
    if n in ("whole", "subset", "painted", "dropped_copy", "dense", "linked_mesh"):
        continue
    try:
        fn()
    except Exception as ex:
        traceback.print_exc()
        check(n + " raised", False, err=repr(ex))
print("RES TOTAL", sum(c["ok"] for c in CHECKS), "of", len(CHECKS))
