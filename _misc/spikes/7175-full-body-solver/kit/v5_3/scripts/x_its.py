# iteration statistics: per solve call the sum of iterations (X + F), for the drags of the selected tasks; goes with tasks via extra=
import solve_puppet as SPm
ITS = []
_o = SPm.PuppetStaged.solve
def _solve(self, *a, **k):
    t0 = time.perf_counter(); p = _o(self, *a, **k); ITS.append((p.iters, (time.perf_counter() - t0) * 1e3, bool(self.complete))); return p
SPm.PuppetStaged.solve = _solve
_t = t_tasks
def t_tasks2():
    _t(); a = np.array([x[0] for x in ITS]); ms = np.array([x[1] for x in ITS]); c = np.array([x[2] for x in ITS])
    log("ITS n %d mean %.2f p50 %.0f p95 %.0f max %d | ms mean %.2f p95 %.1f max %.1f | incomplete %d" % (len(a), a.mean(), np.percentile(a, 50), np.percentile(a, 95), a.max(), ms.mean(), np.percentile(ms, 95), ms.max(), (~c).sum()))
T.update(tasks=t_tasks2)
