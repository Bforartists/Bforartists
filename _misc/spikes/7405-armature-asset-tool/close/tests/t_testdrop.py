# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA #7405: what Back to Make Asset takes out again, headless, on a 3D body: a second armature marked as a test builds into it, with and without a rig there already, and ending it must leave parents, modifiers, vertex groups, weights and armatures as they were. run_bfa.sh - tests/t_testdrop.py"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flib import *
register()
from bfa_rigging import tool, entry, testdrop

CHECKS = []


def check(name, ok, **kw):
    CHECKS.append(dict(name=name, ok=bool(ok), **kw))
    print("RES", "PASS" if ok else "FAIL", name, kw or "", flush=True)


def shot():
    out = dict(armatures=sorted(o.name for o in bpy.data.objects if o.type == 'ARMATURE'), data=sorted(a.name for a in bpy.data.armatures))
    for o in bpy.data.objects:
        if o.type == 'MESH':
            names = [g.name for g in o.vertex_groups]
            out[o.name] = (o.parent.name if o.parent else None, o.parent_type, [m.name for m in o.modifiers], sorted(names),
                           sorted((v.index, names[g.group], round(g.weight, 4)) for v in o.data.vertices for g in v.groups))
    return out


def leg_into(rig):
    d = defn("Part Leg")
    rig.update_from_editmode()
    body = max((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
    H = body.dimensions.z
    at = body.matrix_world.translation
    for x, z in ((0.06, 0.30), (0.06, 0.35), (0.07, 0.20), (0.05, 0.40)):
        st = state(d, "leg", Vector((at.x + x * H, -20.0, z * H)), Vector((0.0, 1.0, 0.0)))
        if st.get("kind") == "ok":
            break
    st["attach"] = None
    drop.prepare_build(bpy.context, st)
    tool.activate(bpy.context); tool.sync(force=True)
    A.add_new(bpy.context, st, d)
    bpy.ops.bfa_rig.adjust_apply(parents='REPLACE')


def case(name, first_rig):
    open_blend(os.path.join(W, "blend", "body3d.blend"))
    bpy.ops.bfa_rig.armature_assets_add()
    own = bpy.context.edit_object.name
    if first_rig:
        leg_into(bpy.context.edit_object)
    bpy.ops.object.mode_set(mode='OBJECT')
    before = shot()
    weighted = sum(len(v[4]) for k, v in before.items() if k not in ("armatures", "data"))
    ob = entry.new_armature(bpy.context, "Test x")
    ob[testdrop.MARK] = json.dumps(dict(asset=own, meshes=testdrop._meshes_record(), source=None))
    tool.activate(bpy.context); tool.sync(force=True)
    leg_into(ob)
    during = shot()
    check("%s: the test build changes the mesh" % name, during != before and (weighted > 100) == first_rig, weights_before=weighted)
    testdrop.end(bpy.context, reopen=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    after = shot()
    bad = [k for k in set(before) | set(after) if before.get(k) != after.get(k)]
    check("%s: parents, modifiers, groups, weights and armatures as before" % name, not bad, differ=bad)


case("a mesh with weights of another rig", True)
case("a mesh the test binds itself", False)
dump("t_testdrop.json", CHECKS)
print("RES TOTAL", sum(c["ok"] for c in CHECKS), "of", len(CHECKS))
