"""every line of v5_3/code that is new or changed against v5_2/code must carry V53 (difflib, line based). usage: python marks.py"""
import difflib, sys
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/puppet-round/")
for f in ("puppet.py", "solver/solve_puppet.py"):
    a = open(W + "v5_2/code/" + f, encoding="utf-8").read().splitlines(); b = open(W + "v5_3/code/" + f, encoding="utf-8").read().splitlines()
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False); new = []; rem = 0
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op in ("replace", "insert"): new += list(range(j1, j2))
        if op in ("replace", "delete"): rem += i2 - i1
    un = [j for j in new if "V53" not in b[j]]
    code_un = [j for j in un if b[j].strip() and not b[j].strip().startswith("#") and not b[j].strip().startswith(('"', "'"))]
    print(f, "changed/new lines", len(new), "removed", rem, "without V53:", len(un), "of them code:", len(code_un))
    for j in un[:40]: print("   %5d: %s" % (j + 1, b[j][:160]))
