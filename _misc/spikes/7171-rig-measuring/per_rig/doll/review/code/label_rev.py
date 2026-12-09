"""OPTIONAL stretch C: label the 22 joints WITHOUT names, from the deform tree and the rest geometry only (head/tail positions, parents).
Offline (plain python + numpy) on a saved result JSON (meta.deform). No bone name is read. Usage: python label.py <tag> <rig>... (writes results/label_<tag>_<rig>.json)
Rules (z up, L = +x of the symmetry plane, Blender convention):
 feet ends = the lowest tail on each side; hand ends = the tail farthest from the symmetry plane on each side; head top = the highest tail.
 hips = lowest common ancestor of the two foot ends; chest(spine3) = lowest common ancestor of the two hand ends; spine1, spine2 = tree bones between them;
 clavicle = child of the chest on the arm path; then upper arm, forearm, hand = the next bones along the path (near-collinear helper segments merged);
 thigh, shin, foot, toe = the bones of the leg path below the hips; neck/head = the last two bones of the head path above the chest."""
import json, sys, os, math
import numpy as np
R = None   # REVIEW copy: not used
ARM_PRIOR = (0.25, 1.0, 0.9, 0.35); LEG_PRIOR = (1.0, 0.95, 0.4, 0.25); USE_LEG_PRIOR = True; SHORT_FRAC = 0.25   # REVIEW knobs
FIX_TOE = FIX_HAND = FIX_SPINE = False
FIX_PROP = False
FIX_SHORT = False

def label(meta):
    # tracked bones (deform, weighted + pass-through + extras) carry the labels; ancestry uses the whole armature hierarchy so disconnected deform trees still join
    AB = {b["name"]: b for b in meta["all_bones"]}
    names_all = [b["name"] for b in meta["all_bones"]]; idx = {nm: i for i, nm in enumerate(names_all)}
    par = [idx[b["parent"]] if b["parent"] else -1 for b in meta["all_bones"]]
    P = np.array([b["head"] for b in meta["all_bones"]]); T = np.array([b["tail"] for b in meta["all_bones"]]); H = meta["height"]
    dn = {d["name"] for d in meta["deform"] if d["name"] not in set(meta.get("extra_tracked", []))}      # weighted deform + pass-through (no evaluation extras)
    isd = np.array([nm in dn for nm in names_all]); n = len(names_all)
    dk = [[] for _ in range(n)]
    for i, p in enumerate(par):
        if p >= 0: dk[p].append(i)
    def ndef_children(i):
        c = 0; st = list(dk[i])
        while st:
            x = st.pop()
            if isd[x]: c += 1
            else: st += dk[x]
        return c
    def direct_def_children(i):
        out = []; st = list(dk[i])
        while st:
            x = st.pop()
            if isd[x]: out.append(x)
            else: st += dk[x]
        return out
    x0 = float(np.mean([P[i, 0] for i in range(n) if isd[i]]) * 0 + (P[isd, 0].max() + P[isd, 0].min()) / 2)
    def anc(i):
        out = [i]
        while par[out[-1]] >= 0: out.append(par[out[-1]])
        return out
    def lca(a, b):
        sb = set(anc(b))
        for x in anc(a):
            if x in sb: return x
        return None
    def mid_x(i): return (P[i, 0] + T[i, 0]) / 2 - x0
    notes = []; out = {}
    side_idx = {s: [i for i in range(n) if isd[i] and s * mid_x(i) > 0.02 * H] for s in (1, -1)}
    if not side_idx[1] or not side_idx[-1]: return {}, ["no bones on one side"]
    feet = {s: min(side_idx[s], key=lambda i: min(T[i, 2], P[i, 2])) for s in (1, -1)}
    if FIX_TOE:
        def leaf_below(i):          # follow the deform children down to the leaf that lies farthest from the bone's head (a toe below the foot)
            best = i; bd = -1; st = [i]
            while st:
                x = st.pop()
                for c in direct_def_children(x):
                    if np.linalg.norm(T[c] - P[i]) > bd:
                        bd = np.linalg.norm(T[c] - P[i]); best = c
                    st.append(c)
            return best
        feet = {s: leaf_below(feet[s]) for s in (1, -1)}
    hands = {s: max(side_idx[s], key=lambda i: abs(T[i, 0] - x0)) for s in (1, -1)}
    top = max([i for i in range(n) if isd[i]], key=lambda i: max(T[i, 2], P[i, 2]))
    def first_def_at_or_below(i, toward):
        """the lowest-down deform bone on the path from i toward `toward` (including i), i.e. i itself if deform else the next deform bone on the way"""
        a = anc(toward); path = a[:a.index(i) + 1][::-1] if i in a else []
        for x in path:
            if isd[x]: return x
        return None
    def central(i): return abs(P[i, 0] - x0) < 0.02 * H and abs(T[i, 0] - x0) < 0.02 * H
    def chain_up(end):        # deform ancestors of `end` (end first), stopping before the first central bone
        out_ = []
        for x in anc(end):
            if not isd[x]: continue
            if central(x): break
            out_.append(x)
        return out_
    def dir_cut(ch_down):
        return ch_down
    legs = {s: chain_up(feet[s]) for s in (1, -1)}      # tip ... top
    arms = {s: chain_up(hands[s]) for s in (1, -1)}
    cen = [i for i in range(n) if isd[i] and central(i)]
    if not cen: return {}, ["no central deform bones"]
    leg_top_mid = (P[legs[1][-1]] + P[legs[-1][-1]]) / 2 if legs[1] and legs[-1] else None
    arm_top_mid = (P[arms[1][-1]] + P[arms[-1][-1]]) / 2 if arms[1] and arms[-1] else None
    hips = min(cen, key=lambda i: np.linalg.norm(P[i] - leg_top_mid)) if leg_top_mid is not None else None
    chest = min([i for i in cen if i != hips], key=lambda i: np.linalg.norm(T[i] - arm_top_mid)) if arm_top_mid is not None else None
    if hips is not None: out["hips"] = hips
    if hips is not None and chest is not None:
        sp = sorted([i for i in cen if P[hips, 2] + 1e-6 < P[i, 2] <= P[chest, 2] + 1e-6 and i != hips], key=lambda i: P[i, 2])
        if sp:
            if FIX_SPINE and len(sp) < 3:
                out["spine1"] = sp[0]; out["spine2"] = sp[-1]; out["spine3"] = sp[-1]
            else:
                out["spine3"] = sp[-1]
                if len(sp) >= 2: out["spine2"] = sp[-2]
                if len(sp) >= 3: out["spine1"] = sp[-3]
        elif chest is not None: out["spine3"] = chest
    if chest is not None:
        up = sorted([i for i in cen if P[i, 2] > P[chest, 2] + 1e-6], key=lambda i: P[i, 2])
        if up:
            Ls = {i: float(np.linalg.norm(T[i] - P[i])) for i in up}
            big = [i for i in up if Ls[i] > 0.3 * max(Ls.values())]
            out["neck"] = up[0]
            out["head"] = big[-1]
            if out["neck"] == out["head"] and len(up) > 1: out.pop("neck")
    def merge_to(path, k, protect_last=False, prior=None):
        path = list(path)
        if FIX_PROP and prior is not None and len(path) > k:
            # choose which consecutive bones to join by matching segment lengths to anatomical proportions (no angles): all ways to cut the path into k consecutive groups
            import itertools
            n = len(path); seg = [float(np.linalg.norm((P[path[i + 1]] if i + 1 < n else T[path[i]]) - P[path[i]])) for i in range(n)]
            best = None
            for cuts in itertools.combinations(range(1, n), k - 1):
                if protect_last and FIX_HAND and cuts[-1] != n - 1: continue
                b = (0,) + cuts + (n,); L_ = np.array([sum(seg[b[g]:b[g + 1]]) for g in range(k)])
                cost = float(np.sum(np.abs(np.log((L_ / L_.sum() + 1e-9) / (np.array(prior) / sum(prior))))))
                if FIX_SHORT: cost += sum(1.0 for c in cuts if seg[c - 1] < SHORT_FRAC * seg[c])      # a short bone is the start of the next segment (the elbow piece), not the end of the previous one
                if best is None or cost < best[0]: best = (cost, b)
            return [path[best[1][g]] for g in range(k)]
        while len(path) > k:
            rng = range(1, len(path) - 1) if (protect_last and FIX_HAND and len(path) > 2) else range(1, len(path))
            j = min(rng, key=lambda t: ang(path[t - 1], path[t])); del path[j]
        return path
    def ang(i, j):
        u = T[i] - P[i]; v = T[j] - P[j]; return math.degrees(math.acos(max(-1, min(1, float(np.dot(u, v) / (np.linalg.norm(u) * np.linalg.norm(v) + 1e-12))))))
    for s, tg in ((1, "L"), (-1, "R")):
        ap = arms[s][::-1]      # top ... tip
        cut = next((k for k, x in enumerate(ap) if len(direct_def_children(x)) >= 3), None)
        if cut is not None: ap = ap[:cut + 1]
        ap = merge_to(ap, 4, protect_last=(cut is not None), prior=ARM_PRIOR) if len(ap) > 4 else ap
        if len(ap) == 4: out["clav_" + tg], out["uarm_" + tg], out["farm_" + tg], out["hand_" + tg] = ap
        elif len(ap) == 3: out["uarm_" + tg], out["farm_" + tg], out["hand_" + tg] = ap; notes.append("arm %s: 3 bones, no clavicle" % tg)
        lp = legs[s][::-1]
        lp = merge_to(lp, 4, prior=(LEG_PRIOR if USE_LEG_PRIOR else None)) if len(lp) > 4 else lp
        if len(lp) == 4: out["thigh_" + tg], out["shin_" + tg], out["foot_" + tg], out["toe_" + tg] = lp
        elif len(lp) == 3: out["thigh_" + tg], out["shin_" + tg], out["foot_" + tg] = lp; notes.append("leg %s: 3 bones, no toe" % tg)
    return {j: names_all[i] for j, i in out.items()}, notes

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import truth as TR, score as S
    tag = sys.argv[1]
    for key in sys.argv[2:]:
        res = json.load(open(R + "%s_%s.json" % (tag, key))); meta = res["meta"]
        lab, notes = label(meta); truth, _ = TR.load(key); ok = 0; rows = []
        for j in TR.JOINTS:
            tb, how = S.map_truth_bone(meta, truth[j]["bone"])
            pb = lab.get(j)
            good = pb is not None and tb is not None and (pb == tb or S.geo_equiv(meta, truth[j]["bone"], pb))
            ok += bool(good); rows.append(dict(joint=j, truth=tb, labelled=pb, ok=bool(good)))
        print("C", key, "%d/22" % ok, "wrong:", [(r["joint"], r["truth"], r["labelled"]) for r in rows if not r["ok"]][:8], notes[:2])
        json.dump(dict(rig=key, C=ok, rows=rows, notes=notes), open(R + "label_%s_%s.json" % (tag, key), "w"), indent=1)
