"""Reference method: today's "With Automatic Weights" (bone heat), wrapped in the bench contract (issue #7356).

Must not leave the mesh parented or change the selection.
"""
import time
import bpy

PARENT_TYPE = 'ARMATURE_AUTO'
NAME = "With Automatic Weights"


def _parent(meshes, arm_obj, parent_type):
    view = bpy.context.view_layer
    was_selected = [o for o in view.objects if o.select_get()]
    was_active = view.objects.active
    kept = [(o, o.matrix_world.copy()) for o in meshes]
    for o in view.objects:
        o.select_set(False)
    for o in meshes + [arm_obj]:
        o.select_set(True)
    view.objects.active = arm_obj
    try:
        bpy.ops.object.parent_set(type=parent_type)
    finally:
        for o, matrix in kept:
            o.parent = None
            o.matrix_world = matrix
            for m in o.modifiers:
                if m.type == 'ARMATURE':
                    m.use_vertex_groups, m.use_bone_envelopes = True, False
        for o in view.objects:
            o.select_set(o in was_selected)
        view.objects.active = was_active


def run(mesh_obj, arm_obj, parent_type, name):
    meshes = list(mesh_obj) if isinstance(mesh_obj, (list, tuple)) else [mesh_obj]
    start = time.perf_counter()
    _parent(meshes, arm_obj, parent_type)
    seconds = time.perf_counter() - start
    deform = {b.name for b in arm_obj.data.bones if b.use_deform}
    total = empty = 0
    for o in meshes:
        # "With Envelope Weights" makes no group for a bone that reaches nothing; the contract wants all.
        for bone in deform:
            if bone not in o.vertex_groups:
                o.vertex_groups.new(name=bone)
        ids = {g.index for g in o.vertex_groups if g.name in deform}
        total += len(o.data.vertices)
        empty += sum(1 for v in o.data.vertices if not any(g.group in ids and g.weight > 0 for g in v.groups))
    message = "%s: %d of %d points got no weight" % (name, empty, total)
    return {"ok": empty == 0, "seconds": seconds, "message": message, "points_without_weight": empty}


def compute_weights(mesh_obj, arm_obj, options=None):
    return run(mesh_obj, arm_obj, PARENT_TYPE, NAME)
