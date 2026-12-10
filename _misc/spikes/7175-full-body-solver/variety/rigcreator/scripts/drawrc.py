"""Rig Creator pictures from caps_*.npz of rvc.py (evaluated rig mesh). Mesh drawing copied from v5_3/review/scripts/draw53r.py (own paths, markers added).
usage: python drawrc.py <caps.npz> <outname-prefix> [caps2.npz]   -> pictures\\"""
import sys, os, io
sys.dont_write_bytecode = True
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection, LineCollection
from PIL import Image
V = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/rigcreator/"); PIC = V + "pictures/"; os.makedirs(PIC, exist_ok=True)
GHOST = np.array((0.85, 0.86, 0.90)); SOLID = np.array([0.30, 0.47, 0.70]); HOT = np.array([0.85, 0.25, 0.15])


def proj(X, view):
    if view == "front": return np.stack([X[..., 0], X[..., 2]], -1)
    return np.stack([-X[..., 1], X[..., 2]], -1)


def mesh(ax, Vv, F, view, color, z, shade=True, alpha=1.0):
    T = Vv[F]; xy = proj(T, view)
    depth = (-T[..., 1].mean(1)) if view == "front" else (-T[..., 0].mean(1)); order = np.argsort(depth)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    vd = np.array([0, -1.0, 0]) if view == "front" else np.array([-1.0, 0, 0]); lam = np.clip(np.abs(n @ vd), 0, 1)
    base = np.tile(color, (len(F), 1)); cols = np.clip(base * (0.55 + 0.45 * lam[:, None]), 0, 1) if shade else base
    ax.add_collection(PolyCollection(xy[order], facecolors=cols[order], edgecolors="none", zorder=z, alpha=alpha))


def skel(ax, P, par, view, color, lw=0.6, z=3):
    xy = proj(P, view); ax.add_collection(LineCollection([[xy[par[k]], xy[k]] for k in range(len(par)) if par[k] >= 0], colors=color, linewidths=lw, zorder=z))
    ax.plot(xy[:, 0], xy[:, 1], "o", color=color, ms=1.8, zorder=z)


def save(fig, name):
    buf = io.BytesIO(); fig.savefig(buf, format="png", dpi=100); plt.close(fig)
    im = Image.open(buf).convert("RGB").quantize(colors=64); p = PIC + name; im.save(p, optimize=True)
    kb = os.path.getsize(p) // 1024; print(name, kb, "KB"); assert kb < 400, name


def sheet(name, title, cols, foot, views=("front", "side"), size=(16, 10)):
    """cols: dict(head, cap, F, par, names, X0, X1, P1, P0, tgt, pins=[joint ids], Xcmp)"""
    n = len(cols); fig = plt.figure(figsize=size, dpi=100); fig.suptitle(title, fontsize=12.5, fontweight="bold", y=0.99)
    for i, c in enumerate(cols):
        x = 0.005 + i * (0.99 / n); w = 0.99 / n
        pts = [proj(c[k], v).reshape(-1, 2) for k in ("X0", "X1") for v in views if c.get(k) is not None]
        for r, view in enumerate(views):
            h = 0.78 / len(views); ax = fig.add_axes([x, 0.15 + (len(views) - 1 - r) * (h + 0.005), w - 0.006, h]); ax.set_aspect("equal"); ax.axis("off")
            mesh(ax, c["X0"], c["F"], view, GHOST, 1, shade=False); mesh(ax, c["X1"], c["F"], view, SOLID, 2)
            if c.get("P1") is not None: skel(ax, c["P1"], c["par"], view, "#1b2838")
            if c.get("tgt") is not None and np.abs(c["tgt"]).sum() > 0: q = proj(np.asarray(c["tgt"])[None], view)[0]; ax.plot([q[0]], [q[1]], marker="x", color="#d4a017", ms=9, mew=2.2, zorder=5)
            for j in c.get("pins", []):
                q = proj(c["P0"][list(c["names"]).index(j)][None], view)[0]; ax.plot([q[0]], [q[1]], marker="o", mfc="none", mec="#c01010", ms=10, mew=2.0, zorder=6)
            allp = np.concatenate([proj(c[k], view).reshape(-1, 2) for k in ("X0", "X1")]); lo, hi = allp.min(0), allp.max(0); d = 0.05 * (hi - lo).max(); ax.set_xlim(lo[0] - d, hi[0] + d); ax.set_ylim(lo[1] - d, hi[1] + d)
            if r == 0: ax.set_title(c["head"], fontsize=9, fontweight="bold")
            ax.text(0.99, 0.01, view, transform=ax.transAxes, ha="right", va="bottom", fontsize=7, color="gray")
        fig.text(x + 0.003, 0.14, c.get("cap", ""), fontsize=7.6, family="monospace", va="top")
    fig.text(0.5, 0.006, foot, ha="center", fontsize=8.5); save(fig, name)


def col(z, key, head, pins, cap=""):
    g = lambda k: z[key + "|" + k].astype(float) if key + "|" + k in z else None
    return dict(F=z["FACES"], par=z["parent"], names=z["names"], X0=g("X0"), X1=g("X1"), P1=g("P1"), P0=g("P0"), tgt=g("target"), head=head, pins=pins, cap=cap)


if __name__ == "__main__":
    z = np.load(sys.argv[1]); pre = sys.argv[2]
    feet = ["foot_L", "foot_R", "toe_L", "toe_R"]
    FOOT = "Ghost = start pose, solid = end pose of the whole task (2-4 drags), red ring = pinned joint (position at start), yellow x = last mouse target, dark skeleton = puppet pose at the end."
    sheet(pre + "_1_hips_arm_step.png", "Rig Creator light biped (puppet preset, FK): end poses", [
        col(z, "T01_A", "T01 hips held: arm overhead, forward, down", ["hips"]), col(z, "T05_A", "T05 step forward, then shift weight", ["foot_R"]),
        col(z, "T06_A", "T06 feet pinned: left hand to the right knee", feet)], FOOT)
    sheet(pre + "_2_crouch_elbow_chest.png", "Rig Creator light biped: end poses", [
        col(z, "T07_A", "T07 crouch, then hand to the floor", feet), col(z, "T09_A", "T09 elbow pinned: place the hand around it", feet),
        col(z, "T11_A", "T11 feet pinned: chest back / side / forward", feet)], FOOT)
    sheet(pre + "_3_head_knee_sideways.png", "Rig Creator light biped: end poses", [
        col(z, "T12_A", "T12 feet+hips pinned: head looks down", feet + ["hips"]), col(z, "T14_A", "T14 knee up, then foot onto a step", ["foot_R", "toe_R"]),
        col(z, "T16_A", "T16 left hand pinned: hips sideways", ["hand_L", "hand_end_L"])], FOOT)
