"""Pictures of the quadruped runs from caps_*.npz (evaluated rig mesh at the end of each task: ghost = start, solid = end; ring = pinned joint, yellow x = last mouse target;
dark lines = puppet joints). Style of v5_3/review/scripts/drawr.py / draw53r.py, with side and top views (a quadruped is read from the side).
usage: python drawq.py <caps npz> <picture name> <title> <task_route[,task_route...]> [views side,top]"""
import sys, os, io
sys.dont_write_bytecode = True
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection, LineCollection
from PIL import Image
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/quadruped/")
PIC = W + "review/pictures/"  # REV: reviewer copy of the tester's drawq.py (style of v5_3 drawr.py), writes to review/pictures; os.makedirs(PIC, exist_ok=True)
GHOST = np.array((0.85, 0.86, 0.90)); SOLID = np.array([0.30, 0.47, 0.70]); HOT = np.array([0.85, 0.25, 0.15])
PINS = {"Q01": "HL HR FL FR", "Q02": "HL HR FL FR hips", "Q03": "HL HR FR", "Q04": "HL HR hips", "Q05": "HL HR FL FR hips", "Q06": "HL HR FL FR", "Q07": "HR FL FR", "Q08": "", "Q09": "HL HR FL FR chest",
        "Q10": "HR FL FR", "Q11": "FL FR hips", "Q12": "HR FL FR", "Q13": "HR FL FR"}
TITLE = {"Q01": "sit: hips down, shift weight", "Q02": "play bow: chest down", "Q03": "lift + place a front paw", "Q04": "rear up: chest up", "Q05": "head: aside, then to the ground", "Q06": "tail: right-up, up, left-down",
         "Q07": "hind step forward", "Q08": "nothing pinned: hips", "Q09": "head down, chest pinned mid-drag", "Q10": "hind knee up-forward", "Q11": "stretch: hips up, chest down", "Q12": "hind paw to the belly", "Q13": "flip probe: hind paw back/up"}


ALIAS = dict(hips="DEF-spine.004", chest="DEF-spine.008")  # REV: short name -> auto map joint id
for _s in ("L", "R"):
    ALIAS.update({"hpaw_" + _s: "DEF-toe." + _s, "hpaw_end_" + _s: "DEF-toe.%s.tip" % _s, "fpaw_" + _s: "DEF-front_toe." + _s, "fpaw_end_" + _s: "DEF-front_toe.%s.tip" % _s})


def proj(X, view):
    if view == "front": return np.stack([X[..., 0], X[..., 2]], -1)
    if view == "top": return np.stack([-X[..., 0], -X[..., 1]], -1)
    return np.stack([-X[..., 1], X[..., 2]], -1)


def mesh(ax, V, F, view, color, z, shade=True, alpha=1.0):
    T = V[F]; xy = proj(T, view)
    depth = {"front": -T[..., 1].mean(1), "top": T[..., 2].mean(1), "side": -T[..., 0].mean(1)}[view]; order = np.argsort(depth)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    vd = {"front": np.array([0, -1.0, 0]), "side": np.array([-1.0, 0, 0]), "top": np.array([0, 0, 1.0])}[view]; lam = np.clip(np.abs(n @ vd), 0, 1)
    cols = np.clip(np.tile(color, (len(F), 1)) * (0.55 + 0.45 * lam[:, None]), 0, 1) if shade else np.tile(color, (len(F), 1))
    ax.add_collection(PolyCollection(xy[order], facecolors=cols[order], edgecolors="none", zorder=z, alpha=alpha))


def save(fig, name):
    buf = io.BytesIO(); fig.savefig(buf, format="png", dpi=100); plt.close(fig)
    im = Image.open(buf).convert("RGB").quantize(colors=64); p = PIC + name; im.save(p, optimize=True)
    kb = os.path.getsize(p) // 1024; print(name, kb, "KB"); assert kb < 400, name


LABELS = None


def draw(npz, name, title, keys, views=("side", "top"), size=None):
    z = np.load(npz); F = z["FACES"]; par = z["parent"]; names = [str(x) for x in z["names"]]; ix = {n: i for i, n in enumerate(names)}
    n = len(keys); size = size or (4.6 * n, 3.4 * len(views) + 0.9); fig = plt.figure(figsize=size, dpi=100); fig.suptitle(title, fontsize=11.5, fontweight="bold", y=0.995)
    for c, key in enumerate(keys):
        npz_, key = (key.split("@", 1) if "@" in key else (None, key))  # REV: key may name another npz: <npz path>@<key>
        zz = np.load(npz_) if npz_ else z
        X0 = zz[key + "|X0"].astype(float); X1 = zz[key + "|X1"].astype(float); P1 = zz[key + "|P1"].astype(float); tgt = zz[key + "|target"].astype(float); q = key.split("_")[0]
        if npz_: par = zz["parent"]; names = [str(x) for x in zz["names"]]; ix = {n: i for i, n in enumerate(names)}
        for r, view in enumerate(views):
            h = 0.86 / len(views); ax = fig.add_axes([c / n + 0.004, 0.02 + (len(views) - 1 - r) * h, 1 / n - 0.008, h - 0.045]); ax.set_aspect("equal"); ax.axis("off")
            mesh(ax, X0, F, view, GHOST, 1, shade=False); mesh(ax, X1, F, view, SOLID, 2)
            xy = proj(P1, view); ax.add_collection(LineCollection([[xy[par[k]], xy[k]] for k in range(len(par)) if par[k] >= 0], colors="#1b2838", linewidths=0.5, zorder=3))
            for t in PINS.get(q, "").split():
                for jn in ({"HL": ["hpaw_L", "hpaw_end_L"], "HR": ["hpaw_R", "hpaw_end_R"], "FL": ["fpaw_L", "fpaw_end_L"], "FR": ["fpaw_R", "fpaw_end_R"], "hips": ["hips"], "chest": ["chest"]}[t]):
                    jn = jn if jn in ix else ALIAS.get(jn, jn)  # REV
                    if jn in ix: p = proj(P1[ix[jn]][None], view)[0]; ax.plot([p[0]], [p[1]], marker="o", mfc="none", mec="#c0392b", ms=7, mew=1.6, zorder=5)
            p = proj(tgt[None], view)[0]; ax.plot([p[0]], [p[1]], marker="x", color="#d4a017", ms=9, mew=2.2, zorder=6)
            pts = np.concatenate([proj(X0, view), proj(X1, view), p[None]]); lo, hi = pts.min(0), pts.max(0); pad = 0.05 * (hi - lo).max()
            ax.set_xlim(lo[0] - pad, hi[0] + pad); ax.set_ylim(lo[1] - pad, hi[1] + pad)
            if r == 0: ax.set_title(LABELS[c] if LABELS and c < len(LABELS) else "%s %s" % (q, TITLE.get(q, "")), fontsize=8.5, fontweight="bold")
            ax.text(0.99, 0.01, view, transform=ax.transAxes, ha="right", va="bottom", fontsize=7, color="gray")
    save(fig, name)


if __name__ == "__main__":
    npz, name, title, keys = sys.argv[1:5]
    views = tuple(sys.argv[5].split(",")) if len(sys.argv) > 5 else ("side", "top")
    if len(sys.argv) > 6: LABELS = sys.argv[6].split("|")  # REV: column titles
    draw(npz, name, title, keys.split(","), views)
