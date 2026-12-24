# What it is: does the ring solve really converge? Its residual is thrown away by the method (#7356 review). Wraps the
#   solver to read iterations, residual and the sign the solver stops on. Must never: save files.
# usage: silent.py <final|patched> <case> [joints or "all rings"]
import os, sys
REV = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); FINAL = os.path.dirname(REV); a = sys.argv[sys.argv.index("--") + 1:]
sys.path.insert(0, os.path.join(FINAL, "methods") if a[0] == "final" else os.path.join(FINAL, "methods")); import controls, vh_solve, vh_ring, volume_weights as VW
sys.path.insert(1, os.path.join(FINAL, "..", "bench")); sys.path.insert(2, os.path.join(FINAL, "tests"))
import numpy as np
from benchlib import cases as C
import worker_shim
log = []; real = vh_solve.pcg
def pcg(levels, b, x0, tol, maxit, precond):
    x, it, res = real(levels, b, x0, tol, maxit, precond)
    r = b - levels[0].apply(x); err = np.abs(r / levels[0].diag).max(0)
    log.append((it.copy(), err, tol, [l.n for l in levels], levels[-1].inv is not None)); return x, it, res
vh_solve.pcg = pcg
arm, ms = worker_shim.scene(C.load(a[1])); s = controls.Session(ms, arm, VW.DEFAULTS); F0, R0, w0 = s.field.copy(), list(s.radii), s.weights()
def show(label):
    it = np.concatenate([l[0] for l in log]); er = np.concatenate([l[1] for l in log]); tol = log[0][2]; w = s.weights()
    print("%-44s bones %2d, stopped unsolved %2d (0 rounds: %2d), true residual %.2g (wanted %.0e), levels %s dense %s | points moved over 0.1: %d of %d, largest %.3f" % (label, len(it), (er > 2 * tol).sum(), ((er > 2 * tol) & (it == 0)).sum(), er.max(), tol, log[0][3], log[0][4], (np.abs(w - w0).sum(1)/2 > .1).sum(), len(w), np.abs(w-w0).max()), flush=True); log.clear(); return w
log.clear()
for f in (1.5, 2., .5):
    s.field, s.radii = F0.copy(), [f * r for r in R0]; s.resolve(); x = show("%s all rings x%g, warm" % (a[1], f))
    s.field, s.radii = F0.copy(), [f * r for r in R0]; s.resolve(warm=False); y = show("%s all rings x%g, from zero" % (a[1], f)); print("    warm against from zero: largest %.3f" % np.abs(x - y).max())
for n in (a[2].split(",") if len(a) > 2 else []):
    for f in (2., .5):
        s.field, s.radii = F0.copy(), list(R0); j = next((q for q in s.joints if q["name"] == n), None)
        if j is None: print("no joint", n); break
        s.drag(n, f * j["body"], write=False); show("%s drag %s x%g" % (a[1], n, f))
