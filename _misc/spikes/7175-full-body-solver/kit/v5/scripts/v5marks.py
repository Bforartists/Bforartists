"""every line that differs from the 4.1 kit (added or changed) in v5 files must carry the marker V5 (or sit in a block opened by a line that does, inside a V5 docstring or continuation).
usage: v5marks.py <v5 code dir> -> prints unmarked changed lines per file"""
import difflib, sys, os
V41 = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v4_1/code/"); C = sys.argv[1].rstrip("/") + "/"
bad = 0
BASEF = {"solver/solve_puppet.py": "solver/solve_gen.py"}
for f in ("puppet.py", "rig_tests.py", "check_map.py", "run_headless.py", "run_bfa.sh", "solver/solve_puppet.py"):
    a = open(V41 + BASEF.get(f, f), encoding="utf-8").read().splitlines()
    b = open(C + f, encoding="utf-8").read().splitlines()
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False); un = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("replace", "insert"):
            blk = b[j1:j2]
            for k, l in enumerate(blk):
                if l.strip() == "" or "V5" in l: continue
                un.append((j1 + k + 1, l.strip()[:110]))
    print("%-22s changed-and-unmarked lines: %d" % (f, len(un)))
    for n, l in un[:200]: print("   %5d  %s" % (n, l))
    bad += len(un)
print("TOTAL unmarked", bad)
