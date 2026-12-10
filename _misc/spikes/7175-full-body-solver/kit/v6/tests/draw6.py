"""V6 pictures from pictures/caps/*.npz (evaluated mesh before = ghost, after = solid, solver-independent: the rig's own mesh). usage: python draw6.py"""
import sys, os, io
sys.dont_write_bytecode = True
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection, LineCollection
from PIL import Image
V = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v6/"); CAP = V + "pictures/caps/"; PIC = V + "pictures/"
GHOST = np.array((0.80, 0.82, 0.88)); SOLID = np.array([0.30, 0.47, 0.70]); HOT = np.array([0.85, 0.25, 0.15])
def proj(X, view):
    if view == "front": return np.stack([X[..., 0], X[..., 2]], -1)
    if view == "side": return np.stack([-X[..., 1], X[..., 2]], -1)
    return np.stack([X[..., 0], X[..., 1]], -1)       # top
def mesh(ax, Vx, F, view, color, z, alpha=1.0):
    T = Vx[F]; xy = proj(T, view)
    depth = {"front": -T[..., 1].mean(1), "side": -T[..., 0].mean(1), "top": T[..., 2].mean(1)}[view]; order = np.argsort(depth)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    vd = {"front": np.array([0, -1.0, 0]), "side": np.array([-1.0, 0, 0]), "top": np.array([0, 0, 1.0])}[view]; lam = np.clip(np.abs(n @ vd), 0, 1)
    cols = np.clip(np.tile(color, (len(F), 1)) * (0.55 + 0.45 * lam[:, None]), 0, 1)
    ax.add_collection(PolyCollection(xy[order], facecolors=cols[order], edgecolors="none", zorder=z, alpha=alpha))
def skel(ax, P, par, view, color, lw=1.0, z=3):
    xy = proj(P, view); ax.add_collection(LineCollection([[xy[par[k]], xy[k]] for k in range(len(par)) if par[k] >= 0], colors=color, linewidths=lw, zorder=z)); ax.plot(xy[:, 0], xy[:, 1], "o", color=color, ms=1.8, zorder=z)
def save(fig, name):
    buf = io.BytesIO(); fig.savefig(buf, format="png", dpi=100); plt.close(fig); im = Image.open(buf).convert("RGB").quantize(colors=64); p = PIC + name; im.save(p, optimize=True)
    kb = os.path.getsize(p) // 1024; print(name, kb, "KB"); assert kb < 400, name
def sheet(name, title, cols, views, size=(16, 7.5)):
    """cols: list of (head, npz file, case, show_skel)"""
    nr, nc = len(views), len(cols); fig, axs = plt.subplots(nr, nc, figsize=size, dpi=100, squeeze=False); fig.suptitle(title, fontsize=12.5, fontweight="bold")
    for ci, (head, f, case, sk) in enumerate(cols):
        Z = np.load(CAP + f); F = Z["FACES"]; par = Z["parent"]; k = float(Z["K"][0]) if "K" in Z.files else 1.0
        X0, X1, P0, P1 = Z[case + "|X0"], Z[case + "|X1"], Z[case + "|P0"], Z[case + "|P1"]
        for vi, v in enumerate(views):
            ax = axs[vi][ci]; pts = np.concatenate([proj(X0, v), proj(X1, v)]); lo, hi = pts.min(0), pts.max(0); pad = 0.06 * (hi - lo).max()
            mesh(ax, X0, F, v, GHOST, 1); mesh(ax, X1, F, v, SOLID, 2, alpha=0.92)
            if sk: skel(ax, P1 / k, par, v, (0.1, 0.1, 0.1))
            if case + "|extra" in Z.files:
                for q in Z[case + "|extra"]:
                    xy = proj(np.asarray(q, float)[None, :], v)[0]; ax.plot([xy[0]], [xy[1]], "*", color=HOT, ms=11, zorder=6)
            ax.set_xlim(lo[0] - pad, hi[0] + pad); ax.set_ylim(lo[1] - pad, hi[1] + pad); ax.set_aspect("equal"); ax.axis("off")
            if vi == 0: ax.set_title(head, fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.95)); save(fig, name)
sheet("v6_waist_bend.png", "Chest pulled 100 mm forward, hips pinned (Mixamo control rig). Ghost = start, blue = result, star = target", [("v5.3: nothing moves (1.5 mm)", "mixamo_v53.npz", "W1", False), ("v6 default: waist bends, S curve, head follows the chest", "mixamo_v6.npz", "W1", True), ("reviewer patch only (no hold): chest tilts, head thrown 460 mm", "mixamo_v6nohold.npz", "W1", True)], ["front", "side"])
sheet("v6_torso_twist_grab.png", "Torso twist by grabbing the chest surface (stars: grab point, target), hips pinned, Rigify; top and front view", [("target -40 deg", "rigify_v6.npz", "TW-40", True), ("target +40 deg", "rigify_v6.npz", "TW+40", True)], ["top", "front"], size=(11, 8.5))
sheet("v6_knee_fold.png", "Left knee dragged up and forward, right foot pinned (Mixamo control rig), side view", [("v5.3: the straight leg swings (knee 174.5 deg)", "mixamo_v53.npz", "KN", True), ("v6: the knee folds (114 deg)", "mixamo_v6.npz", "KN", True)], ["side", "front"], size=(11, 8.5))
sheet("v6_tentacle_bend.png", "Tentacle T12, base pinned, tip pulled to 0.5 L at 90 deg (top view) and to 1.5 L (out of reach)", [("v5.3 (tilted map): bell bend, 12 mm short", "T12_v53.npz", "bend0.5_90", True), ("v6: more even bend, 4 mm short", "T12_v6.npz", "bend0.5_90", True), ("v5.3 wide pull: 0.95 L", "T12_v53.npz", "wide1.5_90", True), ("v6 wide pull: 0.998 L", "T12_v6.npz", "wide1.5_90", True)], ["top"], size=(16, 5))
