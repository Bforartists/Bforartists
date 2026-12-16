# SPDX-License-Identifier: GPL-2.0-or-later
"""Review H7: the 198k sculpt arm, round 4's add-on against this round's at the same six cursor rays along the arm (front, orthographic): state, guess and time of the
first search (which builds the proxy) and of a second search. -- <v4|new>"""
import sys, os, json, time
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(HERE); W = os.path.dirname(R)
which = sys.argv[sys.argv.index("--") + 1]
sys.path.insert(0, os.path.join(os.path.dirname(W), "7178_drop_part_v4") if which == "v4" else W)
import bpy, numpy as np
from mathutils import Vector
from bfa_rigging import drop, ops
print("ADDON", drop.__file__)
bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "Arm-Sculpt-CC0.blend"))
drop.register(); ops.register()
d = drop.read_definition_from_file(os.path.join(os.path.dirname(drop.__file__), "parts.blend"), "Part Arm")
body = bpy.data.objects["Mirrored skin modifier mesh.001__0.001"]
n = len(body.data.vertices); c = np.empty(n * 3, np.float32); body.data.vertices.foreach_get("co", c)
M = np.array(body.matrix_world); P = c.reshape(n, 3).astype(np.float64) @ M[:3, :3].T + M[:3, 3]
ctr = P.mean(axis=0); _u, _s, vt = np.linalg.svd(P[::50] - ctr, full_matrices=False); ax = vt[0]
t = (P - ctr) @ ax
out = dict(which=which, verts=n, drops=[])
for f in (0.1, 0.25, 0.4, 0.55, 0.7, 0.85):
    tt = t.min() + f * (t.max() - t.min())
    sel = np.abs(t - tt) < 0.01 * (t.max() - t.min())
    q = P[sel]; i = int(np.argmin(q[:, 1]))                   # the front-most surface point of that slice (the view looks along +Y)
    p = Vector(q[i])
    o, dr = p - Vector((0, 600, 0)), Vector((0, 1, 0))
    dg = bpy.context.evaluated_depsgraph_get()
    t0 = time.perf_counter(); st = drop.make_state(dg, bpy.context.scene, d, "arm", o, dr); t1 = time.perf_counter()
    st2 = drop.make_state(dg, bpy.context.scene, d, "arm", o, dr); t2 = time.perf_counter()
    g = st.get("guess") or {}
    out["drops"].append(dict(frac=f, kind=st["kind"], reason=st.get("reason"), guess=g.get("kind"), needs_adjust=st.get("needs_adjust"), first_ms=round((t1 - t0) * 1000, 1), second_ms=round((t2 - t1) * 1000, 1),
                             root=[round(x, 3) for x in st["tube"]["joints"][0][1]] if st["kind"] == "ok" else None))
    print("DROP", json.dumps(out["drops"][-1]))
json.dump(out, open(os.path.join(R, "results", "h7_sculpt_%s.json" % which), "w"), indent=1)
