"""Review: is the slow first evaluation the Subdivision of the target (OpenSubdiv on an all-triangle cage)?
Run: bforartists.exe -b --factory-startup --python r_shrink2.py"""
import bpy, time, json, os, sys
pc = time.perf_counter
HERE = os.path.dirname(os.path.abspath(__file__))
out = {}
sc = bpy.context.scene
def clear():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
def t_update():
    a = pc(); bpy.context.view_layer.update(); return (pc() - a) * 1e3
def case(label, make, limit=True):
    clear(); make(); ob = bpy.context.active_object; bpy.context.view_layer.update()
    md = ob.modifiers.new("s", 'SUBSURF'); md.levels = 1; md.use_limit_surface = limit
    t = t_update()
    a = pc(); nv = len(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices); t_force = (pc() - a) * 1e3
    nf = len(ob.data.polygons); tri = sum(1 for p in ob.data.polygons if len(p.vertices) == 3)
    # second graph that only pulls the object in as a dependency? link it directly (fresh evaluated copy)
    s2 = bpy.data.scenes.new("h"); s2.collection.objects.link(ob)
    a = pc(); s2.frame_set(2); t2 = (pc() - a) * 1e3
    a = pc(); nv2 = len(ob.evaluated_get(s2.view_layers[0].depsgraph).data.vertices); t2_force = (pc() - a) * 1e3
    bpy.data.scenes.remove(s2)
    out[label] = dict(cage_faces=nf, triangles=tri, first_eval_main_graph_ms=t, first_eval_second_graph_ms=t2, limit_surface=limit, eval_verts=nv, force_cpu_subdiv_main_ms=t_force, force_cpu_subdiv_second_graph_ms=t2_force)
    print(label, out[label]); sys.stdout.flush()
case("ico6_tris_limit", lambda: bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=6, radius=4))
case("ico6_tris_nolimit", lambda: bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=6, radius=4), limit=False)
case("grid_quads_same_count", lambda: bpy.ops.mesh.primitive_grid_add(x_subdivisions=144, y_subdivisions=143, size=8))
case("ico6_tris_to_quads", lambda: (bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=6, radius=4), bpy.ops.object.mode_set(mode='EDIT'),
                                    bpy.ops.mesh.select_all(action='SELECT'), bpy.ops.mesh.tris_convert_to_quads(), bpy.ops.object.mode_set(mode='OBJECT')))
json.dump(out, open(os.path.join(HERE, "r_shrink2.json"), "w"), indent=1)
