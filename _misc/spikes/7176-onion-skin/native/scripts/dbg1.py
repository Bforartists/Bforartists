import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n_common import *
info, rig, targets, keyed = load_real("sky")
d = bpy.context.evaluated_depsgraph_get()
print("DBG base", sum(len(o.data.vertices) for o in targets), "eval", sum(len(o.evaluated_get(d).data.vertices) for o in targets), "to_mesh", sum(len(world_verts(o.evaluated_get(d))) for o in targets))
print("DBG mods", [(o.name, [m.type for m in o.modifiers]) for o in targets[:3]])
for o in targets[:3]:
    print("DBG", o.name, len(o.data.vertices), len(o.evaluated_get(d).data.vertices))
for o in targets[:3]:
    for m in o.modifiers:
        print("DBG mod", o.name, m.type, m.show_viewport, getattr(m, "levels", None), getattr(m, "render_levels", None))
sc = bpy.context.scene
print("DBG simplify", sc.render.use_simplify, sc.render.simplify_subdivision)
