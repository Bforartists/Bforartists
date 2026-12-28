# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
A proxy of the target mesh for the limb finder.

Why: the finder measures the mesh vertex by vertex (an inward ray each). On a dense sculpt that costs seconds per
search and a drag lags; on a mesh made of intersecting shells (fingers and a hand joined to an arm by a boolean)
the surface has holes in the sense of the finder: the growth stops at every seam. A proxy is a watertight, even,
low-resolution stand-in: a voxel remesh of the evaluated mesh (the Remesh modifier in voxel mode on a temporary
object; the OpenVDB step also fuses intersecting shells into one skin). Decimation is not used: it is slow on
dense meshes and keeps every seam.

The proxy vertices are then snapped onto the real surface (BVH nearest point, only when it is closer than 0.9
voxel) so that a patch drawn on the proxy lies on the real mesh and thicknesses are the real ones.

Nothing is left in the scene: the temporary object, its mesh and the result mesh are removed in a finally block.
"""
import time
import numpy as np
import bpy
from mathutils.bvhtree import BVHTree

TARGET_VERTS = 6000          # proxy size aimed at; 5000 to 20000 vertices are enough to find a limb
SNAP_FRAC = 0.9              # a proxy vertex moves onto the real surface when it is closer than this x the voxel size
PROXY_MIN_VERTS = 20000      # a real mesh below this and clean (watertight, one shell) is used as it is ("auto")


def read_mesh_arrays(me):
    """(co float64 Nx3, tris int Mx3) of mesh data"""
    nv = len(me.vertices)
    co = np.empty(nv * 3, np.float32)
    me.vertices.foreach_get("co", co)
    me.calc_loop_triangles()
    nt = len(me.loop_triangles)
    tv = np.empty(nt * 3, np.int32)
    me.loop_triangles.foreach_get("vertices", tv)
    return co.reshape(nv, 3).astype(np.float64), tv.reshape(nt, 3)


def mesh_health(me):
    """
    (open_edges, shells) of a mesh: edges not shared by exactly two faces, and the number of connected shells.
    Cheap numpy, no bmesh.
    """
    nv, ne = len(me.vertices), len(me.edges)
    if ne == 0:
        return 0, 0
    nl = len(me.loops)
    le = np.empty(nl, np.int32)
    me.loops.foreach_get("edge_index", le)
    cnt = np.bincount(le, minlength=ne)
    ed = np.empty(ne * 2, np.int32)
    me.edges.foreach_get("vertices", ed)
    ed = ed.reshape(ne, 2)
    lab = np.arange(nv)
    # label propagation: the number of passes is the longest hop distance inside a shell
    for _ in range(4000):
        m = np.minimum(lab[ed[:, 0]], lab[ed[:, 1]])
        new = lab.copy()
        np.minimum.at(new, ed[:, 0], m)
        np.minimum.at(new, ed[:, 1], m)
        if np.array_equal(new, lab):
            break
        lab = new
    return int((cnt != 2).sum()), int(len(np.unique(lab)))


def surface_area(me):
    n = len(me.polygons)
    a = np.empty(n, np.float32)
    me.polygons.foreach_get("area", a)
    return float(a.sum())


def build(depsgraph, obj, real_bvh=None, target=TARGET_VERTS):
    """
    Voxel proxy of the evaluated `obj`, in its local space.
    -> dict(co, tris, voxel, ms, ms_remesh, ms_snap, snapped, real_bvh)
    """
    t0 = time.perf_counter()
    ev = obj.evaluated_get(depsgraph)
    src = bpy.data.meshes.new_from_object(ev)            # the evaluated mesh as data (modifiers applied), local space
    tmp = bpy.data.objects.new("bfa_proxy_tmp", src)
    out_me = None
    try:
        A = surface_area(src)
        voxel = max((A / target) ** 0.5 * 1.15, 1e-5)    # 1.15: the remesh gives about 0.87 vertices per voxel face
        bpy.context.scene.collection.objects.link(tmp)
        m = tmp.modifiers.new("bfa_proxy", 'REMESH')
        m.mode = 'VOXEL'
        m.voxel_size = voxel
        m.use_smooth_shade = True
        dg = bpy.context.evaluated_depsgraph_get()
        out_me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
        co, tris = read_mesh_arrays(out_me)
        ms_remesh = (time.perf_counter() - t0) * 1000.0
    finally:
        try:
            bpy.context.scene.collection.objects.unlink(tmp)
        except RuntimeError:
            pass
        bpy.data.objects.remove(tmp)
        bpy.data.meshes.remove(src)
        if out_me is not None:
            bpy.data.meshes.remove(out_me)
        # the removed object must leave the view layer's list now: a later loop over a stale entry raises
        bpy.context.view_layer.update()
    t1 = time.perf_counter()
    if real_bvh is None:
        real_bvh = BVHTree.FromObject(obj, depsgraph)
    snapped = 0
    lim = SNAP_FRAC * voxel
    for i in range(len(co)):
        hit = real_bvh.find_nearest(co[i])
        if hit[0] is not None and hit[3] < lim:
            co[i] = hit[0]
            snapped += 1
    ms_snap = (time.perf_counter() - t1) * 1000.0
    return dict(co=co, tris=tris, voxel=voxel, ms=(time.perf_counter() - t0) * 1000.0, ms_remesh=ms_remesh,
                ms_snap=ms_snap, snapped=snapped, real_bvh=real_bvh)
