"""Runs the round's own measuring scripts (their judging code unchanged) with the results written into this folder, and notes per drop which joints are asked.
run.sh <add-on> - measure.py <tune|holdout|ten|c21> <tag>"""
import sys, os, re
sys.dont_write_bytecode = True
SET, TAG = sys.argv[-2:]
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = os.path.dirname(os.path.dirname(H))
OUT = os.path.join(H, "out", TAG)
os.makedirs(OUT, exist_ok=True)
sys.path[:0] = [os.path.join(W, "tests"), os.path.join(W, "check21")]
if SET in ("tune", "holdout"):
    f = os.path.join(W, "tests", "real.py")
    sys.argv = [f, "--", TAG, SET]
    s = open(f, encoding="utf-8").read()
    s = s.replace('os.path.join(os.path.dirname(HERE), "results")', repr(OUT)).replace('os.path.join(os.path.dirname(HERE), "results", ', 'os.path.join(%r, ' % OUT)
    s = s.replace('r.update(result="ask" if ask else "ok", joints_good', 'r.update(asked=list(ask), label=m["comp"] and list(m["chosen"]), result="ask" if ask else "ok", joints_good')
else:
    f = os.path.join(W, "hold_script", "measure.py")
    sys.argv = [f, "--", TAG]
    s = open(f, encoding="utf-8").read()
    s = s.replace('os.path.join(HERE, "results")', repr(OUT)).replace('os.path.join(HERE, "results", TAG + ".json")', repr(os.path.join(OUT, "ten.json")))
    s = s.replace('r.update(result="ask" if ask else "ok", good', 'r.update(asked=list(m["ask"]), errs=[round(x * 100, 1) for x in e], result="ask" if ask else "ok", good')
assert OUT.replace("\\", "\\\\") in s
exec(compile(s, f, "exec"), dict(__name__="__main__", __file__=f))
