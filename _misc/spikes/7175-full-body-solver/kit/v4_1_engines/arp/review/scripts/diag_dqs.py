"""diagnosis: where the 77 mm at frame 31 sits (vertex groups of the worst vertex) after a 0.1 mm keyed hand drag at 16; and hand edits of the head twist both ways"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rvlib import *
from t_keyed_build import *
case = ARGS[0] if ARGS else "euler_fk"
build(case)
for f in FR: sc.frame_set(f); upd()
sc.frame_set(31); upd(); m0 = mesh()
for s in (+0.01, -0.01, -0.1):
    build(case); sc.frame_set(31); upd()
    e = list(PB["c_head.x"].rotation_euler); e[1] += math.radians(s); PB["c_head.x"].rotation_euler = e; upd()
    log("hand edit %+.2f deg on c_head.x Y at frame 31: mesh %.3f mm" % (s, mm(m0, mesh())))
build(case); sc.frame_set(16); upd(); drag_measure("hand", size_m=0.0001, key=True)
for f in FR: sc.frame_set(f); upd()
sc.frame_set(31); upd(); m1 = mesh()
d = np.linalg.norm(m1 - m0, axis=1) * 1e3; i = int(d.argmax()); log("worst vertex", i, "%.3f mm" % d[i], "n over 1 mm:", int((d > 1).sum()))
o = MESH[0]; me = o.data
if i < len(me.vertices):
    v = me.vertices[i]; log("groups", sorted([(o.vertex_groups[g.group].name, round(g.weight, 3)) for g in v.groups], key=lambda x: -x[1])[:5])
else: log("worst vertex is a subdivision vertex; base mesh has", len(me.vertices))
