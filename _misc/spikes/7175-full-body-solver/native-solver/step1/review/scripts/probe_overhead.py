# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""RVS1: the shim's own cost per call, measured part by part on real calls (headless, PUPPET_NATIVE=1). The builder's 'shim wall' starts AFTER _nat_get(), so the signature check
(_sig: settings + globals, tobytes of 5 arrays, every call) is not in it. -- <kind plain|rigify> <out json>"""
import sys, os, json, time
A = sys.argv[sys.argv.index("--") + 1:]; KIND, OUT = A[0], A[1]
import bpy, numpy as np
import native_shim as NS, solve_puppet as SP, puppet as pp, puppet_window as PW
if KIND == "plain":
    import automap
    arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH']
    mp = os.path.join(os.environ.get("TEMP", "."), "ov_map.json"); json.dump(automap.auto_map(arm, meshes), open(mp, "w")); hand = "mixamorig:RightHand"
else:
    mp = os.path.join(os.environ["PUPPET_CODE"], "maps", "rigify__biped_light.json"); hand = "hand_R"
C = PW.CORE; C.setup(mp, os.environ.get("TEMP", "."), mode="keep", solver="PUPPET"); R = C.R; S = R.S
if KIND == "rigify": R.reset_pose("fk"); R.vl.update()
CAP = []
cls_cache = {}
j = S.idx[hand]; d = C.begin_drag(j); p0 = R.to_world(d.pose0.P[j])
C.solver.inner(0)   # makes the proxy class
proxy = None
for b, cls in NS._PROXY.items(): proxy = cls
onc = proxy._nat_call
def cap(self, pose, pins, drag, ref, kw, budget):
    CAP.append((self, pose, pins, drag, ref, dict(kw))); return onc(self, pose, pins, drag, ref, kw, budget)
proxy._nat_call = cap
for k in range(1, 9): d.move(p0 + np.array([0.0, -0.03 * k, 0.02 * k]))
d.cancel(); C.end_drag(); proxy._nat_call = onc
def tm(f, n=400):
    f(); t0 = time.perf_counter()
    for _ in range(n): f()
    return (time.perf_counter() - t0) / n * 1e6
rows = []
for (sol, pose, pins, drag, ref, kw) in CAP[::max(1, len(CAP) // 12)][:12]:
    kw1 = {k: v for k, v in kw.items() if k != "deadline"}
    nat = sol._nat
    r = dict(N=int(sol.S.N), iters=int(proxy.solve(sol, pose, pins, drag, ref=ref, **kw1).iters))
    r["proxy_solve_us"] = tm(lambda: proxy.solve(sol, pose, pins, drag, ref=ref, **kw1))
    r["sig_us"] = tm(lambda: NS._sig(sol, SP))
    r["nat_get_us"] = tm(lambda: sol._nat_get())
    rv_, W_, P_ = (ref.rv, ref.W, ref.P) if ref is not None else (pose.rv, pose.W, pose.P)
    r["c_call_us"] = tm(lambda: nat.solve(pose.root, pose.rv, rv_, W_, P_, pins, drag, **kw1))
    r["python_solve_us"] = tm(lambda: type(sol).__mro__[1].solve(sol, pose, pins, drag, ref=ref, **kw1), n=20)
    r["shim_overhead_us"] = r["proxy_solve_us"] - r["c_call_us"]
    rows.append(r)
summ = {k: float(np.median([r[k] for r in rows])) for k in rows[0]}
json.dump(dict(kind=KIND, captured=len(CAP), rows=rows, median=summ), open(OUT, "w"), indent=1)
print("OVERHEAD", KIND, json.dumps({k: round(v, 1) for k, v in summ.items()}), flush=True)
