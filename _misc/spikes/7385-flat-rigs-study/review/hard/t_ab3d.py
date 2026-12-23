# SPDX-License-Identifier: GPL-2.0-or-later
"""3D characters through the drop's own entry (make_state), a grid of cursor rays from three views, bare and with a floor and a backdrop plane. Run once per add-on
(RV_ADDON); -- <tag>. -> results/ab3d_<tag>.json (compared by ab3d_cmp.py)"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rlib import *
register()
B = os.path.join(R, "reg3d", "blend"); out = {}; cost = {}
for f in ("mesh__biped_light", "mesh__biped_heavy", "mesh__body_female_stylized", "mesh__body_male_stylized", "Arms-v2"):
    for planes in (0, 1):
        bpy.ops.wm.open_mainfile(filepath=os.path.join(B, f + ".blend"))
        if FLAT: flat.clear()
        drop._caches.clear(); drop._guess_memo.clear(); drop._skin_memo.clear()
        ms = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.visible_get()]
        P = np.array([tuple(o.matrix_world @ Vector(c)) for o in ms for c in o.bound_box]); lo, hi = P.min(0), P.max(0)
        if planes:
            for nm, vs in (("floor", [(-9, -9, lo[2]), (9, -9, lo[2]), (9, 9, lo[2]), (-9, 9, lo[2])]), ("wall", [(-9, hi[1] + 1, -5), (9, hi[1] + 1, -5), (9, hi[1] + 1, 9), (-9, hi[1] + 1, 9)])):
                me = bpy.data.meshes.new(nm); me.from_pydata(vs, [], [(0, 1, 2, 3)]); bpy.context.scene.collection.objects.link(bpy.data.objects.new(nm, me))
        bpy.context.view_layer.update()
        D = dict(arm=defn("Part Arm"), leg=defn("Part Leg"), spine=defn("Part Spine"))
        c = (lo + hi) / 2
        for vn, dr in (("front", (0, 1, 0)), ("right", (-1, 0, 0)), ("3q", (0.6, 0.75, -0.28))):
            dr = Vector(dr).normalized(); r = dr.cross(Vector((0, 0, 1))).normalized(); u = r.cross(dr)
            hx = max(abs((Vector(p - c)).dot(r)) for p in P); hz = max(abs((Vector(p - c)).dot(u)) for p in P)
            for i in range(9):
                for j in range(9):
                    o = Vector(c) + r * hx * (i - 4) / 4.5 + u * hz * (j - 4) / 4.5 - dr * 30
                    for v in ("arm", "leg", "spine"):
                        t0 = time.perf_counter()
                        try:
                            st = state(D[v], v, o, dr)
                            res = [st["kind"], (st.get("guess") or {}).get("kind"), [[round(x, 5) for x in p] for _n, p, _s in ((st.get("tube") or {}).get("joints") or [])]]
                        except Exception as ex:
                            res = ["exception", repr(ex), []]
                        k = "%s|%d|%s|%d,%d|%s" % (f, planes, vn, i, j, v)
                        out[k] = res; cost[k] = round((time.perf_counter() - t0) * 1000, 2)
dump("ab3d_%s.json" % ARGS[0], dict(res=out, ms=cost))
print("RES", ARGS[0], len(out))
