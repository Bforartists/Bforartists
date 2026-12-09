"""Review probe: rig facts that bear on claims 1 and 2 (bendy bones, IK stretch, IK constraints). Background mode."""
import bpy, sys
out = sys.argv[sys.argv.index("--") + 1]
L = []
rig = bpy.data.objects[sys.argv[sys.argv.index("--") + 2]]
pb = rig.pose.bones
for b in rig.data.bones:
    p = pb[b.name]
    interesting = b.name.startswith(("DEF-", "MCH-thigh", "MCH-shin", "MCH-upper_arm", "MCH-forearm", "MCH-foot", "MCH-hand", "foot_ik", "hand_ik", "thigh_ik", "upper_arm_ik", "ORG-thigh", "ORG-shin", "ORG-spine", "spine_fk", "torso", "hips", "chest", "foot_heel", "foot_spin", "toe_ik", "thigh_parent", "upper_arm_parent", "tweak_spine"))
    if not interesting:
        continue
    L.append("BONE %s par=%s def=%s bbseg=%d inh_rot=%s inh_scale=%s loc_local=%s ik_stretch=%.3f lock_ik=%s rotmode=%s len=%.4f" % (
        b.name, b.parent.name if b.parent else None, b.use_deform, b.bbone_segments, b.use_inherit_rotation, b.inherit_scale,
        b.use_local_location, p.ik_stretch, (p.lock_ik_x, p.lock_ik_y, p.lock_ik_z), p.rotation_mode, b.length))
    if b.bbone_segments > 1:
        L.append("    BBONE handles=%s/%s %s/%s ease=%s/%s roll=%s/%s" % (b.bbone_handle_type_start, b.bbone_custom_handle_start.name if b.bbone_custom_handle_start else None,
                 b.bbone_handle_type_end, b.bbone_custom_handle_end.name if b.bbone_custom_handle_end else None, b.bbone_easein, b.bbone_easeout, b.bbone_roll1 if hasattr(b,'bbone_roll1') else '', b.bbone_roll2 if hasattr(b,'bbone_roll2') else ''))
    for c in p.constraints:
        tg = getattr(c, "target", None); st = getattr(c, "subtarget", "")
        extra = ""
        if c.type == 'IK':
            extra = "chain=%d stretch=%s pole=%s/%s pole_angle=%.3f iter=%d use_tail=%s" % (c.chain_count, c.use_stretch, c.pole_target.name if c.pole_target else None, c.pole_subtarget, c.pole_angle, c.iterations, c.use_tail)
        if c.type == 'STRETCH_TO':
            extra = "rest_len=%.4f volume=%s keep_axis=%s" % (c.rest_length, c.volume, c.keep_axis)
        if c.type == 'LIMIT_DISTANCE':
            extra = "dist=%.4f mode=%s" % (c.distance, c.limit_mode)
        L.append("    CON %s '%s' tgt=%s/%s infl=%.3f mute=%s %s" % (c.type, c.name, tg.name if tg else None, st, c.influence, c.mute, extra))
    ks = [k for k in p.keys() if not k.startswith("_")]
    if ks: L.append("    PROPS %s" % {k: (p[k] if isinstance(p[k], (int, float, str)) else '?') for k in ks})
if rig.animation_data:
    for d in rig.animation_data.drivers:
        if any(s in d.data_path for s in ("ik_stretch", "IK_Stretch", "thigh", "shin", "upper_arm", "forearm", "foot", "influence")):
            L.append("DRV %s [%d] expr=%s vars=%s" % (d.data_path, d.array_index, d.driver.expression, [(v.name, [(t.id.name if t.id else None, t.data_path) for t in v.targets]) for v in d.driver.variables]))
scn = bpy.context.scene
L.append("IK solver: %s" % rig.pose.ik_solver)
open(out, "w", encoding="utf8").write("\n".join(L))
