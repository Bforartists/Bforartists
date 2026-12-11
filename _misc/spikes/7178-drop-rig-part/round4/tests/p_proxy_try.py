# SPDX-License-Identifier: GPL-2.0-or-later
"""Probe: voxel remesh against decimation as the finder's proxy, time and fit, on every test mesh. Headless."""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import *
import numpy as np
from mathutils.bvhtree import BVHTree
CASES = [("light", "mesh__biped_light.blend", "BIPED Light"), ("heavy", "mesh__biped_heavy.blend", "BIPED Heavy"),
         ("female", "mesh__body_female_stylized.blend", "GEO-body_female_stylized"), ("male", "mesh__body_male_stylized.blend", "GEO-body_male_stylized"),
         ("sculpt3k", "Arm-Sculpt-CC0.blend", "Mirrored skin modifier mesh__0.001"), ("sculpt198k", "Arm-Sculpt-CC0.blend", "Mirrored skin modifier mesh.001__0.001")]
want = args()[0] if args() else None
TARGET = int(args()[1]) if len(args()) > 1 else 8000
res = {}
for key, blend, name in CASES:
    if want and key != want:
        continue
    bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", blend))
    o = bpy.data.objects[name]
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg)
    me0 = ev.to_mesh()
    nv = len(me0.vertices)
    co = np.empty(nv * 3, np.float32); me0.vertices.foreach_get("co", co); co = co.reshape(nv, 3).astype(np.float64)
    me0.calc_loop_triangles()
    nt = len(me0.loop_triangles); tv = np.empty(nt * 3, np.int32); me0.loop_triangles.foreach_get("vertices", tv); tv = tv.reshape(nt, 3)
    A = 0.5 * np.linalg.norm(np.cross(co[tv[:, 1]] - co[tv[:, 0]], co[tv[:, 2]] - co[tv[:, 0]]), axis=1).sum()
    ev.to_mesh_clear()
    t0 = time.perf_counter()
    real_bvh = BVHTree.FromObject(o, dg)
    t_bvh = (time.perf_counter() - t0) * 1000
    r = dict(verts=nv, area_local=round(A, 3), real_bvh_ms=round(t_bvh, 1))
    vox = (A / TARGET) ** 0.5 * 1.15
    for method in ("voxel", "decimate"):
        t0 = time.perf_counter()
        src = bpy.data.meshes.new_from_object(ev)
        tmp = bpy.data.objects.new("tmp_proxy", src)
        bpy.context.scene.collection.objects.link(tmp)
        if method == "voxel":
            m = tmp.modifiers.new("r", 'REMESH'); m.mode = 'VOXEL'; m.voxel_size = vox; m.use_smooth_shade = True
        else:
            m = tmp.modifiers.new("d", 'DECIMATE'); m.ratio = min(1.0, TARGET / nv)
        dg2 = bpy.context.evaluated_depsgraph_get()
        pm = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg2))
        pn = len(pm.vertices)
        pc = np.empty(pn * 3, np.float32); pm.vertices.foreach_get("co", pc); pc = pc.reshape(pn, 3).astype(np.float64)
        ms = (time.perf_counter() - t0) * 1000
        pm.calc_loop_triangles(); npt = len(pm.loop_triangles)
        ptv = np.empty(npt * 3, np.int32); pm.loop_triangles.foreach_get("vertices", ptv); ptv = ptv.reshape(npt, 3)
        # fit: distance of each proxy vertex to the real surface
        t1 = time.perf_counter()
        d = np.array([(real_bvh.find_nearest(tuple(p))[3]) for p in pc[::max(1, pn // 2000)]])
        fit_ms = (time.perf_counter() - t1) * 1000
        # edges used by exactly 2 triangles
        e = np.sort(np.concatenate([ptv[:, [0, 1]], ptv[:, [1, 2]], ptv[:, [2, 0]]]), axis=1)
        _u, cnt = np.unique(e[:, 0] * pn + e[:, 1], return_counts=True)
        r[method] = dict(verts=pn, tris=npt, build_ms=round(ms, 1), voxel_local=round(vox, 4) if method == "voxel" else None, dist_mean_mm=round(float(d.mean() * 1000), 2), dist_max_mm=round(float(d.max() * 1000), 2),
                         open_edges=int((cnt != 2).sum()), edges=len(cnt), fit_sample_ms=round(fit_ms, 1))
        bpy.context.scene.collection.objects.unlink(tmp)
        bpy.data.objects.remove(tmp); bpy.data.meshes.remove(src); bpy.data.meshes.remove(pm)
    res[key] = r
    print("PROXY", key, json.dumps(r))
write_json("p_proxy_try_%s.json" % (want or "all"), res)
