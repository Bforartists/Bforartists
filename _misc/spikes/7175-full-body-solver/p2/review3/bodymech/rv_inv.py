"""Review 3 (bodymech): independent inventory + trunk structure probe. Read only, nothing saved.
Run: bforartists.exe -b --factory-startup --disable-autoexec --python rv_inv.py -- <out.json>"""
import bpy, sys, os, json
import numpy as np
out = sys.argv[sys.argv.index("--") + 1:][0]
F = r"C:\3D_Stuff\bfa_spikes\7175-full-body-solver\p2\work\bodymech.blend"
R = {}
try:
    bpy.ops.wm.open_mainfile(filepath=F, load_ui=False, use_scripts=False); R["open"] = "ok"
except Exception as e:
    R["open"] = "ERROR " + str(e)[:300]
R["saved_with"] = list(bpy.data.version)
dg = bpy.context.evaluated_depsgraph_get()
R["armatures"] = {}
for ob in bpy.data.objects:
    if ob.type != 'ARMATURE': continue
    drv = []
    for owner in (ob, ob.data):
        if owner.animation_data: drv += list(owner.animation_data.drivers)
    scripted = [d for d in drv if d.driver.type == 'SCRIPTED']
    a = dict(bones=len(ob.data.bones), deform=sum(b.use_deform for b in ob.data.bones), constraints=sum(len(p.constraints) for p in ob.pose.bones),
             drivers=len(drv), scripted=len(scripted), scripted_simple=sum(d.driver.is_simple_expression for d in scripted),
             invalid=[(d.data_path, d.driver.expression) for d in drv if not d.driver.is_valid],
             expressions=sorted(set(d.driver.expression for d in scripted)),
             zrange=[min(min(b.head_local.z, b.tail_local.z) for b in ob.data.bones), max(max(b.head_local.z, b.tail_local.z) for b in ob.data.bones)],
             matrix_world_scale=list(ob.matrix_world.to_scale()))
    names = [b.name for b in ob.data.bones]
    a["fk_like_trunk"] = [n for n in names if "fk" in n.lower() and not n.endswith((".L", ".R")) and ".L." not in n and ".R." not in n]
    a["trunk_bones"] = []
    for b in ob.data.bones:
        if b.name.endswith((".L", ".R")) or ".L." in b.name or ".R." in b.name: continue
        p = ob.pose.bones[b.name]
        cons = []
        for c in p.constraints:
            cons.append((c.type, getattr(c, "subtarget", ""), round(c.influence, 3), getattr(c, "head_tail", None)))
        a["trunk_bones"].append(dict(name=b.name, parent=b.parent.name if b.parent else None, head=[round(x, 3) for x in b.head_local], tail=[round(x, 3) for x in b.tail_local],
                                     deform=b.use_deform, shape=p.custom_shape is not None, lockrot="".join("x" if v else "." for v in p.lock_rotation),
                                     lockloc="".join("x" if v else "." for v in p.lock_location), mode=p.rotation_mode, cons=cons, inherit_rot=b.use_inherit_rotation,
                                     connect=b.use_connect, bbone=b.bbone_segments, props={k: p[k] for k in p.keys() if isinstance(p[k], (int, float))}))
    a["tweak_locks"] = {p.name: dict(rot="".join("x" if v else "." for v in p.lock_rotation), loc="".join("x" if v else "." for v in p.lock_location), mode=p.rotation_mode)
                        for p in ob.pose.bones if "tweak" in p.name and "MCH" not in p.name}
    R["armatures"][ob.name] = a
R["meshes"] = {}
for mo in bpy.data.objects:
    if mo.type != 'MESH': continue
    mods = [(m.type, m.object.name if getattr(m, "object", None) else None, m.show_viewport) for m in mo.modifiers]
    if not any(t == 'ARMATURE' for t, _, _ in mods): continue
    ev = mo.evaluated_get(dg); me = ev.to_mesh()
    co = np.array([mo.matrix_world @ v.co for v in me.vertices]); n = len(me.vertices); ev.to_mesh_clear()
    R["meshes"][mo.name] = dict(base=len(mo.data.vertices), evaluated=n, mods=mods, zmin=float(co[:, 2].min()), zmax=float(co[:, 2].max()), visible=mo.visible_get(),
                                colls=[c.name for c in mo.users_collection])
json.dump(R, open(out, "w"), indent=1, default=str)
for k, a in R["armatures"].items():
    print("ARM", k, {x: a[x] for x in ("bones", "deform", "constraints", "drivers", "scripted", "scripted_simple", "zrange", "fk_like_trunk")}, "invalid", a["invalid"])
for k, m in R["meshes"].items(): print("MESH", k, m)
print("OPEN", R["open"], R["saved_with"])
