"""summ.py <LABEL> [REGROOT] : per test script: runs, checks, failed (from result_*.json and from RV *_RESULT lines in logs). Prints a table + every failed check name."""
import sys, os, re, glob, json, collections
LB = sys.argv[1]; R = sys.argv[2] if len(sys.argv) > 2 else (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/review/reg")
rows = collections.OrderedDict(); fails = []
for lg in sorted(glob.glob("%s/logs/%s/*.log" % (R, LB))):
    tag = os.path.basename(lg)[:-4]; txt = open(lg, errors="replace").read()
    tb = "Traceback" in txt
    res = re.findall(r"RV (\w+_RESULT) (.*)", txt)
    jj = glob.glob("%s/out/%s/%s/result_*.json" % (R, LB, tag))
    fam = re.sub(r"_(plain|rigify|steps|tentacle|tent|sparse|ak|noak).*$", "", re.sub(r"^(p6\d_[a-z]+)_.*", r"\1", tag))
    fam = re.match(r"(p6\d_[a-z0-9]+)", tag)
    fam = fam.group(1) if fam else tag
    for kind, line in res:
        m = re.search(r"(\d+) checks, (\d+) failed(.*)", line); s = re.search(r"(\d+) of (\d+) skin", line)
        if m: n, f = int(m.group(1)), int(m.group(2)); rows.setdefault(fam, []).append((tag, n, f, tb)); (f and fails.append((tag, m.group(3)[:300])))
        elif s: rows.setdefault(fam, []).append((tag, int(s.group(2)), int(s.group(2)) - int(s.group(1)), tb))
        else: rows.setdefault(fam, []).append((tag, 0, 0, tb))
    for p in jj:
        try: d = json.load(open(p))
        except Exception: continue
        n = len(d["results"]); f = d["failed"]; rows.setdefault(fam, []).append((tag + ":" + d.get("name", "")[:30], n, len(f), tb)); [fails.append((tag, x)) for x in f]
    if not res and not jj: rows.setdefault(fam + "(info only)", []).append((tag, 0, 0, tb))
tot = [0, 0]
for fam, rs in rows.items():
    n = sum(r[1] for r in rs); f = sum(r[2] for r in rs); tot[0] += n; tot[1] += f
    print("%-26s logs %3d checks %5d failed %3d traceback-in-log %d" % (fam, len(rs), n, f, sum(1 for r in rs if r[3])))
print("TOTAL checks %d failed %d" % tuple(tot))
for t, x in fails: print("FAIL", t, x)
