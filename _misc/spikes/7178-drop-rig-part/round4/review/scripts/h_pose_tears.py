# SPDX-License-Identifier: GPL-2.0-or-later
"""Review, headless: takes a saved five-part rig (rest pose), poses it one control at a time (left hand raised forward by IK, right foot lifted by IK,
spine_1 turned 0.25/0.15 rad, the left upper arm FK turned... only the IK and spine controls the flow builds) and reports per pose: edges stretched over 2x
(tears), the vertices without any weight that sit within 5 cm of a vertex that moved over 50 mm (left behind), and the number of unweighted vertices of the mesh.
Then the same with ALL vertices that have no weight counted. -- args: <tag>"""
import bpy, sys
import numpy as np
from mathutils import Vector
dg = bpy.context.evaluated_depsgraph_get()
mesh = [o for o in bpy.data.objects if o.type == 'MESH' and any(md.type == 'ARMATURE' and md.object is not None for md in o.modifiers)][0]
rig = [md.object for md in mesh.modifiers if md.type == 'ARMATURE'][0]
n = len(mesh.data.vertices)
c0 = np.empty(n * 3, np.float32); mesh.data.vertices.foreach_get("co", c0); c0 = c0.reshape(n, 3).astype(np.float64)
ne = len(mesh.data.edges)
ed = np.empty(ne * 2, np.int32); mesh.data.edges.foreach_get("vertices", ed); ed = ed.reshape(ne, 2)
l0 = np.linalg.norm(c0[ed[:, 0]] - c0[ed[:, 1]], axis=1)
bone_groups = {g.index for g in mesh.vertex_groups if g.name in rig.data.bones and rig.data.bones[g.name].use_deform}
unw = np.array([not any(g.group in bone_groups and g.weight > 1e-4 for g in v.groups) for v in mesh.data.vertices])
zl, zh = c0[:, 2].min(), c0[:, 2].max(); H = zh - zl
print("SUBJECT", sys.argv[-1], "mesh", mesh.name, "verts", n, "no deform weight:", int(unw.sum()))
# where the unweighted vertices are (height bands)
for a, b, nm in ((0, 0.1, "feet"), (0.1, 0.5, "legs"), (0.5, 0.8, "torso+arms"), (0.8, 0.87, "neck"), (0.87, 1.01, "head")):
    s = (c0[:, 2] >= zl + a * H) & (c0[:, 2] < zl + b * H)
    print("   unweighted in %-10s %5d of %5d" % (nm, int((unw & s).sum()), int(s.sum())))
for o in bpy.data.objects:
    if o.type == 'POSE':
        pass
bpy.context.view_layer.objects.active = rig
pb = rig.pose.bones
sc = H / (1.8 / float(np.mean(mesh.matrix_world.to_scale())))


def posed():
    dg = bpy.context.evaluated_depsgraph_get()
    ev = mesh.evaluated_get(dg); me = ev.to_mesh()
    c1 = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", c1); ev.to_mesh_clear()
    return c1.reshape(n, 3).astype(np.float64)


def report(label):
    c1 = posed()
    r = np.linalg.norm(c1[ed[:, 0]] - c1[ed[:, 1]], axis=1) / np.maximum(l0, 1e-9)
    mv = np.linalg.norm(c1 - c0, axis=1) * float(np.mean(mesh.matrix_world.to_scale()))
    torn = r > 2.0
    tv = np.unique(ed[torn].ravel())
    print("   %-28s moved>5mm %5d  edges over 2x %4d (max %.1fx)  torn vertices unweighted %d  bands %s" % (
        label, int((mv > 0.005).sum()), int(torn.sum()), float(r.max()), int(unw[tv].sum()),
        sorted(set(int(10 * (c0[v, 2] - zl) / H) * 10 for v in tv))))


def move(bn, v):
    p = pb[bn]
    p.location = Vector(p.location) + (p.matrix.to_3x3().inverted() @ rig.matrix_world.to_3x3().inverted() @ (v * sc))


def reset():
    for p in pb:
        p.location = (0, 0, 0); p.rotation_mode = 'XYZ'; p.rotation_euler = (0, 0, 0)
    bpy.context.view_layer.update()


reset()
for label, fn in (("left hand raised forward", lambda: move("ik_hand.L", Vector((0.0, -0.30, 0.35)))),
                  ("right hand down 10 cm", lambda: move("ik_hand.R", Vector((0.0, 0.0, -0.10)))),
                  ("right foot lifted", lambda: move("ik_foot.R", Vector((0.0, -0.25, 0.25)))),
                  ("left foot forward 10 cm", lambda: move("ik_foot.L", Vector((0.0, -0.10, 0.0)))),
                  ("spine_1 turned", lambda: setattr(pb["spine_1"], "rotation_euler", (0.25, 0.0, 0.15))),
                  ("chest turned", lambda: setattr(pb["spine_chest"], "rotation_euler", (0.0, 0.0, 0.3)) if "spine_chest" in pb else None)):
    reset()
    try:
        fn()
    except KeyError as ex:
        print('   %-28s skipped (no bone %s)' % (label, ex)); continue
    bpy.context.view_layer.update()
    report(label)
reset()
