# SPDX-License-Identifier: GPL-2.0-or-later
"""The whole flow on each hold-out character with the frozen add-on: Spine first, then every limb, one drop each at the first good-looking point (middle of the first
segment, on the piece), no correction except placing an asked joint; then: how many armatures, which assets, did any piece move at rest.  run_bfa.sh - fix/holdout/build_all.py"""
import sys, os, json, traceback
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, "measure.py"), encoding="utf-8").read().split("\nrows = []\nfor case in CASES")[0].replace("TAG = ARGS[0]", "TAG = 'build'"))


def points_of():
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    out = {}
    for ob in bpy.context.scene.objects:
        if ob.type == 'MESH':
            ev = ob.evaluated_get(dg)
            me = ev.to_mesh()
            out[ob.name] = np.array([tuple(ev.matrix_world @ v.co) for v in me.vertices])
            ev.to_mesh_clear()
    return out


def build(st, kind, T, limb):
    A.begin_drop(bpy.context, st, defn(PART[kind]))
    A.ADJ["replace_parents"] = True
    m = FU.model()
    if m is not None and limb:
        tr = list(T["joints"][limb].values())
        for k in FU.pending():
            FC.click_joint(m, k, m["F"].q_of(Vector(tr[k])))
            FU.update_part()
    try:
        A.apply_session(bpy.context)
        return A.ADJ["last_report"]
    finally:
        A.end_session(bpy.context)


for case in CASES:
    open_blend(os.path.join(HERE, "blend", case + ".blend"))
    T = json.load(open(os.path.join(HERE, "blend", case + ".json")))
    polys = {n: (np.array(p, float), d) for n, (p, d) in T["polys"].items()}
    before = points_of()
    Gi = Matrix(T["G"]).inverted()
    done, fail = [], []
    todo = [("spine", None)] + [("arm" if k.startswith("arm") else "leg", k) for k in T["joints"]]
    for kind, limb in todo:
        if limb is None:
            q = polys[T["torso"]][0]
            cands = [q.min(0) + (q.max(0) - q.min(0)) * np.array((fx, fz)) for fz in (.5, .3, .7) for fx in (.5, .35)]
            cands = [p for p in cands if front_piece(polys, p) == T["torso"]]
        else:
            P = [np.array(((Gi @ Vector(v))[0], (Gi @ Vector(v))[2])) for v in T["joints"][limb].values()]
            cands = [a + (b - a) * f for a, b in zip(P, P[1:]) for f in (.5, .3, .7)]
            cands = [p for p in cands if front_piece(polys, p) in T["own"][limb]]
        try:
            st = drop_at(kind, cands[0], T)
            if st.get("flat") is None:
                fail.append((limb or "spine", str(st.get("flat_refused") or st.get("reason"))[:60]))
                continue
            build(st, kind, T, limb)
            done.append(limb or "spine")
        except Exception as ex:
            fail.append((limb or "spine", repr(ex)[:100]))
            traceback.print_exc()
    after = points_of()
    moved = max(float(np.linalg.norm(after[n][None, :, :] - before[n][:, None, :], axis=2).min(axis=1).max()) for n in before)          # a subdivided mesh: every old point is still there
    rigs = [o for o in bpy.context.scene.objects if o.type == 'ARMATURE']
    print("RES build %-14s built %d/%d armatures %d assets %s moved %.4f mm fail %s" % (case, len(done), len(todo), len(rigs),
          sorted(c.name for r in rigs for c in r.data.collections if "." in c.name or c.name.startswith(("Arm", "Leg", "Spine"))), moved / T["size"] * 1000, fail or ""), flush=True)
