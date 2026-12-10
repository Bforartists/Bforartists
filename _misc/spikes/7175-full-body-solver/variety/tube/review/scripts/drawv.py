"""pictures for the tube round from caps_*.npz (evaluated rig mesh). pale ghost = start pose, solid blue = end pose, dark lines = puppet joints, yellow x = last mouse target, red rings = pinned points.
Own copy of the drawing functions of v5_3/scripts/drawr.py (paths changed: writes only into variety/tube/pictures). PNG palette images, checked < 400 KB.
usage: python draw.py <sheet name>"""
import sys, os, io, json
sys.dont_write_bytecode = True
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection, LineCollection
from PIL import Image
V = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/review/")
PIC = V + "pictures/"; os.makedirs(PIC, exist_ok=True)
GHOST = np.array((0.85, 0.86, 0.90)); SOLID = np.array([0.30, 0.47, 0.70]); HOT = np.array([0.85, 0.25, 0.15])


def proj(X, view):
    if view == "front": return np.stack([X[..., 0], X[..., 2]], -1)         # x right, z up
    if view == "side": return np.stack([-X[..., 1], X[..., 2]], -1)         # -y right (character forward), z up
    return np.stack([X[..., 0], X[..., 1]], -1)                              # top: x right, y up


def depth(T, view):
    if view == "front": return -T[..., 1].mean(1)
    if view == "side": return -T[..., 0].mean(1)
    return T[..., 2].mean(1)


def mesh(ax, Vv, F, view, color, z, shade=True):
    T = Vv[F]; xy = proj(T, view); order = np.argsort(depth(T, view))
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    vd = {"front": np.array([0, -1.0, 0]), "side": np.array([-1.0, 0, 0]), "top": np.array([0, 0, 1.0])}[view]; lam = np.clip(np.abs(n @ vd), 0, 1)
    base = np.tile(color, (len(F), 1)); cols = np.clip(base * (0.55 + 0.45 * lam[:, None]), 0, 1) if shade else base
    ax.add_collection(PolyCollection(xy[order], facecolors=cols[order], edgecolors="none", zorder=z))


def panel(fig, x, w, c, views, lim, top=0.84, bottom=0.12):
    F = c["F"]; nv = len(views)
    for r, view in enumerate(views):
        h = (top - bottom) / nv
        ax = fig.add_axes([x, bottom + (nv - 1 - r) * (h + 0.004), w - 0.006, h]); ax.set_aspect("equal"); ax.axis("off")
        if c.get("X0") is not None: mesh(ax, c["X0"], F, view, GHOST, 1, shade=False)
        mesh(ax, c["X1"], F, view, SOLID, 2)
        if c.get("P1") is not None and c.get("par") is not None:
            xy = proj(c["P1"], view); par = c["par"]; ax.add_collection(LineCollection([[xy[par[k]], xy[k]] for k in range(1, len(par)) if par[k] >= 0], colors="#1b2838", linewidths=0.7, zorder=3))
        if c.get("pins") is not None and len(c["pins"]):
            q = proj(np.asarray(c["pins"]), view); ax.plot(q[:, 0], q[:, 1], "o", mfc="none", mec="#d62728", ms=11, mew=2.2, zorder=5)
        if c.get("tgt") is not None: q = proj(np.asarray(c["tgt"])[None], view)[0]; ax.plot([q[0]], [q[1]], marker="x", color="#d4a017", ms=10, mew=2.4, zorder=4)
        lo, hi = lim[view]; ax.set_xlim(lo[0], hi[0]); ax.set_ylim(lo[1], hi[1])
        if r == 0: ax.set_title(c["head"], fontsize=9, fontweight="bold")
        ax.text(0.99, 0.01, view, transform=ax.transAxes, ha="right", va="bottom", fontsize=7, color="gray")
    fig.text(x + 0.003, bottom - 0.005, c.get("cap", ""), fontsize=7.4, family="monospace", va="top")


def limits(cols, views):
    out = {}
    for v in views:
        pts = np.concatenate([proj(c[k], v) for c in cols for k in ("X0", "X1") if c.get(k) is not None] + [proj(np.asarray(c["tgt"])[None], v) for c in cols if c.get("tgt") is not None])
        lo, hi = pts.min(0), pts.max(0); pad = 0.05 * (hi - lo).max(); out[v] = (lo - pad, hi + pad)
    return out


def save(fig, name):
    buf = io.BytesIO(); fig.savefig(buf, format="png", dpi=100); plt.close(fig)
    im = Image.open(buf).convert("RGB").quantize(colors=48); p = PIC + name; im.save(p, optimize=True)
    kb = os.path.getsize(p) // 1024; print(name, kb, "KB"); assert kb < 400, name


def sheet(name, title, cols, foot, views=("front", "top"), size=(16, 8.5), common=True):
    n = len(cols); fig = plt.figure(figsize=size, dpi=100); fig.suptitle(title, fontsize=12, fontweight="bold", y=0.985)
    lim = limits(cols, views) if common else None
    for i in range(n): panel(fig, 0.005 + i * (0.99 / n), 0.99 / n, cols[i], views, lim if common else limits([cols[i]], views))
    fig.text(0.5, 0.006, foot, ha="center", fontsize=8.5); save(fig, name)


def load(npz):
    return np.load(V + "out/" + npz)


def cap(z, key, head, cap_txt="", **kw):
    d = dict(F=z["FACES"], par=z["parent"], X0=z[key + "|X0"].astype(float) if key + "|X0" in z else None, X1=z[key + "|X1"].astype(float),
             P1=z[key + "|P1"].astype(float) if key + "|P1" in z else None, tgt=z[key + "|target"].astype(float) if key + "|target" in z else None,
             pins=z[key + "|pins"].astype(float) if key + "|pins" in z else None, head=head, cap=cap_txt)
    d.update(kw); return d


def tasks_sheet(subj, tag, keys, name, title, views, route="A", foot=""):
    z = load("caps_%s_%s.npz" % (subj, tag)); res = json.load(open(V + "results/tasks_%s_%s.json" % (subj, tag)))
    cols = []
    for k in keys:
        tn = [t for t in res["tasks"] if t["task"].startswith(k) and t["route"] == route][0]
        d = tn["drags"][-1]
        capt = "\n".join(["last drag: miss %.1f mm, pops %d (max %.0f mm)" % (d["miss_release_mm"], d["pops"], d["pop_max_mm"]), "pin slip max %.2f mm, untouched moved %.0f mm" % (max(x["slip_max_mm"] for x in tn["drags"]), max(x["untouched_moved_mm"] for x in tn["drags"])),
                          "step ms median %.1f, %d drags, route %s" % (d["step_ms"]["median"], len(tn["drags"]), route)])
        cols.append(cap(z, "%s_%s" % (k, route), tn["task"][:48], capt))
    sheet(name, title, cols, foot or "ghost = start, solid = end, red ring = pinned point, yellow x = last mouse target. Rig mesh evaluated after the real write-back.", views=views)


if __name__ == "__main__":
    which = sys.argv[1].split(",")
    exec(open(V + "scripts/sheets_rv.py").read())
