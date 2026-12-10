"""Exclusive-time instrumentation of the puppet kit (class level wrappers, no kit file is changed).
Categories: solver_inner (PuppetSolver.solve), staged (PuppetStaged.solve without the inner solves), read (rig reads), write (rig writes), eval (Blender depsgraph update)."""
import time, functools, collections
pc = time.perf_counter
ACC = collections.defaultdict(float); CNT = collections.defaultdict(int); STACK = []


def reset():
    ACC.clear(); CNT.clear()


def snapshot():
    return dict(ACC), dict(CNT)


def wrap(owner, name, cat):
    f = getattr(owner, name)
    if getattr(f, "_instr", False): return

    @functools.wraps(f)
    def w(*a, **k):
        t = pc()
        if STACK: ACC[STACK[-1][0]] += t - STACK[-1][1]
        STACK.append([cat, t]); CNT[cat] += 1
        try: return f(*a, **k)
        finally:
            t2 = pc(); ACC[cat] += t2 - STACK[-1][1]; STACK.pop()
            if STACK: STACK[-1][1] = t2
    w._instr = True; w._orig = f
    setattr(owner, name, w)


class VLProxy:
    def __init__(self, vl): self._vl = vl
    def update(self):
        t = pc()
        if STACK: ACC[STACK[-1][0]] += t - STACK[-1][1]
        STACK.append(["eval", t]); CNT["eval"] += 1
        try: return self._vl.update()
        finally:
            t2 = pc(); ACC["eval"] += t2 - STACK[-1][1]; STACK.pop()
            if STACK: STACK[-1][1] = t2
    def __getattr__(self, n): return getattr(self._vl, n)


def install(pp, SP):
    wrap(SP.PuppetSolver, "solve", "solver_inner")
    wrap(SP.PuppetStaged, "solve", "staged")
    for n in ("joint_world", "read_pose", "snapshot", "state_key", "channel_value", "translate_residual"): wrap(pp.Rig, n, "read")
    wrap(pp.Rig, "write", "write")
    orig_rebind = pp.Rig.rebind
    if not getattr(orig_rebind, "_instr", False):
        def rebind(self):
            orig_rebind(self)
            if not isinstance(self.vl, VLProxy): self.vl = VLProxy(self.vl)
        rebind._instr = True; pp.Rig.rebind = rebind


def proxy_rig(R):
    if not isinstance(R.vl, VLProxy): R.vl = VLProxy(R.vl)


def pct(v, q):
    import numpy as np
    v = np.asarray(v, float); return float(np.percentile(v, q)) if v.size else 0.0
