"""Name-free mirror pairing with (a) the symmetry plane estimated from the geometry instead of 'world x' and (b) the 'central control' test replaced by 'my own head is the nearest control head to my mirrored point'.
Same pairing logic as measure_v2._mirror (states 0 and 1, response sets, Jaccard >= 0.8, nearest mirrored head); channel map left out (the first report found it wrong). Plain numpy."""
import numpy as np

def estimate_plane(Hh, H, prefer_x=True, tol_frac=0.02):
    """Hh (n,3) world heads. Returns (normal, offset c) so that the mirror of p is p - 2((p.n) - c) n. Votes for the direction of the difference vectors of all point pairs
    (every left/right pair of a symmetric body gives the same direction), keeps the 6 strongest direction bins, scores each by how many heads find a mirrored partner."""
    n = len(Hh); tol = tol_frac * H
    iu, ju = np.triu_indices(n, 1)
    d = Hh[iu] - Hh[ju]; L = np.linalg.norm(d, axis=1); ok = L > 0.05 * H
    d = d[ok] / L[ok][:, None]; ii, jj = iu[ok], ju[ok]
    s = np.where(d[:, [np.argmax(np.abs(d), axis=1)[0]]] >= 0, 1, 1)   # placeholder (sign fixed below)
    big = np.argmax(np.abs(d), axis=1); sg = np.sign(d[np.arange(len(d)), big]); sg[sg == 0] = 1
    d = d * sg[:, None]
    key = np.round(d / 0.04).astype(int)
    keys, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    inv = inv.ravel()
    cands = []
    def score(nv, c):
        P = Hh - 2 * ((Hh @ nv) - c)[:, None] * nv[None, :]
        D = np.linalg.norm(Hh[None, :, :] - P[:, None, :], axis=2); j = D.argmin(axis=1); ok_ = D[np.arange(n), j] < tol
        return int(ok_.sum()), int((ok_ & (j != np.arange(n))).sum())
    for k in np.argsort(-cnt)[:6]:
        m = inv == k; nv = d[m].mean(axis=0); nv /= np.linalg.norm(nv)
        mid = (Hh[ii[m]] + Hh[jj[m]]) / 2; c = float(np.median(mid @ nv))
        cands.append((nv, c))
    xw = np.array([1.0, 0, 0]); cx = float((Hh[:, 0].max() + Hh[:, 0].min()) / 2)
    base = score(xw, cx); best = (base, xw, cx, "x")
    for nv, c in cands:
        sc = score(nv, c)
        if sc[1] > best[0][1] * (1.05 if prefer_x else 1.0) + 1e-9 and sc[1] > best[0][1]: best = (sc, nv, c, "estimated")
    return best[1], best[2], best[3], best[0]

def mirror(meta, arrays, resp, R_, names, eps_r, eps_t, plane="est", central="nearest"):
    D = meta["deform"]; nd = len(D); H = meta["height"]
    Hh = np.array([d["head"] for d in D]); tol = 0.02 * H
    if plane == "est": nv, c, how, sc = estimate_plane(Hh, H)
    else: nv = np.array([1.0, 0, 0]); c = float((Hh[:, 0].max() + Hh[:, 0].min()) / 2); how = "x"
    refl = lambda p: p - 2 * ((p @ nv) - c)[..., None] * nv
    dist_plane = lambda p: np.abs((p @ nv) - c)
    mir = np.full(nd, -1)
    P = refl(Hh)
    for i in range(nd):
        d = np.linalg.norm(Hh - P[i], axis=1); j = int(d.argmin())
        if d[j] < tol and (j != i or dist_plane(Hh[i]) < tol): mir[i] = j
    sig = {}
    for ri, r in enumerate(R_):
        if not resp[ri]["nmoved"] or r["state"] > 1: continue
        sig.setdefault(r["ctrl"], []).append(ri)
    ctrls = {cc["name"]: cc for cc in meta["controls"]}
    sets = {}
    for cn, ris in sig.items():
        s = np.zeros(nd, bool)
        for ri in ris: s |= resp[ri]["moved"]
        sets[cn] = s
    cn_list = list(sets); CH = np.array([ctrls[n]["head"] for n in cn_list])
    pairs = []; used = set()
    for a in sorted(sets, key=lambda n: float(np.array(ctrls[n]["head"]) @ nv)):
        if a in used: continue
        ha = np.array(ctrls[a]["head"]); pa = refl(ha)
        if central == "tol":
            if dist_plane(ha) < tol: continue
        else:
            dd = np.linalg.norm(CH - pa, axis=1); dd[cn_list.index(a)] = 1e9
            if np.linalg.norm(ha - pa) <= dd.min(): continue          # my own head is the nearest control head to my mirrored point: I am on the plane
        sa = sets[a]; mapped = np.zeros(nd, bool)
        for i in np.where(sa)[0]:
            if mir[i] >= 0: mapped[mir[i]] = True
        best = None
        for b in sets:
            if b == a or b in used: continue
            dist = float(np.linalg.norm(np.array(ctrls[b]["head"]) - pa))
            if dist > tol * 2: continue
            sb = sets[b]; u = (mapped | sb).sum(); j = (mapped & sb).sum() / u if u else 0
            if j >= 0.8 and (best is None or dist < best[2]): best = (b, j, dist)
        if best:
            used |= {a, best[0]}; pairs.append(dict(a=a, b=best[0], jaccard=float(best[1]), channel_map=[]))
    return dict(axis_x=c, plane=how, normal=[float(x) for x in nv], pairs=pairs, n_deform_mirrored=int((mir >= 0).sum()), n_deform=nd)
