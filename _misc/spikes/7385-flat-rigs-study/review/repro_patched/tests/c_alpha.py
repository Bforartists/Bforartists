# SPDX-License-Identifier: GPL-2.0-or-later
"""C: what reading the visible shape of a picture costs (512, 1024, 2048 px square, one quad 1 x 1 m), and how often the rectangle is what a plain ray cast hits
instead of the visible piece (the plain and margin characters, 4 mm grid of points over the whole character). -> results/c_alpha.json"""
import sys, os, time, statistics
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flatlib import *
from bfa_rigging import flat, placement, drop
ensure_addon()
res = dict(cost=[], pick={})
for size in (512, 1024, 2048):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    img = bpy.data.images.new("p%d" % size, size, size, alpha=True)
    y, x = np.mgrid[0:size, 0:size] / size
    px = np.zeros((size, size, 4), np.float32)
    px[..., 3] = (np.hypot((x - 0.5) * 3.0, y - 0.5) < 0.45)          # an upright oval: a limb-like piece
    img.pixels.foreach_set(px.ravel())
    img.pack()
    me = bpy.data.meshes.new("q")
    me.from_pydata([(-0.5, 0, 0), (0.5, 0, 0), (0.5, 0, 1), (-0.5, 0, 1)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new()
    for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = c
    m = bpy.data.materials.new("m"); m.use_nodes = True
    t = m.node_tree.nodes.new("ShaderNodeTexImage"); t.image = img
    me.materials.append(m)
    ob = bpy.data.objects.new("q", me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    a, s, f = [], [], []
    for _ in range(5):
        flat.clear()
        t0 = time.perf_counter(); flat.alpha_mask(img); a.append((time.perf_counter() - t0) * 1000)
        flat.clear()
        t0 = time.perf_counter(); F = flat.Flat(dg, bpy.context.scene, (0, -1, 0)); s.append((time.perf_counter() - t0) * 1000)
        t0 = time.perf_counter(); tris = flat.fill_triangles(F, F.pieces[0]); f.append((time.perf_counter() - t0) * 1000)
    res["cost"].append(dict(px=size, alpha_read_ms=round(statistics.median(a), 2), scene_with_one_piece_ms=round(statistics.median(s), 2), highlight_ms=round(statistics.median(f), 2),
                            highlight_triangles=len(tris) // 3, cell_mm=round(F.cell * 1000, 2)))
for fname in ("flat_image", "flat_image_margin"):
    open_file(fname)
    flat.clear()
    dg = bpy.context.evaluated_depsgraph_get()
    F = flat.Flat(dg, bpy.context.scene, (0, -1, 0))
    n = wrong = transparent = 0
    for x in np.arange(-0.65, 0.65, 0.008):
        for z in np.arange(0.0, 1.82, 0.008):
            o, d = Vector((x, -20, z)), Vector((0, 1, 0))
            h = F.pick(o, d)
            hits = placement.all_hits(dg, o, d, 100.0)
            body = placement.pick_body(dg, hits, None)
            if h is None:
                transparent += 1 if body is not None else 0
                continue
            n += 1
            wrong += 1 if (body is None or body.name != h[0].obj) else 0
    res["pick"][fname] = dict(visible_points=n, plain_ray_picks_another_object=wrong, share_pct=round(100 * wrong / n, 1), points_with_nothing_visible_but_a_rectangle=transparent)
save("c_alpha.json", res)
print(res)
