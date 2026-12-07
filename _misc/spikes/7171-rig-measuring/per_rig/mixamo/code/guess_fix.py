"""offline: a name-free repair of the name guesser's leg roles, tested on all nine rigs. Rule (geometry and tree only):
 if the guess has a thigh and a foot on one side but NO shin, and the guessed thigh bone is the parent of the foot bone (so the guessed 'thigh' is really the lower leg),
 then shin := the guessed thigh bone, thigh := its parent bone, provided that parent is not on the body midline (its head is more than 2 % of the height off the symmetry plane).
Also tried for arms (farm missing, hand present, guessed uarm is the parent of the hand)."""
import sys, os, json, copy, types, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import score as S, truth as TR
SH = "D:/bfa_spikes_work/7171-measure/results/"
RIGS = [("devF", k) for k in ("sky", "rigify", "mixamo")] + [("heldF", k) for k in ("cartoon", "bm_jack", "bm_jill", "mrb", "doll", "rain")]
def fix(g, meta, arms=True):
    g = copy.deepcopy(g); AB = {b["name"]: b for b in meta["all_bones"]}; H = meta["height"]
    xs = [b["head"][0] for b in meta["all_bones"] if b["deform"]]; x0 = (max(xs) + min(xs)) / 2; changed = []
    sk = g["skeleton"]
    for s in "LR":
        for up, lo, end in (("thigh", "shin", "foot"),) + ((("uarm", "farm", "hand"),) if arms else ()):
            u, l, e = sk.get(up + "_" + s), sk.get(lo + "_" + s), sk.get(end + "_" + s)
            if u and e and not l and AB[e["bone"]]["parent"] == u["bone"]:
                p = AB[u["bone"]]["parent"]
                if p and p in AB and abs(AB[p]["head"][0] - x0) > 0.02 * H:
                    sk[lo + "_" + s] = dict(u); sk[up + "_" + s] = dict(u, bone=p, how="repair: parent of the lower-leg bone"); changed.append((up, s, u["bone"], p))
    return g, changed
if __name__ == "__main__":
    tot0 = tot1 = 0
    for base, key in RIGS:
        res = json.load(open(SH + "%s_%s.json" % (base, key))); g = json.load(open(SH + "guess_%s.json" % key))
        g2, ch = fix(g, res["meta"])
        # score_rig reads results from MY results dir by tag: point it at the shared one for this call
        S.R = SH
        o0 = S.score_rig(base, key, g); o1 = S.score_rig(base, key, g2)
        tot0 += o0["B"]; tot1 += o1["B"]
        print("%-8s B before %2d after %2d  guess-only G %2d -> %2d  changed %s" % (key, o0["B"], o1["B"], o0["G"], o1["G"], [(c[0], c[1], c[2].split(":")[-1], c[3].split(":")[-1]) for c in ch]))
    print("sum B", tot0, "->", tot1)
