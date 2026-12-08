# Can the Ik generator build the leg without IK stretch / without a pole? (scene options of the add-on)
import bpy, sys, json
out_path = sys.argv[sys.argv.index("--") + 1:][0]
ns = {}
exec(compile(open("<setup notes>/rc_setup.py").read(), "rc_setup", "exec"), ns)
rig = bpy.data.objects["RC RIG LEG Single"]; vl = bpy.context.view_layer; P = bpy.context.scene.RGC_GrupsProps
res = {"defaults": {"use_stretch_to_ik": P.use_stretch_to_ik, "use_pole_target": P.use_pole_target}}
for o in vl.objects: o.select_set(False)
rig.select_set(True); vl.objects.active = rig
def clean():
    for pb in rig.pose.bones:
        for c in list(pb.constraints): pb.constraints.remove(c)
    bpy.ops.object.mode_set(mode='EDIT'); eb = rig.data.edit_bones
    for b in [b for b in eb if not b.use_deform]: eb.remove(b)
    bpy.ops.object.mode_set(mode='OBJECT')
for stretch, pole in ((True, True), (False, True), (False, False)):
    clean(); P.use_stretch_to_ik = stretch; P.use_pole_target = pole
    ns["_gen"](rig, ["thigh.L", "shin.L", "foot.L"], "Ik"); ns["_gen"](rig, ["toe.L"], "Fk")
    ik = [(p.name, c.use_stretch, c.pole_subtarget or None) for p in rig.pose.bones for c in p.constraints if c.type == 'IK']
    res["stretch=%s pole=%s" % (stretch, pole)] = {"bones": len(rig.data.bones), "constraints": sum(len(p.constraints) for p in rig.pose.bones), "ik": ik}
json.dump(res, open(out_path, "w"), indent=1); print("RES", res)
