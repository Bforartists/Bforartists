"""REVIEW: where the Python inner solve spends its time (outside Bforartists, Bforartists' Python). cProfile over one pass of a recording, plus a plain timing
of the pure linear algebra each iteration needs (A = J^T J, b = J^T e, solve) at that size, to see how much of a call is maths and how much is interpreter overhead.
usage: python pyprof.py <file.nsd> <out.txt>"""
import sys, os, io, time, cProfile, pstats, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
sys.path.insert(0, os.environ["NS_WORK"] + "/scripts"); sys.path.insert(0, os.environ["PUPPET_CODE"] + "/solver")
from rnsd import read_nsd
import nspack, solve_puppet as SP
from skel_gen import SkelGen
f, outp = sys.argv[1], sys.argv[2]
recs = read_nsd(f); nspack.set_globals(SP, recs[0][1]); skels = {int(d["sid"]): nspack.build_skeleton(SkelGen, d) for k, d in recs if k == 1}
calls = [d for k, d in recs if k == 2 and "unsupported" not in d]
built = [(nspack.build_solver(SP, skels[int(d["sid"])], d),) + nspack.build_args(SP, d) for d in calls]
for s, a, k in built: s.solve(*a, **k)   # warm
t0 = time.perf_counter(); its = 0
for s, a, k in built: its += s.solve(*a, **k).iters
tt = time.perf_counter() - t0
pr = cProfile.Profile(); pr.enable()
for s, a, k in built: s.solve(*a, **k)
pr.disable(); st = io.StringIO(); pstats.Stats(pr, stream=st).sort_stats("tottime").print_stats(30)
# pure maths at this size: rows ~ 3*(tasks+orient+springs) and nd columns
nd = built[0][0].ndof; rows = 3 * 40; J = np.random.rand(rows, nd); e = np.random.rand(rows); n = 3000
t1 = time.perf_counter()
for _ in range(n):
    A = J.T @ J + 0.01 * np.eye(nd); b = J.T @ e; d = np.linalg.solve(A, b)
tm = (time.perf_counter() - t1) / n
with open(outp, "w") as fo:
    fo.write(f"file {f}\ncalls {len(built)} iterations {its} wall {tt*1e3:.1f} ms -> {tt/len(built)*1e6:.0f} us/call, {tt/its*1e6:.0f} us/iteration\n")
    fo.write(f"pure maths per iteration at nd={nd}, rows={rows} (J^T J, J^T e, solve; numpy): {tm*1e6:.1f} us = {100*tm/(tt/its):.1f} % of a Python iteration\n\n")
    fo.write(st.getvalue())
print(open(outp).read()[:3000])
