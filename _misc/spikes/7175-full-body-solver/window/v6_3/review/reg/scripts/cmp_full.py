import json, sys, re, collections
def flat(o, p=""):
    if isinstance(o, dict):
        for k, v in o.items(): yield from flat(v, p + "/" + str(k))
    elif isinstance(o, list):
        for i, v in enumerate(o): yield from flat(v, p + "[%d]" % i)
    else: yield p, o
def isnum(x): return isinstance(x, (int, float)) and not isinstance(x, bool)
def clock(sec):
    m = re.match(r"(\d+)", sec); n = int(m.group(1)) if m else -1
    return (11 <= n <= 17) or sec.startswith("3b") or n == 19 or "step_ms" in sec
def mmleaf(k): return bool(re.search(r"mm", k)) 
def timeleaf(k): return bool(re.search(r"(_ms|ms_|\bms\b|time|_s\b|seconds)", k.split("/",2)[-1]))
a, b = (dict(flat(json.load(open(f)))) for f in sys.argv[1:3])
print("leaves A=%d B=%d common=%d onlyA=%d onlyB=%d" % (len(a), len(b), len(set(a)&set(b)), len(set(a)-set(b)), len(set(b)-set(a))))
bs = [(k, a[k], b[k]) for k in a if k in b and not (isnum(a[k]) and isnum(b[k])) and a[k] != b[k]]
bsd = [x for x in bs if not clock(x[0].split("/")[1])]
print("bool/str leaves differing: %d (deterministic sections: %d)" % (len(bs), len(bsd)))
for k, x, y in bsd[:15]: print("   DET", k, repr(x)[:60], "->", repr(y)[:60])
sec = collections.defaultdict(lambda: dict(n=0, mx=0.0, mxk="", mmx=0.0, mmk="", nt=0, tmx=0.0))
for k in a:
    if k in b and isnum(a[k]) and isnum(b[k]):
        s = k.split("/")[1]; d = abs(a[k]-b[k]); e = sec[s]
        if d > max(1e-6, 1e-6*abs(a[k])): e["n"] += 1
        if timeleaf(k) and not mmleaf(k): e["tmx"] = max(e["tmx"], d); e["nt"] += 1; continue
        if d > e["mx"]: e["mx"] = d; e["mxk"] = k
        if mmleaf(k) and d > e["mmx"]: e["mmx"] = d; e["mmk"] = k
print("%-40s %-5s %5s %12s %12s %10s" % ("section", "class", "ndiff", "max_any_nontime", "max_mmleaf", "max_timeleaf"))
for s in sorted(sec, key=lambda z: (int(re.match(r"\d+", z).group()), z)):
    e = sec[s]; c = "CLOCK" if clock(s) else "det"
    flag = " <<< >0.1mm" if (c == "det" and e["mmx"] > 0.1) else ""
    print("%-40s %-5s %5d %12.5g %12.5g %10.4g%s" % (s[:40], c, e["n"], e["mx"], e["mmx"], e["tmx"], flag))
    if c == "det" and e["mmx"] > 0.1: print("      worst mm leaf:", e["mmk"][:140])
    if c == "det" and e["mx"] > 0.1 and e["mxk"] != e["mmk"]: print("      worst nontime leaf:", e["mxk"][:140], )
