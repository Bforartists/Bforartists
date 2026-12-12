# RK1: permm.py <off> <cfg> [...]  per-step maxima NORMALISED to the mouse travel of the step (a step that shows two merged mouse events moved the mouse 20 mm): head / free hand / free foot movement per 10 mm of mouse,
# largest over the pull, and over the first 20 mouse events after the limit; better / worse against OFF with the 3 mm tolerance of the review (24 scored pulls)
import sys, json, numpy as np; sys.path.insert(0, "scripts"); import sum2
off = sys.argv[1] if len(sys.argv) > 1 else None
def norm(r):
    ev = np.array(r["ev_k"]); dk = np.maximum(np.diff(np.concatenate([[-1], ev])), 1); L = r["limit_step"] or 0; evL = ev[L - 1] if L > 0 else 0
    out = {}
    for k, v in r["watch"].items():
        s = np.array(v["step"]) / dk[:len(v["step"])]; e = ev[:len(s)]
        out[k] = (float(s.max()), float(s[(e > evL) & (e <= evL + 20)].max()) if np.any((e > evL) & (e <= evL + 20)) else 0.0)
    head = out["HeadTop"]; hand = max([out[k] for k in out if "Hand" in k], default=(0.0, 0.0))
    return dict(head=head[0], hand=hand[0], head20=head[1], hand20=hand[1])
if __name__ == "__main__":
  B = {rg: sum2.load(off, rg) for rg in ("plain", "rigify")}
  for c in sys.argv[2:]:
      C = {rg: sum2.load(c, rg) for rg in ("plain", "rigify")}; t = {k: [0, 0] for k in ("head", "hand", "head20", "hand20")}; mx = 0.0; rows = []
      for rg in B:
          for n, b in B[rg].items():
              if n.startswith("spine") or n == "shin_out": continue
              nb = norm(b); nx = norm(C[rg][n]); mx = max(mx, nx["head"], nx["hand"])
              for k in t:
                  if nx[k] < nb[k] - 3: t[k][0] += 1
                  elif nx[k] > nb[k] + 3: t[k][1] += 1
              rows.append("%s.%-14s head %5.1f -> %5.1f  hand %5.1f -> %5.1f  | first 20 events after the limit: head %5.1f -> %5.1f  hand %5.1f -> %5.1f" % (rg[0], n, nb["head"], nx["head"], nb["hand"], nx["hand"], nb["head20"], nx["head20"], nb["hand20"], nx["hand20"]))
      print("%-10s per 10 mm of mouse: " % c + " ".join("%s %d/%d" % (k, *v) for k, v in t.items()) + " | largest head/hand per 10 mm %.0f" % mx)
      if "-v" in sys.argv[2:]: pass
      if len(sys.argv) == 3: print("\n".join(rows))
