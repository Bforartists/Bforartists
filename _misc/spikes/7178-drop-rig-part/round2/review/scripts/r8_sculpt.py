"""R8: the sculpted arm meshes, BOTH visible (as in the hands-on window), limb radius limit 0.2 m as the launcher sets it.
A mouse sweep: 40 cursor positions along each mesh's long axis (end to end, through the centroid line) in 6 views x 2 modes.
Per search: ms, casts, found, which mesh, root end (which end of the long axis; the end with the larger cross-section is called
'blob end'), bends, joints inside (ray parity)."""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_common import *
import tube, placement
dg = bpy.context.evaluated_depsgraph_get()
meshes = [o for o in bpy.data.objects if o.type == 'MESH']
res = dict(meshes={o.name: len(o.data.vertices) for o in meshes}, rows=[])
for body in meshes:
    ax, length, corners = placement.longest_axis(dg, body)
    M = body.matrix_world
    W = [M @ v.co for v in body.data.vertices]
    a = [w.dot(ax) for w in W]
    a0, a1 = min(a), max(a)
    # centroid line: slice centroids at 41 stations
    cen = []
    for i in range(41):
        t = a0 + (a1 - a0) * (0.02 + 0.96 * i / 40)
        sl = [w for w, aa in zip(W, a) if abs(aa - t) < 0.015 * (a1 - a0)]
        if sl:
            cen.append(sum(sl, Vector()) / len(sl))
    def spread(lo, hi):
        sl = [w for w, aa in zip(W, a) if lo <= aa <= hi]
        c = sum(sl, Vector()) / len(sl)
        return max(((w - c) - ax * (w - c).dot(ax)).length for w in sl)
    sA, sB = spread(a0, a0 + 0.12 * (a1 - a0)), spread(a1 - 0.12 * (a1 - a0), a1)
    blob_is_A = sA > sB
    res.setdefault("ends", {})[body.name] = dict(spread_A_m=round(sA, 3), spread_B_m=round(sB, 3), length_m=round(a1 - a0, 3))
    tgt = sum(cen, Vector()) / len(cen)
    for vname, az, el in (("top", 0, 89.9), ("front", 0, 0), ("side", 90, 0), ("turn45", 45, 0), ("high", 30, 40), ("low", -30, -20)):
        for mode in ("ortho", "persp"):
            cam = PixCam(tgt, az, el, mode, 3.0)
            for i, p in enumerate(cen):
                o, d = cam.ray_px(*cam.px_of(p))
                r = tube.find_tube(dg, o, d, target=None, part="arm", common=dict(max_radius=0.2))
                row = dict(mesh=body.name, view=vname, mode=mode, i=i, ok=r["ok"], ms=r["ms"], casts=r["casts"], reason=r["reason"])
                if r["ok"]:
                    row["picked"] = r["obj"].name
                    root = r["joints"][0][1]
                    ra = root.dot(ax)
                    root_at_A = abs(ra - a0) < abs(ra - a1)
                    row["root_at_blob"] = (root_at_A == blob_is_A)
                    row["root_end"] = r["root_end"]
                    row["bends"] = len(r["bends"])
                    row["length"] = r["length"]
                    if i % 4 == 0 and r["obj"] == body:
                        row["joints_inside"] = sum(inside(dg, body, q) for _n, q, _s in r["joints"][:3])
                res["rows"].append(row)
rows = res["rows"]
summ = {}
for m in res["meshes"]:
    rr = [r for r in rows if r["mesh"] == m]
    ok = [r for r in rr if r["ok"]]
    ms = sorted(r["ms"] for r in rr)
    ins = [r["joints_inside"] for r in ok if "joints_inside" in r]
    summ[m] = dict(searches=len(rr), found=len(ok), picked_other_mesh=sum(1 for r in ok if r["picked"] != m), root_at_blob_end=sum(1 for r in ok if r["root_at_blob"]),
                   root_end_kinds={k: sum(1 for r in ok if r["root_end"] == k) for k in ("body", "thicker end")}, with_bend=sum(1 for r in ok if r["bends"]),
                   joints_inside=[sum(ins), 3 * len(ins)], ms_median=round(statistics.median(ms), 1), ms_p95=round(ms[int(0.95 * len(ms))], 1), ms_max=round(ms[-1], 1),
                   over_20ms=sum(1 for x in ms if x > 20), casts_median=statistics.median(r["casts"] for r in rr))
res["summary"] = summ
write_json("r8_sculpt.json", res)
print("R8", json.dumps(dict(ends=res["ends"], summary=summ), indent=1))
