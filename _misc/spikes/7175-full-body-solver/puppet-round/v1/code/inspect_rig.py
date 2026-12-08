"""Dump rig structure to a text file (exploration for hand-writing the rig map). Run in background mode."""
import bpy, sys, os
out = sys.argv[sys.argv.index("--") + 1]
L = []
for ob in bpy.data.objects:
    L.append("OBJ %s type=%s parent=%s mods=%s hide=%s/%s" % (ob.name, ob.type, ob.parent.name if ob.parent else None, [m.type for m in ob.modifiers], ob.hide_viewport, ob.hide_get() if ob.name in bpy.context.view_layer.objects else 'n/a'))
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name.startswith("RIG")][0]
L.append("RIG %s" % rig.name)
L.append("scale %s loc %s" % (tuple(rig.scale), tuple(rig.location)))
L.append("fps %s frame %s-%s" % (bpy.context.scene.render.fps, bpy.context.scene.frame_start, bpy.context.scene.frame_end))
L.append("TEXTS %s" % [t.name for t in bpy.data.texts])
for b in rig.data.bones:
    pb = rig.pose.bones[b.name]
    L.append("BONE %s par=%s def=%s head=%s tail=%s roll-mode=%s inh_rot=%s conn=%s rotmode=%s" % (b.name, b.parent.name if b.parent else None, b.use_deform, tuple(round(x,4) for x in b.head_local), tuple(round(x,4) for x in b.tail_local), "", b.use_inherit_rotation, b.use_connect, pb.rotation_mode))
    if not b.name.startswith(("DEF-",)):
        for c in pb.constraints:
            tg = getattr(c, "target", None); st = getattr(c, "subtarget", "")
            L.append("    CON %s %s tgt=%s/%s infl=%s %s" % (c.type, c.name, tg.name if tg else None, st, c.influence, ""))
    else:
        for c in pb.constraints:
            tg = getattr(c, "target", None); st = getattr(c, "subtarget", "")
            L.append("    CON %s %s tgt=%s/%s infl=%s" % (c.type, c.name, tg.name if tg else None, st, c.influence))
    ks = [k for k in pb.keys() if not k.startswith("_")]
    if ks: L.append("    PROPS %s" % {k: (pb[k] if isinstance(pb[k], (int, float, str)) else '?') for k in ks})
    if rig.animation_data:
        pass
if rig.animation_data:
    for d in rig.animation_data.drivers:
        L.append("DRV %s [%s] %s vars=%s" % (d.data_path, d.array_index, d.driver.expression, [(v.name, [(t.id.name if t.id else None, t.data_path) for t in v.targets]) for v in d.driver.variables]))
L.append("RIG PROPS %s" % list(rig.keys()))
for ob in bpy.data.objects:
    if ob.type == 'MESH':
        L.append("MESH %s verts=%d vgroups=%d first=%s" % (ob.name, len(ob.data.vertices), len(ob.vertex_groups), [g.name for g in ob.vertex_groups][:50]))
        L.append("   mods %s parent=%s ptype=%s" % ([(m.type, getattr(m,'object',None) and m.object.name) for m in ob.modifiers], ob.parent and ob.parent.name, ob.parent_type))
for t in bpy.data.texts:
    L.append("TEXT %s lines=%d" % (t.name, len(t.lines)))
open(out, "w", encoding="utf8").write("\n".join(L))
