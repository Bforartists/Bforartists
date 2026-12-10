"""Puts the marker V5 on every line of the final code that differs from its baseline (the 4.1 kit; for solver/solve_puppet.py the v3 solver file) and has no marker yet.
A line inside a multi-line string gets " V5" at its end; any other line gets "  # V5". usage: mark_v5.py <code dir>"""
import difflib, io, os, sys, tokenize
V41 = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v4_1/code/"); C = sys.argv[1].rstrip("/") + "/"
BASE = {"puppet.py": V41 + "puppet.py", "rig_tests.py": V41 + "rig_tests.py", "check_map.py": V41 + "check_map.py", "run_headless.py": V41 + "run_headless.py", "run_bfa.sh": V41 + "run_bfa.sh",
        "solver/solve_puppet.py": V41 + "solver/solve_gen.py"}
tot = 0
for f, base in BASE.items():
    a = open(base, encoding="utf-8").read().splitlines(); src = open(C + f, encoding="utf-8").read(); b = src.splitlines()
    strs = []
    if f.endswith(".py"):
        for t in tokenize.generate_tokens(io.StringIO(src).readline):
            if t.type == tokenize.STRING and t.end[0] > t.start[0]: strs.append((t.start[0], t.end[0]))
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False); n = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag not in ("replace", "insert"): continue
        for k in range(j1, j2):
            l = b[k]
            if l.strip() == "" or "V5" in l: continue
            ln = k + 1
            inside = any(s0 <= ln < s1 for s0, s1 in strs)
            if l.lstrip().startswith("#"): b[k] = l + " V5"
            elif f.endswith(".sh"): b[k] = l + "  # V5"
            elif inside: b[k] = l + " V5"
            else: b[k] = l + "  # V5"
            n += 1
    open(C + f, "w", encoding="utf-8", newline="\n").write("\n".join(b) + ("\n" if src.endswith("\n") else ""))
    print(f, "marked", n); tot += n
print("total", tot)
