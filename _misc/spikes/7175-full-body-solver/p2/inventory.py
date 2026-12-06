"""Part 2 / a: inventory of a rig file. Read only.
Run: bforartists.exe -b --factory-startup --disable-autoexec <file.blend> --python inventory.py -- <key> <out.json>
For an FBX: no .blend argument, the FBX path is passed after the key (third argument).
Python auto execution stays off (--disable-autoexec); scripted drivers that need it are listed as failing.
"""
import bpy, sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rigio import open_rig, args

key, out = args()[0], args()[1]
src = args()[2] if len(args()) > 2 else None
info = open_rig(key, src)
rep = dict(key=key, running_blender=bpy.app.version_string, file_saved_with=list(bpy.data.version) if bpy.data.filepath else None,
           autoexec_pref=bpy.context.preferences.filepaths.use_scripts_auto_execute, autoexec_blocked_this_session=bool(bpy.app.autoexec_fail),
           autoexec_message=bpy.app.autoexec_fail_message)
rep["libraries"] = [dict(name=l.name, path=l.filepath, exists=os.path.exists(bpy.path.abspath(l.filepath))) for l in bpy.data.libraries]
rep["missing_images"] = sum(1 for i in bpy.data.images if i.source == 'FILE' and i.filepath and not os.path.exists(bpy.path.abspath(i.filepath)))
rep["images"] = len(bpy.data.images)
rep["texts"] = [dict(name=t.name, lines=len(t.lines), is_module=t.use_module, first=t.lines[0].body[:60] if len(t.lines) else "") for t in bpy.data.texts]
rep["actions"] = len(bpy.data.actions)

PRE = ("MCH", "ORG", "DEF", "VIS", "WGT", "TWK", "ROOT")
arms = []
dg = bpy.context.evaluated_depsgraph_get()
for ob in bpy.data.objects:
    if ob.type != 'ARMATURE': continue
    bones = ob.data.bones; pbs = ob.pose.bones
    drivers = []
    for owner in (ob, ob.data):
        ad = owner.animation_data
        if ad: drivers += list(ad.drivers)
    scripted_py = [d for d in drivers if d.driver.type == 'SCRIPTED' and not d.driver.is_simple_expression]
    invalid = [d for d in drivers if not d.driver.is_valid]
    # drivers that need scripts: python expressions (not simple) and drivers flagged invalid after the evaluation
    ncons = sum(len(p.constraints) for p in pbs)
    ctypes = {}
    for p in pbs:
        for c in p.constraints: ctypes[c.type] = ctypes.get(c.type, 0) + 1
    deform = [b for b in bones if b.use_deform]
    shaped = [p for p in pbs if p.custom_shape is not None]
    likely_ctrl = [p for p in shaped if not p.bone.use_deform]
    propkeys = {p.name: sorted(k for k in p.keys() if not k.startswith("_")) for p in pbs if len([k for k in p.keys() if not k.startswith("_")])}
    meshes = []
    for mo in bpy.data.objects:
        if mo.type != 'MESH': continue
        arm_mods = [m for m in mo.modifiers if m.type == 'ARMATURE' and m.object == ob]
        parent_arm = (mo.parent == ob and mo.parent_type in ('ARMATURE', 'BONE'))
        if not arm_mods and not parent_arm: continue
        ev = mo.evaluated_get(dg)
        me = ev.to_mesh()
        nv = len(me.vertices); ev.to_mesh_clear()
        subs = [dict(name=m.name, viewport=m.levels, render=m.render_levels, show_viewport=m.show_viewport) for m in mo.modifiers if m.type == 'SUBSURF']
        meshes.append(dict(name=mo.name, base_verts=len(mo.data.vertices), evaluated_verts=nv, modifiers=[m.type for m in mo.modifiers], subsurf=subs,
                           hide_viewport=mo.hide_viewport, hide_get=mo.hide_get(), parent=mo.parent.name if mo.parent else None,
                           armature_mod=bool(arm_mods), vgroups=len(mo.vertex_groups), shape_keys=len(mo.data.shape_keys.key_blocks) if mo.data.shape_keys else 0))
    arms.append(dict(name=ob.name, data=ob.data.name, bones=len(bones), deform=len(deform), non_deform=len(bones) - len(deform),
                     with_custom_shape=len(shaped), likely_controls=len(likely_ctrl), prefixed_helpers=sum(b.name.upper().startswith(PRE) for b in bones),
                     constraints=ncons, constraint_types=ctypes, drivers=len(drivers), drivers_python_expression=len(scripted_py),
                     drivers_invalid_without_scripts=len(invalid),
                     invalid_examples=[(d.data_path, d.driver.expression[:60]) for d in invalid[:6]],
                     python_examples=[(d.data_path, d.driver.expression[:60]) for d in scripted_py[:6]],
                     object_props=sorted(k for k in ob.keys() if not k.startswith("_")), bone_props=propkeys,
                     matrix_world_scale=[round(x, 4) for x in ob.matrix_world.to_scale()], matrix_world_translation=[round(x, 3) for x in ob.matrix_world.translation],
                     matrix_world_euler_deg=[round(__import__("math").degrees(x), 2) for x in ob.matrix_world.to_euler()],
                     parent=ob.parent.name if ob.parent else None, collections=len(ob.data.collections_all), meshes=meshes,
                     mesh_verts_evaluated_total=sum(m["evaluated_verts"] for m in meshes)))
rep["armatures"] = arms
rep["objects_total"] = len(bpy.data.objects); rep["mesh_objects"] = sum(o.type == 'MESH' for o in bpy.data.objects)
rep["import_info"] = info
json.dump(rep, open(out, "w"), indent=1, default=str)
print("inventory written", out, [(a["name"], a["bones"], a["deform"], a["constraints"], a["drivers"], a["mesh_verts_evaluated_total"]) for a in arms])
