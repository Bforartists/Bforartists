"""REVIEW v6.0: does the layer act outside its contacts? -- <tentacle|steps> <out>. Per frame: visible vs layer-muted (raw) joint difference, and the largest non-neutral layer value"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rv, json, numpy as np, bpy
A = sys.argv[sys.argv.index("--") + 1:]; KIND, OUT = A[0], A[1]
G = rv.init(KIND, OUT, tool=True); C, R, E, LAY = G["C"], G["R"], G["E"], G["LAY"]
sc = rv.sc(); FR = list(range(sc.frame_start, sc.frame_end + 1)); tr, st, act = LAY.layer_parts(C); cb = LAY.cb_of(C)
cons = [(c["jn"], c["a"], c["b"]) for c in E.holding()]
def neutral(dp, i): return 1.0 if (dp.endswith("rotation_quaternion") and i == 0) or dp.endswith("scale") else 0.0
rows = []
Vh = rv.series(FR); tr.mute = True; R.vl.update(); Vr = rv.series(FR); tr.mute = False
for f in FR:
    off = max(abs(fc.evaluate(f) - neutral(fc.data_path, fc.array_index)) for fc in cb.fcurves)
    held = any(a <= f < (b or 10 ** 6) for _, a, b in cons)
    rows.append((f, held, round(float(np.linalg.norm(Vh[f] - Vr[f], axis=1).max()) * 1e3, 1), round(off, 4)))
last_key = {fc.data_path + str(fc.array_index): (fc.keyframe_points[-1].co.x, round(fc.keyframe_points[-1].co.y - neutral(fc.data_path, fc.array_index), 4)) for fc in cb.fcurves if len(fc.keyframe_points)}; out_empty = sum(1 for fc in cb.fcurves if not len(fc.keyframe_points))
nonneutral_tail = {k: v for k, v in last_key.items() if abs(v[1]) > 1e-6}
out = dict(empty_curves=out_empty, contacts=cons, strip=(st.frame_start, st.frame_end, st.extrapolation, st.blend_type), per_frame=rows, curves=len(cb.fcurves), curves_ending_non_neutral=len(nonneutral_tail), examples=list(nonneutral_tail.items())[:6])
rv.dumpj("tail_%s.json" % KIND, out); rv.log("TAIL", json.dumps(out)[:4000])
