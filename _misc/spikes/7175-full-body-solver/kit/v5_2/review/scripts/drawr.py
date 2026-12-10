"""review picture sheets from the caps_*.npz of rv52r.py (evaluated rig mesh). pale ghost = reference mesh, solid blue = pose, red = where this pose differs from the
compared one by more than 30 mm (or from the ghost, see each sheet), dark lines = puppet joints, yellow x = last mouse target. PNG palette images, checked < 400 KB.
usage: python drawr.py <sheet>[,<sheet>]"""
import sys, os, io, json
sys.dont_write_bytecode = True
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection, LineCollection
from PIL import Image
RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_2/review/")
OUT = RV + "out/"; PIC = RV + "pictures/"; os.makedirs(PIC, exist_ok=True)
GHOST = np.array((0.85, 0.86, 0.90)); SOLID = np.array([0.30, 0.47, 0.70]); HOT = np.array([0.85, 0.25, 0.15])


def proj(X, view):
    if view == "front": return np.stack([X[..., 0], X[..., 2]], -1)
    return np.stack([-X[..., 1], X[..., 2]], -1)


def mesh(ax, V, F, view, color, z, shade=True, hot=None):
    T = V[F]; xy = proj(T, view)
    depth = (-T[..., 1].mean(1)) if view == "front" else (-T[..., 0].mean(1)); order = np.argsort(depth)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    vd = np.array([0, -1.0, 0]) if view == "front" else np.array([-1.0, 0, 0]); lam = np.clip(np.abs(n @ vd), 0, 1)
    base = np.tile(color, (len(F), 1))
    if hot is not None: base[hot] = HOT
    cols = np.clip(base * (0.55 + 0.45 * lam[:, None]), 0, 1) if shade else base
    ax.add_collection(PolyCollection(xy[order], facecolors=cols[order], edgecolors="none", zorder=z))


def panel(fig, x, w, c, views, lim):
    F = c["F"]; hot = None
    if c.get("Xcmp") is not None: hot = (np.linalg.norm(c["X1"] - c["Xcmp"], axis=1)[F].max(1) * 1e3 > c.get("hot_mm", 30.0))
    for r, view in enumerate(views):
        h = 0.80 / len(views)
        ax = fig.add_axes([x, 0.14 + (len(views) - 1 - r) * (h + 0.005), w - 0.006, h]); ax.set_aspect("equal"); ax.axis("off")
        if c.get("X0") is not None: mesh(ax, c["X0"], F, view, GHOST, 1, shade=False)
        mesh(ax, c["X1"], F, view, SOLID, 2, hot=hot)
        if c.get("P1") is not None:
            xy = proj(c["P1"], view); par = c["par"]; ax.add_collection(LineCollection([[xy[par[k]], xy[k]] for k in range(1, len(par)) if par[k] >= 0], colors="#1b2838", linewidths=0.6, zorder=3))
        if c.get("tgt") is not None: q = proj(c["tgt"][None], view)[0]; ax.plot([q[0]], [q[1]], marker="x", color="#d4a017", ms=9, mew=2.2, zorder=4)
        lo, hi = lim[view]; ax.set_xlim(lo[0], hi[0]); ax.set_ylim(lo[1], hi[1])
        if r == 0: ax.set_title(c["head"], fontsize=9.5, fontweight="bold")
        ax.text(0.99, 0.01, view, transform=ax.transAxes, ha="right", va="bottom", fontsize=7, color="gray")
    fig.text(x + 0.003, 0.13, c.get("cap", ""), fontsize=7.8, family="monospace", va="top")


def limits(cols, views):
    out = {}
    for v in views:
        pts = np.concatenate([proj(c[k], v) for c in cols for k in ("X0", "X1") if c.get(k) is not None] + [proj(c["tgt"][None], v) for c in cols if c.get("tgt") is not None])
        lo, hi = pts.min(0), pts.max(0); pad = 0.04 * (hi - lo).max(); out[v] = (lo - pad, hi + pad)
    return out


def save(fig, name):
    buf = io.BytesIO(); fig.savefig(buf, format="png", dpi=100); plt.close(fig)
    im = Image.open(buf).convert("RGB").quantize(colors=48); p = PIC + name; im.save(p, optimize=True)
    kb = os.path.getsize(p) // 1024; print(name, kb, "KB"); assert kb < 400, name


def sheet(name, title, cols, foot, views=("front", "side"), size=(16, 11), group=2):
    n = len(cols); fig = plt.figure(figsize=size, dpi=100); fig.suptitle(title, fontsize=12.5, fontweight="bold", y=0.99)
    for g in range(0, n, group):     # common limits per group (a v5.1 / v5.2 pair)
        lim = limits(cols[g:g + group], views)
        for i in range(g, min(n, g + group)): panel(fig, 0.005 + i * (0.99 / n), 0.99 / n, cols[i], views, lim)
    fig.text(0.5, 0.006, foot, ha="center", fontsize=8.5)
    save(fig, name)


def Z(p): return np.load(OUT + p)


def cap(npz, key, **kw):
    z = Z(npz); d = dict(F=z["FACES"], par=z["parent"], X0=z[key + "|X0"].astype(float) if key + "|X0" in z else None, X1=z[key + "|X1"].astype(float),
                         P1=z[key + "|P1"].astype(float) if key + "|P1" in z else None, tgt=z[key + "|target"].astype(float) if key + "|target" in z else None)
    d.update(kw); return d


if __name__ == "__main__":
    which = sys.argv[1].split(",") if len(sys.argv) > 1 else []
    exec(open(RV + "scripts/drawr_sheets.py").read())
