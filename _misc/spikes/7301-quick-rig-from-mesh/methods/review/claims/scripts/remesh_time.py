import bpy, time
bpy.ops.wm.open_mainfile(filepath='" + os.environ.get("RIG_WORK", ".") + "/wp_l_quickrig/meshes/out/tree_bare.blend')
ob = bpy.data.objects['tree_bare']
bpy.context.view_layer.objects.active = ob; ob.select_set(True)
ob.data.remesh_voxel_size = 0.0024
t = time.perf_counter(); bpy.ops.object.voxel_remesh(); t1 = time.perf_counter() - t
n = len(ob.data.polygons)
md = ob.modifiers.new('Dec', 'DECIMATE'); md.decimate_type = 'COLLAPSE'; md.ratio = 24000 / (2 * n); md.use_collapse_triangulate = True
t = time.perf_counter(); dg = bpy.context.evaluated_depsgraph_get(); eo = ob.evaluated_get(dg); m = eo.to_mesh(); t2 = time.perf_counter() - t
print('REMESH %.2fs quads %d  DECIMATE %.2fs -> %d polys' % (t1, n, t2, len(m.polygons)))
