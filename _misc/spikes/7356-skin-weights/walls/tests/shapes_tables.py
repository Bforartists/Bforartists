# What it is: print the shape test results as compact tables (issue #7356). System Python.
# Must never: change any result file.
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(n):
    p = os.path.join(ROOT, "results", "shapes_%s.json" % n)
    return json.load(open(p)) if os.path.exists(p) else []


def table(rows, keys, group=("variant", "across"), col="gap_cubes", fmt="%.1f"):
    cols = sorted({r[col] for r in rows})
    print("| " + " | ".join(group) + " | " + " | ".join("%s %g" % (col, c) for c in cols) + " |")
    seen = dict.fromkeys(tuple(r.get(g) for g in group) for r in rows)
    for s in seen:
        q = {r[col]: r for r in rows if tuple(r.get(g) for g in group) == s}
        print("| " + " | ".join(str(x) for x in s) + " | " + " | ".join(
            "/".join(fmt % q[c][k] for k in keys) if c in q else "-" for c in cols) + " |")


comb = load("comb")
main = [r for r in comb if not r["variant"].startswith("hops")]
for title, keys, f in (("comb leak % aligned/turn7/turn30", ("leak", "leak_turn7", "leak_turn30"), "%.1f"),
                       ("comb own weight at base / at 0.2", ("own_at_base", "own_at_0.2"), "%.2f")):
    print("\n##", title)
    table(main, keys, fmt=f)
print("\n## hops: leak % / own at base")
table([r for r in comb if r["variant"].startswith("hops")], ("leak", "own_at_base"), ("variant", "palm_bones"), fmt="%.2f")
torso = load("torso")
for title, keys in (("forearm from torso % aligned/turn7/turn30", ("forearm_from_torso", "turn7", "turn30")),
                    ("torso side from arm %", ("torso_side_from_arm",)), ("upper arm from torso %", ("upper_from_torso",))):
    print("\n##", title)
    table(torso, keys)
cloth = load("cloth")
print("\n## cloth: mean diff to skin / points read from nearest cube")
table(cloth, ("cloth_vs_skin_mean", "nearest"), ("variant", "kind"), fmt="%.3g")
