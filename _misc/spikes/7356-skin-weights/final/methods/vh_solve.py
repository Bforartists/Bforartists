# What it is: "Volume Weights" prototype, part 3: own solver for the steady-state heat balance (issue #7356).
# Must never: derive weights from distances through the cubes, or depend on anything beyond numpy.
"""Laplace balance on the cube graph with fixed source cubes.

All bones fix the same set of cubes, only the values differ. So there is ONE matrix and
one preconditioner, and each bone is just another right hand side. Columns are solved
in batches with preconditioned conjugate gradients. The preconditioner is either the
diagonal ("jacobi") or a multigrid V-cycle over 2x2x2 blocks of cubes ("multigrid").
"""
import numpy as np
from concurrent.futures import ThreadPoolExecutor

OMEGA = 0.8          # damping of the Jacobi smoother
OVERCORRECT = 1.8    # block-constant coarse corrections come out about half size
COARSEST = 1500


class Level:
    def __init__(self, ijk, nb, w, diag):
        self.ijk, self.n = ijk, len(ijk)
        self.nb = [nb[:, d].copy() for d in range(6)]
        self.w = [w[:, d:d + 1].astype(np.float32) for d in range(6)]
        self.diag = diag.astype(np.float32)[:, None]
        self.children = self.parent = self.inv = None

    def apply(self, x):
        xp = np.concatenate([x, np.zeros((1, x.shape[1]), x.dtype)])
        y = self.diag * x
        for nb, w in zip(self.nb, self.w):
            t = np.take(xp, nb, axis=0)
            t *= w
            y -= t
        return y

    def nbytes(self):
        return self.n * (6 * 8 + 6 * 4 + 4 + 3 * 8)


def system(cubes, fixed, val, heated, ties=None):
    """Matrix over the free heated cubes, and a builder for the right hand sides of some bones."""
    free = heated.copy()
    free[fixed] = False
    nodes = np.flatnonzero(free)
    m = len(nodes)
    new = np.full(cubes.n + 1, m)
    new[nodes] = np.arange(m)
    fix_row = np.full(cubes.n + 1, -1)
    fix_row[fixed] = np.arange(len(fixed))
    nb_old, w = cubes.nb[nodes], cubes.w[nodes]
    diag = w.sum(1)
    if ties:                       # a tie is one more link, from the cube to its bone
        ties = [(new[n], s) for n, s in ties]
        ties = [(n[n < m], s[n < m]) for n, s in ties]
        for n, s in ties:
            diag[n] += s
    links = []
    for d in range(6):
        r = fix_row[nb_old[:, d]]
        sel = np.flatnonzero((r >= 0) & (w[:, d] > 0))
        links.append((sel, r[sel], w[sel, d:d + 1]))

    def rhs(bones):
        b = np.zeros((m, val[:, bones].shape[1]), np.float32)
        for sel, row, lw in links:
            b[sel] += lw * val[row][:, bones]
        if ties:
            for col, (n, s) in enumerate(ties[bones]):
                b[n, col] += s
        return b
    nb = new[nb_old]
    w = np.where(nb < m, w, 0)
    return nodes, Level(cubes.ijk[nodes], nb, w, diag), rhs


def coarsen(fine):
    """Galerkin operator for block-constant transfer: sum the fine links between blocks."""
    ijk = fine.ijk // 2
    dims = ijk.max(0) + 3
    key = (ijk[:, 0] * dims[1] + ijk[:, 1]) * dims[2] + ijk[:, 2]
    keys, first, parent = np.unique(key, return_index=True, return_inverse=True)
    m = len(keys)
    cijk = ijk[first]
    diag = np.bincount(parent, fine.diag[:, 0], m)
    nb = np.full((m, 6), m, np.int64)
    w = np.zeros((m, 6))
    for d in range(6):
        j, fw = fine.nb[d], fine.w[d][:, 0]
        live = np.flatnonzero((j < fine.n) & (fw > 0))
        a, b = parent[live], parent[j[live]]
        same = a == b
        diag -= np.bincount(a[same], fw[live][same], m)
        w[:, d] = np.bincount(a[~same], fw[live][~same], m)
        nb[a[~same], d] = b[~same]
    level = Level(cijk, nb, w, diag)
    order = np.argsort(parent, kind="stable")
    count = np.bincount(parent, minlength=m)
    children = np.full((m, count.max()), fine.n)
    slot = np.arange(fine.n) - np.repeat(np.cumsum(count) - count, count)
    children[parent[order], slot] = order
    fine.parent, fine.children = parent, [children[:, i].copy() for i in range(children.shape[1])]
    return level


def hierarchy(top, coarsest=None):
    """coarsest: stop coarsening below this many cubes. An argument, so that no caller changes it for others."""
    levels = [top]
    while levels[-1].n > (coarsest or COARSEST) and len(levels) < 10:
        nxt = coarsen(levels[-1])
        if nxt.n >= levels[-1].n:
            break
        levels.append(nxt)
    last = levels[-1]
    if last.n <= 6000:
        a = np.diag(last.diag[:, 0].astype(np.float64))
        for d in range(6):
            sel = np.flatnonzero(last.nb[d] < last.n)
            np.add.at(a, (sel, last.nb[d][sel]), -last.w[d][sel, 0])
        last.inv = np.linalg.inv(a).astype(np.float32)
    return levels


def vcycle(levels, l, r):
    lv = levels[l]
    if lv.inv is not None:
        return lv.inv @ r
    scale = OMEGA / lv.diag
    x = scale * r
    x += scale * (r - lv.apply(x))
    if l + 1 < len(levels):
        res = r - lv.apply(x)
        res = np.concatenate([res, np.zeros((1, r.shape[1]), r.dtype)])
        coarse = np.take(res, lv.children[0], axis=0)
        for c in lv.children[1:]:
            coarse += np.take(res, c, axis=0)
        e = vcycle(levels, l + 1, coarse)
        x += OVERCORRECT * np.take(e, lv.parent, axis=0)
    x += scale * (r - lv.apply(x))
    x += scale * (r - lv.apply(x))
    return x


def pcg(levels, b, x0, tol, maxit, precond):
    """Conjugate gradients on many columns at once. A column stops when max |r / diag| < tol."""
    a = levels[0]
    k = b.shape[1]
    x = np.zeros_like(b) if x0 is None else x0.astype(np.float32)
    r = b - a.apply(x) if x0 is not None else b.copy()
    idiag = 1.0 / a.diag
    M = (lambda v: vcycle(levels, 0, v)) if precond == "multigrid" else (lambda v: idiag * v)
    iters, resid = np.zeros(k, int), np.zeros(k)
    cols = np.arange(k)
    xa = x.copy()
    z = M(r)
    p = z.copy()
    rz = np.einsum("ij,ij->j", r, z, dtype=np.float64)
    for it in range(maxit + 1):
        err = np.abs(r * idiag).max(0) if len(r) else np.zeros(len(cols))
        go = (err >= tol) & (rz > 0)
        if it == maxit:
            go[:] = False
        if not go.all():
            done = ~go
            x[:, cols[done]] = xa[:, done]
            iters[cols[done]], resid[cols[done]] = it, err[done]
            cols, xa, r, p, rz = cols[go], xa[:, go], r[:, go], p[:, go], rz[go]
        if not len(cols):
            break
        ap = a.apply(p)
        alpha = rz / np.einsum("ij,ij->j", p, ap, dtype=np.float64)
        xa += p * alpha.astype(np.float32)
        r -= ap * alpha.astype(np.float32)
        z = M(r)
        rz_new = np.einsum("ij,ij->j", r, z, dtype=np.float64)
        p = z + p * (rz_new / rz).astype(np.float32)
        rz = rz_new
    return x, iters, resid


def solve(levels, rhs, k, consume, tol=1e-4, maxit=3000, precond="multigrid", batch=16, threads=1,
          coarse_start=False):
    """rhs(slice) builds the right hand sides of some bones, consume(slice, x) takes their answer.
    Nothing of size cubes x all bones is ever held here."""
    iters, resid = np.zeros(k, int), np.zeros(k)

    def run(s):
        sel = slice(s, min(s + batch, k))
        col = rhs(sel)
        x0 = None
        if coarse_start and len(levels) > 1:
            x0 = coarse_guess(levels, col, tol, precond)
        x, iters[sel], resid[sel] = pcg(levels, col, x0, tol, maxit, precond)
        consume(sel, x)

    starts = range(0, k, batch)
    if threads > 1:
        with ThreadPoolExecutor(threads) as pool:
            list(pool.map(run, starts))
    else:
        for s in starts:
            run(s)
    return iters, resid


def coarse_guess(levels, b, tol, precond):
    """Solve on blocks of 2x2x2 first and use that as the starting value."""
    fine = levels[0]
    bp = np.concatenate([b, np.zeros((1, b.shape[1]), b.dtype)])
    cb = sum(np.take(bp, c, axis=0) for c in fine.children)
    xc = pcg(levels[1:], cb, None, tol * 10, 200, precond)[0]
    return np.take(xc, fine.parent, axis=0)


def solve_region(top, b, levels, threshold, tol, maxit, precond):
    """Each bone only where a coarse solve says its heat is above `threshold`; zero elsewhere."""
    depth = min(2, len(levels) - 1)
    cb, up = b, []
    for l in range(depth):
        bp = np.concatenate([cb, np.zeros((1, cb.shape[1]), cb.dtype)])
        cb = sum(np.take(bp, c, axis=0) for c in levels[l].children)
        up.append(levels[l].parent)
    xc = pcg(levels[depth:], cb, None, tol * 5, 300, precond)[0]
    coarse = levels[depth]
    x = np.zeros_like(b)
    iters, sizes = np.zeros(b.shape[1], int), []
    nb_full = np.stack(top.nb, 1)
    w_full = np.stack([w[:, 0] for w in top.w], 1)
    for k in range(b.shape[1]):
        mask = np.append(xc[:, k] > threshold, False)
        grown = mask.copy()
        for nb in coarse.nb:
            grown[:-1] |= mask[nb]                      # one coarse block of margin
        keep = grown[:-1]
        for parent in reversed(up):
            keep = keep[parent]
        keep |= b[:, k] > 0
        nodes = np.flatnonzero(keep)
        sizes.append(len(nodes))
        if not len(nodes):
            continue
        m = len(nodes)
        new = np.full(top.n + 1, m)
        new[nodes] = np.arange(m)
        nb = new[nb_full[nodes]]
        sub = Level(top.ijk[nodes], nb, np.where(nb < m, w_full[nodes], 0), top.diag[nodes, 0])
        lv = hierarchy(sub) if precond == "multigrid" else [sub]
        x[nodes, k:k + 1], it, _ = pcg(lv, b[nodes, k:k + 1], None, tol, maxit, precond)
        iters[k] = it[0]
    return x, iters, float(np.mean(sizes)) / max(1, top.n)
