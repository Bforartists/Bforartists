"""reviewer pictures for the Mixamo subject, drawn from the evaluated rig mesh captured by rvw_rv.py (caps_*.npz). Drawing functions copied from v5_3/review/scripts/draw53r.py (proj, mesh, skel, save, mesh_panels, cap).
usage: python draw_rv.py"""
import sys, os, io, json
sys.dont_write_bytecode = True
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection, LineCollection
from PIL import Image
RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/mixamo/review/")
OUT = RV + "out/"; PIC = RV + "pictures/"; os.makedirs(PIC, exist_ok=True)
GHOST = np.array((0.85, 0.86, 0.90)); SOLID = np.array([0.30, 0.47, 0.70]); HOT = np.array([0.85, 0.25, 0.15])


def proj(X, view):
    if view == "front": return np.stack([X[..., 0], X[..., 2]], -1)
    return np.stack([-X[..., 1], X[..., 2]], -1)


def mesh(ax, V, F, view, color, z, shade=True, hot=None, alpha=1.0):
    T = V[F]; xy = proj(T, view)
    depth = (-T[..., 1].mean(1)) if view.startswith("front") else (-T[..., 0].mean(1)); order = np.argsort(depth)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    vd = np.array([0, -1.0, 0]) if view.startswith("front") else np.array([-1.0, 0, 0]); lam = np.clip(np.abs(n @ vd), 0, 1)
    base = np.tile(color, (len(F), 1))
    if hot is not None: base[hot] = HOT
    cols = np.clip(base * (0.55 + 0.45 * lam[:, None]), 0, 1) if shade else base
    ax.add_collection(PolyCollection(xy[order], facecolors=cols[order], edgecolors="none", zorder=z, alpha=alpha))


def skel(ax, P, par, view, color, lw=1.2, z=3, ls="-"):
    xy = proj(P, view); ax.add_collection(LineCollection([[xy[par[k]], xy[k]] for k in range(len(par)) if par[k] >= 0], colors=color, linewidths=lw, zorder=z, linestyles=ls))
    ax.plot(xy[:, 0], xy[:, 1], "o", color=color, ms=2.2, zorder=z)


def save(fig, name):
    buf = io.BytesIO(); fig.savefig(buf, format="png", dpi=100); plt.close(fig)
    im = Image.open(buf).convert("RGB").quantize(colors=64); p = PIC + name; im.save(p, optimize=True)
    kb = os.path.getsize(p) // 1024; print(name, kb, "KB"); assert kb < 400, name


def Z(p): return np.load(OUT + p)


def lim_of(arrs, view, pad=0.05):
    pts = np.concatenate([proj(a, view).reshape(-1, 2) for a in arrs if a is not None]); lo, hi = pts.min(0), pts.max(0); d = pad * (hi - lo).max(); return lo - d, hi + d


def mesh_panels(name, title, cols, foot, views=("front", "side"), size=(16, 10.5), hot_mm=20.0, share=None):
    """cols: dict(head, cap, F, X0 (ghost, may be None), X1, P1 (joints, may be None), tgt (may be None), Xcmp (hot where X1 differs from it))"""
    n = len(cols); fig = plt.figure(figsize=size, dpi=100); fig.suptitle(title, fontsize=12.5, fontweight="bold", y=0.99)
    groups = share or [list(range(n))]
    lims = {}
    for g in groups:
        for v in views:
            L = lim_of([cols[i][k] for i in g for k in ("X0", "X1")], v)
            for i in g: lims[(i, v)] = L
    for i, c in enumerate(cols):
        x = 0.005 + i * (0.99 / n); w = 0.99 / n
        hot = None
        if c.get("Xcmp") is not None: hot = (np.linalg.norm(c["X1"] - c["Xcmp"], axis=1)[c["F"]].max(1) * 1e3 > hot_mm)
        for r, view in enumerate(views):
            h = 0.78 / len(views)
            ax = fig.add_axes([x, 0.15 + (len(views) - 1 - r) * (h + 0.005), w - 0.006, h]); ax.set_aspect("equal"); ax.axis("off")
            if c.get("X0") is not None: mesh(ax, c["X0"], c["F"], view, GHOST, 1, shade=False)
            mesh(ax, c["X1"], c["F"], view, SOLID, 2, hot=hot, alpha=c.get("alpha", 1.0))
            if c.get("P1") is not None: skel(ax, c["P1"], c["par"], view, "#1b2838", 0.6)
            if c.get("tgt") is not None and np.abs(c["tgt"]).sum() > 0: q = proj(np.asarray(c["tgt"])[None], view)[0]; ax.plot([q[0]], [q[1]], marker="x", color="#d4a017", ms=9, mew=2.2, zorder=4)
            lo, hi = lims[(i, view)]; ax.set_xlim(lo[0], hi[0]); ax.set_ylim(lo[1], hi[1])
            if r == 0: ax.set_title(c["head"], fontsize=9.5, fontweight="bold")
            ax.text(0.99, 0.01, view, transform=ax.transAxes, ha="right", va="bottom", fontsize=7, color="gray")
        fig.text(x + 0.003, 0.14, c.get("cap", ""), fontsize=7.6, family="monospace", va="top")
    fig.text(0.5, 0.006, foot, ha="center", fontsize=8.5)
    save(fig, name)


def cap(npz, key, **kw):
    z = Z(npz); g = lambda k: z[key + "|" + k].astype(float) if key + "|" + k in z else None
    d = dict(F=z["FACES"], par=z["parent"], X0=g("X0"), X1=g("X1"), P1=g("P1"), tgt=g("target")); d.update(kw); return d


def capx(npz, key, **kw):
    d = cap(npz, key, **kw)
    for k in ("X0", "P1", "tgt"):
        if d.get(k) is not None and np.ndim(d[k]) == 0: d[k] = None
    return d


def sheet_knee():
    a = "w2_base/caps_mixamo_v53_base.npz"; b = "w2_mc/caps_mixamo_v53_mc.npz"
    rb = {r["case"][:2]: r for r in json.load(open(OUT + "w2_base/r_mixamo_v53_base.json"))["knee"]}; rm = {r["case"][:2]: r for r in json.load(open(OUT + "w2_mc/r_mixamo_v53_mc.json"))["knee"]}
    cols = []
    for k, lab in (("K1", "knee forward-up 300, right foot pinned"), ("K7", "knee up 400, right foot pinned")):
        for npz, rr, who in ((a, rb, "kit v5.3"), (b, rm, "patch: shin keeps its direction")):
            r = rr[k]; cols.append(capx(npz, "knee_" + k, head="%s %s" % (k, who), cap="%s\n%s\nknee %.0f -> %.0f deg (180 = straight)\npops %d (in reach %d), worst %.0f mm\nmiss %.1f mm" % (lab, who, r["knee_deg_start"], r["knee_deg_end"], r["pops"], r["pops_in_reach"], r["pop_max"], r["miss"])))
    mesh_panels("rv_1_knee_lift.png", "Knee dragged up: the kit swings a straight leg (no spring below a dragged knee); with the shin carried along, the knee folds", cols,
                "blue = end pose (no ghost), dark lines = puppet joints, yellow x = mouse target. Patch: review/code_patch/solver/solve_puppet.py RVW_MID_CARRY=1 (springs below a dragged knee/elbow kept and carried). Evaluated rig mesh, headless.")


def sheet_bow():
    cols = []
    for npz, js, key, who in (("w6_base/caps_mixamo_v53_basex.npz", "w6_base/r_mixamo_v53_basex.json", "X05_A", "kit v5.3 + tester map"),
                              ("w7_limbmlo/caps_mixamo_v53_limbmlox.npz", "w7_limbmlo/r_mixamo_v53_limbmlox.json", "X05_A", "neck group 30, spine 10 (M_LO)"),
                              ("w6_cand/caps_mixamo_v53_candx.npz", "w6_cand/r_mixamo_v53_candx.json", "X05_A", "+ anatomical box, no pelvis hold, hips 30"),
                              ("w6_base/caps_mixamo_v53_base.npz", "w6_base/r_mixamo_v53_base.json", "T11_A", "kit v5.3: chest forward (T11)")):
        r = next(t for t in json.load(open(OUT + js))["tasks"] if t["task"].startswith(key[:3]) and t["route"] == "A"); d = r["drags"]
        cols.append(capx(npz, key, head=who, cap="%s\npops %d (in reach %d), worst %.0f mm\nmiss %s mm\nuntouched moved up to %.0f mm" % (r["task"][:34], sum(x["pops"] for x in d), sum(x["pops_in_reach"] for x in d), max(x["pop_max_mm"] for x in d), "/".join("%.0f" % x["miss_release_mm"] for x in d), max(x["free_moved_mm"] for x in d))))
    mesh_panels("rv_2_bow.png", "Bow (head forward-down, feet pinned): the neck folds because the neck group is 10x softer than the spine; chest drag leans the body like a board", cols,
                "pale ghost = start, blue = end pose after release, yellow x = last mouse target. Map limits and the map's stiffness table change nothing here (stiffness is not read by the puppet preset). Evaluated rig mesh, headless.")


def sheet_chest():
    cols = []
    for npz, js, key, who in (("w3_base/caps_mixamo_v53_x_base.npz", "w3_base/r_mixamo_v53_x_base.json", "X06_A", "kit v5.3 (limits +-0.45)"),
                              ("w3_sp08/caps_mixamo_v53_x_sp08.npz", "w3_sp08/r_mixamo_v53_x_sp08.json", "X06_A", "spine limits widened to +-0.8"),
                              ("w3_nohold/caps_mixamo_v53_x_nohold.npz", "w3_nohold/r_mixamo_v53_x_nohold.json", "X06_A", "patch: dragged chest may turn")):
        r = next(t for t in json.load(open(OUT + js))["tasks"] if t["task"].startswith("X06") and t["route"] == "A"); d = r["drags"]
        cols.append(capx(npz, key, head=who, cap="chest sideways 150 then back\nfeet + hips pinned\npops %d (in reach %d), worst %.0f mm\nmiss %s mm\nuntouched moved up to %.0f mm" % (sum(x["pops"] for x in d), sum(x["pops_in_reach"] for x in d), max(x["pop_max_mm"] for x in d), "/".join("%.0f" % x["miss_release_mm"] for x in d), max(x["free_moved_mm"] for x in d))))
    mesh_panels("rv_3_chest_sideways.png", "Chest sideways with hips pinned: not the limits. The dragged chest keeps its world orientation (kit rule), so it cannot move at all", cols,
                "pale ghost = start, blue = end pose after release, yellow x = last mouse target. Without the rule the chest moves but the T-pose arms swing up with it. Evaluated rig mesh, headless.", size=(13, 10.5))


def sheet_t02():
    fig = plt.figure(figsize=(15, 8.0), dpi=100); fig.suptitle("T02 drag 3 (hips + head pinned, hand back from beyond reach): what the window shows vs the exact replay, frame 25 of the drag", fontsize=11.5, y=0.985, fontweight="bold")
    za = np.load(OUT + "w1_base/caps_mixamo_v53_base.npz"); zb = np.load(OUT + "w1_min3/caps_mixamo_v53_min3.npz"); par = za["parent"]
    panels = [("kit: shown (window)", za["PP_T02_A_2|Psol"][25], "#2a5599"), ("kit: exact replay of the same targets", za["vx_T02_A_2|Pexact"], "#b03020"), ("min bend 3 deg: shown", zb["PP_T02_A_2|Psol"][25], "#2a5599")]
    for i, (t, P, c) in enumerate(panels):
        for r, view in enumerate(("front (character right = image left)", "top (forward = up)")):
            ax = fig.add_axes([0.01 + i * 0.33, 0.50 - r * 0.42, 0.31, 0.40]); ax.set_aspect("equal"); ax.axis("off")
            pr = (lambda X: np.stack([X[..., 0], X[..., 2]], -1)) if view.startswith("front") else (lambda X: np.stack([X[..., 0], -X[..., 1]], -1))
            Pg = za["PP_T02_A_2|Psol"][0]
            xy0 = pr(Pg); ax.add_collection(LineCollection([[xy0[par[k]], xy0[k]] for k in range(len(par)) if par[k] >= 0], colors="#c8c8d0", linewidths=2.5))
            xy = pr(P); ax.add_collection(LineCollection([[xy[par[k]], xy[k]] for k in range(len(par)) if par[k] >= 0], colors=c, linewidths=2.0)); ax.plot(xy[:, 0], xy[:, 1], "o", color=c, ms=2.5)
            names = list(za["names"]); el = names.index("farm_R"); ax.plot([xy[el, 0]], [xy[el, 1]], "o", color="#e0a000", ms=7)
            allp = np.concatenate([pr(q[1]) for q in panels] + [xy0]); lo = allp.min(0) - 0.05; hi = allp.max(0) + 0.05; ax.set_xlim(lo[0], hi[0]); ax.set_ylim(lo[1], hi[1])
            if r == 0: ax.set_title(t, fontsize=10, fontweight="bold")
            ax.text(0.99, 0.01, view, transform=ax.transAxes, ha="right", fontsize=7, color="gray")
    fig.text(0.01, 0.01, "grey = pose at the press of this drag (the right arm fully straight after the previous beyond-reach pull), orange dot = right elbow.\nKit: shown and exact differ by up to 289 mm: the exact replay brings the shoulder forward and turns the chest (left arm swings back), the window keeps the shoulder and flares the elbow out sideways.\nThe exact replay jumps back to the shown branch at frame 26; the release pose matches (0.4 mm). With the elbow never straighter than 3 deg the two agree within 11 mm. Solver joints (rig equal within 0.3 mm).", fontsize=8)
    save(fig, "rv_4_T02_elbow.png")


def sheet_session():
    cols = []
    for npz, key, who, js, sec in (("w7_sess/caps_mixamo_v53_sess.npz", "long_end", "30 drags in a row (FK copy)", "w7_sess/r_mixamo_v53_sess.json", "long"),
                                   ("w7_ik/caps_mixamo_v53_ik.npz", "long_end", "30 drags, original IK file, mode keep", "w7_ik/r_mixamo_v53_ik.json", "long"),
                                   ("w8_hp10/caps_mixamo_v53_hp10.npz", "handpose", "hand pose, forearm 10 deg off-plane (FK)", "w8_hp10/r_mixamo_v53_hp10.json", "handpose"),
                                   ("w7_ik/caps_mixamo_v53_ik.npz", "handpose", "hand-made start pose, 3 drags (IK keep)", "w7_ik/r_mixamo_v53_ik.json", "handpose")):
        r = json.load(open(OUT + js)).get(sec, {})
        if sec == "long":
            d = r["drags"]; c = "pops %d (in reach %d), worst %.0f mm\nrig vs solver after release max %.2f mm\nodd controls: %d" % (sum(x["pops"] for x in d), sum(x["pops_in"] for x in d), max(x["pop_max"] for x in d), max(x["rig_vs_solver_after_release_mm"] for x in d), len(r["odd"]))
        else:
            d = r["drags"]; c = "read vs deform bones %.2f mm, touch %.3f mm\npops %d, worst %.0f mm, miss %s mm" % (r["read_vs_deform_heads_mm_max"], r["touch_mesh_mm"], sum(x["pops"] for x in d), max(x["pop_max"] for x in d), "/".join("%.0f" % x["miss"] for x in d))
        cols.append(capx(npz, key, head=who, cap=c))
    mesh_panels("rv_5_session_handpose.png", "Long session (30 drags, pins added and removed) and a start pose made by hand with the rig's own controls", cols,
                "pale ghost = start of the session / the hand-made pose, blue = end. Evaluated rig mesh, headless.")


if __name__ == "__main__":
    for f in (sys.argv[1].split(",") if len(sys.argv) > 1 else ["knee", "bow", "chest", "t02", "session"]): globals()["sheet_" + f]()
