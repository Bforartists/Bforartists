import sys, os; sys.path.insert(0,'.')
import orders as O
exec(open('hand.py').read().split("for v in")[0])
for v in ("base","rel","relw"):
    t=O.load(v); print("#### table",v, "(rigs:", O.RIGN, ")")
    for n,o in cands.items():
        r=O.score(t,o.split(",")); print("  %-55s"%n, [r[k] for k in O.RIGN], O.tot(r), "held", O.tot(r,O.RIGN[3:]))
