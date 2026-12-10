"""V52 picture sheets, drawn from the evaluated rig mesh captured by rv51.py (caps_*.npz). Pale ghost = reference pose, solid blue = compared pose, red = vertices that moved more than 20 mm between the two;
dark lines = puppet joints of the compared pose. PNG palette images under 400 KB. usage: python draw52.py <sheet>[,<sheet>]"""
import sys, os, io, json
sys.dont_write_bytecode = True
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection, LineCollection
from PIL import Image
V2 = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_2/")
OUT = V2 + "out/"; PIC = V2 + "pictures/"; os.makedirs(PIC, exist_ok=True)
GHOST = np.array((0.84, 0.85, 0.90)); SOLID = np.array([0.30, 0.47, 0.70]); HOT = np.array([0.85, 0.25, 0.15])


def proj(X, view):
    if view == "front": return np.stack([X[..., 0], X[..., 2]], -1)
    return np.stack([-X[..., 1], X[..., 2]], -1)


def mesh(ax, V, F, view, color, z, shade=True, hot=None, alpha=1.0):
    T = V[F]; xy = proj(T, view)
    depth = (-T[..., 1].mean(1)) if view == "front" else (-T[..., 0].mean(1)); order = np.argsort(depth)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    vd = np.array([0, -1.0, 0]) if view == "front" else np.array([-1.0, 0, 0]); lam = np.clip(np.abs(n @ vd), 0, 1)
    base = np.tile(color, (len(F), 1))
    if hot is not None: base[hot] = HOT
    cols = np.clip(base * (0.55 + 0.45 * lam[:, None]), 0, 1) if shade else base
    ax.add_collection(PolyCollection(xy[order], facecolors=cols[order], edgecolors="none", zorder=z, alpha=alpha))


def panel(fig, rect_x, w, F, par, head, cap, X0, X1, P1, tgt, views):
    d = np.linalg.norm(X1 - X0, axis=1) * 1e3 if X0 is not None else np.zeros(len(X1)); hotf = (d[F].max(1) > 20.0)
    allx = np.concatenate([X0, X1]) if X0 is not None else X1
    for r, view in enumerate(views):
        h = 0.80 / len(views)
        ax = fig.add_axes([rect_x, 0.135 + (len(views) - 1 - r) * (h + 0.01), w - 0.008, h]); ax.set_aspect("equal"); ax.axis("off")
        if X0 is not None: mesh(ax, X0, F, view, GHOST, 1, shade=False)
        mesh(ax, X1, F, view, SOLID, 2, hot=hotf)
        xy = proj(P1, view); ax.add_collection(LineCollection([[xy[par[k]], xy[k]] for k in range(1, len(par))], colors="#1b2838", linewidths=0.6, zorder=3))
        if tgt is not None: q = proj(tgt[None], view)[0]; ax.plot([q[0]], [q[1]], marker="x", color="#d4a017", ms=9, mew=2.2, zorder=4)
        q = proj(allx, view); lo, hi = q.min(0), q.max(0)
        if tgt is not None: t2 = proj(tgt[None], view)[0]; lo = np.minimum(lo, t2); hi = np.maximum(hi, t2)
        pad = 0.05 * (hi - lo).max(); ax.set_xlim(lo[0] - pad, hi[0] + pad); ax.set_ylim(lo[1] - pad, hi[1] + pad)
        if r == 0: ax.set_title(head, fontsize=10, fontweight="bold")
        ax.text(0.99, 0.01, view, transform=ax.transAxes, ha="right", va="bottom", fontsize=8, color="gray")
    fig.text(rect_x + 0.004, 0.125, cap + ("\nlargest mesh difference %.0f mm" % d.max() if X0 is not None else ""), fontsize=8.5, family="monospace", va="top")


def save(fig, name):
    buf = io.BytesIO(); fig.savefig(buf, format="png", dpi=100); plt.close(fig)
    im = Image.open(buf).convert("RGB").quantize(colors=64); p = PIC + name; im.save(p, optimize=True)
    print(name, os.path.getsize(p) // 1024, "KB")


FOOT = "pale ghost = reference, solid blue = compared pose, red = mesh more than 20 mm from the ghost, yellow x = mouse target; drawn from the evaluated rig mesh (headless)"


def Z(npz): return np.load(OUT + npz)


def col(npz, key, head, cap, k0="X0", k1="X1", p1="P1", ghost_from=None):
    """one panel: ghost = key|k0 (or the mesh of another cap `ghost_from` = (npz, key, field)), solid = key|k1"""
    z = Z(npz); F = z["FACES"]; par = z["parent"]
    X1 = z[key + "|" + k1].astype(float); P1 = z[key + "|" + p1].astype(float); tg = z[key + "|target"].astype(float) if key + "|target" in z else None
    if ghost_from is not None: zg = Z(ghost_from[0]); X0 = zg[ghost_from[1]].astype(float)
    else: X0 = z[key + "|" + k0].astype(float) if key + "|" + k0 in z else None
    return dict(F=F, par=par, head=head, cap=cap, X0=X0, X1=X1, P1=P1, tgt=tg)


def sheet(name, title, cols, foot=FOOT, views=("front", "side"), size=(16, 11)):
    n = len(cols); fig = plt.figure(figsize=size, dpi=100); fig.suptitle(title, fontsize=13, fontweight="bold", y=0.985)
    for i, c in enumerate(cols): panel(fig, 0.01 + i * (0.98 / n), 0.98 / n, c["F"], c["par"], c["head"], c["cap"], c["X0"], c["X1"], c["P1"], c["tgt"], views)
    fig.text(0.5, 0.008, foot, ha="center", fontsize=9)
    save(fig, name)


if __name__ == "__main__":
    which = sys.argv[1].split(",") if len(sys.argv) > 1 else []
    exec(open(V2 + "scripts/draw52_sheets.py").read())
