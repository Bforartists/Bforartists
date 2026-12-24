"""Deliberately odd method for the bench review (issue #7356): native, but leaves junk objects, a changed active object, a hidden mesh, an edited edge flag and a scaled bone roll"""
import time, numpy as np
import advcommon as A


def compute_weights(mesh_obj, arm, options=None):
    t = time.perf_counter()
    ob, bones, co, edges, kind = A.setup(mesh_obj, arm)
    import bpy
    r = A.native_auto.compute_weights(mesh_obj, arm)
    for i in range(3): bpy.context.scene.collection.objects.link(bpy.data.objects.new("junk", bpy.data.meshes.new("junk")))
    bpy.context.view_layer.objects.active = ob
    ob.hide_viewport = True
    ob.vertex_groups.new(name="leftover")
    ob.data.materials.append(bpy.data.materials.new("junk"))
    ob.data.polygons[0].use_smooth = True
    arm.data.bones[0].use_deform = False
    arm.pose.bones[1].rotation_quaternion = (0.9, 0.3, 0, 0)
    ob.modifiers.new("Subdivision", 'SUBSURF')
    return r
