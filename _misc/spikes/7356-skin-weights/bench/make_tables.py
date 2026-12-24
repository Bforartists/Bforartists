"""Markdown tables comparing methods side by side (issue #7356). Python 3 with numpy, no Blender.

    python make_tables.py --results results --methods native_auto,native_envelope [--ref native_auto]

Also computes the difference between each method and the reference on the same case.
Writes <results>/tables.md and <results>/differences.json.

Every table carries a mark saying whether it may be used to decide between methods. There is no median over
all cases on purpose: the cases are not equally spread over characters.
"""
import argparse
import json
import os
import sys
import tempfile

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from benchlib import poses as PS
import run_cases


def load(results, method, case):
    p = os.path.join(results, method, case + ".json")
    return json.load(open(p)) if os.path.exists(p) else None


USE, CARE, NO = "✅ USE", "⚠ WITH CARE", "⛔ DO NOT DECIDE ON THIS"

# What kind of difficulty a case is. Names not listed are the untouched characters.
SITUATIONS = (("tiny or huge", ("_tiny", "_huge")), ("8 to 100 m away", ("_far",)),
              ("a few mm to 5 m away", ("_off", "_nudged")), ("turned", ("_turn",)),
              ("pieces, clothes, holes", ("_eyes", "_face", "_loose", "_floating", "_holes", "_neckcut", "_dressed", "_shell")),
              ("parts touching", ("_legs", "_arm_", "_closed")), ("dense", ("_dense",)),
              ("files as artists have them", ("_objscale", "_flipped", "_groups")))

# Same points and bones as the named case: the weights should come out the same.
SAME_AS = {"biped_light": "biped_light", "body_male": "body_male_realistic", "hand": "hand_realistic",
           "head": "head_stylized", "female": "body_female_stylized", "male": "body_male_realistic",
           "heavy": "biped_heavy", "dog": "quad_dog"}
SAME_TAILS = ("_tiny", "_huge", "_far8", "_far100", "_nudged", "_turned", "_off0p5", "_off2", "_off5",
              "_turn7_up", "_turn7_tilt", "_turn30_up", "_turn30_tilt", "_objscale", "_flipped",
              "_groups_other", "_groups_stale")


def situation(case):
    return next((name for name, keys in SITUATIONS if any(k in case for k in keys)), "untouched characters")


def twin(case):
    for tail in SAME_TAILS:
        if case.endswith(tail) and case[:-len(tail)] in SAME_AS:
            return SAME_AS[case[:-len(tail)]]
    return None


def invalid(case, key):
    """The review found the wing's joint zones too small (flat mesh): segment numbers mean nothing there."""
    return case.startswith("wing") and key in ("wrong_segment_mean", "points_to_repaint_pct", "places_to_repaint",
                                                "points_leaking_pct")


def weights_of(results, method, case):
    p = os.path.join(results, method, case + ".npz")
    if not os.path.exists(p):
        return None
    z = np.load(p)
    return z["vi"].astype(np.int64), z["bi"].astype(np.int64), z["w"].astype(np.float64)


def difference(results, case, a, b, height):
    """Per point: half the summed difference of the normalised weights (0 same, 1 entirely other bones),
    and the distance between the posed positions over all poses."""
    wa, wb = weights_of(results, a, case), weights_of(results, b, case)
    if wa is None or wb is None:
        return None
    geo = np.load(os.path.join(results, "geo", case + ".npz"))
    co, mats = geo["co"], geo["mats"].astype(np.float64)
    nb = mats.shape[1]
    keys, values = [], []
    for sign, w in ((1.0, wa), (-1.0, wb)):
        total = np.bincount(w[0], w[2], len(co))
        ok = total[w[0]] > 1e-4
        keys.append(w[0][ok] * nb + w[1][ok])
        values.append(sign * w[2][ok] / total[w[0][ok]])
    keys, values = np.concatenate(keys), np.concatenate(values)
    unique, inverse = np.unique(keys, return_inverse=True)
    summed = np.abs(np.bincount(inverse, values, len(unique)))
    tv = 0.5 * np.bincount(unique // nb, summed, len(co))
    dist = []
    for m, name in zip(mats, geo["poses"]):
        if name != "rest":
            dist.append(np.linalg.norm(PS.skin(co, wa, m) - PS.skin(co, wb, m), axis=1))
    dist = np.concatenate(dist)
    return {"weight_diff_mean": float(tv.mean()), "weight_diff_max": float(tv.max()),
            "points_differing_over_10pct_pct": 100.0 * float((tv > 0.1).mean()),
            "pose_diff_mm_mean": 1000 * float(dist.mean()), "pose_diff_mm_p95": 1000 * float(np.quantile(dist, 0.95)),
            "pose_diff_mm_max": 1000 * float(dist.max()), "pose_diff_pct_height_mean": 100 * float(dist.mean()) / height,
            "pose_diff_pct_height_max": 100 * float(dist.max()) / height}


def get(r, path):
    for key in path.split("."):
        if not isinstance(r, dict):
            return None
        r = r.get(key)
    return r


def pair(r, names, field):
    vals = [get(r, "wrong_part.pairs") or {}]
    got = [vals[0][n][field] for n in names if n in vals[0]]
    return sum(got) / len(got) if got else None


MISSING_LIMIT = 10.0      # percent of points without weight from which a case counts as failed
GAP_LIMIT = 0.1           # percent of height between the bench's posing and the real modifier
FILL_LIMIT = 10.0         # percent of points taken from a nearest bone from which a case counts as not solved


def fills(r):
    """(points the method says it filled, of which by nearest bone, any other fallback flag). Only what the method
    reports about itself: a silent fill is visible only in 'hard borders'."""
    reply = (r or {}).get("method_reply") or {}
    cube = reply.get("points_from_nearest_cube")          # the volume method's own last resort
    return (reply.get("points_filled") or 0, reply.get("points_from_nearest_bone") or 0,
            reply.get("fallback_used") or reply.get("fallback") or
            ("%d points from the nearest heated cube" % cube if cube else None))


def verdict(r):
    """(word, reason). 'failed' hides every quality number of that case; 'partly' keeps them with a mark."""
    if r is None:
        return "not run", ""
    if r.get("status") != "measured":
        return "failed", r.get("status", "?") + ("" if r.get("exit") in (0, None) else ", exit %s" % r["exit"])
    if r.get("method_exception"):
        return "failed", "crashed: " + str((r.get("method_reply") or {}).get("message"))[:80]
    gap = r.get("modifier_check_gap_pct_height")
    if gap is not None and gap > GAP_LIMIT:
        return "failed", "the real modifier poses it differently (%.3g %% of height)" % gap
    broken = r["static"].get("non_finite_weights", 0)
    if broken:
        return "failed", "%d weights are not numbers (NaN or infinite)" % broken
    missing = r["static"]["points_without_weight_pct"]
    if missing >= MISSING_LIMIT:
        return "failed", "%.0f %% of the points have no weight" % missing
    filled, nearest, flag = fills(r)
    if 100.0 * nearest / r["points"] >= FILL_LIMIT:
        return "failed", "not solved: %.0f %% of the points only tied to the nearest bone" % (100.0 * nearest / r["points"])
    if missing > 0:
        return "partly", "%d points have no weight" % r["static"]["points_without_weight"]
    if (r.get("method_reply") or {}).get("ok") is False:
        return "partly", "the method reports a problem: %s" % str(r["method_reply"].get("message"))[:80]
    if nearest or flag:
        return "partly", "fallback used: %s" % ("%d points tied to the nearest bone" % nearest if nearest else str(flag)[:60])
    dirt = [p for p in r.get("contract_problems", []) if "envelope radii" not in p]
    if dirt:
        return "partly", "left the scene changed: " + "; ".join(dirt)[:160]
    return "ok", ("%d points filled" % filled if filled else "")


def failed(r):
    return verdict(r)[0] in ("failed", "not run")


def fmt(v, digits):
    if v is None:
        return "-"
    return "%.*f" % (digits, v)


def table(trust, title, note, cases, methods, data, column, digits, key="", always=False):
    """One measure. `always` keeps the number of a failed case (points without weight, time)."""
    out = ["", "### %s — %s" % (title, trust), "", note, "", "| case | " + " | ".join(methods) + " |",
           "|---|" + "---|" * len(methods)]
    for c in cases:
        row = []
        for m in methods:
            r = data[m][c]
            word, _ = verdict(r)
            if word == "not run":
                row.append("not run")
            elif word == "failed" and (not always or r.get("status") != "measured"):
                row.append("❌")          # no number: a mesh that stays still looks perfect in numbers
            else:
                row.append(fmt(column(r), digits) + (" †" if invalid(c, key) else "") + (" ⚠" if word == "partly" else ""))
        out.append("| %s | %s |" % (c, " | ".join(row)))
    return out


def family_table(trust, title, cases, methods, data, column, digits, key, group_of, group_word):
    """Median per family over the cases every method solved. Never one number over everything."""
    out = ["", "### %s, median per %s — %s" % (title, group_word, trust), "",
           "| %s | cases compared | %s |" % (group_word, " | ".join(methods)), "|---|---|" + "---|" * len(methods)]
    groups = {}
    for c in cases:
        groups.setdefault(group_of(c), []).append(c)
    for name, members in groups.items():
        shared = [c for c in members if not invalid(c, key) and not any(failed(data[m][c]) for m in methods)]
        cells = []
        for m in methods:
            v = [column(data[m][c]) for c in shared]
            v = [x for x in v if x is not None]
            cells.append(fmt(float(np.median(v)) if v else None, digits))
        out.append("| %s | %d of %d | %s |" % (name, len(shared), len(members), " | ".join(cells)))
    return out


def count_table(cases, methods, data, group_of, group_word):
    out = ["", "### Cases not solved (❌) / solved with a problem (⚠), per %s — %s" % (group_word, USE), "",
           "| %s | cases | %s |" % (group_word, " | ".join(methods)), "|---|---|" + "---|" * len(methods)]
    groups = {}
    for c in cases:
        groups.setdefault(group_of(c), []).append(c)
    groups["all"] = list(cases)
    for name, members in groups.items():
        cells = []
        for m in methods:
            words = [verdict(data[m][c])[0] for c in members]
            cells.append("%d ❌ / %d ⚠" % (words.count("failed"), words.count("partly")) +
                         (" / %d not run" % words.count("not run") if "not run" in words else ""))
        out.append("| %s | %d | %s |" % (name, len(members), " | ".join(cells)))
    return out


def stability_table(results, cases, methods, data):
    out = ["", "### The same character moved, sized, turned or stored differently — " + USE, "",
           "Share of points (%) whose weights differ by more than 0.1 from the same method on the character as it "
           "stands, and the largest difference. 0 / 0.00 is what an artist expects. `female_groups_stale` shows "
           "whether old weights leak through.", "",
           "| case | compared with | " + " | ".join(methods) + " |", "|---|---|" + "---|" * len(methods)]
    for c in cases:
        base = twin(c)
        if base is None or base not in cases:
            continue
        cells = []
        for m in methods:
            r, rb = data[m][c], data[m][base]
            if verdict(r)[0] == "not run" or verdict(rb)[0] == "not run":
                cells.append("not run")
                continue
            if failed(r) or failed(rb):
                cells.append("❌")
                continue
            wa, wb = weights_of(results, m, base), weights_of(results, m, c)
            if wa is None or wb is None or r["points"] != rb["points"] or r["bones"] != rb["bones"]:
                cells.append("-")
                continue
            tv = weight_difference(wa, wb, r["points"], r["bones"])
            cells.append("%.1f / %.2f" % (100.0 * float((tv > 0.1).mean()), float(tv.max())))
        out.append("| %s | %s | %s |" % (c, base, " | ".join(cells)))
    return out


def weight_difference(wa, wb, n, nb):
    """Per point: half the summed difference of the normalised weights."""
    keys, values = [], []
    for sign, w in ((1.0, wa), (-1.0, wb)):
        total = np.bincount(w[0], w[2], n)
        ok = total[w[0]] > 1e-4
        keys.append(w[0][ok] * nb + w[1][ok])
        values.append(sign * w[2][ok] / total[w[0][ok]])
    keys, values = np.concatenate(keys), np.concatenate(values)
    unique, inverse = np.unique(keys, return_inverse=True)
    summed = np.abs(np.bincount(inverse, values, len(unique)))
    return 0.5 * np.bincount(unique // nb, summed, n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=os.path.join(os.environ.get("SKIN_WORK") or os.path.join(tempfile.gettempdir(), "skin_weights_7356"), "results"))
    ap.add_argument("--methods", required=True)
    ap.add_argument("--ref", default="")
    ap.add_argument("--cases", default="", help="comma list; default every case any method ran")
    ap.add_argument("--name", default="tables", help="file name of the output, without .md")
    a = ap.parse_args()
    methods = a.methods.split(",")
    ref = a.ref or methods[0]
    wanted = a.cases.split(",") if a.cases else run_cases.all_cases()
    cases = [c for c in wanted if any(load(a.results, m, c) for m in methods)]
    data = {m: {c: load(a.results, m, c) for c in cases} for m in methods}
    out = ["# Bench tables", "", "Methods: %s. ❌ = the case failed, no quality number is shown. ⚠ = solved with a problem, see the first table." % ", ".join(methods),
           "", "**How to read.** ✅ measures say what is broken; none of them notices weights without any blend, and the leak "
           "measures even like stiff weights. A method is better only if it loses on no ✅ measure, on neither *points to "
           "repaint* nor *all or nothing borders*, and looks right in the side by side pictures."]

    out += ["", "### Cases", "", "| case | points | pieces | bones | how it was made |", "|---|---|---|---|---|"]
    for c in cases:
        r = next(data[m][c] for m in methods if data[m][c] and "points" in data[m][c])
        out.append("| %s | %d | %d | %d | %s |" % (c, r["points"], r["pieces"], r["bones"], r["how_made"]))

    def number(path, factor=1.0):
        return lambda r: None if get(r, path) is None else factor * get(r, path)

    def part(names):
        return lambda r: None if pair(r, names, "mean") is None else 100 * pair(r, names, "mean")

    def t(trust, title, note, fn, digits, **kw):
        out.extend(table(trust, title, note, cases, methods, data, fn, digits, **kw))

    out.extend(["", "## Read this first", "", "### What worked — " + USE, "", "❌ = crashed, did not finish, %g %% or more "
                "of the points without weight, %g %% or more only tied to the nearest bone, or posed differently by the real "
                "modifier." % (MISSING_LIMIT, FILL_LIMIT), "",
                "| case | " + " | ".join(methods) + " |", "|---|" + "---|" * len(methods)])
    mark = {"ok": "✅", "partly": "⚠", "failed": "❌", "not run": ""}
    for c in cases:
        cells = []
        for m in methods:
            word, why = verdict(data[m][c])
            text = (mark[word] + " " + (why or ("" if word == "ok" else word))).strip()
            cells.append(text.replace("|", "/").replace("\n", " "))
        out.append("| %s | %s |" % (c, " | ".join(cells)))

    character = lambda c: next(data[m][c]["subject"] for m in methods if data[m][c] and "subject" in data[m][c])
    out.extend(count_table(cases, methods, data, situation, "situation"))

    out.extend(["", "### Points filled and fallbacks, as the method reports them — " + USE, "",
                "filled / of which nearest bone. Only cases where a method reports either.", "",
                "| case | " + " | ".join(methods) + " |", "|---|" + "---|" * len(methods)])
    for c in cases:
        got = [fills(data[m][c]) for m in methods]
        if any(g[0] or g[1] or g[2] for g in got):
            out.append("| %s | %s |" % (c, " | ".join(
                "%d / %d%s" % (g[0], g[1], " (%s)" % g[2] if g[2] else "") if data[m][c] else "not run"
                for m, g in zip(methods, got))))

    out.extend(stability_table(a.results, cases, methods, data))

    out.extend(["", "## Medians per family"])
    for trust, title, key, factor, digits in (
            (USE, "Dead joints", "dead_joints", 1.0, 1),
            (USE, "Weight from an unrelated part, mean (%)", "wrong_unrelated_mean", 100.0, 2),
            (CARE, "Points to repaint (%)", "points_to_repaint_pct", 1.0, 1),
            (CARE, "All or nothing borders (%)", "hard_border_pct", 1.0, 1)):
        for group_of, word in ((character, "character"), (situation, "situation")):
            out.extend(family_table(trust, title, cases, methods, data, number("review." + key, factor), digits, key,
                                    group_of, word))

    out.extend(["", "## Per case: may be used"])
    t(USE, "Points without weights (%)", "Points whose deform weights add up to less than 0.0001.",
      number("static.points_without_weight_pct"), 1, always=True)
    t(USE, "Dead joints", "Limb joints where under half of the segment follows when that joint alone turns.",
      number("review.dead_joints"), 0)
    t(USE, "Weight from an unrelated part, mean (%)", "Next finger, other leg: a real leak.",
      number("review.wrong_unrelated_mean", 100), 2)
    t(USE, "Neighbouring fingers or toes, mean (%)", "Mean over the points of those parts.", part(["neighbour_digit"]), 2)
    t(USE, "The other leg, mean (%)", "Mean over the points of the legs.", part(["other_leg.L", "other_leg.R"]), 2)

    out.extend(["", "## Per case: use with care", "", "† = not valid on this case (flat wing: joint zones too small)."])
    t(CARE, "Points to repaint (%)", "No weight, over 10 % from an unrelated part or a wrong segment of the same limb, or on "
      "an all or nothing border. A lower bound: it knows nothing of beauty. Fixed limits, chosen, not tuned.",
      number("review.points_to_repaint_pct"), 1, key="points_to_repaint_pct")
    t(CARE, "... of which leaks and wrong segment (%)", "Without the border points.", number("review.points_leaking_pct"), 1,
      key="points_leaking_pct")
    t(CARE, "... of which on an all or nothing border (%)", "", number("review.points_on_hard_border_pct"), 1)
    t(CARE, "All or nothing borders (%)", "Of the edges where the leading bone segment changes, the share across which more "
      "than 0.9 of the weight changes hands. 100 = no blend at all. Catches no blend, not a blend that is only too narrow.",
      number("review.hard_border_pct"), 1)
    t(CARE, "All or nothing borders, limit 0.7 instead of 0.9 (%)", "Shows how much the limit matters.",
      number("review.hard_border_pct_at_0p7"), 1)
    t(CARE, "Places to repaint", "Separate areas made of the points to repaint.", number("review.places_to_repaint"), 0,
      key="places_to_repaint")
    t(CARE, "Weakest joint", "Share of the segment that follows its own joint; 1 is best.", number("review.joint_response_min"), 2)
    t(CARE, "Weight from the wrong segment of the same limb, mean (%)", "Forearm weight on the upper arm.",
      number("review.wrong_segment_mean", 100), 2, key="wrong_segment_mean")
    t(CARE, "Worst stretched edge, 30 degree limb turns (times)", "Finds hard edges; blind to dead joints.",
      number("limbs.worst_stretch"), 2)
    t(CARE, "Edge stretch over all poses, worst edge (times)", "One edge decides it.", number("pose_summary.stretch_max"), 2)
    t(CARE, "Segment volume change at single joint bends, mean (%)", "Smaller keeps more volume. Weights without blend score "
      "well here.", number("pose_summary.segment_volume_change_pct_mean_abs"), 1)
    t(CARE, "Segment volume change, worst segment (%)", "", number("pose_summary.segment_volume_change_pct_worst_abs"), 0)
    t(CARE, "Change in self intersections, all poses", "Also counts normal contact. Up to 40,000 faces.",
      number("pose_summary.new_self_intersections_total"), 0)
    t(CARE, "Roughness, 99th percentile", "Distance from the average of the neighbours; noise raises it.",
      number("review.roughness_p99"), 3)
    t(CARE, "Left and right differ", "0 is a perfect mirror; - = mesh or skeleton not symmetric.",
      number("review.left_right_difference"), 3)
    t(CARE, "Time of the method (s)", "Wall clock. The machine was shared: compare only the dense cases.",
      number("seconds"), 3, always=True)

    out.extend(["", "## Per case: information only"])
    t(NO, "Weight from a joined part beyond the joint zone, mean (%)", "Wide hips and shoulders. Often on purpose.",
      number("review.wrong_joined_mean", 100), 2)
    t(NO, "Weight from the wrong part as one number, mean (%)", "Mostly measures how wide a blend is.",
      number("wrong_part.mean", 100), 2)
    t(NO, "Weight from the wrong part, worst point (%)", "", number("wrong_part.max", 100), 0)
    t(NO, "Points with over 10 % wrong weight (%)", "", number("wrong_part.points_over_10pct_pct"), 1)
    t(NO, "Torso weight on the arms, mean (%)", "A joined pair: blend width.", part(["arm_takes_torso"]), 2)
    t(NO, "Arm weight on the torso, mean (%)", "A joined pair: blend width.", part(["torso_takes_arm"]), 2)
    t(NO, "Limb follows its bone, middle limb", "Turns only the first bone of a limb.", number("limbs.follow_median"), 3)
    t(NO, "Limb follows its bone, worst limb", "", number("limbs.follow_min"), 3)
    t(NO, "Rest of the body stays, worst limb", "", number("limbs.stay_min"), 3)
    t(NO, "Edge stretch over all poses, 99th percentile (times)", "Misses hard edges on few edges.",
      number("pose_summary.stretch_p99"), 2)
    t(NO, "Edges stretched over 1.5 times (%)", "", number("pose_summary.edges_stretched_over_1p5_pct"), 2)
    t(NO, "Edges squashed under half (%)", "", number("pose_summary.edges_squashed_under_0p5_pct"), 2)
    t(NO, "Weight change along the surface, mean", "Cannot tell a hard edge from a soft one.",
      number("smoothness.change_per_1pct_height_mean"), 3)
    t(NO, "Weight change along the surface, 99th percentile", "", number("smoothness.change_per_1pct_height_p99"), 3)
    t(NO, "Bones per point, average", "Counted above 0.001.", number("static.bones_per_point_avg"), 2)
    t(NO, "Bones per point, maximum", "", number("static.bones_per_point_max"), 0)
    t(NO, "Points whose weights do not add up to 1", "Blender evens this out while posing.",
      number("static.points_sum_not_1"), 0)
    t(NO, "Negative weights", "", number("static.negative_weights"), 0)
    t(NO, "Peak extra memory of the method (MB)", "Only the dense cases show it; 0 or - = too small to see.",
      number("method_peak_memory_mb"), 0, always=True)

    out += ["", "### What Bforartists printed", "", "| case | method | message |", "|---|---|---|"]
    for c in cases:
        for m in methods:
            r = data[m][c] or {}
            lines = r.get("printed", [])
            if lines or r.get("contract_problems"):
                msg = "; ".join([ln.split("|", 1)[-1].strip() for ln in lines] + r.get("contract_problems", []))
                out.append("| %s | %s | %s |" % (c, m, msg.replace("|", "/")[:300]))

    diffs = {}
    others = [m for m in methods if m != ref]
    if others:
        out += ["", "### Difference from %s on the same case — %s (size of a difference, not quality)" % (ref, CARE), "",
                "Weights: per point, 0 = the same, 1 = entirely other bones. Position: over all poses.", "",
                "| case | method | weight mean | weight max | points differing > 0.1 (%) | position mean (mm) | "
                "position mean (% height) | 95th (mm) | max (mm) | max (% height) |", "|---|" + "---|" * 9]
        for c in cases:
            for m in others:
                r = data[m][c]
                if not r or r.get("status") != "measured" or not data[ref][c] or data[ref][c].get("status") != "measured":
                    continue
                if failed(r) or failed(data[ref][c]):      # half against nothing is always 0.50: not a measurement
                    who = " and ".join(x for x in (ref, m) if failed(data[x][c]))
                    out.append("| %s | %s | not comparable: %s failed |%s" % (c, m, who, " |" * 7))
                    continue
                d = difference(a.results, c, ref, m, r["height"])
                if d is None:
                    continue
                diffs.setdefault(c, {})[m] = d
                note = ""
                out.append("| %s%s | %s | %.3f | %.2f | %.1f | %.3g | %.3f | %.3g | %.3g | %.2f |" % (
                    c, note, m, d["weight_diff_mean"], d["weight_diff_max"], d["points_differing_over_10pct_pct"],
                    d["pose_diff_mm_mean"], d["pose_diff_pct_height_mean"], d["pose_diff_mm_p95"],
                    d["pose_diff_mm_max"], d["pose_diff_pct_height_max"]))
    with open(os.path.join(a.results, a.name + ".md"), "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    with open(os.path.join(a.results, a.name + "_differences.json"), "w") as f:
        json.dump(diffs, f, indent=1)
    print("wrote", os.path.join(a.results, a.name + ".md"))


if __name__ == "__main__":
    main()
