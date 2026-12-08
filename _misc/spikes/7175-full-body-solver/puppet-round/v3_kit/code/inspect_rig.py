"""Dump a rig's structure to a text file, for writing a rig map by hand.
bforartists -b --factory-startup <rig>.blend --python inspect_rig.py -- <out.txt> [armature object name]
Lists: bones (parent, deform flag, rotation mode, Local Location flag, head and tail), every constraint with its target, custom properties, drivers,
IK chains (owner, chain length, use_stretch, ik_stretch of each bone), controls with no parent or with a Child Of / Armature / Copy constraint,
and the meshes with their vertex groups and modifiers."""
import bpy, sys, os
A = sys.argv[sys.argv.index("--") + 1:]
out = A[0]
rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE']
rig = bpy.data.objects[A[1]] if len(A) > 1 else next((o for o in rigs if any(not b.use_deform for b in o.data.bones) and sum(b.use_deform for b in o.data.bones) > 5), rigs[0])
L = []
for ob in bpy.data.objects:
    L.append("OBJ %s type=%s parent=%s mods=%s" % (ob.name, ob.type, ob.parent.name if ob.parent else None, [m.type for m in ob.modifiers]))
L.append("RIG %s  (armatures in the file: %s)" % (rig.name, [o.name for o in rigs]))
L.append("scale %s loc %s rot %s" % (tuple(rig.scale), tuple(rig.location), tuple(rig.rotation_euler)))
L.append("fps %s frame %s-%s" % (bpy.context.scene.render.fps, bpy.context.scene.frame_start, bpy.context.scene.frame_end))
L.append("TEXTS %s" % [t.name for t in bpy.data.texts])
for b in rig.data.bones:
    pb = rig.pose.bones[b.name]
    L.append("BONE %s par=%s def=%s head=%s tail=%s inh_rot=%s conn=%s rotmode=%s local_loc=%s ik_stretch=%s" % (b.name, b.parent.name if b.parent else None, b.use_deform, tuple(round(x, 4) for x in b.head_local), tuple(round(x, 4) for x in b.tail_local), b.use_inherit_rotation, b.use_connect, pb.rotation_mode, b.use_local_location, round(pb.ik_stretch, 3)))
    for c in pb.constraints:
        extra = ""
        if c.type == 'IK': extra = " chain=%s stretch=%s pole=%s" % (c.chain_count, c.use_stretch, c.pole_target.name if c.pole_target else None)
        if c.type == 'ARMATURE': extra = " targets=%s" % [(t.target.name if t.target else None, t.subtarget, round(t.weight, 3)) for t in c.targets]
        tg = getattr(c, "target", None); st = getattr(c, "subtarget", "")
        L.append("    CON %s %s tgt=%s/%s infl=%.2f mute=%s%s" % (c.type, c.name, tg.name if tg else None, st, c.influence, c.mute, extra))
    ks = [k for k in pb.keys() if not k.startswith("_")]
    if ks: L.append("    PROPS %s" % {k: (pb[k] if isinstance(pb[k], (int, float, str)) else '?') for k in ks})
L.append("--- IK chains")
for p in rig.pose.bones:
    for c in p.constraints:
        if c.type == 'IK':
            b = p; chain = []
            for _ in range(c.chain_count or 1):
                if b is None: break
                chain.append((b.name, round(b.ik_stretch, 3))); b = b.parent
            L.append("IK owner=%s chain=%s use_stretch=%s mute=%s" % (p.name, chain, c.use_stretch, c.mute))
L.append("--- controls without a parent, or with a parent-like constraint (the writer takes their base frame from the evaluated matrix)")
for p in rig.pose.bones:
    kinds = [c.type for c in p.constraints if c.type in ("CHILD_OF", "ARMATURE", "COPY_TRANSFORMS", "COPY_LOCATION", "COPY_ROTATION") and not c.mute]
    if p.parent is None or kinds:
        if not p.bone.use_deform: L.append("CTRL %s parent=%s constraints=%s" % (p.name, p.parent.name if p.parent else None, kinds))
if rig.animation_data:
    for d in rig.animation_data.drivers:
        L.append("DRV %s [%s] %s vars=%s" % (d.data_path, d.array_index, d.driver.expression, [(v.name, [(t.id.name if t.id else None, t.data_path) for t in v.targets]) for v in d.driver.variables]))
L.append("RIG PROPS %s" % list(rig.keys()))
for ob in bpy.data.objects:
    if ob.type == 'MESH':
        L.append("MESH %s verts=%d vgroups=%d first=%s" % (ob.name, len(ob.data.vertices), len(ob.vertex_groups), [g.name for g in ob.vertex_groups][:50]))
        L.append("   mods %s parent=%s ptype=%s" % ([(m.type, getattr(m, 'object', None) and m.object.name, m.show_viewport) for m in ob.modifiers], ob.parent and ob.parent.name, ob.parent_type))
open(out, "w", encoding="utf8").write("\n".join(L))
