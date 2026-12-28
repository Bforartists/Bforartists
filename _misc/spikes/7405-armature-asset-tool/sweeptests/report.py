# SPDX-License-Identifier: GPL-2.0-or-later
"""Tables from the sweep results (plain Python).

 python tests/report.py <tag> [<tag> ...]          counts per kind of character and half
 python tests/report.py --causes <tag> [half]      why drops went wrong (half: tune by default)
 python tests/report.py --list <tag> <half>        the failing drops one per line
"""
import json
import os
import sys
import collections

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SUBS = {s["id"]: s for s in json.load(open(os.path.join(W, "local", "subjects", "subjects.json")))}
KINDS = ["human_realistic", "human_stylised", "dressed", "blocky_generated", "blocky_downloaded", "quadruped", "creature_biped", "master_body"]
CLASSES = ["right", "right+adjust", "off+adjust", "off", "swapped/other+adjust", "swapped/other", "refused", "error", "no truth"]


def load(tag):
    return [json.loads(l) for l in open(os.path.join(W, "results", "sweep_%s.jsonl" % tag))]


def cls(r):
    o = r.get("outcome")
    if r.get("error"):
        return "error"
    if o in ("refused", "read as flat"):
        return "refused"
    if o == "no truth":
        return "no truth"
    if o in ("swapped", "other limb"):
        return "swapped/other" + ("+adjust" if r.get("adjust") else "")
    return o + ("+adjust" if r.get("adjust") else "")


def table(rows, title):
    print("\n" + title)
    print("| kind | half | drops with truth | right, built at once | right, adjust mode | off, adjust mode | off, built at once | wrong way / other limb, adjust | wrong way / other limb, at once | refused | error |")
    print("|---" * 11 + "|")
    total = {h: collections.Counter() for h in ("tune", "hold")}
    for k in KINDS + ["all"]:
        for h in ("tune", "hold"):
            if k == "all":
                c = total[h]
            else:
                c = collections.Counter(cls(r) for r in rows if SUBS[r["id"]]["kind"] == k and SUBS[r["id"]]["half"] == h)
                total[h].update(c)
            n = sum(v for x, v in c.items() if x != "no truth")
            if not n:
                continue
            print("| %s | %s | %d | %s |" % (k, h, n, " | ".join("%d (%.0f %%)" % (c[x], 100.0 * c[x] / n) if c[x] else "0" for x in CLASSES[:-1])))


def main():
    a = sys.argv[1:]
    if a[0] == "--size":
        return
    if a[0] == "--causes":
        rows = load(a[1])
        half = a[2] if len(a) > 2 else "tune"
        rows = [r for r in rows if r["scen"] not in ("done", "subject") and SUBS[r["id"]]["half"] == half]
        c = collections.Counter()
        for r in rows:
            k = cls(r)
            if k in ("right", "no truth"):
                continue
            key = r["target"].split(".")[0]
            why = (r.get("error") or r.get("why_adjust") or r.get("reason") or "")[:70]
            c[(k, key, r.get("guess", ""), r.get("finder", ""), why)] += 1
        for k, v in c.most_common(45):
            print(v, k)
        return
    if a[0] == "--list":
        for r in load(a[1]):
            if r["scen"] not in ("done", "subject") and SUBS[r["id"]]["half"] == a[2] and cls(r) not in ("right", "no truth"):
                print(r["id"], SUBS[r["id"]]["kind"], r["scen"], r["target"], r.get("place", ""), r.get("view", ""), cls(r), r.get("finder"), r.get("err_root"), r.get("err_mid"), r.get("err_tip"), r.get("other", ""))
        return
    for tag in a:
        rows = load(tag)
        sub = [r for r in rows if r["scen"] == "subject"]
        done = [r for r in rows if r["scen"] == "done"]
        print("\n#### %s: %d characters, %d whole-character failures" % (tag, len(done), len(sub)))
        for part in (("arm", "leg"), ("spine",)):
            name = "/".join(part)
            table([r for r in rows if r["scen"] == "find" and r["target"].split(".")[0] in part], "%s: cursor places and views (nothing built)" % name)
            table([r for r in rows if r["scen"] in ("new", "spine", "handleg") and r["target"].split(".")[0] in part], "%s: builds (new armature, after a spine, into a hand-made-leg armature)" % name)
        print("\nbuilds by scenario:")
        for scen in ("new", "spine", "handleg"):
            for h in ("tune", "hold"):
                c = collections.Counter(cls(r) for r in rows if r["scen"] == scen and SUBS[r["id"]]["half"] == h)
                b = [r for r in rows if r["scen"] == scen and SUBS[r["id"]]["half"] == h and r.get("built")]
                print(" ", scen, h, dict(c), "built", len(b))
        nt = [r for r in rows if r["scen"] == "find" and r.get("outcome") == "no truth"]
        print("no truth (find):", len(nt), "found", sum(1 for r in nt if r.get("found")), "way up", sum(1 for r in nt if r.get("way_up")))
        ms = sorted(r["build_ms"] for r in rows if "build_ms" in r)
        sh = [r["bind_ms"] / max(r["build_ms"], 1) for r in rows if "build_ms" in r]
        if ms:
            print("build ms: median %d, 95th %d, max %d; binding share median %.0f %%" % (ms[len(ms) // 2], ms[int(0.95 * len(ms))], ms[-1], 100 * sorted(sh)[len(sh) // 2]))
        ws = [r for r in rows if r.get("weights") and r["weights"].get("limb_weighted") is not None]
        if ws:
            good = [r for r in ws if cls(r).startswith("right")]
            for label, g in (("all builds", ws), ("builds with right joints", good)):
                if not g:
                    continue
                lw = sorted(r["weights"]["limb_weighted"] for r in g)
                print("weights, %s (%d): limb vertices weighted median %.3f, 5th %.3f; limb under 90%%: %d; other limbs >5%% taken: %d; head >5%% taken: %d" % (
                    label, len(g), lw[len(lw) // 2], lw[int(0.05 * len(lw))], sum(x < 0.9 for x in lw),
                    sum(r["weights"].get("other_limbs_taken", 0) > 0.05 for r in g), sum(r["weights"].get("head_taken", 0) > 0.05 for r in g)))
        tb = collections.Counter(r["error"][:90] for r in rows if r.get("error"))
        print("errors:", sum(tb.values()), dict(tb.most_common(10)))


main()


def oversized(tag):
    """arm and leg drops with truth whose bone chain is more than half as long again as the real limb"""
    def length(p):
        return sum(sum((b[i] - a[i]) ** 2 for i in range(3)) ** 0.5 for a, b in zip(p, p[1:]))
    out = collections.Counter()
    for r in load(tag):
        t = SUBS.get(r.get("id"), {}).get("truth", {}).get(r.get("target", ""))
        if not t or r["scen"] not in ("find", "new", "spine", "handleg") or not r.get("joints"):
            continue
        real = [t["root"], t["mid"]] + ([t["tip"]] if t["tip"] else [])
        have = r["joints"][:len(real)]
        out[(SUBS[r["id"]]["half"], "drops")] += 1
        out[(SUBS[r["id"]]["half"], "over")] += length(have) > 1.5 * length(real)
    for h in ("tune", "hold"):
        print("%s %s: bone chain over 1.5 x the limb in %d of %d (%.0f %%)" % (tag, h, out[(h, "over")], out[(h, "drops")], 100.0 * out[(h, "over")] / max(out[(h, "drops")], 1)))


if len(sys.argv) > 2 and sys.argv[1] == "--size":
    for tag_ in sys.argv[2:]:
        oversized(tag_)
