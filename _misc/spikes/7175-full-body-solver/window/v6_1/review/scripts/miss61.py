"""REVIEW v6.1, finding 8: a hold that cannot be met (tentacle, a second contact on the tip 3..11, the base moved at 12): is it said? -- <out>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]
G = rv.init("tentacle", OUT); C, R, S, PW = G["C"], G["R"], G["S"], G["PW"]
import puppet_v61_live as LIVE
tip = S.names[-1]; base = S.names[0]; fwd = np.array(R.fwd, float)
rv.autokey(True); rv.at(3); rv.toggle(tip); rv.at(12); rv.drag(base, fwd * 0.03, ak=True); rv.toggle(tip); rv.autokey(False); PW.tool_sync()
rv.at(3); pl = rv.Pw()[S.N - 1].copy(); rows = []
for k in range(0, 4 * 8 + 1):
    f = 3 + 0.25 * k; rv.at(f); e = float(np.linalg.norm(rv.Pw()[S.N - 1] - pl) * 1e3); txt = LIVE.overlay_line(C)[0]
    rows.append((f, round(e, 2), txt))
res = dict(contacts=[(c["jn"], c["a"], c["e"]) for c in C.contacts.holding()], worst=max(rows, key=lambda r: r[1]), said_where_over_1mm=sum(1 for r in rows if r[1] > 1.0 and "misses" in r[2]), frames_over_1mm=sum(1 for r in rows if r[1] > 1.0), rows=rows)
rv.log("MISS", json.dumps({k: v for k, v in res.items() if k != "rows"})); rv.dumpj("miss61.json", res)
