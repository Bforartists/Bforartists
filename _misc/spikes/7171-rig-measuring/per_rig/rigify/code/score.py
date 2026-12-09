"""Scoring (plain python): python score.py <tag> <rigkey>...   reads results/<tag>_<key>.json and (optional) results/guess_<key>.json
A: truth deform bone given -> measured control vs truth.   B: guess.py picks the deform bone -> measured control; joint right when bone and control both right."""
import json, sys, numpy as np, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import truth as TR
R = "D:/bfa_spikes_work/7171-measure/results/"
MY = "D:/bfa_spikes_work/7171-measure/per_rig/rigify/results/"
def P(name):
    return MY + name if os.path.exists(MY + name) else R + name

def resolve(meta, bone):
    """truth bone name -> deform index. Exact if it is a weighted deform bone, else the weighted deform bone that coincides geometrically (head and tail within 2% of height)."""
    D = meta["deform"]; names = [d["name"] for d in D]
    if bone in names: return names.index(bone), "exact"
    allb = {b["name"]: b for b in meta["all_bones"]}
    if bone not in allb: return None, "missing"
    return None, "not deform"

def geo_equiv(meta, truth_bone, bone):
    """is deform bone `bone` the same anatomical bone as truth_bone: head within 2% height and tail direction within 25 deg (uses rest data of results)."""
    D = {d["name"]: d for d in meta["deform"]}; H = meta["height"]
    allb = {b["name"]: b for b in meta["all_bones"]}
    if bone not in D or truth_bone not in allb: return False
    return np.linalg.norm(np.array(D[bone]["head"]) - np.array(allb[truth_bone]["head"])) < 0.02 * H

def map_truth_bone(meta, tb):
    """truth bone -> tracked bone. If the truth bone is a weighted deform bone: itself. Else the weighted deform bone with the same head and tail (head within 2% of height, tail within max(1% height, 30% bone length)).
    Else the truth bone itself, which was tracked as an extra (not a weighted deform bone)."""
    extra = set(meta.get("extra_tracked", [])); D = [d for d in meta["deform"] if d["name"] not in extra]
    names = [d["name"] for d in D]; H = meta["height"]
    if tb in names: return tb, "exact"
    if tb.startswith("ORG-") and ("DEF-" + tb[4:]) in names: return "DEF-" + tb[4:], "scoring convention: Rigify ORG-x is scored as its deform bone DEF-x (the truth JSON used ORG for the solver)"
    allb = {b["name"]: b for b in meta["all_bones"]}
    if tb not in allb: return None, "missing"
    h = np.array(allb[tb]["head"]); t = np.array(allb[tb]["tail"]); ln = np.linalg.norm(t - h); best = None
    for d in D:
        dh = np.linalg.norm(np.array(d["head"]) - h); dt = np.linalg.norm(np.array(d["tail"]) - t)
        if dh < 0.02 * H and dt < max(0.01 * H, 0.3 * ln) and (best is None or dh + dt < best[0]): best = (dh + dt, d["name"])
    if best: return best[1], "geometric (truth bone %s is not a weighted deform bone; same head and tail)" % tb
    if tb in extra: return tb, "truth bone tracked as an extra (not a weighted deform bone, no deform bone coincides)"
    return None, "no deform bone coincides"

def ctrl_of(res, bone):
    if bone is None: return None, None
    f = res["analysis"]["fk"].get(bone)
    if not f or not f["best"]: return None, f
    return f["best"]["ctrl"], f

def in_q(f, tc):
    """truth control is among the qualifying controls of this bone (any state), or truth says none and the measurer found no carrying FK control"""
    if tc is None:
        return (not f) or (not f["best"]) or (not f["best"]["carries_children"])
    if not f: return False
    return tc in {x["ctrl"] for x in f.get("qualifying", [])}

def score_rig(tag, key, guess=None, verbose=True):
    res = json.load(open(P("%s_%s.json" % (tag, key)))); meta = res["meta"]; fk = res["analysis"]["fk"]
    truth, body = TR.load(key)
    pairs = {frozenset((p["a"], p["b"])) for p in res["analysis"]["mirror"]["pairs"]}
    rows = []; A = Aq = B = Bq = G = Ac = 0; seen = {}
    for j in TR.JOINTS:
        t = truth[j]; tb, how = map_truth_bone(meta, t["bone"])
        virtual = tb in seen.values()
        seen[j] = tb
        tc = t["ctrl"]
        mc, f = ctrl_of(res, tb)
        if virtual: mc, f = None, None       # same bone as an earlier joint: the joint has no bone of its own
        okA = (mc == tc); okAq = okA or in_q(f, tc)
        okAc = bool(okA or (f and tc is not None and tc in [c['ctrl'] for c in f.get('coupled', [])]))
        A += int(okA); Aq += int(okAq); Ac += int(okAc)
        row = dict(joint=j, truth_bone=t["bone"], mapped_bone=tb, bone_map=how, truth_ctrl=tc, measured_ctrl=mc, A=bool(okA), A_in_qualifying=bool(okAq), A_or_coupled=okAc, virtual=virtual)
        if f and f["best"]:
            bb = f["best"]; row["why"] = dict(ratio=round(bb["ratio"], 2), pivot_mm=round(1000 * bb["pivot"], 1), nmoved=bb["nmoved"], state=bb["state"], cls="FK" if bb["carries_children"] else "tweak/local", ties=f["ties"][:4], n_qualifying=f["n_qualifying"])
            row["truth_ctrl_rank_in_qualifying"] = next((i for i, x in enumerate(f.get("qualifying", [])) if x["ctrl"] == tc), None)
        if f and not f["best"]: row["why"] = dict(coupled=[(c["ctrl"], round(c["ratio"], 2), round(1000 * c["pivot"], 1)) for c in f["coupled"]])
        if guess is not None:
            g = guess["skeleton"].get(j); gb = g["bone"] if g else None
            bone_ok = gb is not None and (gb == t["bone"] or gb == tb or (tb is not None and geo_equiv_g(meta, t["bone"], gb, guess)))
            # B: the guessed bone is the one that gets measured (tracked as extra if needed)
            gmc, gf = ctrl_of(res, gb) if gb else (None, None)
            if gb and virtual: gmc, gf = None, None
            okB = bone_ok and gmc == tc; okBq = bone_ok and in_q(gf, tc)
            B += int(okB); Bq += int(okBq)
            # guess only: guess.py's own control for its own bone
            gc = guess["controls"].get(j, {}).get("control") if g else None
            okG = bool(bone_ok and gc == tc); G += int(okG)
            row.update(guess_bone=gb, guess_bone_ok=bool(bone_ok), B_ctrl=gmc, B=bool(okB), B_in_qualifying=bool(okBq), guess_ctrl=gc, G=bool(okG))
        rows.append(row)
    # mirror: left/right controls of the 8 limb joints recognised as a pair
    mp = 0; mt = 0; mp_truth = 0
    for jn in ("clav", "uarm", "farm", "hand", "thigh", "shin", "foot", "toe"):
        l, r = [x for x in rows if x["joint"] == jn + "_L"][0], [x for x in rows if x["joint"] == jn + "_R"][0]
        if l["truth_ctrl"] and r["truth_ctrl"]:
            mt += 1
            if frozenset((l["truth_ctrl"], r["truth_ctrl"])) in pairs: mp_truth += 1
            if l["A"] and r["A"] and frozenset((l["measured_ctrl"], r["measured_ctrl"])) in pairs: mp += 1
    bl = res["analysis"]["body_ranking"]; bm = bl[0]["ctrl"] if bl else None
    return dict(rig=key, tag=tag, A=A, A_in_qualifying=Aq, A_or_coupled=Ac, B=B if guess is not None else None, B_in_qualifying=Bq if guess is not None else None, G=G if guess is not None else None, rows=rows,
                mirror_truth_pairs_recognised=mp_truth, mirror_measured_pairs_recognised=mp, mirror_denominator=mt,
                body_truth=body, body_measured=bm, body_ranking=[(b["ctrl"], b["frac_union"], b["n_all_moved"]) for b in bl[:4]], body_ok=(bm == body[0]),
                body_in_top3=body[0] in [b["ctrl"] for b in bl[:3]])

def geo_equiv_g(meta, truth_bone, gbone, guess):
    """guess bone vs truth bone: the same anatomical bone if heads coincide within 2% of height and the guess bone is a deform/tracked bone of the same direction (tail)"""
    hs = guess.get("heads", {}); H = meta["height"]
    allb = {b["name"]: b for b in meta["all_bones"]}
    if gbone not in allb or truth_bone not in allb: return False
    a, b = allb[gbone], allb[truth_bone]
    dh = np.linalg.norm(np.array(a["head"]) - np.array(b["head"]))
    ln = np.linalg.norm(np.array(b["tail"]) - np.array(b["head"]))
    dt = np.linalg.norm(np.array(a["tail"]) - np.array(b["tail"]))
    return dh < 0.02 * H and dt < max(0.01 * H, 0.3 * ln, 0.5 * np.linalg.norm(np.array(a["tail"]) - np.array(a["head"])))

if __name__ == "__main__":
    tag = sys.argv[1]
    for key in sys.argv[2:]:
        g = None
        gp = R + "guess_%s.json" % key
        if os.path.exists(gp): g = json.load(open(gp))
        o = score_rig(tag, key, g)
        print("==", key, "A=%s A_in_qual=%s B=%s B_in_qual=%s guess-only G=%s | body %s (truth %s) %s top3=%s | mirror %s/%s (truth pairs %s)" % (o["A"], o["A_in_qualifying"], o["B"], o["B_in_qualifying"], o["G"], o["body_measured"], o["body_truth"][0], "ok" if o["body_ok"] else "WRONG", o["body_in_top3"], o["mirror_measured_pairs_recognised"], o["mirror_denominator"], o["mirror_truth_pairs_recognised"]))
        if "-v" in sys.argv or True:
            for r in o["rows"]:
                if not r["A"]:
                    print("    A-miss %-8s truth %-24s ctrl %-20s measured %-20s inQ=%s rank=%s %s" % (r["joint"], r["mapped_bone"], r["truth_ctrl"], r["measured_ctrl"], r["A_in_qualifying"], r.get("truth_ctrl_rank_in_qualifying"), r.get("why", "")))
        json.dump(o, open(MY + "score_%s_%s.json" % (tag, key), "w"), indent=1, default=str)
