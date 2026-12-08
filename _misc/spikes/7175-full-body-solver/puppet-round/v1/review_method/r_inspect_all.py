"""Review probe: full dump of every armature in the file (bones, deform flag, parents, constraints, props, drivers). Background mode.
args: <out txt>"""
import bpy, sys
out = sys.argv[sys.argv.index("--") + 1]
L = []
for ob in bpy.data.objects:
    L.append("OBJ %s type=%s parent=%s mods=%s" % (ob.name, ob.type, ob.parent.name if ob.parent else None, [(m.type, getattr(m, 'object', None) and m.object.name) for m in ob.modifiers]))
    if ob.type == 'MESH':
        L.append("   verts=%d vgroups=%s" % (len(ob.data.vertices), [g.name for g in ob.vertex_groups]))
for ob in [o for o in bpy.data.objects if o.type == 'ARMATURE']:
    L.append("ARMATURE %s bones=%d scale=%s" % (ob.name, len(ob.data.bones), tuple(ob.scale)))
    L.append("  collections %s" % [(c.name, c.is_visible) for c in ob.data.collections_all])
    for b in ob.data.bones:
        p = ob.pose.bones[b.name]
        L.append("BONE %s par=%s def=%s head=%s tail=%s conn=%s loc_local=%s inh_rot=%s rot=%s locks=%s/%s ik_stretch=%.2f bbseg=%d coll=%s" % (
            b.name, b.parent.name if b.parent else None, b.use_deform, tuple(round(x, 3) for x in b.head_local), tuple(round(x, 3) for x in b.tail_local),
            b.use_connect, b.use_local_location, b.use_inherit_rotation, p.rotation_mode, tuple(p.lock_location), tuple(p.lock_rotation), p.ik_stretch, b.bbone_segments, [c.name for c in b.collections]))
        for c in p.constraints:
            tg = getattr(c, "target", None); st = getattr(c, "subtarget", "")
            ex = ""
            if c.type == 'IK': ex = "chain=%d stretch=%s pole=%s/%s pole_angle=%.3f" % (c.chain_count, c.use_stretch, c.pole_target.name if c.pole_target else None, c.pole_subtarget, c.pole_angle)
            L.append("    CON %s '%s' tgt=%s/%s infl=%.2f mute=%s %s" % (c.type, c.name, tg.name if tg else None, st, c.influence, c.mute, ex))
        ks = [k for k in p.keys() if not k.startswith("_")]
        if ks: L.append("    PROPS %s" % {k: (p[k] if isinstance(p[k], (int, float, str)) else '?') for k in ks})
    if ob.animation_data:
        for d in ob.animation_data.drivers:
            L.append("DRV %s [%d] type=%s expr=%s vars=%s" % (d.data_path, d.array_index, d.driver.type, d.driver.expression, [(v.name, [(t.id.name if t.id else None, t.data_path, t.bone_target) for t in v.targets]) for v in d.driver.variables]))
    L.append("OBJPROPS %s" % {k: str(ob[k])[:60] for k in ob.keys()})
open(out, "w", encoding="utf8").write("\n".join(L))
