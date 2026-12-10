"""V5 picture sheets (plain Python, matplotlib). Drawn from the EVALUATED rig mesh saved by s2_run.py. Pale ghost = before, solid blue = after, green dot = drag start, orange star = target,
black x = where the dragged point ended, orange arrow start -> target, red-brown round marker = PIN (dot = location, ring = rotation, ring with dot = both), blue square = LOCK (filled = stop,
open = rotation, open with dot = both), thick blue bones = what a lock freezes. Top row front view (the character's left on the right), bottom row side view (the character faces right).
Each sheet: old solver and `puppet` side by side. 1600 px wide, palette PNG under 400 KB. No machine paths, no names in the pictures.
usage: python draw5.py <plain|rigify> [scenario ...]"""
import sys, os, json, io
sys.dont_write_bytecode = True
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection, LineCollection
from matplotlib.lines import Line2D
from PIL import Image
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5/")
GHOST = (0.84, 0.85, 0.90); SOLID = np.array([0.30, 0.47, 0.70]); PINC = "#c0392b"; LOCKC = "#1f4e9c"
KIND = sys.argv[1]; D = W + "results/s2_%s/main/" % KIND; PIC = W + "pictures/"; os.makedirs(PIC, exist_ok=True)
TITLE = dict(plain="plain biped (auto map)", rigify="Rigify light biped, through its control rig")
SOL = dict(old="old solver", puppet="puppet")


def proj(X, view):
    if view == "front": return np.stack([X[..., 0], X[..., 2]], -1)
    return np.stack([-X[..., 1], X[..., 2]], -1)


def mesh(ax, V, F, view, color, z, shade=True):
    T = V[F]; xy = proj(T, view)
    depth = (-T[..., 1].mean(1)) if view == "front" else (-T[..., 0].mean(1)); order = np.argsort(depth)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    vd = np.array([0, -1.0, 0]) if view == "front" else np.array([-1.0, 0, 0])
    lam = np.clip(np.abs(n @ vd), 0, 1)
    cols = np.clip(np.asarray(color)[None, :] * (0.55 + 0.45 * lam[:, None]), 0, 1) if shade else np.tile(np.asarray(color), (len(F), 1))
    ax.add_collection(PolyCollection(xy[order], facecolors=cols[order], edgecolors="none", zorder=z))


def panel(ax, c, F, view, lim):
    mesh(ax, c["X0"], F, view, np.array(GHOST), 1, shade=False); mesh(ax, c["X1"], F, view, SOLID, 2)
    P1 = c["P1"]; xy1 = proj(P1, view); xy0 = proj(c["P0"], view); par = c["parent"]
    segs = [[xy1[par[i]], xy1[i]] for i in range(1, len(par))]; ax.add_collection(LineCollection(segs, colors="#1b2838", linewidths=0.6, zorder=3))
    if c["frozen"]:
        fz = set(c["frozen"]); ax.add_collection(LineCollection([[xy1[par[i]], xy1[i]] for i in range(1, len(par)) if i in fz], colors=LOCKC, linewidths=2.4, zorder=4))
    dj = c["dj"]; s = xy0[dj]; t = proj(np.asarray(c["target"]), view)
    ax.annotate("", xy=t, xytext=s, arrowprops=dict(arrowstyle="-|>", color="#d9822b", lw=1.5), zorder=6)
    ax.plot(*s, "o", ms=5, color="#2e8b57", mec="w", mew=0.6, zorder=7); ax.plot(*t, "*", ms=11, color="#f0a030", mec="#7a4a00", mew=0.6, zorder=7); ax.plot(*xy1[dj], "x", ms=7, color="k", mew=1.6, zorder=8)
    pinj = {}
    for j, al in c["pins"]:
        q = xy1[j] if al is None else xy1[j] + al[1] * (xy1[al[0]] - xy1[j]); pinj.setdefault(j, [q, "loc"])
    for j in c["pin_rot"]:
        if j in pinj: pinj[j][1] = "both"
        else: pinj[j] = [xy1[j], "rot"]
    for j, (q, kind) in pinj.items():
        if kind in ("rot", "both"): ax.plot(*q, "o", ms=11, mfc="none", mec=PINC, mew=2.0, zorder=9)
        if kind in ("loc", "both"): ax.plot(*q, "o", ms=5.5, color=PINC, mec="w", mew=0.5, zorder=10)
    for lk in c["locks"]:
        j = c["names"].index(lk["joint"]); q = xy1[j]
        if lk["stop"] and not lk["rot"]: ax.plot(*q, "s", ms=8, color=LOCKC, mec="w", mew=0.6, zorder=9)
        else:
            ax.plot(*q, "s", ms=12, mfc="none", mec=LOCKC, mew=2.0, zorder=9)
            if lk["stop"]: ax.plot(*q, "s", ms=4.5, color=LOCKC, zorder=10)
    ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
    for s_ in ax.spines.values(): s_.set_color("#bbbbbb")
    ax.set_xlim(*lim[0]); ax.set_ylim(*lim[1])


def legend(ax):
    ax.axis("off")
    h = [Line2D([], [], marker="o", ls="none", ms=6, color=PINC, mec="w", label="PIN location"), Line2D([], [], marker="o", ls="none", ms=11, mfc="none", mec=PINC, mew=2, label="PIN rotation"),
         Line2D([], [], marker="s", ls="none", ms=8, color=LOCKC, mec="w", label="LOCK stop (solve ends here)"), Line2D([], [], marker="s", ls="none", ms=11, mfc="none", mec=LOCKC, mew=2, label="LOCK rotation (joint rigid)"),
         Line2D([], [], color=LOCKC, lw=2.4, label="bones a lock freezes"), Line2D([], [], marker="o", ls="none", ms=6, color="#2e8b57", label="drag start"),
         Line2D([], [], marker="*", ls="none", ms=11, color="#f0a030", mec="#7a4a00", label="target"), Line2D([], [], marker="x", ls="none", ms=7, color="k", mew=1.6, label="where it ended"),
         matplotlib.patches.Patch(color=GHOST, label="before (ghost)"), matplotlib.patches.Patch(color=SOLID, label="after")]
    ax.legend(handles=h, loc="center", ncol=5, fontsize=9.5, frameon=False, handletextpad=0.4, columnspacing=1.6)


def save(fig, name):
    buf = io.BytesIO(); fig.savefig(buf, dpi=100, format="png"); plt.close(fig)
    im = Image.open(buf).convert("RGB")
    if im.size[0] != 1600: im = im.resize((1600, int(im.size[1] * 1600 / im.size[0])), Image.LANCZOS)
    im = im.quantize(colors=160, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE); im.save(PIC + name, optimize=True)
    return os.path.getsize(PIC + name)


def load_caps(sn):
    a = np.load(D + "caps_%s.npz" % sn); meta = json.load(open(D + "caps_%s.json" % sn)); names = [str(x) for x in a["names"]]; out = {}
    for key, m in meta.items():
        c = dict(m); c.update({f: a["%s|%s" % (key, f)].astype(float) for f in ("X0", "X1", "P0", "P1", "target")}); c["parent"] = a["parent"]; c["names"] = names; out[key] = c
    return out, a["FACES"]


def sheet(name, title, cols, F, foot):
    """cols: list of (label, cap, caption lines)"""
    n = len(cols); pts = {"front": [], "side": []}
    for _, c, _ in cols:
        for v in pts:
            for X in (c["X0"], c["X1"]): pts[v].append(proj(X, v))
            pts[v].append(proj(np.asarray(c["target"])[None], v))
    lim = {}
    for v in pts:
        a = np.concatenate(pts[v]); lo = a.min(0) - 0.06; hi = a.max(0) + 0.06; lim[v] = ((lo[0], hi[0]), (lo[1], hi[1]))
    wf = lim["front"][0][1] - lim["front"][0][0]; hf = lim["front"][1][1] - lim["front"][1][0]; ws = lim["side"][0][1] - lim["side"][0][0]; hs = lim["side"][1][1] - lim["side"][1][0]
    colw = 16.0 / n; h_front = min(colw * hf / wf, 5.2); h_side = min(colw * hs / ws, 5.2)
    H = 0.6 + h_front + h_side + 1.55 + 0.5
    fig = plt.figure(figsize=(16, H)); fig.text(0.5, 1 - 0.28 / H, title, ha="center", va="center", fontsize=12.5, weight="bold")
    for i, (lab, c, cap) in enumerate(cols):
        x0 = i / n
        axf = fig.add_axes([x0 + 0.004, 1 - (0.6 + h_front) / H, 1 / n - 0.008, h_front / H]); axs = fig.add_axes([x0 + 0.004, 1 - (0.6 + h_front + h_side) / H, 1 / n - 0.008, h_side / H])
        panel(axf, c, F, "front", lim["front"]); panel(axs, c, F, "side", lim["side"])
        axf.set_title(lab, fontsize=10.5, pad=3, weight="bold" if "puppet" in lab else None)
        axf.text(0.98, 0.02, "front", transform=axf.transAxes, fontsize=7.5, color="#888888", ha="right", va="bottom"); axs.text(0.98, 0.02, "side", transform=axs.transAxes, fontsize=7.5, color="#888888", ha="right", va="bottom")
        fig.text(x0 + 0.008, 1 - (0.6 + h_front + h_side + 0.08) / H, "\n".join(cap), ha="left", va="top", fontsize=8.6, family="DejaVu Sans Mono", linespacing=1.35)
    la = fig.add_axes([0, 0.0, 1, 0.5 / H]); legend(la)
    if foot: fig.text(0.5, 0.5 / H + 0.01, foot, ha="center", va="bottom", fontsize=8.6, color="#444444")
    return save(fig, name)


def cap_lines(r, extra=()):
    L = ["miss %.1f mm" % r["miss_rig_mm"], "pins moved %.2f mm" % r["pin_rig_max_mm"], "free parts %.0f mm" % r["free_move_max_mm"], "head %.0f chest %.0f hand2 %.0f" % (r["head_mm"], r["chest_mm"], r["other_hand_mm"]),
         "step %.0f ms (worst %.0f)" % (r["ms_step_median"], r["ms_step_max"])]
    return L + list(extra)


def SN(sn):
    R_ = json.load(open(D + "s2_%s_%s.json" % (KIND, "S" if sn.startswith("S") else "N")))["results"][sn]
    caps, F = load_caps(sn); labs = []
    for r in R_:
        if r["label"] not in labs: labs.append(r["label"])
    rec = {(r["solver"], r["label"]): r for r in R_}
    sel = [labs[0]]
    if len(labs) > 1:
        best = max(labs[1:], key=lambda l: abs(rec[("old", l)]["free_move_max_mm"] - rec[("puppet", l)]["free_move_max_mm"])); sel.append(best)
    cols = []
    for l in sel:
        for sol in ("old", "puppet"):
            r = rec[(sol, l)]; cols.append(("%s | %s" % (SOL[sol], l), caps["%s|%s|%s" % (sn, sol, l)], cap_lines(r)))
    note = json.load(open(W + "scripts/notes5.json"))[sn]
    return sheet("%s_%s.png" % (KIND, sn), "%s: %s (%s)" % (sn, note, TITLE[KIND]), cols, F, None)


E_PICK = dict(E1="PIN_rot", E2="LOCK_both", E2b="LOCK_both", E3="LOCK_stop", E4="PIN_loc", E4b="PIN_loc", E5="LOCK_both")
def EC(cn):
    R_ = json.load(open(D + "s2_%s_E.json" % KIND))["results"]["E"]; caps, F = load_caps(cn); kind = E_PICK[cn]
    r0 = [r for r in R_ if r["case"] == cn]; lab = r0[-1]["label"] if cn == "E3" else r0[0]["label"]
    cols = []
    for sol in ("old", "puppet"):
        for k in ("none", kind):
            r = [x for x in r0 if x["solver"] == sol and x["kind"] == k and x["label"] == lab][0]; c = caps["%s|%s|%s|%s" % (cn, sol, k, lab)]
            cols.append(("%s | %s" % (SOL[sol], "no pin or lock" if k == "none" else k.replace("_", " ")), c, cap_lines(r)))
    note = json.load(open(W + "scripts/notes5.json"))[cn]
    return sheet("%s_%s.png" % (KIND, cn), "%s: %s (%s) - drag: %s" % (cn, note, TITLE[KIND], lab), cols, F, None)


if __name__ == "__main__":
    which = sys.argv[2:] or ["S%d" % i for i in range(1, 9)] + ["N%d" % i for i in range(1, 11)] + list(E_PICK)
    for sn in which:
        sz = EC(sn) if sn.startswith("E") else SN(sn); print(KIND, sn, sz // 1024, "KB", flush=True)
