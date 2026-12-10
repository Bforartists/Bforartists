"""V52: lists (and with --fix marks) the lines that differ from the v5 code and carry no V52 marker. Lines inside a multi line string count as marked when the string contains V52 anywhere."""
import sys, difflib, io, tokenize
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/puppet-round/"); fix = "--fix" in sys.argv
tot = 0
for f in ("code/puppet.py", "code/solver/solve_puppet.py"):
    a = open(W + "v5_2/" + f, newline="").read().split("\n"); b = open(W + "v5_3/" + f, newline="").read().split("\n")
    ml = {}                                    # line -> (start, end) of the multi line string it is in
    for tok in tokenize.generate_tokens(io.StringIO("\n".join(b)).readline):
        if tok.type == tokenize.STRING and tok.start[0] != tok.end[0]:
            txt = tok.string
            for ln in range(tok.start[0], tok.end[0] + 1): ml[ln] = ("V53" in txt)
    miss = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag in ("replace", "insert"):
            for j in range(j1, j2):
                line = b[j]
                if not line.strip() or "V53" in line: continue
                if (j + 1) in ml:
                    if ml[j + 1]: continue
                miss.append(j)
    print(f, "unmarked changed lines:", len(miss)); tot += len(miss)
    if fix:
        for j in miss:
            if (j + 1) in ml and not ml[j + 1]: print("  inside a string, not fixed:", j + 1, b[j][:80]); continue
            st = b[j].rstrip(); b[j] = st + ("  # V52" if not st.lstrip().startswith("#") else " V52")
        open(W + "v5_3/" + f, "w", newline="").write("\n".join(b))
    else:
        for j in miss[:12]: print("   ", j + 1, b[j][:110])
print("TOTAL", tot)
