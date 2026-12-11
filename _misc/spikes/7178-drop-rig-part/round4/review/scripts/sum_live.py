# SPDX-License-Identifier: GPL-2.0-or-later
"""Review helper: prints the checks of the builder's live result files (read only). Plain Python, no Bforartists."""
import json, os, sys, glob
d = sys.argv[1]
for f in sorted(glob.glob(os.path.join(d, "*.json"))):
    j = json.load(open(f))
    print("==", os.path.basename(f), "all_ok=", j.get("all_ok"), "err=", str(j.get("error", ""))[:200])
    for c in j.get("checks", []):
        kw = {k: v for k, v in c.items() if k not in ("name", "ok")}
        print("  ", "PASS" if c["ok"] else "FAIL", c["name"], json.dumps(kw, default=str)[:300])
