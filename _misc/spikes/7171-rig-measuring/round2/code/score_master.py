"""Scores a result of run_master.py against a truth table (truth/<id>.json). Plain python, no Blender.
usage: python code/score_master.py <tag> <id> [<id> ...]      e.g.  python code/score_master.py mF rigify__biped_light
Re-uses the FROZEN scorer (frozen/score.py, unchanged) for the strict FK score and the body control, by pointing its
two module-level inputs at this folder (score.R = results folder; truth.load = reads our JSON). Everything else here is new:
  A_strict     frozen score A: best measured control == truth primary control (joint with truth null: right if the measurer returns none / no carrying control)
  A_valid      measured best control is the primary or in the posing-verified 'valid' list
  A_any_route  ... or the measured control is a valid control of the IK route of that joint (truth ik.primary/valid)
  A_partial    ... or in the 'partial' list (verified only on some axes)
  A_in_qual    frozen: truth control is among the controls the measurer lists as qualifying (capped list of 12)
  IK           for each ik_limb in the truth: end control found as an 'ik_end', pole control found as 'pole' (any state); false ik_end controls listed
  switches     truth IK/FK properties found among the measurer's switch list, and the state numbers where they change an influence
"""
import json, sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(HERE, "frozen"))
import numpy as np, score as S, truth as TR
RES = os.path.join(ROOT, "results") + "/"
TRUTH_NAME = {}    # id -> truth file stem (default: same as id); set with  id:truthstem  on the command line
S.R = RES
JOINTS = TR.JOINTS
def _truth_loader(key):
    T = json.load(open(os.path.join(ROOT, "truth", TRUTH_NAME.get(key, key) + ".json")))
    out = {}
    for j in JOINTS:
        e = T["joints"].get(j)
        if e is None: raise KeyError("truth %s has no joint %s (joint list %s)" % (key, j, T.get("joint_list")))
        fk = e.get("fk") or {}
        out[j] = dict(bone=e["bone"], ctrl=fk.get("primary"))
    return out, (T["body"]["primary"], "truth file")
TR.load = _truth_loader

def generic_rows(tag, key, T):
    """Scoring for any joint list (frozen score_rig is hard-wired to the 22 human joints). Uses the frozen helpers map_truth_bone / ctrl_of / in_q unchanged."""
    res = json.load(open(RES + "%s_%s.json" % (tag, key))); meta = res["meta"]
    rows = []; seen = {}; A = Aq = 0
    for j, e in T["joints"].items():
        tb, how = S.map_truth_bone(meta, e["bone"]); virtual = tb in seen.values(); seen[j] = tb
        tc = (e.get("fk") or {}).get("primary")
        mc, f = S.ctrl_of(res, tb)
        if virtual: mc, f = None, None
        okA = (mc == tc); okAq = okA or S.in_q(f, tc); A += int(okA); Aq += int(okAq)
        row = dict(joint=j, truth_bone=e["bone"], mapped_bone=tb, bone_map=how, truth_ctrl=tc, measured_ctrl=mc, A=bool(okA), A_in_qualifying=bool(okAq), virtual=virtual)
        if f and f["best"]:
            bb = f["best"]; row["why"] = dict(ratio=round(bb["ratio"], 2), pivot_mm=round(1000 * bb["pivot"], 1), nmoved=bb["nmoved"], state=bb["state"], n_qualifying=f["n_qualifying"])
            row["truth_ctrl_rank_in_qualifying"] = next((i for i, x in enumerate(f.get("qualifying", [])) if x["ctrl"] == tc), None)
        rows.append(row)
    ik = res["analysis"]["body_ranking"]
    return dict(rig=key, tag=tag, A=A, A_in_qualifying=Aq, rows=rows, body_measured=ik[0]["ctrl"] if ik else None, body_ranking=[(b["ctrl"], b["frac_union"], b["n_all_moved"]) for b in ik[:4]])

def score(tag, key):
    T = json.load(open(os.path.join(ROOT, "truth", TRUTH_NAME.get(key, key) + ".json")))
    res = json.load(open(RES + "%s_%s.json" % (tag, key))); meta = res["meta"]; ana = res["analysis"]
    if T.get("joint_list") == "human22":
        o = S.score_rig(tag, key, None)
        g = generic_rows(tag, key, T)
        assert g["A"] == o["A"] and g["A_in_qualifying"] == o["A_in_qualifying"], "generic scorer and frozen scorer disagree"
        o["generic_scorer_agrees"] = True
    else:
        o = generic_rows(tag, key, T); o["body_truth"] = [(T.get("body") or {}).get("primary")]; o["body_ok"] = o["body_measured"] == o["body_truth"][0]
    Av = Ap = Ar = 0
    for r in o["rows"]:
        fk = T["joints"][r["joint"]].get("fk") or {}
        ok_set = set(([fk["primary"]] if fk.get("primary") else []) + fk.get("valid", [])); part = set(fk.get("partial", []))
        if fk.get("primary") is None and not ok_set:
            v = r["A"]; p = r["A"]     # truth says: no own control. right = measurer found none (frozen rule)
        else:
            v = r["measured_ctrl"] in ok_set; p = v or r["measured_ctrl"] in (ok_set | part)
        r["A_valid"] = bool(v); r["A_partial"] = bool(p); Av += int(v); Ap += int(p)
        ik = T["joints"][r["joint"]].get("ik") or {}
        any_set = ok_set | set(([ik["primary"]] if ik.get("primary") else []) + ik.get("valid", []))
        r["A_any_route"] = bool(v or (r["measured_ctrl"] in any_set)); Ar += int(r["A_any_route"])
    o["A_any_route"] = Ar; o["A_valid"] = Av; o["A_valid_or_partial"] = Ap
    # IK
    ik_end = {}; ik_pole = {}
    for c in ana["ik_candidates"]:
        (ik_end if c["kind"] == "ik_end" else ik_pole).setdefault(c["ctrl"], set()).add((c["end"], c["state"]))
    ik_rows = []; truth_ends = set(); truth_poles = set()
    for name, L in T.get("ik_limbs", {}).items():
        truth_ends.add(L["end"]); truth_poles.add(L["pole"])
        ik_rows.append(dict(limb=name, end=L["end"], end_found=L["end"] in ik_end, end_bones=sorted({e for e, s in ik_end.get(L["end"], [])}), pole=L["pole"], pole_found=L["pole"] in ik_pole))
    o["ik"] = dict(rows=ik_rows, ends_found="%d/%d" % (sum(r["end_found"] for r in ik_rows), len(ik_rows)), poles_found="%d/%d" % (sum(r["pole_found"] for r in ik_rows), len(ik_rows)),
                   false_ik_end_ctrls=sorted(set(ik_end) - truth_ends), false_pole_ctrls=sorted(set(ik_pole) - truth_poles))
    # switches
    sw_truth = [s for s in T["switches"] if s["kind"] == "ik_fk"]; found = []
    for s in sw_truth:
        hit = [m for m in meta["switches"] if m["name"] == s["prop"] and m["owner"][1] == s["bone"]]
        found.append(dict(limb=s["limb"], prop="%s[%s]" % (s["bone"], s["prop"]), found=bool(hit), changes_influence=bool(hit and hit[0].get("changes_influence")), state_id=hit[0].get("state_id") if hit else None))
    other = [s for s in T["switches"] if s["kind"] != "ik_fk"]
    o["switches"] = dict(ik_fk=found, ik_fk_found="%d/%d" % (sum(f["found"] for f in found), len(found)),
                         other_truth_switches=len(other), other_found=sum(1 for s in other if any(m["name"] == s["prop"] and m["owner"][1] == s["bone"] for m in meta["switches"])),
                         other_changing_influence=sum(1 for s in other if any(m["name"] == s["prop"] and m["owner"][1] == s["bone"] and m.get("changes_influence") for m in meta["switches"])),
                         n_measurer_switches=len(meta["switches"]), n_measurer_flips=meta.get("switch_flips"))
    json.dump(o, open(RES + "scoreM_%s_%s%s.json" % (tag, key, ("__" + TRUTH_NAME[key]) if key in TRUTH_NAME else ""), "w"), indent=1, default=str)
    return o

if __name__ == "__main__":
    tag = sys.argv[1]
    for key in sys.argv[2:]:
        if ":" in key: key, tn = key.split(":"); TRUTH_NAME[key] = tn
        o = score(tag, key)
        print("==", key, "| A strict %d/%d | A valid %d | A valid+partial %d | A any route (FK or IK control) %d | A in qualifying list %d" % (o["A"], len(o["rows"]), o["A_valid"], o["A_valid_or_partial"], o["A_any_route"], o["A_in_qualifying"]),
              "| body measured %s truth %s %s | IK ends %s poles %s | IK/FK switches %s" % (o["body_measured"], o["body_truth"][0], "ok" if o["body_ok"] else "WRONG", o["ik"]["ends_found"], o["ik"]["poles_found"], o["switches"]["ik_fk_found"]))
        for r in o["rows"]:
            if not r["A_any_route"]:
                print("   miss %-9s bone %-18s truth %-14s measured %-18s inQ=%s rank=%s %s" % (r["joint"], r["mapped_bone"], r["truth_ctrl"], r["measured_ctrl"], r["A_in_qualifying"], r.get("truth_ctrl_rank_in_qualifying"), r.get("why", "")))
        print("   IK:", json.dumps(o["ik"]))
        print("   switches:", json.dumps(o["switches"]))
