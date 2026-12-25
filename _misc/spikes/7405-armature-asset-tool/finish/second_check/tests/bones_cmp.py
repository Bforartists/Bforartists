# SPDX-License-Identifier: GPL-2.0-or-later
import json, sys
fs = [json.load(open(f)) for f in sys.argv[1:]]
a = fs[0]
for b in fs[1:]:
    ks = set(a["rigs"]) | set(b["rigs"]); n = 0; w = 0.0; ex = 0
    for k in ks:
        x, y = a["rigs"][k], b["rigs"][k]
        assert set(x["m"]) == set(y["m"]), k
        for m in x["m"]:
            n += 1; d = max(abs(p - q) for p, q in zip(x["m"][m], y["m"][m])); w = max(w, d); ex += d == 0
    print(a["v"], "/", b["v"], "add-on", a["addon"], b["addon"], "rigs", len(ks), "matrices", n, "bit-equal", ex, "worst", w, "collections equal", all(a["rigs"][k]["c"] == b["rigs"][k]["c"] for k in ks),
          "marked", sum(v[2] for r in b["rigs"].values() for v in r["c"].values()), "invalid drivers", sum(len(r["bad"]) for r in b["rigs"].values()))
