# What it is: posed-shape measurements shared by the shape and character tests (issue #7356).
# Must never: save .blend files.
import bpy
import numpy as np


def evaluated(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    m = np.array(ob.matrix_world)
    out = co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
    ev.to_mesh_clear()
    return out


def edges_of(obs):
    out, base = [], 0
    for ob in obs:
        e = np.empty(len(ob.data.edges) * 2, np.int32)
        ob.data.edges.foreach_get("vertices", e)
        out.append(e.reshape(-1, 2) + base)
        base += len(ob.data.vertices)
    return np.concatenate(out)


def volume(p, tris):
    a, b, c = p[tris[:, 0]], p[tris[:, 1]], p[tris[:, 2]]
    return float((a * np.cross(b, c)).sum() / 6)


def bend(arm, bone, degrees, world_axis):
    """Rotate one pose bone about a world axis through its head."""
    from mathutils import Matrix, Vector
    bpy.context.view_layer.update()
    pb = arm.pose.bones[bone]
    pb.rotation_mode = "QUATERNION"
    local = (arm.matrix_world @ pb.bone.matrix_local).to_3x3().inverted() @ Vector(world_axis)
    pb.rotation_quaternion = Matrix.Rotation(np.radians(degrees), 4, local.normalized()).to_quaternion()
    bpy.context.view_layer.update()


def reset_pose(arm):
    for pb in arm.pose.bones:
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.rotation_euler = (0, 0, 0)
        pb.location = (0, 0, 0)
    bpy.context.view_layer.update()


def stretch(rest, posed, edges, near):
    """Edge length posed / rest, only for edges with an end inside `near` (bool per point)."""
    sel = edges[near[edges].any(1)]
    l0 = np.linalg.norm(rest[sel[:, 0]] - rest[sel[:, 1]], axis=1)
    l1 = np.linalg.norm(posed[sel[:, 0]] - posed[sel[:, 1]], axis=1)
    r = l1 / np.maximum(l0, 1e-12)
    worst = np.maximum(r, 1 / np.maximum(r, 1e-6))
    return {"worst_edge_median": float(np.median(worst)), "worst_edge_p95": float(np.percentile(worst, 95)),
            "worst_edge_max": float(worst.max()), "stretch_max": float(r.max()), "squash_min": float(r.min())}
