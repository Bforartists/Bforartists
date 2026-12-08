"""Is Match to Rig idempotent on the file as saved? Rest-pose deform heads/rolls: file vs press 1 vs press 2.
  -- <armature> <out.json>"""
import bpy, os, importlib.util, math
here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("rv", os.path.join(here, "rv_common.py"))
rv = importlib.util.module_from_spec(spec); spec.loader.exec_module(rv)
A = rv.argv(); rig = bpy.data.objects[A[0]]
rv.enable_arp()


def rest():
    return {b.name: b.matrix_local.copy() for b in rig.data.bones}


def cmp(a, b, only_deform=True):
    out = []
    for k in a:
        if k in b and (not only_deform or rig.data.bones[k].use_deform):
            dt, dr = rv.mat_diff(a[k], b[k])
            if dt > 0.01 or dr > 0.01:
                out.append((k, round(dt, 3), round(dr, 3)))
    out.sort(key=lambda x: -(x[1] + x[2]))
    return {"n_moved": len(out), "worst": out[:12]}


r0 = rest()
w0 = rv.weights(rig)
p1 = rv.press_match(rig); r1 = rest()
p2 = rv.press_match(rig); r2 = rest()
res = {"press1": p1, "press2": p2, "file_vs_press1_deform": cmp(r0, r1), "press1_vs_press2_deform": cmp(r1, r2),
       "file_vs_press1_all_bones": cmp(r0, r1, False)["n_moved"]}
# weight carried by the moved bones
moved = [x[0] for x in res["file_vs_press1_deform"]["worst"]]
tot = {}
for m, d in w0.items():
    for (vi, g), w in d.items():
        if g in moved:
            tot[g] = tot.get(g, 0) + w
res["weight_sum_of_moved_bones"] = {k: round(v, 3) for k, v in tot.items()}
rv.dump(res, A[1])
print("IDEM", res["file_vs_press1_deform"]["n_moved"], res["press1_vs_press2_deform"]["n_moved"], res["file_vs_press1_all_bones"])
