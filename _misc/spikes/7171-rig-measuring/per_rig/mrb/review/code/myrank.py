"""Reviewer's own re-implementation of the FK-control ranking, from the saved response data (results/*_resp.npz) of the nine rigs.
Written from the rule as stated in RIG_REPORT.md section 5, not by editing mine_base.py. Shared pieces used read-only:
  measure_frozen.analyse  -> only for the IK list (feature 'ik') and as a cross-check of the V0 picks,
  score.map_truth_bone / geo_equiv_g, truth.load -> the scoring convention of the spike.
Usage as a module: build(rigs, needed='A'|'AB') -> per rig: channel records; feats(...) -> per (bone, ctrl, state) feature dicts; pick(...)."""
import sys, os, json, math, types
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
for n in ("bpy", "mathutils"):
    if n not in sys.modules: sys.modules[n] = types.ModuleType(n)
for a in ("Matrix", "Quaternion", "Euler", "Vector"): setattr(sys.modules["mathutils"], a, object)
import numpy as np
import measure_frozen as MF, score as SC, truth as TR

SH = "D:/bfa_spikes_work/7171-measure/results/"
RIGS = [("devF", "sky"), ("devF", "rigify"), ("devF", "mixamo"), ("heldF", "cartoon"), ("heldF", "bm_jack"), ("heldF", "bm_jill"), ("heldF", "mrb"), ("heldF", "doll"), ("heldF", "rain")]
FEATS = ["ik", "carry", "carry2", "pivot", "dof", "mixed", "nmoved", "nall", "shape", "depth", "nout", "nout0", "nextra", "state", "pivotv", "ratio", "nkidsfrac", "anc", "present"]
TAIL_OLD = ["ik", "carry", "pivot", "dof", "mixed", "nmoved", "nall", "shape", "depth", "state", "pivotv", "ratio"]
TAIL_NEW = [f for f in TAIL_OLD if f != "carry"]

def load(tag, k, resp_override=None, meta_override=None):
    d = json.load(open(meta_override if meta_override else SH + "%s_%s.json" % (tag, k)))
    a = dict(np.load(resp_override if resp_override else SH + "%s_%s_resp.npz" % (tag, k)))
    return d, a

class Rig:
    """channel records for the bones that are scored (truth-mapped joint bones + guess bones)"""
    def __init__(self, tag, k, resp_override=None, with_guess=True, meta_override=None):
        self.tag, self.k = tag, k
        d, a = load(tag, k, resp_override, meta_override); meta = d["meta"]; self.meta = meta
        D = meta["deform"]; self.names = [x["name"] for x in D]; nd = len(D); dpar = np.array([x["parent"] for x in D])
        self.H = meta["height"]; eps_r, eps_t = meta["eps_r"], meta["eps_t"]
        ROT = a["rot"].astype(np.float64); DP = a["dpos"].astype(np.float64); R_ = meta["responses"]
        # IK list from the frozen analysis (same code in v2 and in the investigator's mine_base)
        an0 = MF.analyse(meta, {kk: a[kk] for kk in a})
        self.frozen_fk = {b: (f["best"]["ctrl"] if f["best"] else None) for b, f in an0["fk"].items()}
        self.ik_ctrl = {(i["ctrl"], i["state"]) for i in an0["ik_candidates"] if i["kind"] == "ik_end"}
        self.ik_driven = {}
        for i in an0["ik_candidates"]:
            if i["kind"] == "ik_end": self.ik_driven.setdefault(i["state"], set()).update([i["end"]] + i["chain"] + i["rotated"])
        # truth + guess bones
        self.truth, self.body = TR.load(k)
        self.guess = json.load(open(SH + "guess_%s.json" % k)) if (with_guess and os.path.exists(SH + "guess_%s.json" % k)) else None
        self.joint_rows = []; seen = {}
        for j in TR.JOINTS:
            t = self.truth[j]; tb, how = SC.map_truth_bone(meta, t["bone"]); virtual = tb in seen.values(); seen[j] = tb
            row = dict(joint=j, tb=tb, tc=t["ctrl"], virtual=virtual, truth_bone=t["bone"])
            if self.guess is not None:
                g = self.guess["skeleton"].get(j); gb = g["bone"] if g else None
                row["gb"] = gb; row["g_ok"] = gb is not None and (gb == t["bone"] or gb == tb or (tb is not None and SC.geo_equiv_g(meta, t["bone"], gb, self.guess)))
            self.joint_rows.append(row)
        need = {r["tb"] for r in self.joint_rows if r["tb"]} | {r.get("gb") for r in self.joint_rows if r.get("gb")}
        idx = {n: i for i, n in enumerate(self.names)}
        need_i = np.array(sorted(idx[n] for n in need if n in idx))
        # subtree of each needed bone
        ch = [[] for _ in range(nd)]
        for i, p in enumerate(dpar):
            if p >= 0: ch[p].append(i)
        def sub(i):
            s = [int(i)]
            for c in ch[i]: s.extend(sub(c).tolist())
            return np.array(s)
        SUB = {i: sub(i) for i in need_i}
        ctrl = {c["name"]: c for c in meta["controls"]}; self.ctrl = ctrl
        allb = {b["name"]: b for b in meta["all_bones"]}; self.allb = allb
        def depth(n):
            dd = 0; p = allb[n]["parent"]
            while p: dd += 1; p = allb[p]["parent"]
            return dd
        def anc(n):
            s = set(); p = allb[n]["parent"] if n in allb else None
            while p: s.add(p); p = allb[p]["parent"]
            return s
        self.depth = {}; self.anc = {}
        # group order: first appearance of (ctrl, state) among rotation responses
        order = {}
        for r in R_:
            if r["kind"] == "rot": order.setdefault((r["ctrl"], r["state"]), len(order))
        self.gorder = order
        recs = []
        has = dpar >= 0; pidx = np.where(has, dpar, 0)
        for ri, r in enumerate(R_):
            if r["kind"] != "rot": continue
            rot = ROT[ri]; dp = DP[ri]; step = r["step"]
            angA = np.linalg.norm(rot, axis=1); disp = np.linalg.norm(dp, axis=1)
            moved = (angA > eps_r) | (disp > eps_t); nmoved = int(moved.sum())
            if nmoved == 0: continue
            st = r["state"]; Hs = a["H0" if st == 0 else "H0_state%d" % st].astype(np.float64) if ("H0" if st == 0 else "H0_state%d" % st) in a else a["H0"].astype(np.float64)
            rrel = np.where(has[:, None], rot - rot[pidx], rot)
            drel = np.where(has[:, None], dp - dp[pidx] - np.cross(rot[pidx], Hs - Hs[pidx]), dp)
            angR = np.linalg.norm(rrel, axis=1)
            thr = max(0.2 * step, eps_r * 5)
            wa = np.array(r["world_axis"])
            for b in need_i:
                if not (angA[b] > thr or angR[b] > thr): continue
                S = SUB[b]; kids = S[S != b]
                if len(kids):
                    rig_frac = float((np.linalg.norm(rot[kids] - rot[b], axis=1) < 0.25 * step).mean())
                    nb = rot[b] / max(angA[b], 1e-12); c2 = float(((rot[kids] @ nb) >= 0.5 * angA[b]).mean())
                else: rig_frac = 1.0; c2 = 1.0
                inS = np.zeros(nd, bool); inS[S] = True; n_out = int((moved & ~inS).sum())
                def mk(v, dv, an):
                    if an <= thr: return None
                    return (an / step, float(np.linalg.norm(dv) / (2 * math.sin(min(an, 3.0) / 2))), float(np.dot(v / max(an, 1e-12), wa)))
                recs.append(dict(b=int(b), ctrl=r["ctrl"], st=st, ch=r["axis"], A=mk(rot[b], dp[b], angA[b]), R=mk(rrel[b], drel[b], angR[b]) if has[b] else mk(rot[b], dp[b], angA[b]),
                                 rig_frac=rig_frac, c2=c2, nk=int(len(kids)), nmoved=nmoved, n_out=n_out, n_all=int(r.get("n_all_moved", 0))))
        self.recs = recs
        for c in {x["ctrl"] for x in recs}:
            self.depth[c] = depth(c); self.anc[c] = anc(c)

    def features(self, relband=(0.4, 2.5), pivot_good=0.01, carry2_frac=0.5, band=(0.8, 1.25), pivot_ok=0.08, axis_min=0.9):
        """-> {bone index: [feature dict per qualifying (ctrl, state)] in candidate-list order}"""
        H = self.H
        def good(v, bd): return v is not None and bd[0] <= v[0] <= bd[1] and v[1] <= pivot_ok * H and v[2] >= axis_min
        G = {}
        for e in self.recs:
            gA = good(e["A"], band)
            if gA: use = e["A"]
            elif relband is not None and good(e["R"], relband): use = e["R"]
            else: continue
            G.setdefault((e["b"], e["ctrl"], e["st"]), []).append((e, use))
        out = {}
        for (b, c, st), L in sorted(G.items(), key=lambda kv: self.gorder[(kv[0][1], kv[0][2])]):
            es = [x[0] for x in L]; us = [x[1] for x in L]
            nk = es[0]["nk"]; rigf = float(np.median([x["rig_frac"] for x in es])); c2 = float(np.median([x["c2"] for x in es]))
            nm = int(np.median([x["nmoved"] for x in es])); nall = int(np.median([x["n_all"] for x in es])); nout = int(np.median([x["n_out"] for x in es]))
            piv = float(np.median([u[1] for u in us])); ra = float(np.median([u[0] for u in us]))
            ci = self.ctrl.get(c, {}); n_unl = sum(1 for q in range(3) if ci["rot"][q]) if ci else len(es)
            mixed = len(es) < min(n_unl, 3)
            shape = bool(ci.get("custom_shape"))
            present = shape or (bool(ci.get("visible_collections")) and not ci.get("hide"))
            bn = self.names[b]
            f = dict(ctrl=c,
                     ik=(1 if (c, st) in self.ik_ctrl else 0) + (1 if bn in self.ik_driven.get(st, ()) else 0),
                     carry=0 if (nk == 0 or rigf >= 0.5) else 1, carry2=0 if (c2 >= carry2_frac or nk == 0) else 1,
                     pivot=0 if piv <= pivot_good * H else 1, dof=-len(es), mixed=1 if mixed else 0, nmoved=nm, nall=nall,
                     shape=0 if shape else 1, depth=-self.depth[c], nout=nout, nout0=0 if nout == 0 else 1, nextra=nall - nm, state=st,
                     pivotv=piv, ratio=abs(ra - 1), nkidsfrac=nm / max(1, nk + 1), anc=1 if c in self.anc_of(bn) else 0,
                     present=0 if present else 1)
            out.setdefault(b, []).append(f)
        return out

    def anc_of(self, bn):
        if bn not in self.anc:
            s = set(); p = self.allb[bn]["parent"] if bn in self.allb else None
            while p: s.add(p); p = self.allb[p]["parent"]
            self.anc[bn] = s
        return self.anc[bn]

def best(cands, order):
    if not cands: return None
    return min(range(len(cands)), key=lambda i: (tuple(cands[i][o] for o in order), i))

def score(rig, feats, order):
    """A strict, B strict, per-joint picks"""
    idx = {n: i for i, n in enumerate(rig.names)}
    def pick_bone(bn):
        if bn is None or bn not in idx: return None
        L = feats.get(idx[bn], []); i = best(L, order); return None if i is None else L[i]["ctrl"]
    A = B = 0; rows = []
    for r in rig.joint_rows:
        mc = None if r["virtual"] else pick_bone(r["tb"])
        okA = mc == r["tc"]; A += okA
        row = dict(joint=r["joint"], truth=r["tc"], pick=mc, A=okA)
        if rig.guess is not None:
            gmc = None if (r["gb"] and r["virtual"]) else pick_bone(r["gb"])
            okB = bool(r["g_ok"] and gmc == r["tc"]); B += okB; row["B"] = okB
        rows.append(row)
    return A, B, rows

RULES = {
    "V0 frozen order": (dict(relband=None), TAIL_OLD),
    "MrB rule (rel 0.4-2.5; carry2,pivot,mixed,shape + tail without carry)": (dict(relband=(0.4, 2.5)), ["carry2", "pivot", "mixed", "shape"] + TAIL_NEW),
    "MrB 4-feature form with old tail (carry kept)": (dict(relband=(0.4, 2.5)), ["carry2", "pivot", "mixed", "shape"] + [f for f in TAIL_OLD if f not in ("carry2", "pivot", "mixed", "shape")]),
    "doll rule R (ik,carry,pivot,mixed,shape,dof,...)": (dict(relband=None), ["ik", "carry", "pivot", "mixed", "shape", "dof", "nmoved", "nall", "depth", "state", "pivotv", "ratio"]),
    "cartoon rule R (present first, then frozen)": (dict(relband=None), ["present"] + TAIL_OLD),
}
