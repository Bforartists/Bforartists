import sys, json
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/scripts"))
import tl, numpy as np
A = sys.argv[sys.argv.index("--") + 1:]
subj = A[0]
G = tl.init(subj)
S = G["S"]; MM = G["MM"]
print("map frame", G["map"]["_frame_info"], "height", G["R"].height, "N", S.N)
reset = tl.reset
tip = G["tips"][0]; root = 0
reset(); P = tl.pos(); L = float(sum(G["SEG0"]))
print("L", L, "tip", tl.jn(tip))
a = P[tip]; tgt = a + np.array([0, 0.5 * L, 0.2 * L]) if abs(P[tip][0]) > 0.1 else a + np.array([0.3 * L, 0, 0.3 * L])
rng = np.random.default_rng(1)
ev = tl.hand_events(a, [tgt], rng)
rec = tl.run_drag(tip, ev, pins=tl.pins_of([(root, "both")]), pins_ok=None) if False else tl.run_drag(tip, ev, pins=tl.pins_of([(root, "both")]))
sm = tl.summarize(rec, [root])
print(json.dumps({k: v for k, v in sm.items() if k not in ("pop_list", "stills")}, default=str))
print(json.dumps(tl.end_profile(rec)))
