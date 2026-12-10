import sys, os, json, time
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/rv"))
import numpy as np, bpy
import r5
from mathutils.bvhtree import BVHTree
A = sys.argv[sys.argv.index("--") + 1:]
CODE, KIND, OUT = A[0], A[1], A[2]
G = r5.init(CODE, KIND, OUT, register=False); C, R, S = G["C"], G["R"], G["S"]
ob = bpy.data.objects[R.map["meshes"][0]]
dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg); me = ev.data
print("orig", len(ob.data.vertices), "eval", len(me.vertices), len(me.polygons), "ev groups", [g.name for g in ev.vertex_groups][:3])
v = me.vertices[100]; print("ev vertex groups sample", [(g.group, round(g.weight,3)) for g in v.groups])
t0 = time.perf_counter(); bvh = BVHTree.FromObject(ob, dg); print("bvh ms", (time.perf_counter()-t0)*1e3)
Mi = ob.matrix_world.inverted()
from mathutils import Vector
o = Vector((0, -3, 1.2)); d = Vector((0, 1, 0))
o = Mi @ o; d = (Mi.to_3x3() @ d).normalized()
t0 = time.perf_counter(); r = bvh.ray_cast(o, d); print("ray ms", (time.perf_counter()-t0)*1e3, r)
if r[0] is not None:
    p = me.polygons[r[2]]; print("poly", r[2], list(p.vertices), [tuple(round(x,3) for x in me.vertices[i].co) for i in p.vertices], tuple(round(x,3) for x in r[0]))
print(hasattr(me, "loop_triangle_polygons"), len(me.loop_triangles), hasattr(me, "vertex_normals"))
