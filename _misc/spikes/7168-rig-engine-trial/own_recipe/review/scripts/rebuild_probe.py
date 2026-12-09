"""Rebuild test for the own recipe.

phase 'key'   (run on own2__leg_single__drv.blend): key a pose at frames 1, 10, 20 the way a user does
               (keyframe_insert), key the IK/FK slider on one copy and only set it on the other, save both,
               record deform matrices.
phase 'swap'  (run on the animated file): append the freshly rebuilt rig (built by build_rig.py from an edited
               landmark) and rebuild IN PLACE: give the old object the new armature data, replace its pose
               constraints / pose settings with the new ones (retargeted), keep its action, drivers, custom
               properties and the mesh. Optionally rebind the mesh with automatic weights. Report what is kept.

  bforartists -b --factory-startup <file> --python rebuild_probe.py -- key <out_dir>
  bforartists -b --factory-startup <animated.blend> --python rebuild_probe.py -- swap <rebuilt.blend> <out.json> <rebind 0|1> <before.json>
"""
import bpy, sys, os, json, math
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index("--") + 1:]
PH = argv[0]
FR = (1, 10, 20)


def rig_obj():
    return [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]


def deform_state(rig):
    out = {}
    sc = bpy.context.scene
    for f in FR:
        sc.frame_set(f)
        out[f] = {b.name: [list(rig.pose.bones[b.name].head), list(rig.pose.bones[b.name].tail)]
                  for b in rig.data.bones if b.use_deform}
        out[f]["_ik_foot"] = list(rig.pose.bones["ik_foot"].head)
        out[f]["_ik"] = rig.pose.bones["ik_foot"]["ik"]
    return out


if PH == "key":
    outdir = argv[1]
    rig = rig_obj()
    pb = rig.pose.bones
    sc = bpy.context.scene
    for keyed in (argv[2] == "1",):
        poses = {1: ((0, 0, 0.0), (0, 0, 0), 0, 1.0), 10: ((0, -0.1, 0.12), (0.3, 0, 0), 25, 1.0), 20: ((0.05, 0.08, 0.05), (-0.2, 0, 0.3), -20, 0.0)}
        for f, (loc, rot, roll, ik) in poses.items():
            sc.frame_set(f)
            pb["ik_foot"].location = loc
            pb["ik_foot"].rotation_euler = rot
            pb["foot_roll"].rotation_euler = (math.radians(roll), 0, 0)
            pb["ik_leg_pole"].location = (0.02 * f / 20, 0, 0)
            pb["fk_shin"].rotation_euler = (math.radians(2 * f), 0, 0)
            for n in ("ik_foot", "foot_roll", "ik_leg_pole", "fk_shin"):
                pb[n].keyframe_insert("location")
                pb[n].keyframe_insert("rotation_euler")
            if keyed:
                pb["ik_foot"]["ik"] = ik
                pb["ik_foot"].keyframe_insert('["ik"]')
        if not keyed:
            pb["ik_foot"]["ik"] = 0.0     # set by hand, not keyed
        st = deform_state(rig)
        name = "rebuild_animated_%s" % ("keyed" if keyed else "setonly")
        json.dump(st, open(os.path.join(outdir, name + ".before.json"), "w"))
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(outdir, name + ".blend"), copy=True)
        print("KEYED", name, "action", rig.animation_data.action.name, "fcurves", len(rig.animation_data.action.fcurves) if hasattr(rig.animation_data.action, "fcurves") else "layered")

elif PH == "swap":
    newfile, OUT, rebind, beforef = argv[1], argv[2], argv[3] == "1", argv[4]
    before = json.load(open(beforef))
    old = rig_obj()
    res = {"rebind_weights": rebind}
    act = old.animation_data.action if old.animation_data else None
    res["before"] = {"action": act.name if act else None, "drivers": len(old.animation_data.drivers),
                     "ik_value_now": old.pose.bones["ik_foot"]["ik"]}
    with bpy.data.libraries.load(newfile, link=False) as (src, dst):
        dst.objects = [n for n in src.objects if n.endswith("leg")]
    new = dst.objects[0]
    bpy.context.scene.collection.objects.link(new)
    bpy.context.view_layer.update()
    mesh = [o for o in bpy.data.objects if o.type == 'MESH' and o.parent == old][0]
    # 1. armature data swap (bone rest positions)
    olddata = old.data
    old.data = new.data
    # 2. pose constraints and pose settings from the rebuilt rig, retargeted to the old object
    copied = 0
    for p in old.pose.bones:
        for c in list(p.constraints):
            p.constraints.remove(c)
        if p.name not in new.pose.bones:
            continue
        q = new.pose.bones[p.name]
        for c in q.constraints:
            nc = p.constraints.copy(c)
            for attr in ("target", "pole_target"):
                if getattr(nc, attr, None) == new:
                    setattr(nc, attr, old)
            if nc.type == 'ARMATURE':
                for t in nc.targets:
                    if t.target == new:
                        t.target = old
            copied += 1
        for k in ("lock_ik_x", "lock_ik_y", "lock_ik_z", "use_ik_limit_x", "ik_min_x", "ik_max_x", "ik_stretch", "rotation_mode"):
            setattr(p, k, getattr(q, k))
        for k in q.keys():          # new custom properties only; existing values (switch settings) are kept
            if k not in p.keys():
                p[k] = q[k]
    res["constraints_copied"] = copied
    res["drivers_left_after_constraint_replace"] = len(old.animation_data.drivers) if old.animation_data else 0
    if len(argv) > 5 and argv[5] == "copy_drivers":
        nd = 0
        for fc in new.animation_data.drivers:
            try:
                f2 = old.driver_add(fc.data_path, fc.array_index)
            except TypeError:
                f2 = old.driver_add(fc.data_path)
            d2, d1 = f2.driver, fc.driver
            d2.type = d1.type
            d2.expression = d1.expression
            for v in list(d2.variables):
                d2.variables.remove(v)
            for v in d1.variables:
                v2 = d2.variables.new()
                v2.name, v2.type = v.name, v.type
                for t1, t2 in zip(v.targets, v2.targets):
                    t2.id = old if t1.id == new else t1.id
                    t2.data_path = t1.data_path
                    t2.bone_target = t1.bone_target
                    t2.transform_type = t1.transform_type
                    t2.transform_space = t1.transform_space
            for m in list(f2.modifiers):
                f2.modifiers.remove(m)
            nd += 1
        res["drivers_recreated"] = nd
    bpy.data.objects.remove(new, do_unlink=True)
    bpy.context.view_layer.update()
    # 3. mesh
    if rebind:
        for g in list(mesh.vertex_groups):
            mesh.vertex_groups.remove(g)
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        mesh.select_set(True); old.select_set(True)
        bpy.context.view_layer.objects.active = old
        with bpy.context.temp_override(active_object=old, object=old, selected_objects=[mesh, old], selected_editable_objects=[mesh, old]):
            bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    act2 = old.animation_data.action if old.animation_data else None
    res["after"] = {"same_object": True, "action": act2.name if act2 else None, "drivers": len(old.animation_data.drivers),
                    "ik_value_now": old.pose.bones["ik_foot"]["ik"]}
    # fcurves that still resolve
    bad = 0; tot = 0
    try:
        fcs = list(act2.fcurves)
    except Exception:
        fcs = [fc for l in act2.layers for s in l.strips for cb in s.channelbags for fc in cb.fcurves]
    for fc in fcs:
        tot += 1
        try:
            old.path_resolve(fc.data_path)
        except Exception:
            bad += 1
    res["after"]["fcurves"] = tot
    res["after"]["fcurves_unresolved"] = bad
    after = deform_state(old)
    cmp = {}
    for f in FR:
        fs = str(f)
        d = {n: (Vector(after[f][n][0]) - Vector(before[fs][n][0])).length * 1000 for n in after[f] if not n.startswith("_")}
        cmp[f] = {"ik_slider_before_after": [before[fs]["_ik"], after[f]["_ik"]],
                  "ik_foot_control_moved_mm": round((Vector(after[f]["_ik_foot"]) - Vector(before[fs]["_ik_foot"])).length * 1000, 3),
                  "deform_head_moved_mm": {k: round(v, 2) for k, v in d.items()}}
    res["frames"] = cmp
    res["vertex_groups"] = len(mesh.vertex_groups)
    json.dump(res, open(OUT, "w"), indent=1)
    print("SWAP", json.dumps(res))
