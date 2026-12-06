"""Review 3 (woodendoll): per-joint guess with all rules / with no added rules, scored against the agent's description and against
alternative, equally defensible descriptions. Run through p2/woodendoll/wd_boot.py:  -- review3/woodendoll/rv3_ablate.py"""
import bpy, sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); P2 = os.path.dirname(os.path.dirname(HERE)); SP = os.path.dirname(P2)
sys.path.insert(0, os.path.join(SP, "review2")); sys.path.insert(0, P2); sys.path.insert(0, SP)
from rigio import open_rig, find_armature
import guess_ablate as G
open_rig("woodendoll"); rig = find_armature()
run = json.load(open(os.path.join(P2, "results", "run_woodendoll.json")))
fb = {j: tuple(v) for j, v in run["final"]["bone"].items()}; fc = dict(run["final"]["ctrl"])
# alternative descriptions (each a single change a reasonable person could make)
alts = {"agent": (fb, fc)}
a = dict(fc); a["hips"] = "waist"; alts["hips ctrl = waist (deform) instead of waist.001"] = (fb, a)
a = dict(fc); a["spine3"] = "chest"; alts["spine3 ctrl = chest instead of None"] = (fb, a)
b = dict(fb); b["spine3"] = ("chest", "head"); b["spine2"] = ("body", "mid"); a = dict(fc); a["spine3"] = "chest"; a["spine2"] = None
alts["spine2 = mid of body, spine3 = chest head"] = (b, a)
RULES = ["shape_stop", "ik_overlay", "parent_tweak", "parent_chain", "nondeform_fallback", "fitted_words"]
def guess():
    gu, _ = G.guess(rig); return gu["skeleton"], gu["controls"]
res = {}
for label, on in (("all rules", True), ("no added rules", False)):
    for r in RULES: G.FLAGS[r] = on
    sk, C = guess()
    per = {j: ((sk[j]["bone"], sk[j]["end"]) if j in sk else None, C[j]["control"] if j in C else None) for j in G.JOINTS_BODY}
    res[label] = dict(per_joint=per, scores={k: sum(1 for j in G.JOINTS_BODY if per[j][0] == fbx[j] and per[j][1] == fcx[j]) for k, (fbx, fcx) in alts.items()})
    print("ABL3", label, res[label]["scores"])
    for j in G.JOINTS_BODY: print("   %-8s guess %-28s ctrl %-16s | agent %-24s %s" % (j, per[j][0], per[j][1], fb[j], fc[j]))
json.dump(res, open(os.path.join(HERE, "ablate3.json"), "w"), indent=1, default=str)
