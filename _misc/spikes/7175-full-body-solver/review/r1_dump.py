"""Review: dump trunk bone constraints, rotation modes, driver validity. Read-only on the rig."""
import bpy, sys
rig = bpy.data.objects[sys.argv[sys.argv.index("--") + 1]] if "--" in sys.argv else bpy.data.objects["rig"]
pb = rig.pose.bones
print("autoexec:", bpy.app.autoexec_fail, bpy.app.autoexec_fail_message, "use_scripts_auto_execute", bpy.context.preferences.filepaths.use_scripts_auto_execute)
names = ["MCH-torso.parent", "torso", "hips", "chest", "MCH-spine.001", "spine_fk.001", "MCH-spine", "spine_fk", "tweak_spine", "tweak_spine.001",
         "MCH-spine.002", "spine_fk.002", "MCH-pivot", "tweak_spine.002", "MCH-spine.003", "spine_fk.003", "tweak_spine.003",
         "ORG-spine", "ORG-spine.001", "ORG-spine.002", "ORG-spine.003", "ORG-spine.004", "MCH-ROT-neck", "neck", "MCH-ROT-head", "head",
         "MCH-thigh_parent.L", "MCH-upper_arm_parent.L", "ORG-shoulder.L", "shoulder.L", "DEF-spine", "DEF-spine.001", "DEF-spine.002", "DEF-spine.003"]
for n in names:
    p = pb[n]; b = p.bone
    print("%-22s parent=%-18s rot=%-10s head=%s tail=%s lockloc=%s inherit_rot=%s inherit_scale=%s" % (
        n, b.parent.name if b.parent else None, p.rotation_mode, tuple(round(x, 4) for x in b.head_local), tuple(round(x, 4) for x in b.tail_local),
        tuple(p.lock_location), b.use_inherit_rotation, b.inherit_scale))
    for c in p.constraints:
        extra = ""
        for a in ("subtarget", "mix_mode", "owner_space", "target_space", "head_tail", "use_offset", "use_x", "use_y", "use_z", "mix_mode_rot"):
            if hasattr(c, a): extra += " %s=%s" % (a, getattr(c, a))
        print("     cons %-20s %-16s infl=%.3f%s" % (c.type, c.name, c.influence, extra))
# drivers
ad = rig.animation_data
bad = []; types = {}
for d in list(ad.drivers if ad else []) + list(rig.data.animation_data.drivers if rig.data.animation_data else []):
    dr = d.driver
    k = dr.type + ("/simple" if dr.type == "SCRIPTED" and dr.is_simple_expression else ("/PY" if dr.type == "SCRIPTED" else ""))
    types[k] = types.get(k, 0) + 1
    if not dr.is_valid or (dr.type == "SCRIPTED" and not dr.is_simple_expression): bad.append((d.data_path, dr.expression, dr.is_valid))
print("driver types:", types)
print("invalid or python drivers:", len(bad), bad[:20])
# drivers on trunk MCH
for d in (ad.drivers if ad else []):
    if any(("\"%s\"" % n) in d.data_path for n in ("MCH-spine.001", "MCH-spine.002", "MCH-spine.003", "MCH-spine", "MCH-pivot", "MCH-ROT-neck", "MCH-ROT-head")):
        print("drv", d.data_path, d.driver.type, d.driver.expression, [(v.name, v.targets[0].data_path) for v in d.driver.variables])
