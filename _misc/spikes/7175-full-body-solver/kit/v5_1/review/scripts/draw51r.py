"""Review picture sheets for v5.1, drawn from the evaluated rig mesh captured by rv51.py (caps_*.npz). Pale ghost = reference pose, solid blue = compared pose, red = vertices that
moved more than 20 mm between the two; dark lines = puppet joints of the compared pose. Palette PNG under 400 KB. usage: python draw51r.py <sheet>[,<sheet>]"""
import sys, os, io, json
sys.dont_write_bytecode = True
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection, LineCollection
from PIL import Image
RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_1/review/")
OUT = RV + "out/"; PIC = RV + "pictures/"; os.makedirs(PIC, exist_ok=True)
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


def panel(fig, rect_x, w, Z, key, head, cap, views=("front", "side"), ghost_key=None, X0=None, X1=None, P1=None, tgt=None):
    F = Z["FACES"]; par = Z["parent"]
    if X1 is None:
        X1 = Z[key + "|X1"].astype(float) if key + "|X1" in Z else Z[key + "|X"].astype(float)
        P1 = Z[key + "|P1"].astype(float) if key + "|P1" in Z else Z[key + "|P"].astype(float)
        X0 = Z[key + "|X0"].astype(float) if key + "|X0" in Z else None
        tgt = Z[key + "|target"].astype(float) if key + "|target" in Z else None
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


def sheet(name, title, cols, foot=FOOT, views=("front", "side"), size=(16, 11)):
    n = len(cols); fig = plt.figure(figsize=size, dpi=100); fig.suptitle(title, fontsize=13, fontweight="bold", y=0.985)
    for i, c in enumerate(cols):
        Z = np.load(OUT + c["npz"]); panel(fig, 0.01 + i * (0.98 / n), 0.98 / n, Z, c.get("key"), c["head"], c["cap"], views=views,
                                         **{k: c[k] for k in ("X0", "X1", "P1", "tgt") if k in c})
    fig.text(0.5, 0.008, foot, ha="center", fontsize=9)
    save(fig, name)


if __name__ == "__main__":
    which = sys.argv[1].split(",") if len(sys.argv) > 1 else []
    exec(open(RV + "scripts/draw51r_sheets.py").read())
