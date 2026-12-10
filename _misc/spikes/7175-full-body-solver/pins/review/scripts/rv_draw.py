"""Picture sheets (plain Python, matplotlib). Pale ghost = before, solid = after, green dot = drag start, orange star = target, black x = where
the dragged point ended, orange arrow start -> target. PIN = red round marker (dot = location, ring = rotation, ring with dot = both),
LOCK = blue square (filled = stop, open = rotation, open with dot = both); joints a lock freezes are drawn as thick blue bones.
Front view: looking at the character's front (its left on the right). Side view: from the character's right (it faces right).
1600 px wide, PNG with a reduced palette (< 400 KB)."""
import sys, os, json, io
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection, LineCollection
from matplotlib.lines import Line2D
from PIL import Image
import rv_core as C

RW = C.RW; PIC = RW + "pictures/"
GHOST = (0.84, 0.85, 0.90); SOLID = np.array([0.30, 0.47, 0.70]); PINC = "#c0392b"; LOCKC = "#1f4e9c"
NICE = {"D": "kit default", "X": "tester X (springs, tiers)", "IP3": "inertia joint prior", "WD30": "weighted DLS", "H": "hierarchy order",
        "Fx1": "mass springs", "HFx1": "hierarchy + mass springs", "F1": "mass springs (all)", "Xh": "X half", "X2": "X double"}


class Drawer:
    def __init__(self, form="lim"):
        self.B = C.Body(form); self.S = self.B.S
        self.par = self.S.parent
    def proj(self, X, view):
        if view == "front": return np.stack([X[..., 0], X[..., 2]], -1), -X[..., 1]          # depth: toward the viewer = -Y side is front... viewer at -Y
        return np.stack([-X[..., 1], X[..., 2]], -1), -X[..., 0]                            # viewer at -X (character's right)
    def mesh(self, ax, V, view, color, alpha=1.0, z=1, shade=True):
        F = self.B.F; T = V[F]; xy, d = self.proj(T, view)
        depth = d.mean(1); order = np.argsort(depth)[::-1] if False else np.argsort(-depth)
        # painter: far first. viewer at -Y (front): far = larger Y = smaller -Y ... depth = -Y: larger depth = nearer
        order = np.argsort(depth)
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        vd = np.array([0, -1.0, 0]) if view == "front" else np.array([-1.0, 0, 0])
        lam = np.clip(np.abs(n @ vd), 0, 1)
        if shade: cols = np.clip(np.asarray(color)[None, :] * (0.55 + 0.45 * lam[:, None]), 0, 1)
        else: cols = np.tile(np.asarray(color), (len(F), 1))
        pc = PolyCollection(xy[order], facecolors=cols[order], edgecolors="none", alpha=alpha, zorder=z)
        ax.add_collection(pc)
    def bones(self, ax, P, view, lw=0.8, color="k", z=3, only=None):
        xy, _ = self.proj(P, view); segs = []
        for i in range(1, self.S.N):
            if only is not None and i not in only: continue
            segs.append([xy[self.par[i]], xy[i]])
        if segs: ax.add_collection(LineCollection(segs, colors=color, linewidths=lw, zorder=z))
    def panel(self, ax, P0, W0, P1, W1, view, dj=None, target=None, pins=(), locks=(), frozen=(), note=None, lims=None):
        pose0 = type("p", (), {})(); pose0.P = P0; pose0.W = W0
        pose1 = type("p", (), {})(); pose1.P = P1; pose1.W = W1
        V0 = self.B.skin(pose0); V1 = self.B.skin(pose1)
        self.mesh(ax, V0, view, np.array(GHOST), alpha=1.0, z=1, shade=False)
        self.mesh(ax, V1, view, SOLID, alpha=0.93, z=2)
        self.bones(ax, P1, view, lw=0.7, color="#1b2838", z=3)
        if frozen: self.bones(ax, P1, view, lw=2.6, color=LOCKC, z=4, only=set(frozen))
        xy1, _ = self.proj(P1, view); xy0, _ = self.proj(P0, view)
        if dj is not None:
            s = xy0[dj]; t, _ = self.proj(np.asarray(target), view)
            ax.annotate("", xy=t, xytext=s, arrowprops=dict(arrowstyle="-|>", color="#d9822b", lw=1.6), zorder=6)
            ax.plot(*s, "o", ms=5, color="#2e8b57", mec="w", mew=0.6, zorder=7)
            ax.plot(*t, "*", ms=11, color="#f0a030", mec="#7a4a00", mew=0.6, zorder=7)
            ax.plot(*xy1[dj], "x", ms=7, color="k", mew=1.6, zorder=8)
        for j, kind in pins:       # kind: loc | rot | both
            q = xy1[j]
            if kind in ("rot", "both"): ax.plot(*q, "o", ms=11, mfc="none", mec=PINC, mew=2.0, zorder=9)
            if kind in ("loc", "both"): ax.plot(*q, "o", ms=5.5, color=PINC, mec="w", mew=0.5, zorder=10)
        for j, kind in locks:      # kind: stop | rot | both
            q = xy1[j]
            if kind == "stop": ax.plot(*q, "s", ms=8, color=LOCKC, mec="w", mew=0.6, zorder=9)
            else:
                ax.plot(*q, "s", ms=12, mfc="none", mec=LOCKC, mew=2.0, zorder=9)
                if kind == "both": ax.plot(*q, "s", ms=4.5, color=LOCKC, zorder=10)
        ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
        for s_ in ax.spines.values(): s_.set_color("#bbbbbb")
        if lims is not None: ax.set_xlim(*lims[0]); ax.set_ylim(*lims[1])
        if note: ax.text(0.02, 0.98, note, transform=ax.transAxes, fontsize=8.6, va="top", ha="left", family="DejaVu Sans Mono", zorder=12,
                         bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#cccccc", alpha=0.9))


def legend_axis(ax):
    ax.axis("off")
    h = [Line2D([], [], marker="o", ls="none", ms=6, color=PINC, mec="w", label="PIN location"),
         Line2D([], [], marker="o", ls="none", ms=11, mfc="none", mec=PINC, mew=2, label="PIN rotation"),
         Line2D([], [], marker="s", ls="none", ms=8, color=LOCKC, mec="w", label="LOCK stop (solve ends here)"),
         Line2D([], [], marker="s", ls="none", ms=11, mfc="none", mec=LOCKC, mew=2, label="LOCK rotation (joint rigid)"),
         Line2D([], [], color=LOCKC, lw=2.6, label="bones a lock freezes"),
         Line2D([], [], marker="o", ls="none", ms=6, color="#2e8b57", label="drag start"),
         Line2D([], [], marker="*", ls="none", ms=11, color="#f0a030", mec="#7a4a00", label="target"),
         Line2D([], [], marker="x", ls="none", ms=7, color="k", mew=1.6, label="where it ended"),
         matplotlib.patches.Patch(color=GHOST, label="before (ghost)"), matplotlib.patches.Patch(color=SOLID, label="after")]
    ax.legend(handles=h, loc="center", ncol=5, fontsize=9.5, frameon=False, handletextpad=0.4, columnspacing=1.6)


def save(fig, name):
    buf = io.BytesIO(); fig.savefig(buf, dpi=100, format="png"); plt.close(fig)
    im = Image.open(buf).convert("RGB")
    if im.size[0] != 1600: im = im.resize((1600, int(im.size[1] * 1600 / im.size[0])), Image.LANCZOS)
    im = im.quantize(colors=160, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    im.save(PIC + name, optimize=True)
    return os.path.getsize(PIC + name)
