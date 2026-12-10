"""VAR side-by-side per task: pops (in reach), worst in-reach pop mm, miss, rounds, pin offset, for CloudRig FK / stored (maps LIKOR, LIKORc), Rigify re-run (same harness) and the Rigify numbers of v5_3/review/REVIEW.md"""
import json, numpy as np
TAGS = [("fk_LIKOR", "cloudrig"), ("stored_LIKOR", "cloudrig"), ("fk_LIKORc", "cloudrig"), ("stored_LIKORc", "cloudrig"), ("fk_rigify", "rigify")]
REV = {"T01": (3, 0, 0), "T02": (9, 31, 104.5), "T03": (8, 31, 13.1), "T04": (0, 0, 92.9), "T05": (0, 0, 5.5), "T06": (6, 40, 9.9), "T07": (7, 8, 173.5), "T08": (1, 4, 0.8), "T09": (21, 47, 256.1), "T10": (0, 0, 5.1),
       "T11": (0, 0, 12.7), "T12": (4, 31, 27.1), "T13": (7, 15, 113.3), "T14": (6, 8, 9.9), "T15": (0, 0, 7.9), "T16": (6, 45, 191.3), "T17": (8, 16, 4.5)}
D = {}
for tag, kind in TAGS:
    d = json.load(open("results/tasks/r_%s_v53_%s.json" % (kind, tag))); res = {}
    for t in d["tasks"]:
        drs = [x for x in t["drags"]]; res.setdefault(t["task"][:3], []).extend(drs)
    D[tag] = res
hdr = "| task | " + " | ".join(t for t, _ in TAGS) + " | Rigify (REVIEW.md) |"
def table(title, fn, rev=None, fmt="%s"):
    print("\n**%s**\n" % title); print(hdr); print("|" + "---|" * (len(TAGS) + 2))
    for k in sorted(D["fk_LIKOR"]):
        print("| %s | " % k + " | ".join(fn(D[t][k]) for t, _ in TAGS) + " | %s |" % (rev(k) if rev else ""))
table("pops, all (in reach), worst in-reach pop mm", lambda dr: "%d (%d), %.0f" % (sum(x["pops"] for x in dr), sum(x["pops_in_reach"] for x in dr), max(x["pop_max_in_reach"] for x in dr)), lambda k: "%d, worst in reach %s" % (REV[k][0], REV[k][1]))
table("target miss at release (mm, worst drag, both routes)", lambda dr: "%.0f" % max(x["miss_release_mm"] for x in dr), lambda k: "%.0f" % REV[k][2])
table("rig-vs-solver gap, max over frames (mm)", lambda dr: "%.0f" % max(x["gap_mm"]["max"] for x in dr))
table("write rounds per move: mean / max", lambda dr: "%.1f / %d" % (np.mean([x["rounds"]["mean"] for x in dr]), max(x["rounds"]["max"] for x in dr)))
table("pin capture offset at press / pin slip max (mm)", lambda dr: "%.1f / %.1f" % (max(x["cap_off_mm"] for x in dr), max(x["slip_max_mm"] for x in dr)))
table("untouched body moved (mm, worst drag)", lambda dr: "%.0f" % max(x["free_moved_mm"] for x in dr))
