"""Pictures (system Python, matplotlib): reads results/*.json and results/npz/*.npz written by the Bforartists runs.
Front view = looking at the character from the front (character's left on the right of the picture); side view = from the character's right side (character faces right).
Ghost = mesh before the drag (pale), solid = mesh after. Pins = red circles labelled PIN, locks = blue squares labelled LOCK (the locked part is drawn with thick blue bones)."""
import sys, os, json, io
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection, LineCollection
from PIL import Image
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/pins/")
FACES = np.load(W + "results/npz/faces.npy")
MAP = json.load(open(W + "results/maps/A_lim.json"))
VNAME = {"D": "kit default", "Bs": "rot. stiffness soft", "B": "rot. stiffness centre-out", "Bh": "rot. stiffness hard", "X": "position springs (solver copy)",
         "pin": "PIN only (no lock)", "Lw": "LOCK, world reading", "Ll": "LOCK, local reading", "Lk": "LOCK kit-only (stiffness 1e7)", "mid": "pin mid-forearm (limits on)", "elbow": "pin at elbow (limits on)", "mid_nolim": "pin mid-forearm (no limits)", "elbow_nolim": "pin at elbow (no limits)"}
BLUE = np.array([0.20, 0.42, 0.72]); GHOST = (0.80, 0.82, 0.88)


def load(sn, vn):
    p = W + "results/%s_%s.json" % (sn, vn)
    if not os.path.exists(p): return None, None
    return json.load(open(p)), np.load(W + "results/npz/%s_%s.npz" % (sn, vn))


def parents(names):
    out = []
    for n in names:
        if n == "pinmid": out.append(names.index("mixamorig:RightForeArm")); continue
        out.append(names.index(MAP["joints"][n]["parent"]) if MAP["joints"][n]["parent"] else -1)
    return out


def proj(X, view):
    return np.stack([X[..., 0], X[..., 2]], -1) if view == "front" else np.stack([-X[..., 1], X[..., 2]], -1)


def tri_poly(M, view):
    T = M[FACES]                      # (nt,3,3)
    depth = T[..., 1].mean(1) if view == "front" else T[..., 0].mean(1)
    order = np.argsort(-depth)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); n /= (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)
    v = np.array([0, 1.0, 0]) if view == "front" else np.array([1.0, 0, 0])
    sh = 0.55 + 0.45 * np.abs(n @ v)
    return proj(T, view)[order], sh[order]


def extent(meta_list, arr_list, view):
    pts = []
    for a in arr_list:
        pts += [proj(a["M1"].reshape(-1, 3), view), proj(a["M0"].reshape(-1, 3), view), proj(a["target"].reshape(-1, 3), view)]
    P = np.concatenate(pts); lo = P.min(0) - 0.08; hi = P.max(0) + 0.08
    return lo, hi


def draw_panel(ax, view, M0, M1, P1, P0, pins, pin_labels, drag_start, target, frozen, lock, names, par, title, lim, achieved=None):
    pc = PolyCollection(tri_poly(M0, view)[0], facecolors=[GHOST], edgecolors="none", alpha=0.55, zorder=1); ax.add_collection(pc)
    poly, sh = tri_poly(M1, view)
    ax.add_collection(PolyCollection(poly, facecolors=[tuple(BLUE * s) for s in sh], edgecolors=[tuple(BLUE * s * 0.9) for s in sh], linewidths=0.2, alpha=0.95, zorder=2))
    segs = []; fsegs = []
    for i, p in enumerate(par):
        if p < 0: continue
        seg = proj(np.stack([P1[p], P1[i]]), view)
        (fsegs if i in frozen else segs).append(seg)
    ax.add_collection(LineCollection(segs, colors="#222222", linewidths=0.7, zorder=3))
    if fsegs: ax.add_collection(LineCollection(fsegs, colors="#0b3d91", linewidths=2.6, zorder=3))
    for (jn, lab) in pins:
        i = names.index(jn); xy = proj(P0[i], view)
        ax.scatter([xy[0]], [xy[1]], s=70, c="#d62728", edgecolors="white", linewidths=1.0, zorder=6)
        x0 = float(xy[0]) if view == "front" else 0.0
        if view == "front" and abs(x0) > 0.5: off, ha = ((6, 5), "left") if x0 < 0 else ((-6, 5), "right")
        elif view == "front": off, ha = ((-6, 5), "right") if x0 < 0 else ((6, 5), "left")
        else: off, ha = (6, 5), "left"
        ax.annotate("PIN " + lab, xy, xytext=off, textcoords="offset points", fontsize=6.5, color="#d62728", fontweight="bold", zorder=7, ha=ha,
                    bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.8))
    if lock:
        i = names.index(lock["marker"]); xy = proj(P0[i], view)
        ax.scatter([xy[0]], [xy[1]], s=85, marker="s", c="#1f4fbf", edgecolors="white", linewidths=1.0, zorder=6)
        ax.annotate("LOCK " + lock["label"], xy, xytext=(-6, -11), textcoords="offset points", fontsize=6.5, color="#1f4fbf", fontweight="bold", ha="right", zorder=7,
                    bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.8))
    s = proj(drag_start, view); t = proj(target, view)
    ax.annotate("", xy=t, xytext=s, arrowprops=dict(arrowstyle="-|>", color="#e07b00", lw=1.6), zorder=5)
    ax.scatter([s[0]], [s[1]], s=34, c="#2ca02c", edgecolors="white", linewidths=0.8, zorder=6)
    ax.scatter([t[0]], [t[1]], s=95, marker="*", c="#ff9f1c", edgecolors="black", linewidths=0.6, zorder=6)
    if achieved is not None:
        a = proj(achieved, view); ax.scatter([a[0]], [a[1]], s=28, marker="x", c="black", linewidths=1.2, zorder=7)
    ax.set_xlim(lim[0][0], lim[1][0]); ax.set_ylim(lim[0][1], lim[1][1]); ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
    for sp in ax.spines.values(): sp.set_color("#bbbbbb")
    ax.set_title(title, fontsize=7.5)


def shortlabel(jn): return jn.replace("mixamorig:", "")


def rec_info(meta, k):
    names = meta["joint_names"]; sn = meta["scenario"]
    pins = []
    for pid in meta.get("pinned", []) if "pinned_per_drag" not in meta else meta["pinned_per_drag"][k]:
        lab, jn = meta["pin_labels"][pid]; pins.append((jn, lab))
    lock = None
    if meta.get("lock"): lock = dict(marker=meta["lock"]["marker"], label=shortlabel(meta["lock"]["marker"]).replace("RightShoulder", "chest").replace("Neck", "neck").replace("RightArm", "shoulder R").replace("Hips", "hips"))
    return pins, lock


def figure_to_png(fig, path, colors=96):
    buf = io.BytesIO(); fig.savefig(buf, format="png", dpi=100); plt.close(fig); buf.seek(0)
    im = Image.open(buf).convert("RGB").quantize(colors=colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    im.save(path, optimize=True)
    return os.path.getsize(path)


def variant_figure(sn, vn, out):
    meta, arr = load(sn, vn)
    if meta is None: return None
    names = meta["joint_names"]; par = parents(names); n = len(meta["records"]); ncols = min(n, 4)
    nrows = int(np.ceil(n / ncols)); views = ["front", "side"]
    fz = set(meta.get("lock_joint_ids", []))
    fig = plt.figure(figsize=(4.0 * ncols, 4.6 * nrows * 2 + 0.7))
    gs = fig.add_gridspec(nrows * 2, ncols, top=1 - 0.7 / (4.6 * nrows * 2 + 0.7), bottom=0.01, left=0.01, right=0.99, hspace=0.12, wspace=0.04)
    fig.suptitle("%s: %s | %s | %s | ghost = before, solid = after, green = drag start, star = target, x = reached" % (sn, meta["note"], VNAME.get(vn, vn), "front rows, then side rows"), fontsize=8.5, y=0.995)
    for vi, view in enumerate(views):
        lim = extent([meta], [arr], view)
        for k in range(n):
            r, c = divmod(k, ncols); ax = fig.add_subplot(gs[vi * nrows + r, c]); rec = meta["records"][k]
            pins, lock = rec_info(meta, k)
            nm = rec["named_move_mm"]
            title = "%s [%s]\nmiss %.0f mm | head %.0f chest %.0f hips %.0f | hand L %.0f | feet %.0f/%.0f" % (rec["label"], view, rec["target_miss_mm"], nm["head"], nm["chest"], nm["hips"], nm["handL"], nm["footL"], nm["footR"])
            draw_panel(ax, view, arr["M0"][k], arr["M1"][k], arr["P1"][k], arr["P0"][k], pins, None, arr["start"][k], arr["target"][k], fz, lock, names, par, title, lim,
                       achieved=arr["P1"][k][names.index(rec["drag_joint"])])
    return figure_to_png(fig, out)


def caption(meta, k, kind):
    rec = meta["records"][k]; nm = rec["named_move_mm"]; recs = meta["records"]
    L = ["miss %.0f mm (worst of %d: %.0f)" % (rec["target_miss_mm"], len(recs), max(r["target_miss_mm"] for r in recs)),
         "pins moved %.2f mm (worst %.2f)" % (rec["pin_move_max_mm"], max(r["pin_move_max_mm"] for r in recs)),
         "head %.0f  chest %.0f  hips %.0f mm" % (nm["head"], nm["chest"], nm["hips"]),
         "other hand %.0f  feet %.0f/%.0f mm" % (nm["handL"], nm["footL"], nm["footR"]),
         "worst of all: head %.0f, feet %.0f" % (max(r["named_move_mm"]["head"] for r in recs), max(max(r["named_move_mm"]["footL"], r["named_move_mm"]["footR"]) for r in recs)),
         "over limit: %.2f deg" % max(r["limit_excess_max_deg"] for r in recs)]
    if kind == "K":
        L = ["miss %.0f mm (worst of %d: %.0f)" % (rec["target_miss_mm"], len(recs), max(r["target_miss_mm"] for r in recs)),
             "head turn: world %.0f, local %.0f deg" % (rec["head_world_turn_deg"], rec["head_local_turn_deg"]),
             "frozen part: world %.0f, local %.1f deg" % (rec["frozen_world_turn_max_deg"], rec["frozen_local_turn_max_deg"]),
             "head %.0f chest %.0f hips %.0f mm" % (nm["head"], nm["chest"], nm["hips"]),
             "other hand %.0f feet %.0f/%.0f mm" % (nm["handL"], nm["footL"], nm["footR"]),
             "worst frozen local turn %.1f deg" % max(r["frozen_local_turn_max_deg"] for r in recs)]
    return L


def sheet(sn, variants, rep, out, kind="S"):
    data = [(v,) + load(sn, v) for v in variants]; data = [d for d in data if d[1] is not None]
    if not data: return None
    nv = len(data); names = data[0][1]["joint_names"]; par = parents(names)
    fig = plt.figure(figsize=(16, 10.8))
    gs = fig.add_gridspec(3, nv, height_ratios=[4.2, 3.4, 1.7], top=0.955, bottom=0.01, left=0.005, right=0.995, hspace=0.06, wspace=0.03)
    lab = data[0][1]["records"][rep]["label"]
    fig.suptitle("%s: %s | target: %s | ghost = before, solid = after | red circle = PIN, blue square = LOCK (thick blue bones = locked part)" % (sn, data[0][1]["note"], lab), fontsize=9.5, y=0.985)
    arrs = [d[2] for d in data]
    for vi, view in enumerate(["front", "side"]):
        lim = extent([d[1] for d in data], arrs, view)
        for ci, (v, meta, arr) in enumerate(data):
            ax = fig.add_subplot(gs[vi, ci]); rec = meta["records"][rep]; pins, lock = rec_info(meta, rep)
            fz = set(meta.get("lock_joint_ids", []))
            draw_panel(ax, view, arr["M0"][rep], arr["M1"][rep], arr["P1"][rep], arr["P0"][rep], pins, None, arr["start"][rep], arr["target"][rep], fz, lock, names, par,
                       VNAME.get(v, v) + " [%s]" % view if vi == 0 else "[%s]" % view, lim, achieved=arr["P1"][rep][names.index(rec["drag_joint"])])
    for ci, (v, meta, arr) in enumerate(data):
        ax = fig.add_subplot(gs[2, ci]); ax.axis("off")
        ax.text(0.02, 0.95, "\n".join(caption(meta, rep, kind)), va="top", ha="left", fontsize=8.2, family="monospace", transform=ax.transAxes)
    return figure_to_png(fig, out, colors=64)


def sheet_s8(variants, out):
    data = [(v,) + load("S8", v) for v in variants]; nv = len(data); names = data[0][1]["joint_names"]; par = parents(names)
    rows = [(0, "step 1: pull right hand, nothing pinned"), (3, "step 2 end: shoulders pinned, hand swept (3 drags)"), (5, "step 3 end: elbow pinned, hand placed (2 drags)")]
    fig = plt.figure(figsize=(16, 15.5)); gs = fig.add_gridspec(4, nv, height_ratios=[4.4, 4.4, 4.4, 2.0], top=0.955, bottom=0.01, left=0.005, right=0.995, hspace=0.08, wspace=0.03)
    fig.suptitle("S8: animator sequence, each drag starts from the pose the previous one left | ghost = pose before that drag, solid = after | front view", fontsize=9.5, y=0.985)
    lim = extent([d[1] for d in data], [d[2] for d in data], "front")
    for ri, (k, rl) in enumerate(rows):
        for ci, (v, meta, arr) in enumerate(data):
            ax = fig.add_subplot(gs[ri, ci]); rec = meta["records"][k]; pins, lock = rec_info(meta, k); nm = rec["named_move_mm"]
            draw_panel(ax, "front", arr["M0"][k], arr["M1"][k], arr["P1"][k], arr["P0"][k], pins, None, arr["start"][k], arr["target"][k], set(), lock, names, par,
                       "%s | %s\n%s: miss %.0f | head %.0f chest %.0f hips %.0f feet %.0f/%.0f" % (VNAME[v], rl.split(":")[0], rec["label"], rec["target_miss_mm"], nm["head"], nm["chest"], nm["hips"], nm["footL"], nm["footR"]), lim,
                       achieved=arr["P1"][k][names.index(rec["drag_joint"])])
    for ci, (v, meta, arr) in enumerate(data):
        ax = fig.add_subplot(gs[3, ci]); ax.axis("off"); R_ = meta["records"]
        L = ["worst miss per step: %s" % " / ".join("%.0f" % max(r["target_miss_mm"] for r in R_ if r["step"] == s) for s in (1, 2, 3)),
             "worst head move per step: %s" % " / ".join("%.0f" % max(r["named_move_mm"]["head"] for r in R_ if r["step"] == s) for s in (1, 2, 3)),
             "worst feet move per step: %s" % " / ".join("%.0f" % max(max(r["named_move_mm"]["footL"], r["named_move_mm"]["footR"]) for r in R_ if r["step"] == s) for s in (1, 2, 3)),
             "worst pin move: %.2f mm | limit excess %.2f deg" % (max(r["pin_move_max_mm"] for r in R_), max(r["limit_excess_max_deg"] for r in R_))]
        ax.text(0.02, 0.95, "\n".join(L), va="top", ha="left", fontsize=8.5, family="monospace", transform=ax.transAxes)
    return figure_to_png(fig, out, colors=64)



KIND = {"none": None, "Ploc": ("o", "loc", "#d62728", "PIN loc"), "Prot": ("o", "rot", "#d62728", "PIN rot"), "Pboth": ("o", "both", "#d62728", "PIN loc+rot"),
        "Lloc": ("s", "loc", "#1f4fbf", "LOCK loc"), "Lrotl": ("s", "rot", "#1f4fbf", "LOCK rot (local)"), "Lrotw": ("s", "rot", "#1f4fbf", "LOCK rot (world)"), "Lboth": ("s", "both", "#1f4fbf", "LOCK loc+rot")}
KNAME = {"none": "no pin, no lock (reference)", "Ploc": "PIN location", "Prot": "PIN rotation", "Pboth": "PIN location + rotation", "Lloc": "LOCK location", "Lrotl": "LOCK rotation, local reading",
         "Lrotw": "LOCK rotation, world reading", "Lboth": "LOCK location + rotation"}


def glyph(ax, xy, shape, mode, color, size=1.0, zorder=8):
    if mode in ("rot", "both"): ax.scatter([xy[0]], [xy[1]], s=230 * size, marker=shape, facecolors="none", edgecolors=color, linewidths=2.2, zorder=zorder)
    if mode in ("loc", "both"): ax.scatter([xy[0]], [xy[1]], s=50 * size, marker=shape, c=color, edgecolors="white", linewidths=0.8, zorder=zorder + 1)


def legend_axes(fig, rect):
    ax = fig.add_axes(rect); ax.axis("off"); ax.set_xlim(0, 16); ax.set_ylim(0, 1)
    items = [(0.3, "o", "loc", "#d62728", "PIN loc"), (2.6, "o", "rot", "#d62728", "PIN rot"), (4.9, "o", "both", "#d62728", "PIN loc+rot"),
             (7.6, "s", "loc", "#1f4fbf", "LOCK loc"), (9.9, "s", "rot", "#1f4fbf", "LOCK rot"), (12.2, "s", "both", "#1f4fbf", "LOCK loc+rot")]
    for x, sh, md, col, lab in items:
        glyph(ax, (x + 0.2, 0.55), sh, md, col, 0.8); ax.text(x + 0.7, 0.55, lab, va="center", fontsize=8)
    ax.text(14.3, 0.55, "dot = location\nring = rotation\nround = world space (PIN)\nsquare = hierarchy (LOCK)", va="center", fontsize=6.5)


def v_sheet(sn, rep, out, kinds=("none", "Ploc", "Prot", "Pboth", "Lloc", "Lrotl", "Lrotw", "Lboth")):
    data = [(k,) + load(sn, k) for k in kinds]; data = [d for d in data if d[1] is not None]
    names = data[0][1]["joint_names"]; par = parents(names); J = data[0][1]["test_joint"]; ji = names.index(J)
    fig = plt.figure(figsize=(16, 14.2)); outer = fig.add_gridspec(2, 4, top=0.945, bottom=0.05, left=0.005, right=0.995, hspace=0.04, wspace=0.03)
    lab = data[0][1]["records"][rep]["label"]
    fig.suptitle("%s: %s | target: %s | ghost = before, solid = after | thick blue bones = joints the lock freezes or holds" % (sn, data[0][1]["note"], lab), fontsize=9.5, y=0.985)
    lims = {v: extent([d[1] for d in data], [d[2] for d in data], v) for v in ("front", "side")}
    cr = VCROP.get(sn)
    if cr: lims = {v: (np.array([cr[v][0], cr[v][2]]), np.array([cr[v][1], cr[v][3]])) for v in ("front", "side")}
    for ci, (k, meta, arr) in enumerate(data):
        r, c = divmod(ci, 4); stack = sn in ("V1", "V1b")
        sub = outer[r, c].subgridspec(3, 1, height_ratios=[2.3, 2.3, 1.7], hspace=0.12) if stack else outer[r, c].subgridspec(2, 2, height_ratios=[5.2, 1.9], wspace=0.04, hspace=0.04)
        rec = meta["records"][rep]; fz = set(meta.get("lock_joint_ids", []))
        base = [(sc_pin[1], sc_pin[0]) for sc_pin in [(meta["pin_labels"][q][0], meta["pin_labels"][q][1]) for q in meta["base_pinned"]]]
        for vi, view in enumerate(("front", "side")):
            ax = fig.add_subplot(sub[vi, 0] if stack else sub[0, vi])
            draw_panel(ax, view, arr["M0"][rep], arr["M1"][rep], arr["P1"][rep], arr["P0"][rep], [], None, arr["start"][rep], arr["target"][rep], fz, None, names, par,
                       (KNAME[k] if vi == 0 else "") + ("\n[%s]" % view), lims[view], achieved=arr["P1"][rep][names.index(rec["drag_joint"])])
            for jn, lb in base:
                xy = proj(arr["P0"][rep][names.index(jn)], view); glyph(ax, xy, "o", "both", "#d62728", 0.6)
            if KIND[k]:
                sh, md, col, tx = KIND[k]; xy = proj(arr["P0"][rep][ji], view); glyph(ax, xy, sh, md, col, 1.0)
                ax.annotate(tx, xy, xytext=(8, 6), textcoords="offset points", fontsize=7, color=col, fontweight="bold", zorder=9, bbox=dict(boxstyle="round,pad=0.1", fc="white", ec="none", alpha=0.85))
        cax = fig.add_subplot(sub[2, 0] if stack else sub[1, :]); cax.axis("off")
        L = ["target miss %.0f mm (worst of %d: %.0f)" % (rec["target_miss_mm"], len(meta["records"]), max(x["target_miss_mm"] for x in meta["records"])),
             "%s: moved %.0f mm, turned world %.0f / local %.0f deg" % (meta["test_label"], rec["test_joint_move_mm"], rec["test_joint_world_turn_deg"], rec["test_joint_local_turn_deg"]),
             "head %.0f hips %.0f feet %.0f/%.0f mm" % (rec["named_move_mm"]["head"], rec["named_move_mm"]["hips"], rec["named_move_mm"]["footL"], rec["named_move_mm"]["footR"]),
             "base pins moved max %.2f mm" % max(x["pin_move_max_mm"] for x in meta["records"])]
        cax.text(0.02, 0.97, "\n".join(L), va="top", ha="left", fontsize=7.6, family="monospace", transform=cax.transAxes)
    legend_axes(fig, [0.02, 0.005, 0.96, 0.04])
    return figure_to_png(fig, out, colors=64)


VCROP = dict(V1=dict(front=(-1.3, 0.3, 1.05, 1.95), side=(-0.75, 0.65, 1.05, 1.95)), V1b=dict(front=(-1.3, 0.3, 1.05, 1.95), side=(-0.75, 0.65, 1.05, 1.95)),
             V2=dict(front=(-0.55, 0.55, 0.6, 1.95), side=(-0.55, 0.65, 0.6, 1.95)), V3=dict(front=(-0.6, 0.6, -0.05, 1.2), side=(-0.6, 0.7, -0.05, 1.2)))
VREP = dict(V1=0, V1b=0, V2=0, V3=1)

REP = dict(S1=0, S2=0, S3=5, S4=1, S5=0, S6=0, S7=0, K1a=0, K1b=1, K1c=0, K2=0, K3=1, K4=1, K5=1, K6=1, K7=2)
SV = ["D", "Bs", "B", "Bh", "X"]; KV = ["pin", "Lw", "Ll"]


if __name__ == "__main__":
    os.makedirs(W + "pictures/detail", exist_ok=True); os.makedirs(W + "pictures/sheets", exist_ok=True)
    sizes = {}
    what = sys.argv[1:] or ["all"]
    for sn in ["V1", "V1b", "V2", "V3"]:
        if what != ["all"] and sn not in what: continue
        for v in ("none", "Ploc", "Prot", "Pboth", "Lloc", "Lrotl", "Lrotw", "Lboth"):
            pass
        r = v_sheet(sn, VREP[sn], W + "pictures/sheets/SHEET_%s.png" % sn)
        if r: sizes["sheets/SHEET_%s" % sn] = r
    for sn in ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8", "S9", "K1a", "K1b", "K1c", "K2", "K3", "K4", "K5", "K6", "K7"]:
        if what != ["all"] and sn not in what: continue
        if sn.startswith("K"): vs = ["pin", "Lw", "Ll", "Lk"]
        elif sn == "S9": vs = ["mid", "elbow", "mid_nolim", "elbow_nolim"]
        else: vs = SV
        for v in vs:
            r = variant_figure(sn, v, W + "pictures/detail/%s_%s.png" % (sn, v))
            if r: sizes["detail/%s_%s" % (sn, v)] = r
        if sn.startswith("K"): r = sheet(sn, KV, REP[sn], W + "pictures/sheets/SHEET_%s.png" % sn, "K")
        elif sn == "S8": r = sheet_s8(["D", "B", "X"], W + "pictures/sheets/SHEET_S8.png")
        elif sn == "S9": r = sheet(sn, vs, 0, W + "pictures/sheets/SHEET_S9.png", "S")
        else: r = sheet(sn, SV, REP[sn], W + "pictures/sheets/SHEET_%s.png" % sn, "S")
        if r: sizes["sheets/SHEET_%s" % sn] = r
    json.dump(sizes, open(W + "results/picture_sizes.json", "w"), indent=1)
    print({k: v // 1024 for k, v in sizes.items()})
