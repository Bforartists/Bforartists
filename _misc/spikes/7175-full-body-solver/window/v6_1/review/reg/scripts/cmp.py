"""cmp.py <ref dir> <new dir> -> summary per test section. Compares every json in both dirs; leaves: bool/str differ, numbers differ (rel>1e-6), by section (first path component(s))."""
import json, sys, os, glob, collections, re
def flat(o, p=""):
    if isinstance(o, dict):
        for k, v in o.items(): yield from flat(v, p + "/" + str(k))
    elif isinstance(o, list):
        for i, v in enumerate(o): yield from flat(v, p + "[%d]" % i)
    else: yield p, o
def load(d):
    out = {}
    for f in sorted(glob.glob(os.path.join(d, "*.json"))):
        n = os.path.basename(f)
        if n.startswith(("plain_map", "auto_map")): continue
        try:
            for k, v in flat(json.load(open(f))): out[n + ":" + k] = v
        except Exception as e: out[n + ":ERR"] = repr(e)
    return out
def sec(k):
    f, p = k.split(":", 1); m = re.match(r"/([^/\[]+)", p); return f.replace(".json", "") + "/" + (m.group(1) if m else "")
def cmp(a, b):
    ra, rb = load(a), load(b); S = collections.OrderedDict()
    def g(s):
        return S.setdefault(s, dict(n=0, bs=[], num=[], miss=0, extra=0))
    for k, v in ra.items():
        s = g(sec(k)); s["n"] += 1
        if k not in rb: s["miss"] += 1; continue
        w = rb[k]
        if isinstance(v, (bool, str)) or isinstance(w, (bool, str)):
            if v != w: s["bs"].append((k, v, w))
        elif isinstance(v, (int, float)) and isinstance(w, (int, float)):
            if abs(v - w) > max(1e-6, 1e-6 * abs(v)): s["num"].append((k, v, w, abs(v - w)))
        elif v != w: s["bs"].append((k, v, w))
    for k in rb:
        if k not in ra: g(sec(k))["extra"] += 1
    return S, len(ra), len(rb)
if __name__ == "__main__":
    S, na, nb = cmp(sys.argv[1], sys.argv[2]); print("leaves ref %d new %d" % (na, nb))
    for s, d in S.items():
        if d["bs"] or d["num"] or d["miss"] or d["extra"]:
            mx = max((x[3] for x in d["num"]), default=0)
            print("%-45s n=%d bs=%d num=%d maxabs=%.4g miss=%d extra=%d" % (s, d["n"], len(d["bs"]), len(d["num"]), mx, d["miss"], d["extra"]))
