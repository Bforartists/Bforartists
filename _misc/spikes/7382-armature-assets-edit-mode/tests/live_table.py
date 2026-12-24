# SPDX-License-Identifier: GPL-2.0-or-later
"""Prints the live table (markdown) from results/live/*.json: per test and backend, checks passed / total, all_ok, the failed checks. Plain Python, no Blender."""
import json, glob, os, sys
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rows = {}
for f in sorted(glob.glob(os.path.join(W, "results", "live", "*.json"))):
    d = json.load(open(f))
    tag, be = d["tag"], d["backend"]
    rows.setdefault(tag, {})[be] = d
new = ("a4", "a4b", "a1", "a2", "a3", "a5", "a6", "a8_1080", "a8_1500")
order = [t for t in new if t in rows] + [t for t in sorted(rows) if t not in new]
print("| test | OpenGL | Vulkan |")
print("|---|---|---|")
for t in order:
    cells = []
    for be in ("opengl", "vulkan"):
        d = rows[t].get(be)
        if d is None:
            cells.append("not run")
            continue
        ok = sum(1 for c in d["checks"] if c["ok"])
        cells.append("%s %d/%d" % ("pass" if d.get("all_ok") else "FAIL", ok, len(d["checks"])))
    print("| %s | %s | %s |" % (t, cells[0], cells[1]))
fails = []
for t in order:
    for be, d in rows[t].items():
        for c in d["checks"]:
            if not c["ok"]:
                fails.append((t, be, c["name"]))
        if "error" in d:
            fails.append((t, be, "ERROR " + d["error"][:100].replace("\n", " ")))
print()
print("failed checks:", fails if fails else "none")
