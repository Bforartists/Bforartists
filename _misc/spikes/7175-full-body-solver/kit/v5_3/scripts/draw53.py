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
RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_3/")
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



import sys
which = sys.argv[1].split(",") if len(sys.argv) > 1 else []
NL = chr(10)


def carry_sheets():
    if "carry" not in which: return
    modes = (("rigid", "rigid (default, V5.2): arm and head keep their pose relative to the chest"), ("hang", "hang: shoulder carried, arm hangs from it"), ("room", "room: arms stay in the room, head follows the chest"))
    for case, fname, title in (("carry_1", "v53_carry_hips_sideways.png", "Hips dragged 300 mm sideways, left hand pinned: the three carry modes (V5.3), both rigs"),
                               ("carry_2", "v53_carry_chest_forward.png", "Chest dragged 200 mm forward, nothing pinned: the three carry modes (V5.3), both rigs")):
        cols = []
        for kind in ("plain", "rigify"):
            for mo, lab in modes:
                c = cap("carry_final/caps_%s_v53%s_cp.npz" % (kind, mo), case); c["head"] = "%s, %s" % (kind, mo)
                r = json.load(open(OUT + "carry_final/r_%s_v53%s_cp.json" % (kind, mo)))["carrypic"][int(case[-1]) - 1]
                c["cap"] = NL.join([lab[:40], "chest tilt %.0f deg, R arm vs chest %.0f deg" % (r["chest_tilt_deg"], r["R_arm_vs_chest_deg"]),
                                    "L arm vs chest %.0f deg, head vs chest %.0f deg" % (r["L_arm_vs_chest_deg"], r["head_vs_chest_deg"]), "R hand %+.0f mm up, L hand %+.0f mm" % (r["R_hand_up_mm"], r["L_hand_up_mm"])])
                c["Xcmp"] = None; cols.append(c)
        sheet(fname, title, cols, "pale ghost = pose before the drag, blue = pose at release, yellow x = mouse target. 60 smooth moves, evaluated rig mesh, same drag on all six.", group=3, size=(17, 11))


def elbow_sheet():
    if "elbow" not in which: return
    cols = []
    for kind in ("plain", "rigify"):
        for ver, lab in (("v52", "V5.2"), ("v53", "V5.3")):
            c = cap("elbowpic/caps_%s_%s_ep.npz" % (kind, ver), "elbow_1")
            r = json.load(open(OUT + "elbowpic/r_%s_%s_ep.json" % (kind, ver)))["elbowpic"][1]
            c["head"] = "%s %s" % (kind, lab); c["Xcmp"] = c["X0"]; c["hot_mm"] = 20.0
            c["cap"] = NL.join(["hand placed, elbow pinned", "chest moved %.0f mm, head %.0f mm" % (r["chest_mm"], r["head_mm"]), "hand %.1f mm from the mouse" % r["miss"], "red = moved more than 20 mm"])
            cols.append(c)
    sheet("v53_hand_around_pinned_elbow.png", "Hand placed around a pinned elbow (feet pinned): before (V5.2) and now (V5.3)", cols, "pale ghost = pose before the hand drag (elbow already placed and pinned), blue = pose at release, red = parts that moved more than 20 mm, yellow x = mouse target.", group=2, size=(15, 9))


def stall_chart():
    if "stall" not in which: return
    fig, axs = plt.subplots(1, 2, figsize=(15, 5.4), dpi=100)
    for ax, (key, title) in zip(axs, [("T12|B|0", "plain, feet + hips pinned: head top dragged down (T12, route B)"), ("T09|A|1", "plain, feet + elbow pinned: hand placed around the elbow (T09 drag 2, route A)")]):
        for ver, col, lab in (("v52", "#d0502a", "V5.2"), ("v53", "#2a7a3a", "V5.3")):
            z = np.load(OUT + "solo/raw_plain_%s_all.npz" % ver); g = lambda n: z[key + "##" + n]
            t = g("wall") / 1000.0; miss = g("miss")
            ax.plot(t, miss, color=col, lw=1.6, label="%s: dragged joint to mouse (mm)" % lab)
            ag = g("att") if ver == "v53" else g("at_goal")
            ax.fill_between(t, 0, miss.max() * 1.05, where=~ag.astype(bool), color=col, alpha=0.12, step="mid", label="%s: newest mouse point not yet solved%s" % (lab, " (even loosely)" if ver == "v53" else ""))
        ax.set_title(title, fontsize=10); ax.set_xlabel("seconds of real time (mouse events 16.7 ms apart, compute time included)"); ax.set_ylabel("mm"); ax.legend(fontsize=8, loc="upper left"); ax.grid(alpha=0.3)
    fig.suptitle("Stall: how far the shown pose is from the mouse over time, V5.2 against V5.3 (solo run, same scripted hand paths)", fontsize=12, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, 0.94)); save(fig, "v53_stall_lag.png")


carry_sheets(); elbow_sheet(); stall_chart()
