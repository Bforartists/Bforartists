"""Review picture sheets, drawn from the evaluated rig mesh captured by rvp.py (caps_*.npz). Pale ghost = reference pose, solid blue = compared pose, red = the vertices
that moved more than 20 mm between the two. Top row front view, bottom row side view. 1600 px wide, palette PNG under 400 KB.
usage: python draw_rv.py"""
import sys, os, io, json
sys.dont_write_bytecode = True
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection, LineCollection
from PIL import Image
RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5/review/")
OUT = RV + "out/"; PIC = RV + "pictures/"; os.makedirs(PIC, exist_ok=True)
GHOST = np.array((0.84, 0.85, 0.90)); SOLID = np.array([0.30, 0.47, 0.70]); HOT = np.array([0.85, 0.25, 0.15])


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


def sheet(name, title, cols, foot):
    """cols: list of dict(npz, key, head, cap)"""
    n = len(cols); fig = plt.figure(figsize=(16, 11.5), dpi=100)
    fig.suptitle(title, fontsize=13, fontweight="bold", y=0.985)
    for i, c in enumerate(cols):
        Z = np.load(OUT + c["npz"]); F = Z["FACES"]; par = Z["parent"]
        X0 = Z[c["key"] + "|X0"].astype(float); X1 = Z[c["key"] + "|X1"].astype(float); P1 = Z[c["key"] + "|P1"].astype(float)
        d = np.linalg.norm(X1 - X0, axis=1) * 1e3; hotf = (d[F].max(1) > 20.0)
        allx = np.concatenate([X0, X1])
        for r, view in enumerate(("front", "side")):
            ax = fig.add_axes([0.01 + i * (0.98 / n), 0.53 - r * 0.42, 0.98 / n - 0.01, 0.40]); ax.set_aspect("equal"); ax.axis("off")
            mesh(ax, X0, F, view, GHOST, 1, shade=False); mesh(ax, X1, F, view, SOLID, 2, hot=hotf)
            xy = proj(P1, view); ax.add_collection(LineCollection([[xy[par[k]], xy[k]] for k in range(1, len(par))], colors="#1b2838", linewidths=0.6, zorder=3))
            q = proj(allx, view); lo, hi = q.min(0), q.max(0); pad = 0.05 * (hi - lo).max()
            ax.set_xlim(lo[0] - pad, hi[0] + pad); ax.set_ylim(lo[1] - pad, hi[1] + pad)
            if r == 0: ax.set_title(c["head"], fontsize=10.5, fontweight="bold" if "puppet" in c["head"] else "normal")
            ax.text(0.99, 0.01, view, transform=ax.transAxes, ha="right", va="bottom", fontsize=8, color="gray")
        fig.text(0.01 + i * (0.98 / n) + 0.005, 0.085, c["cap"] + "\nlargest mesh difference %.0f mm" % d.max(), fontsize=9, family="monospace", va="top")
    fig.text(0.5, 0.012, foot, ha="center", fontsize=9.5)
    buf = io.BytesIO(); fig.savefig(buf, format="png", dpi=100); plt.close(fig)
    im = Image.open(buf).convert("RGB").quantize(colors=64); p = PIC + name; im.save(p, optimize=True)
    print(name, os.path.getsize(p) // 1024, "KB")


FOOT = "pale ghost = reference pose, solid blue = compared pose, red = mesh more than 20 mm away from the reference; drawn from the evaluated rig mesh"
sheet("rv1_out_and_back.png", "Hand dragged out and brought back: the same mouse position, a different pose (puppet keeps the bend)", [
    dict(npz="caps_plain_harm.npz", key="hyst_old", head="plain biped | old solver", cap="ghost: 20 mm drag\nsolid: out 630 mm, back to the same 20 mm"),
    dict(npz="caps_plain_harm.npz", key="hyst_puppet", head="plain biped | puppet", cap="ghost: 20 mm drag\nsolid: out 630 mm, back to the same 20 mm"),
    dict(npz="caps_rigify_harm.npz", key="hyst_old", head="Rigify | old solver", cap="ghost: 20 mm drag\nsolid: out 630 mm, back to the same 20 mm"),
    dict(npz="caps_rigify_harm.npz", key="hyst_puppet", head="Rigify | puppet", cap="ghost: 20 mm drag\nsolid: out 630 mm, back to the same 20 mm")], FOOT)
lagk = [k for k in json.load(open(OUT + "caps_rigify_pics.json")) if k.startswith("lag_")][0]
sheet("rv2_rigify_during_drag.png", "Rigify, puppet, what the window shows during a drag (one update per mouse move)", [
    dict(npz="caps_rigify_pics.npz", key=lagk, head="puppet | toe balls pinned, hips up+fwd, move 22 of 40", cap="ghost: the solver's pose (4 more updates)\nsolid: the rig after the move's one update\nthe pinned balls of the feet are off"),
    dict(npz="caps_rigify_pics.npz", key="toggle_on", head="puppet | hips PIN switched on at move 20", cap="ghost: move 19\nsolid: move 20 (mouse moved ~16 mm)\none-move flash, back at move 21")], FOOT)
sheet("rv3_rotation_only_keys.png", "Only rotation keyed: a hips drag keyed at frame 16 moves the body on every frame (frame 1 shown)", [
    dict(npz="caps_plain_pics.npz", key="rotonly_frame1", head="plain biped | puppet | frame 1", cap="ghost: frame 1 before\nsolid: frame 1 after the key at 16"),
    dict(npz="caps_rigify_pics.npz", key="rotonly_frame1", head="Rigify | puppet | frame 1", cap="ghost: frame 1 before\nsolid: frame 1 after the key at 16")], FOOT)
