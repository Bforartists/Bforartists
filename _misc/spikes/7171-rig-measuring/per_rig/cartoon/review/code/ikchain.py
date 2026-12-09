"""Reviewer: IK control discovery (claim 5). For every rig, from the shared saved data:
  base  : shared v2 chain (armature deform parents)
  geo   : the investigator's geometric chain (measure_x.analyse geo_ik=True, imported read only from per_rig/cartoon/code)
  anch  : geo, but an IK end is kept only if its control is an IK-constraint subtarget or an armature ancestor of one; a pole only if it is a pole_subtarget
          or an ancestor of one (constraint data from my live probes, results/probe_<rig>.json)
  cons  : constraints only (no measurement): subtargets / poles resolved to themselves or their nearest shaped ancestor
Output results/ikchain.txt"""
import sys, json, types, importlib.util, pickle
import numpy as np
for n in ("bpy", "mathutils"):
    m = types.ModuleType(n); sys.modules[n] = m
sys.modules["mathutils"].Matrix = sys.modules["mathutils"].Quaternion = sys.modules["mathutils"].Euler = sys.modules["mathutils"].Vector = object
SH = "D:/bfa_spikes_work/7171-measure/"; OUT = SH + "per_rig/cartoon/review/results/"
spec = importlib.util.spec_from_file_location("mx", SH + "per_rig/cartoon/code/measure_x.py"); MX = importlib.util.module_from_spec(spec); spec.loader.exec_module(MX)
RIGS = [("sky", "devF"), ("rigify", "devF"), ("mixamo", "devF"), ("cartoon", "heldF"), ("bm_jack", "heldF"), ("bm_jill", "heldF"), ("mrb", "heldF"), ("doll", "heldF"), ("rain", "heldF")]
lines = []
def P(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); lines.append(s)
for k, t in RIGS:
    d = json.load(open(SH + "results/%s_%s.json" % (t, k))); arr = dict(np.load(SH + "results/%s_%s_resp.npz" % (t, k))); meta = d["meta"]
    pr = json.load(open(OUT + "probe_%s.json" % k)); B = pr["bones"]
    def anc(n):
        s = set(); p = B.get(n, {}).get("parent")
        while p: s.add(p); p = B.get(p, {}).get("parent")
        return s
    subs = {c["subtarget"] for c in pr["ik_constraints"] if c["subtarget"]}; poles = {c["pole"] for c in pr["ik_constraints"] if c["pole"]}
    ok_end = set(subs); [ok_end.update(anc(s)) for s in list(subs)]
    ok_pole = set(poles); [ok_pole.update(anc(s)) for s in list(poles)]
    root_like = {n for n, b in B.items() if b["parent"] is None}
    out = {}
    for nm, kw in (("base", dict()), ("geo", dict(geo_ik=True))):
        a = MX.analyse(meta, arr, list_cap=5, **kw)
        ends = sorted({i["ctrl"] for i in a["ik_candidates"] if i["kind"] == "ik_end"}); pls = sorted({i["ctrl"] for i in a["ik_candidates"] if i["kind"] == "pole"})
        out[nm] = (ends, pls)
    ge, gp = out["geo"]
    ae = sorted(c for c in ge if c in ok_end and c not in root_like); ap = sorted(c for c in gp if c in ok_pole and c not in root_like)
    def up(n):
        i = 0
        while n and n in B and not B[n]["shape"] and i < 50: n = B[n]["parent"]; i += 1
        return n
    ce = sorted({up(s) for s in subs}); cp = sorted({up(s) for s in poles})
    P("== %s  (IK constraints %d)" % (k, len(pr["ik_constraints"])))
    P("   base  ends %3d %s | poles %3d %s" % (len(out["base"][0]), out["base"][0][:10], len(out["base"][1]), out["base"][1][:8]))
    P("   geo   ends %3d %s | poles %3d %s" % (len(ge), ge[:12], len(gp), gp[:8]))
    P("   anch  ends %3d %s | poles %3d %s" % (len(ae), ae, len(ap), ap))
    P("   cons  ends %3d %s | poles %3d %s" % (len(ce), ce, len(cp), cp))
open(OUT + "ikchain.txt", "w").write("\n".join(lines) + "\n")
