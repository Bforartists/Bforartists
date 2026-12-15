"""Rigs for the maintainer's test meshes (read from ../meshes/out, never written): the ground-truth chain of each mesh becomes a plain bone chain,
the mesh is bound by automatic weights. Saves blend/tentacle.blend, tail.blend, snake.blend. Run: run_bfa.sh - tests/make_mesh_fixtures.py"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
MESHES = "" + os.environ.get("RIG_WORK", ".") + "/wp_l_quickrig/meshes/out"
for key, fname, mname in (("tentacle", "tentacle", "tentacle"), ("tail", "tail_fluffy", "tail_fluffy"), ("snake", "snake_coiled", "snake_coiled")):
    clear_scene()
    with bpy.data.libraries.load(os.path.join(MESHES, fname + ".blend")) as (src, dst):
        dst.objects = [n for n in src.objects]
    for o in dst.objects:
        if o is not None:
            bpy.context.scene.collection.objects.link(o)
    mesh = [o for o in bpy.data.objects if o.type == 'MESH'][0]
    d = json.load(open(os.path.join(MESHES, fname + ".skel.json")))
    ch = d["chains"][0]
    pts = [Vector(d["nodes"][i][:3]) for i in ch["nodes"]]
    names = ["%s.%03d" % (key.capitalize(), i + 1) for i in range(len(pts) - 1)]
    arm = make_armature("Rig", [(names, pts)])
    mesh.name = "Mesh"
    try:
        bind_auto(arm, [mesh])
        ok = "auto weights"
    except Exception as e:
        ok = "FAILED " + repr(e)
    n = len(mesh.vertex_groups)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(BLEND, key + ".blend"), compress=True)
    print(key, "bones", len(names), "verts", len(mesh.data.vertices), ok, "groups", n, "length %.2f" % sum((a - b).length for a, b in zip(pts[:-1], pts[1:])))
