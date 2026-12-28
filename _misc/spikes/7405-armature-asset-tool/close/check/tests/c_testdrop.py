# SPDX-License-Identifier: GPL-2.0-or-later
"""Review of #7405, closing round: a Test Drop leaves no trace. Headless, through the operators and testdrop.start/end; the drop of the test is made by the drop's own functions
because the modal needs a window. Cases: an asset of a whole armature, of some bones, one made from a dropped (built) copy, a dense mesh, weights painted during the test.
run_bfa.sh - tests/c_testdrop.py [case ...]"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flib import *
register()
from bfa_rigging import tool, entry, testdrop, states, partedit as P, wizard as WZ_, mirror

CHECKS = []
testdrop.drop_again = lambda context: None          # the modal needs a window


def check(name, ok, **kw):
    CHECKS.append(dict(name=name, ok=bool(ok), **kw))
    print("RES", "PASS" if ok else "FAIL", name, str(kw)[:900] if kw else "", flush=True)


def props(x):
    out = {}
    for k in x.keys():
        v = x[k]
        out[k] = v.to_dict() if hasattr(v, "to_dict") else v.to_list() if hasattr(v, "to_list") else v
    return json.dumps(out, sort_keys=True, default=str)


def shot():
    """the scene as an artist and the file know it"""
    if bpy.context.edit_object:
        bpy.context.edit_object.update_from_editmode()
    out = dict(mode=bpy.context.mode, active=getattr(bpy.context.view_layer.objects.active, "name", None), tool=tool._tool_idname(bpy.context.workspace),
               selected=sorted(o.name for o in bpy.context.view_layer.objects if o.select_get()), hidden=sorted(o.name for o in bpy.data.objects if o.hide_viewport),
               actions=sorted(a.name for a in bpy.data.actions), collections=sorted(c.name for c in bpy.data.collections), meshdata=sorted(m.name for m in bpy.data.meshes),
               armdata=sorted(a.name for a in bpy.data.armatures), objects=sorted(o.name for o in bpy.data.objects))
    for o in bpy.data.objects:
        d = dict(parent=(o.parent.name if o.parent else None, o.parent_type, o.parent_bone), world=[round(x, 5) for r in o.matrix_world for x in r],
                 mods=[(m.name, m.type, getattr(getattr(m, "object", None), "name", None)) for m in o.modifiers], cons=[(c.name, c.mute) for c in o.constraints], props=props(o))
        if o.type == 'MESH':
            names = [g.name for g in o.vertex_groups]
            d.update(data=o.data.name, groups=names, active_group=o.vertex_groups.active_index, weights=hash(tuple((v.index, names[g.group], round(g.weight, 6)) for v in o.data.vertices for g in sorted(v.groups, key=lambda g: names[g.group]))))
        if o.type == 'ARMATURE':
            eb = o.data.edit_bones if o.mode == 'EDIT' else ()
            d.update(bones=sorted((b.name, b.parent.name if b.parent else None, tuple(round(x, 5) for x in b.head_local), tuple(round(x, 5) for x in b.tail_local)) for b in o.data.bones),
                     bonesel=sorted(b.name for b in eb if b.select), active_bone=getattr(o.data.edit_bones.active, "name", None) if o.mode == 'EDIT' else None, colls=[(c.name, props({k: c[k] for k in c.keys() if k != "bfa_rigging_contract"})) for c in o.data.collections_all], drafts=["bfa_rigging_contract " + props({k: c[k] for k in c.keys() if k == "bfa_rigging_contract"}) for c in o.data.collections_all], dprops=props(o.data),
                     pose=sorted((b.name, tuple(round(x, 5) for x in b.location), tuple(c.name for c in b.constraints)) for b in o.pose.bones),
                     drivers=len(o.animation_data.drivers) if o.animation_data else 0)
        out["ob:" + o.name] = d
    return out


def differ(a, b):
    out = []
    for k in sorted(set(a) | set(b)):
        if a.get(k) != b.get(k):
            if isinstance(a.get(k), dict) and isinstance(b.get(k), dict):
                out += ["%s.%s: %s -> %s" % (k, j, str(a[k].get(j))[:90], str(b[k].get(j))[:90]) for j in a[k] if a[k].get(j) != b[k].get(j)]
            else:
                out.append("%s: %s -> %s" % (k, str(a.get(k))[:120], str(b.get(k))[:120]))
    return out


def body():
    return max((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))


def own(name="Own", x=1.0, z=1.43, extra=()):
    arm = bpy.data.armatures.new(name)
    ob = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(ob)
    if bpy.context.object is not None and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for o in bpy.context.view_layer.objects:
        o.select_set(o == ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    prev = None
    for n, h, t in (("a", (0.22, 0, z), (0.45, 0.02, z)), ("b", (0.45, 0.02, z), (0.68, 0, z)), ("c", (0.68, 0, z), (0.82, 0, z))):
        e = arm.edit_bones.new(n)
        e.head, e.tail = h, t
        if prev:
            e.parent, e.use_connect = prev, True
        prev = e
    for n, h, t in extra:
        e = arm.edit_bones.new(n)
        e.head, e.tail = h, t
    for e in arm.edit_bones:
        e.select = e.select_head = e.select_tail = e.name in "abc"
    tool.activate(bpy.context, tool.MAKE_ID)
    return ob


def details():
    """Start, leave the steps: the details with the first answers"""
    print("start", bpy.ops.bfa_rig.make_asset())
    print("leave", bpy.ops.bfa_rig.wizard_leave())
    return P.active()


def place(defn_, x, z, kind=None):
    rig = bpy.context.edit_object
    rig.update_from_editmode()
    st = drop.make_state(bpy.context.evaluated_depsgraph_get(), bpy.context.scene, defn_, kind or C_id(defn_), Vector((x, -20.0, z)), Vector((0.0, 1.0, 0.0)))
    print("place", st.get("kind"), st.get("reason", ""))
    st["attach"] = None
    drop.prepare_build(bpy.context, st)
    tool.sync(force=True)
    p = A.add_new(bpy.context, st, defn_)
    return p


def C_id(d):
    return d["contract"]["variants"][0]["id"]


def built_in_test(x, z):
    ob = bpy.context.edit_object
    state = testdrop.info(ob)
    d = drop.definition_from_object(bpy.data.objects[state["source"] or state["asset"]], "local")
    place(d, x, z)
    n = len(A.pending_new())
    print("apply", bpy.ops.bfa_rig.adjust_apply(parents='REPLACE'))
    b = body()
    return n, len(A.asset_colls(bpy.context.edit_object or bpy.context.object)), len(b.vertex_groups)


def through_test(tag, x=0.45, z=1.42, paint=False):
    before = shot()
    pe = dict(name=P.PE["c"]["name"], subset=sorted(P.PE["subset"] or ()), coll=P.PE.get("coll"), joints=json.dumps(P.PE["c"]["variants"][0]["joints"]))
    t0 = time.perf_counter()
    bpy.ops.bfa_rig.part_test()
    print("MARK", len(bpy.context.edit_object[testdrop.MARK]) if bpy.context.edit_object and testdrop.MARK in bpy.context.edit_object else None, "characters")
    t1 = time.perf_counter()
    check("%s: the test is on" % tag, testdrop.info(bpy.context.edit_object) is not None and tool.build_on(bpy.context), rig=getattr(bpy.context.edit_object, "name", None))
    n, colls, groups = built_in_test(x, z)
    check("%s: built in the test" % tag, n >= 1 and colls >= 1, waiting=n, built=colls, groups=groups)
    if paint:
        b = body()
        g = b.vertex_groups[0]
        g.add(list(range(0, len(b.data.vertices), 3)), 0.77, 'REPLACE')
        h = b.vertex_groups.new(name="painted by hand")
        h.add(list(range(200)), 0.5, 'REPLACE')
    t2 = time.perf_counter()
    r = bpy.ops.bfa_rig.test_back()
    t3 = time.perf_counter()
    after = shot()
    d = differ(before, after)
    # the draft of the asset is written when the test starts (write_draft): kept answers, no trace of the test
    draft = [x for x in d if any(w in x for w in ("bfa_rig_made", "bfa_rigging_part", "bfa_rigging_contract")) and ("props" in x or ".drafts" in x)]
    check("%s: after Back the scene is as before" % tag, not [x for x in d if x not in draft], differ=[x for x in d if x not in draft], draft=len(draft), ret=list(r))
    ok = P.active() and dict(name=P.PE["c"]["name"], subset=sorted(P.PE["subset"] or ()), coll=P.PE.get("coll"), joints=json.dumps(P.PE["c"]["variants"][0]["joints"])) == pe
    check("%s: the details are as they were left" % tag, ok, was=pe, now=P.active() and (P.PE["c"]["name"], sorted(P.PE["subset"] or ()), P.PE.get("coll")))
    print("TIME %s: start %.2f s, back %.2f s" % (tag, t1 - t0, t3 - t2))
    return before


CASES = {}
DENSE = int(os.environ.get("DENSE_LEVELS", 5))          # subdivision steps of the light body


def case(fn):
    CASES[fn.__name__] = fn
    return fn


def fresh():
    open_blend(os.path.join(W, "blend", "body3d.blend"))
    body().location.x = 0.0
    bpy.context.view_layer.update()


@case
def whole():
    fresh(); own(); details()
    through_test("whole armature")


@case
def subset():
    fresh(); own(extra=(("other", (0, 0, 0), (0, 0, 0.3)),))
    bpy.data.objects[body().name].select_set(True)          # something else is selected too
    details()
    through_test("some bones, a mesh selected too")


@case
def painted():
    fresh(); b = body(); g = b.vertex_groups.new(name="mine"); g.add(list(range(500)), 0.3, 'REPLACE'); own(); details()
    through_test("weights painted during the test", paint=True)


@case
def dropped_copy():
    """an asset is saved, dropped into another rig and built; its details are opened from the built bones and tested"""
    fresh(); own(); details()
    bpy.ops.bfa_rig.part_mark()
    if P.active():
        P.end_session(bpy.context, quiet=True)
    d = drop.definition_from_object(bpy.data.objects[[o.name for o in bpy.data.objects if o.asset_data][0]], "local")
    bpy.ops.object.mode_set(mode='OBJECT')
    rig = entry.new_armature(bpy.context, "Rig")
    tool.activate(bpy.context); tool.sync(force=True)
    place(d, 0.45, 1.42)
    print("apply", bpy.ops.bfa_rig.adjust_apply(parents='REPLACE'))
    rig = bpy.context.edit_object
    coll = A.asset_colls(rig)[0]
    names = json.loads(coll["bfa_rigging_bones"])
    for b in rig.data.edit_bones:
        b.select = b.select_head = b.select_tail = b.name in names
    rig.data.edit_bones.active = rig.data.edit_bones[names[0]]
    tool.activate(bpy.context, tool.MAKE_ID)
    print("ENTRIES", [(e["name"], e["state"], len(e["bones"])) for e in states.entries(rig)])
    print("edit", bpy.ops.bfa_rig.part_edit())
    check("a built copy opens in the details", P.active() and P.PE.get("coll") == coll.name, coll=P.PE.get("coll") if P.active() else None)
    through_test("a built copy", x=-0.45)


@case
def dense():
    fresh()
    b = body()
    import bmesh
    bm = bmesh.new(); bm.from_mesh(b.data)
    for _ in range(DENSE):
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)
    bm.to_mesh(b.data); bm.free(); b.data.update()
    g = b.vertex_groups.new(name="mine"); g.add(list(range(0, len(b.data.vertices), 2)), 0.3, 'REPLACE')
    print("DENSE vertices", len(b.data.vertices))
    own(); details()
    through_test("dense mesh")


@case
def linked_mesh():
    """a mesh object of another file, with weights, stands in the scene"""
    fresh()
    path = os.path.join(W, "tmp", "c_lib.blend")
    b = body(); b.name = "LibBody"; g = b.vertex_groups.new(name="lib"); g.add(list(range(300)), 0.4, 'REPLACE')
    bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
    fresh()
    with bpy.data.libraries.load(path, link=True) as (s, t):
        t.objects = ["LibBody"]
    o = t.objects[0]; bpy.context.scene.collection.objects.link(o)
    own(); details()
    through_test("a linked mesh in the scene")


for n, fn in CASES.items():
    if ARGS and n not in ARGS:
        continue
    try:
        fn()
    except Exception as ex:
        traceback.print_exc()
        check(n + " raised", False, err=repr(ex))
print("RES TOTAL", sum(c["ok"] for c in CHECKS), "of", len(CHECKS))
