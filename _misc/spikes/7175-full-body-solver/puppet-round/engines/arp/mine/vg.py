import bpy, sys
out = sys.argv[sys.argv.index('--')+1]
arm = bpy.data.objects['ARP RIG BIPED Light']; me = bpy.data.objects['ARP BIPED Light']
cnt = {}
for v in me.data.vertices:
    for g in v.groups:
        if g.weight > 0.0:
            cnt[g.group] = cnt.get(g.group, 0) + 1
lines = []
for vg in me.vertex_groups:
    b = arm.data.bones.get(vg.name)
    lines.append("%s n=%d deform=%s head=%s tail=%s par=%s" % (vg.name, cnt.get(vg.index,0), b.use_deform if b else None, tuple(round(x,3) for x in b.head_local) if b else None, tuple(round(x,3) for x in b.tail_local) if b else None, b.parent.name if b and b.parent else None))
open(out,'w').write("\n".join(lines))
