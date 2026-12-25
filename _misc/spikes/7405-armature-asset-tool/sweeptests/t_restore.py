# SPDX-License-Identifier: GPL-2.0-or-later
"""A failed build leaves the scene as it was: errors are injected at several stages of a drop (new armature, an armature with a spine,
an armature with a hand-made leg), the scene is compared before and after; then the artist's Ctrl+Z still undoes their own last step.
 run_bfa.sh - tests/t_restore.py <character id>"""
import sys, os, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import numpy as np
exec(open(os.path.join(HERE, "sweep_lib.py")).read())
restore = importlib.import_module(ADDON + ".restore")


def fingerprint():
    if bpy.context.mode == 'EDIT_ARMATURE':
        for o in bpy.context.objects_in_mode:
            o.update_from_editmode()
    f = dict(mode=bpy.context.mode, active=bpy.context.view_layer.objects.active.name, counts=counts())
    for o in sorted(bpy.data.objects, key=lambda o: o.name):
        r = dict(parent=o.parent.name if o.parent else None, mods=[(m.type, m.name) for m in o.modifiers], data=o.data.name if o.data else None,
                 world=[round(x, 5) for row in o.matrix_world for x in row], selected=o.select_get())
        if o.type == 'MESH':
            r["groups"] = [g.name for g in o.vertex_groups]
            names = [g.name for g in o.vertex_groups]     # by name and sorted: the storage order inside a vertex means nothing
            r["weights"] = hashlib.md5(repr([sorted((names[g.group], round(g.weight, 4)) for g in v.groups) for v in o.data.vertices]).encode()).hexdigest()
        if o.type == 'ARMATURE':
            a = o.data
            r["bones"] = [(b.name, b.parent.name if b.parent else None, [round(x, 5) for x in b.head_local], [round(x, 5) for x in b.tail_local]) for b in a.bones]
            r["colls"] = sorted((c.name, sorted(b.name for b in c.bones)) for c in a.collections_all)
            r["props"] = sorted(k for k in a.keys())
            r["drivers"] = sorted((d.data_path, d.array_index) for d in (o.animation_data.drivers if o.animation_data else []))
            r["cons"] = {pb.name: [c.name for c in pb.constraints] for pb in o.pose.bones if pb.constraints}
        f[o.name] = r
    return f


def diff(a, b):
    out = []
    for k in sorted(set(a) | set(b)):
        if a.get(k) != b.get(k):
            if isinstance(a.get(k), dict) and isinstance(b.get(k), dict):
                out += ["%s.%s" % (k, x) for x in diff(a[k], b[k])]
            else:
                out.append(k)
    return out


SID = args()[0]
S = next(s for s in SUBS if s["id"] == SID)
STAGES = [("armature built, then error", build, "build_part"), ("mesh bound, then error", build, "bind_mesh"), ("weights written, then error", build, "finalize_weights")]
bad = 0
results = []
for scen in ("new", "spine", "handleg"):
    for label, mod, fname in STAGES:
        fresh(SID)
        body = body_of(S)
        T = targets_of(S, coords(body))
        S["_T"] = T
        if scen == "handleg":
            rig = hand_leg(S, T)
        else:
            rig = add_armature()
            if scen == "spine":
                sets, head = vertex_sets(S, T, coords(body))
                build_drop(S, T, "spine", scen, sets, head, rig)
                rig = bpy.context.edit_object
        key = "arm.L"
        drop.DropSession().end()
        sockets = [s for s in drop.find_sockets(bpy.context.scene, defn_of("arm")["plug"]) if s["armature"] == rig.name]
        st, d_ = make(S, key, "upper", "front", sockets)
        st["attach"] = None
        drop.prepare_build(bpy.context, st)
        before = fingerprint()
        real = getattr(mod, fname)

        def failing(*a, _real=real, **k):
            _real(*a, **k)
            raise ValueError("operands could not be broadcast together with shapes (10582,) (677442,)")
        setattr(mod, fname, failing)
        try:
            drop.build_from_state(bpy.context, st, d_)
            text = "NO ERROR"
        except Exception as ex:
            text = restore.plain_error(ex)
        finally:
            setattr(mod, fname, real)
        d = diff(before, fingerprint())
        bad += bool(d) or text != restore.GENERIC
        results.append(dict(scen=scen, stage=label, differences=d, report=text == restore.GENERIC))
        print("RESTORE", scen, "|", label, "| differences:", d, "| plain sentence:", text == restore.GENERIC)
        # and the same drop works afterwards
        rep = drop.build_from_state(bpy.context, make(S, key, "upper", "front", sockets)[0] | {"attach": None}, d_)
        print("RESTORE  after it, the same drop builds:", len(rep["bones"]), "bones")

# the artist's undo: their own step (a bone added in Armature Edit Mode), a failed drop, Ctrl+Z. Run once without the drop first
# (the control: what headless undo does). The step has to be an armature one, an Edit Mode undo step holds nothing else.
for with_drop in (False, True):
    fresh(SID)
    body = body_of(S)
    T = targets_of(S, coords(body))
    S["_T"] = T
    rig = add_armature()
    bpy.ops.ed.undo_push(message="armature added")
    n0 = len(bpy.context.edit_object.data.edit_bones)
    eb = bpy.context.edit_object.data.edit_bones.new("mine")
    eb.head, eb.tail = (0, 0, 3), (0, 0, 3.2)
    bpy.ops.ed.undo_push(message="artist added a bone")
    if with_drop:
        st, d_ = make(S, "arm.L", "upper", "front", [s for s in drop.find_sockets(bpy.context.scene, defn_of("arm")["plug"])])
        st["attach"] = None
        real = build.finalize_weights


        def failing(*a, **k):
            real(*a, **k)
            raise ValueError("boom")


        build.finalize_weights = failing
        try:
            drop.build_from_state(bpy.context, st, d_)
        except Exception:
            pass
        build.finalize_weights = real
    bpy.ops.ed.undo()
    o = bpy.context.edit_object
    o.update_from_editmode()
    ok = "mine" not in o.data.edit_bones and len(o.data.edit_bones) == n0 and len(body_of(S).vertex_groups) == 0
    bad += with_drop and not ok
    print("RESTORE undo, failed drop before it:", with_drop, "| the artist's own step is taken back:", ok, "| bones", len(o.data.edit_bones), "before", n0, counts())
json.dump(dict(id=SID, results=results, undo=ok), open(os.path.join(W, "results", "restore_%s.json" % SID), "w"), indent=1)
print("RESTORE failures", bad)
