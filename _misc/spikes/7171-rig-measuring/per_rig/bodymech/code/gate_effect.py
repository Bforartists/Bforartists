import sys, json, os, types, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for n in ("bpy", "mathutils"):
    m = types.ModuleType(n); sys.modules[n] = m
sys.modules["mathutils"].Matrix = sys.modules["mathutils"].Quaternion = sys.modules["mathutils"].Euler = sys.modules["mathutils"].Vector = object
import measure_bm as M
SRC = "D:/bfa_spikes_work/7171-measure/results/"
RIGS = [("sky", "devF"), ("rigify", "devF"), ("mixamo", "devF"), ("cartoon", "heldF"), ("bm_jack", "heldF"), ("bm_jill", "heldF"), ("mrb", "heldF"), ("doll", "heldF"), ("rain", "heldF")]
for k, tag in RIGS:
    d = json.load(open(SRC + "%s_%s.json" % (tag, k))); a = dict(np.load(SRC + "%s_%s_resp.npz" % (tag, k)))
    res = {}
    for g in (0.0, 0.5, 1.0, 2.0, 3.0):
        an = M.analyse(d["meta"], a, order="shape,ik,carry,pivot,dof,mixed,nmoved,nall,depth,state,pivotv,ratio", ik_gate=g)
        res[g] = sorted({(i["ctrl"]) for i in an["ik_candidates"] if i["kind"] == "ik_end"})
    print(k, "ik_end controls at gate 0:", len(res[0.0]), "| dropped by gate 0.5:", sorted(set(res[0.0]) - set(res[0.5])), "| by 1:", sorted(set(res[0.0]) - set(res[1.0])), "| by 2:", sorted(set(res[0.0]) - set(res[2.0])), "| by 3:", sorted(set(res[0.0]) - set(res[3.0])), flush=True)
