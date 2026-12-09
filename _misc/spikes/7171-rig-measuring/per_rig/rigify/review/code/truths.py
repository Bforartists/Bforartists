"""Truth variants.
orig    = the 7175 skeleton JSONs as the shared score.py reads them.
rev     = reviewer's decision for Rigify-type spines (REVIEW.md section 2):
          * a Rigify spine generated WITH per-bone FK controls (Rigify human here): each spine bone's own FK control spine_fk, .001, .002, .003
            (Rigify derives each from its ORG bone, the earlier spike's working harness posed exactly these, and each turns its bone 1:1 on all axes);
          * a Rigify spine WITHOUT FK controls (Body Mechanics Jack, Jill: only torso, hips, chest, tweaks): spine1 and spine2 have no control
            of their own (hips and chest reach them only at 0.5 through Rigify's 1/chain-length copy constraints) -> none; hips (torso) and
            spine3 (chest) unchanged.
lenient = accept the orig OR the rev answer for every changed joint.
rev_rigify = rev for the Rigify human only (Body Mechanics unchanged), to separate the two decisions."""
import rv
CHANGES = {
    ("rigify", "hips"): "spine_fk", ("rigify", "spine1"): "spine_fk.001", ("rigify", "spine2"): "spine_fk.002", ("rigify", "spine3"): "spine_fk.003",
    ("bm_jack", "spine1"): None, ("bm_jack", "spine2"): None,
    ("bm_jill", "spine1"): None, ("bm_jill", "spine2"): None,
}
def get(name, key):
    t = rv.truth_orig(key)
    if name == "orig": return t
    t = {j: dict(v) for j, v in t.items()}
    for (k, j), c in CHANGES.items():
        if k != key: continue
        if name == "rev": t[j]["ctrl"] = c
        elif name == "rev_rigify":      # only the Rigify human changes, Body Mechanics keeps the original truth
            if k == "rigify": t[j]["ctrl"] = c
        elif name == "lenient": t[j]["ctrl"] = frozenset({t[j]["ctrl"], c})
    return t
