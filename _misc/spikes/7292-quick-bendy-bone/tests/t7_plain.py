"""T7 part 2 (plain Blender, the add-on is NOT loaded): open the converted file, check the operator does not exist,
evaluate the stored bent pose and compare with the vertices saved by Bforartists."""
import os, sys, json
import numpy as np
import bpy
name = sys.argv[sys.argv.index("--") + 1]
W = "" + os.environ.get("RIG_WORK", ".") + "/wp_l_quickrig/7292_bendy"
print("app", bpy.app.version_string, "| addon operator present:", hasattr(bpy.types, "ARMATURE_OT_bfa_quick_bendy_bone"))
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
meshes = sorted([o for o in bpy.data.objects if o.type == 'MESH' and o.name not in ("BendyShape.Circle",)], key=lambda o: o.name)
V = []
for m in meshes:
    eo = m.evaluated_get(dg); me = eo.to_mesh()
    a = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', a); V.append(a.reshape(-1, 3)); eo.to_mesh_clear()
V = np.concatenate(V)
ref = np.load(W + "/results/t7_%s_bfa.npy" % name)
res = dict(name=name, binary=os.path.basename(os.path.dirname(bpy.app.binary_path)), branch=str(bpy.app.build_branch), addon_modules=[m for m in sys.modules if "bendy" in m], plain_blender=bpy.app.version_string, operator_present=hasattr(bpy.types, "ARMATURE_OT_bfa_quick_bendy_bone"),
           shape_loaded=bool(bpy.data.objects.get("BendyShape.Circle")), verts=len(V), max_abs_diff_m=float(np.abs(V - ref).max()), same_count=len(V) == len(ref))
print("T7", res)
with open(W + "/results/t7_plain_%s.json" % name, "w") as f:
    json.dump(res, f, indent=1)
