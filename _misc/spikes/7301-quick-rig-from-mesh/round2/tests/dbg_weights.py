import sys, os, json
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K
import bpy, numpy as np
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
me = [o for o in bpy.data.objects if o.type == 'MESH'][0]
cnt = {}
for v in me.data.vertices:
    if v.groups:
        g = max(v.groups, key=lambda g: g.weight)
        cnt[me.vertex_groups[g.group].name] = cnt.get(me.vertex_groups[g.group].name, 0) + 1
for b in arm.data.bones:
    print(b.name, 'len %.3f' % b.length, 'rh %.3f rt %.3f' % (b.head_radius, b.tail_radius), 'verts', cnt.get(b.name, 0), 'head', [round(x, 2) for x in b.head_local], 'tail', [round(x, 2) for x in b.tail_local])
