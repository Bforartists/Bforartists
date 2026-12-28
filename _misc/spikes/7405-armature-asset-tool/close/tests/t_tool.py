# SPDX-License-Identifier: GPL-2.0-or-later
"""The Armature Asset tool's data path, headless: Add > Armature Assets, drops into the armature being edited, mirror, Build, re-adjust, remove, the initializer of a
hand-made armature, make an asset, a same-side pair. run_bfa.sh - tests/t_tool.py  -> results/t_tool.json"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flib import *
import bfa_rigging
register()
from bfa_rigging import tool, hint, adjust_ui, mirror, editor, overlay, entry, refit

CHECKS = []
ONLY = ARGS


def check(name, ok, **kw):
    CHECKS.append(dict(name=name, ok=bool(ok), **kw))
    print("RES", "PASS" if ok else "FAIL", name, kw or "", flush=True)


def section(fn):
    if ONLY and fn.__name__ not in ONLY:
        return fn
    try:
        fn()
    except Exception as ex:
        traceback.print_exc()
        check(fn.__name__ + " raised", False, err=repr(ex))
    return fn


PART = dict(arm="Part Arm", leg="Part Leg", spine="Part Spine")


def back_to_edit():
    """BFA #7405: after a Build the Tweak tool is active (Edit Mode); these sets go on with Build Rig from Assets"""
    if bpy.context.mode == 'EDIT_ARMATURE' and not tool.build_on(bpy.context):
        tool.activate(bpy.context)
        tool.sync(force=True)


def new_armature():
    bpy.ops.bfa_rig.armature_assets_add()
    return bpy.context.edit_object


def drop_in(T, limb, mesh_allowed=None):
    """the drop state of a limb of a test character, made the way the operator makes it"""
    kind = limb.split(".")[0]
    d = defn(PART[kind])
    rig = bpy.context.edit_object
    rig.update_from_editmode()
    socks = [s for s in drop.find_sockets(bpy.context.scene, d["plug"]) if s["armature"] == rig.name]
    kw = dict(sockets=socks)
    if mesh_allowed is not None:
        kw["allowed"] = mesh_allowed
    if kind == "spine":
        polys = [o for o in bpy.context.scene.objects if o.type == 'MESH' and "torso" in o.name.lower()]
        c = sum((polys[0].matrix_world @ Vector(v) for v in polys[0].bound_box), Vector()) / 8 if polys else Vector(T["spine_at"])
        st = state(d, "spine", *ray(c, T["normal"], T), **kw)
    else:
        names = list(T["joints"][limb])
        for i, f in ((0, 0.6), (1, 0.5), (1, 0.8), (2, 0.5), (0, 0.85)):
            p = Vector(T["joints"][limb][names[i]]).lerp(Vector(T["joints"][limb][names[i + 1]]), f)
            st = state(d, kind, *ray(p, T["normal"], T), **kw)
            if st.get("kind") == "ok" and (st.get("flat") is not None or not FLAT_CASE[0]):
                break
    st["attach"] = None
    drop.prepare_build(bpy.context, st)
    return d, st


FLAT_CASE = [True]


def add(T, limb, **kw):
    d, st = drop_in(T, limb, **kw)
    return A.add_new(bpy.context, st, d)


def bones_of(rig):
    if rig.mode == 'EDIT':
        rig.update_from_editmode()
    return {b.name: [round(x, 5) for x in list(b.head_local) + list(b.tail_local)] for b in rig.data.bones}


def describe():
    return [(p["label"], p["kind"], p.get("side")) for p in A.parts()]


@section
def flat_path():
    FLAT_CASE[0] = True
    T = open_case("simple", "flat_image")
    before = points()
    rig = new_armature()
    check("add: edit mode, starter", bpy.context.mode == 'EDIT_ARMATURE' and len(rig.data.edit_bones) == 1)
    tool.activate(bpy.context)
    check("tool active", tool.tool_on(bpy.context), tool=tool._tool_idname(bpy.context.workspace))
    tool.sync(force=True)
    check("session open", A.ADJ.get("rig") == rig.name, adj=A.ADJ.get("rig"))
    check("starter is no socket", A.root_bone_socket(rig) is None)
    add(T, "spine")
    add(T, "arm.L")
    add(T, "leg.L")
    check("three waiting", len(A.pending_new()) == 3, parts=describe())
    h = hint.content(bpy.context)
    check("hint content", h is not None and len(h["lines"]) > 0, title=h and h["title"], lines=h and [l[1] for l in h["lines"]])
    e = adjust_ui.entries(bpy.context)
    check("shelf entries", len(e) > 3, n=len(e))
    for p in A.parts():
        A.select(p["uid"])
        for j in (FU.pending() if FU.model() is not None else []):
            tr = T["joints"].get("%s.%s" % (p["variant"], p.get("side")), {})
            tr = list(tr.values())
            if tr:
                FC.click_joint(p["model"], j, p["model"]["F"].q_of(Vector(tr[j])))
                FU.update_part()
    check("undo history", bool(A.ADJ.get("undo")))
    n_before = len(A.pending_new())
    A.history_undo()
    n_u = len(A.pending_new())
    A.history_redo()
    check("handle undo/redo", len(A.pending_new()) == n_before, after_undo=n_u)
    check("nothing blocked", FU.blocked() is None, why=FU.blocked())
    A.ADJ["replace_parents"] = True
    words = A.apply(bpy.context)
    rig = bpy.context.edit_object
    check("built", rig is not None and len(A.asset_colls(rig)) == 3 and not A.pending_new(), words=words, bones=len(rig.data.edit_bones), parts=describe(),
          starter=[b.name for b in rig.data.edit_bones if b.name == "Bone"])
    moved_ = max(float(np.linalg.norm(before[n] - points()[n], axis=1).max()) for n in before if len(before[n]) == len(points()[n]))
    check("nothing moved at build", moved_ < 2e-5, mm=moved_ * 1000)
    # re-adjust a built asset
    p = next(x for x in A.parts() if x["kind"] == "built" and x["variant"] == "arm")
    A.select(p["uid"])
    name = p["joint_names"][1]
    b0 = bones_of(rig)
    A.push_history()
    A.move_anchor(p["uid"], name, p["pos"][name] + Vector((0.03, 0, 0.02)))
    check("edit waits", len(A.pending()) == 1)
    rig.update_from_editmode()
    W2 = rig.matrix_world
    lb = overlay.live_bones(rig, p, {b.name: (W2 @ b.head_local, W2 @ b.tail_local) for b in rig.data.bones})
    check("live bones", bool(lb), n=len(lb or []))
    words = A.apply(bpy.context)
    b1 = bones_of(rig)
    check("applied", sum(b0[n] != b1.get(n) for n in b0) > 0 and len(A.asset_colls(rig)) == 3, words=words)
    # remove one built asset
    p = next(x for x in A.parts() if x["variant"] == "leg")
    A.select(p["uid"])
    bpy.ops.bfa_rig.asset_remove()
    rig = bpy.context.edit_object
    check("asset removed", rig is not None and len(A.asset_colls(rig)) == 2, left=[c.name for c in A.asset_colls(rig)], mode=bpy.context.mode)


@section
def flat_mirror():
    FLAT_CASE[0] = True
    T = open_case("simple", "flat_image")
    rig = new_armature()
    rig.data.use_mirror_x = True
    tool.activate(bpy.context); tool.sync(force=True)
    add(T, "spine")
    p, note = add(T, "leg.L")
    legs = [q for q in A.pending_new() if q["variant"] == "leg"]
    check("mirror adds the other side", len(legs) == 2 and {q.get("side") for q in legs} == {"L", "R"}, parts=describe(), note=note)
    if len(legs) == 2:
        a, b = legs
        n = a["joint_names"][1]
        x0 = b["pos"][n].copy()
        A.push_history()
        A.move_anchor(a["uid"], n, a["pos"][n] + Vector((0.02, 0, 0)))
        check("mirrored edit", abs((b["pos"][n] - x0).x + 0.02) < 2e-3, d=tuple(round(v, 4) for v in b["pos"][n] - x0))
        A.remove_new(a["uid"])
        check("remove removes both", not [q for q in A.pending_new() if q["variant"] == "leg"], parts=describe())
        A.history_undo()
        check("ctrl z brings both back", len([q for q in A.pending_new() if q["variant"] == "leg"]) == 2)
    A.ADJ["replace_parents"] = True
    words = A.apply(bpy.context)
    rig = bpy.context.edit_object
    check("mirrored build", len(A.asset_colls(rig)) == 3, words=words, names=sorted(b.name for b in rig.data.edit_bones if "thigh" in b.name)[:6])


@section
def same_kind_pair():
    FLAT_CASE[0] = True
    T = open_case("simple", "flat_image")
    rig = new_armature()
    tool.activate(bpy.context); tool.sync(force=True)
    add(T, "leg.L"); add(T, "leg.R")
    sides = [q.get("side") for q in A.pending_new()]
    check("two legs: one L one R", sorted(sides) == ["L", "R"], sides=sides, parts=describe())
    A.ADJ["replace_parents"] = True
    A.apply(bpy.context)
    th = sorted(b.name for b in bpy.context.edit_object.data.edit_bones if b.name.startswith("thigh"))
    check("no .001 names", not [n for n in th if n.endswith(".001")], names=th[:8])


@section
def body3d():
    FLAT_CASE[0] = False
    open_blend(os.path.join(W, "blend", "body3d.blend"))
    body = max((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
    dg = bpy.context.evaluated_depsgraph_get()
    off = new_armature()          # the armature at the world origin, the body 4.5 m beside it: the mirrored side would stand in empty space
    off.data.use_mirror_x = True
    tool.activate(bpy.context); tool.sync(force=True)
    d0 = defn("Part Leg")
    st0 = state(d0, "leg", body.matrix_world @ Vector((0.1, -5, 0.55)), Vector((0, 1, 0)), sockets=[])
    if st0.get("kind") == "ok":
        st0["attach"] = None
        drop.prepare_build(bpy.context, st0)
        _p, note = A.add_new(bpy.context, st0, d0)
        # BFA #7405 (polish): the plain mirror would stand 4.5 m from the model: the other leg is read from the mesh there, and said
        ps = A.pending_new()
        mid = (body.matrix_world.inverted() @ Vector()).x * 0 + body.matrix_world.translation.x
        far = max((mirror.reflect(off, ps[0]["pos"][n], mid) - ps[1]["pos"][n]).length for n in ps[0]["joint_names"]) if len(ps) == 2 else 99.0
        check("off the middle: fitted to the model's other leg, said", len(ps) == 2 and far < 0.05 and "fitted to its own limb" in note, note=note, far=far)
        A.end_session(bpy.context, quiet=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.context.scene.cursor.location = (body.matrix_world.translation.x, 0.0, 0.0)
    rig = new_armature()
    rig.data.use_mirror_x = True
    tool.activate(bpy.context); tool.sync(force=True)
    d = defn("Part Arm")
    found = []
    mw = body.matrix_world
    vs = np.array([tuple(mw @ v.co) for v in body.data.vertices])
    lo, hi = vs.min(0), vs.max(0)
    H_ = hi[2] - lo[2]
    for kind, part, x, z in (("arm", "Part Arm", 0.30, 0.66), ("leg", "Part Leg", 0.06, 0.30), ("spine", "Part Spine", 0.0, 0.65)):
        d = defn(part)
        st = None
        for dx in (0, 0.03, -0.03, 0.06, -0.06, 0.1):
            for dz in (0, 0.04, -0.04, 0.08):
                o = Vector((lo[0] + (hi[0] - lo[0]) / 2 + (x + dx) * H_, -5, lo[2] + (z + dz) * H_))
                rig.update_from_editmode()
                socks = [s for s in drop.find_sockets(bpy.context.scene, d["plug"]) if s["armature"] == rig.name]
                st = state(d, kind, o, Vector((0, 1, 0)), sockets=socks)
                if st.get("kind") == "ok":
                    break
            if st.get("kind") == "ok":
                break
        found.append((kind, st.get("kind"), (st.get("guess") or {}).get("kind")))
        if st.get("kind") != "ok":
            continue
        st["attach"] = None
        drop.prepare_build(bpy.context, st)
        A.add_new(bpy.context, st, d)
    check("3d drops", len(A.pending_new()) >= 3, found=found, parts=describe())
    before = points()
    words = A.apply(bpy.context)
    rig = bpy.context.edit_object
    check("3d build", len(A.asset_colls(rig)) >= 3, words=words, bones=len(rig.data.edit_bones))
    bpy.ops.object.mode_set(mode='OBJECT')
    skinned = [o.name for o in bpy.context.scene.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers)]
    check("3d skinned", bool(skinned), skinned=skinned)


@section
def hand_made():
    """an armature made by hand (one root bone), no asset yet: its root bone is the first socket; (A) with a mesh skinned to it, (B) without"""
    FLAT_CASE[0] = True
    for skinned in (True, False):
        T = open_case("simple", "flat_image")
        arm = bpy.data.armatures.new("Hand"); ob = bpy.data.objects.new("Hand", arm)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.objects.active = ob
        for o in bpy.context.view_layer.objects:
            o.select_set(o == ob)
        bpy.ops.object.mode_set(mode='EDIT')
        eb = arm.edit_bones.new("root"); eb.head, eb.tail = (0, 0, 0), (0, 0, 0.3)
        if skinned:
            for o in bpy.context.scene.objects:
                if o.type == 'MESH':
                    m = o.modifiers.new("Armature", 'ARMATURE'); m.object = ob
        tool.activate(bpy.context); tool.sync(force=True)
        tag = "skinned" if skinned else "unskinned"
        check("%s: root offered" % tag, A.root_bone_socket(ob) == "root")
        add(T, "arm.L")
        A.ADJ["replace_parents"] = True
        words = A.apply(bpy.context)
        rig = bpy.context.edit_object
        roots = [b.name for b in rig.data.edit_bones if b.parent is None]
        mine = [c for c in rig.data.collections_all if "bfa_rigging_bones" in c]
        names = set(json.loads(mine[0]["bfa_rigging_bones"]))
        tops = sorted({"%s<-%s" % (n, rig.data.edit_bones[n].parent.name if rig.data.edit_bones[n].parent else None) for n in names
                       if rig.data.edit_bones[n].parent is None or rig.data.edit_bones[n].parent.name not in names})
        chain = [t for t in tops if t.endswith("<-root")]
        check("%s: hangs on root" % tag, len(chain) == len(tops) and bool(tops), tops=tops, roots=roots[:6], words=words)


@section
def make_asset_and_rigs():
    """a rig of one's own: chosen bones made into an asset through the guided steps (wizard) in Edit Mode"""
    from bfa_rigging import wizard as W_
    open_blend(os.path.join(W, "blend", "body3d.blend"))
    arm = bpy.data.armatures.new("Own"); ob = bpy.data.objects.new("Own", arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    prev = None
    for n, h, t in (("a", (0.2, 0, 1.4), (0.45, 0.02, 1.4)), ("b", (0.45, 0.02, 1.4), (0.7, 0, 1.4)), ("c", (0.7, 0, 1.4), (0.85, 0, 1.4))):
        e = arm.edit_bones.new(n); e.head, e.tail = h, t
        if prev:
            e.parent, e.use_connect = prev, True
        prev = e
    for e in arm.edit_bones:
        e.select = e.select_head = e.select_tail = True
    tool.activate(bpy.context); tool.sync(force=True)
    r = bpy.ops.bfa_rig.make_asset()
    check("make asset starts wizard", W_.active() and bpy.context.mode == 'EDIT_ARMATURE' and tool.tool_on(bpy.context), ret=list(r), step=W_.WZ.get("step"))
    h = hint.content(bpy.context)
    check("wizard hint", h is not None and h["next"], title=h and h["title"], buttons=h and [b["text"] for b in h.get("buttons", [])], lines=h and [l[1] for l in h["lines"]])
    # armature gone while the guided steps run
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.data.objects.remove(ob)
    bpy.context.view_layer.objects.active = None
    other = new_armature()
    tool.activate(bpy.context); tool.sync(force=True)
    check("armature gone: wizard ended", not W_.active() and A.ADJ.get("rig") == other.name, wz=W_.WZ.get("rig"), adj=A.ADJ.get("rig"))


dump("t_tool.json", CHECKS)
print("RES TOTAL", sum(c["ok"] for c in CHECKS), "of", len(CHECKS))
