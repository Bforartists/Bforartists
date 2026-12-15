# SPDX-License-Identifier: GPL-2.0-or-later
"""Review H9: a rig built from the reviewer's hind leg part (armature builder) on the dog subject mesh, saved, and posed in Bforartists and in plain Blender (headless, -Y).
  -- build              (Bforartists) build on the dog mesh with skin weights, save review/tmp/h9_dog_rig.blend
  -- pose <app label>   (either program) open nothing more (the file is given on the command line), apply five poses, write every bone's evaluated matrix and a sample of
                        the skinned mesh's vertices to results/h9_pose_<label>.json"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
import math
a = args()
OUT = os.path.join(R, "tmp", "h9_dog_rig.blend")

if a[0] == "build":
    from bfa_rigging import contract as C, refit
    bpy.ops.wm.open_mainfile(filepath="" + os.environ.get("RIG_TESTFILES", ".") + "/meshes/mesh__quad_dog.blend")
    mesh = bpy.data.objects["QUAD Dog"]
    with bpy.data.libraries.load(os.path.join(R, "blend", "rv_parts.blend"), link=False) as (s, d):
        d.objects = ["rv_hindleg"]
    src = d.objects[0]
    c = C.guess_from_armature(src, "Hind leg")
    v = c["variants"][0]
    v["joints"] = [dict(id=i, label=C.label_from_id(i), bone=b, end=e) for i, b, e in (("hip", "DEF-thigh.L", "head"), ("stifle", "DEF-thigh.L", "tail"), ("hock", "DEF-shin.L", "tail"),
                                                                                       ("fetlock", "DEF-meta.L", "tail"), ("toe_tip", "DEF-toe.L", "tail"))]
    c["builder"]["payload"] = dict(description=None)
    rj = refit.joint_rest_positions(src, v)
    off = Vector((10.92, 0.25, 0.0)) - Vector((0.15, 0.30, 0.0))      # the dog's left hind leg region (x 10.86..11.14, back half)
    lm = {k: p + off for k, p in rj.items()}
    rep = refit.build_armature_part(c, v["id"], src, lm, side="L", name="Dog rig", mesh=mesh)
    print("BUILT", rep["armature"], len(rep["bones"]), rep.get("bind"), rep["fits"])
    bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
    print("SAVED", OUT)
else:
    label = a[1]
    rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name.startswith("Dog rig"))
    mesh = bpy.data.objects["QUAD Dog"]
    pb = rig.pose.bones
    POSES = [("rest", {}), ("foot_up_forward", {"foot_ik.L": dict(loc=(0.0, 0.12, -0.15))}), ("foot_turned", {"foot_ik.L": dict(loc=(0.05, -0.05, -0.1), rot=(0.5, 0.0, 0.2))}),
             ("pole_moved", {"knee_pole.L": dict(loc=(0.08, 0.0, 0.1)), "foot_ik.L": dict(loc=(0.0, 0.05, -0.08))}), ("toe_bent", {"DEF-toe.L": dict(rot=(0.7, 0.0, 0.0)), "foot_ik.L": dict(loc=(0.0, 0.0, -0.05))})]
    out = {}
    idx = list(range(0, len(mesh.data.vertices), 7))
    for name, pose in POSES:
        for p in pb:
            p.location = (0, 0, 0); p.rotation_mode = 'XYZ'; p.rotation_euler = (0, 0, 0)
        for bn, d in pose.items():
            n2 = next(n for n in pb.keys() if n.startswith(bn))
            if "loc" in d:
                pb[n2].location = d["loc"]
            if "rot" in d:
                pb[n2].rotation_euler = d["rot"]
        rig.update_tag(); bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        me = mesh.evaluated_get(dg).to_mesh()
        verts = [list(mesh.matrix_world @ me.vertices[i].co) for i in idx]
        mesh.evaluated_get(dg).to_mesh_clear()
        out[name] = dict(bones={p.name: [list(r) for r in (rig.matrix_world @ p.matrix)] for p in pb}, verts=verts)
    out["program"] = bpy.app.version_string
    json.dump(out, open(os.path.join(R, "results", "h9_pose_%s.json" % label), "w"))
    print("POSED", label, bpy.app.version_string, len(pb), len(idx))
