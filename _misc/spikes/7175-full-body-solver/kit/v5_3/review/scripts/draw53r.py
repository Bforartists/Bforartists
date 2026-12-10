"""review v5.3 pictures from the caps_*.npz / raw_*.npz of rvw.py (evaluated rig mesh / solver joints). Mesh drawing copied from the v5.2 review (drawr.py).
PNG palette images, checked < 400 KB. usage: python draw53r.py <sheet>[,<sheet>]   sheets: twitch, vx, timeline, carry1, carry2, elbow, fade"""
import sys, os, io, json, glob
sys.dont_write_bytecode = True
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection, LineCollection
from PIL import Image
RV = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_3/review/")
OUT = RV + "out/"; PIC = RV + "pictures/"; os.makedirs(PIC, exist_ok=True)
GHOST = np.array((0.85, 0.86, 0.90)); SOLID = np.array([0.30, 0.47, 0.70]); HOT = np.array([0.85, 0.25, 0.15])


def proj(X, view):
    if view == "front": return np.stack([X[..., 0], X[..., 2]], -1)
    return np.stack([-X[..., 1], X[..., 2]], -1)


def mesh(ax, V, F, view, color, z, shade=True, hot=None, alpha=1.0):
    T = V[F]; xy = proj(T, view)
    depth = (-T[..., 1].mean(1)) if view == "front" else (-T[..., 0].mean(1)); order = np.argsort(depth)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    vd = np.array([0, -1.0, 0]) if view == "front" else np.array([-1.0, 0, 0]); lam = np.clip(np.abs(n @ vd), 0, 1)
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


# ---------------------------------------------------------------------------------------------------------------- sheets
def s_twitch():
    cols = []
    for npz, key, head, txt in [("twitch/caps_plain_v53_tw.npz", "tw_T12_A_0", "plain T12: head top down, hips + feet pinned", "mouse stopped (120 ms pause);\n5 polish calls, 150 ms: body moves 108 mm,\nhead top stays on the mouse"),
                                ("twitch/caps_plain_v53_tw.npz", "tw_T13_B_2", "plain T13: hand reach, 4 pins", "mouse stopped; polish moves\nthe body 24 mm"),
                                ("twitch/caps_plain_v53_tw.npz", "tw_T02_B_2", "plain T02: hand fwd, hips+head pinned", "mouse stopped; polish moves\nthe body 15 mm")]:
        try: c = cap(npz, key)
        except Exception as e: print("skip", key, e); continue
        c["Xcmp"] = c["X0"]; c["head"] = head; c["cap"] = txt; cols.append(c)
    mesh_panels("v53r_1_polish_twitch.png", "v5.3: the late settle twitch. Pale = pose shown when the mouse stops, blue = the same mouse point after polish() (red: moved > 20 mm)", cols,
                "rvw.py tasks (window timing), captured at the first polish call and at the last polish call of the same still period. Plain biped. The mouse does not move between the two.", share=[[i] for i in range(len(cols))])


def s_vx():
    fig = plt.figure(figsize=(16, 8.6), dpi=100); fig.suptitle("v5.3 mid-drag: the shown (budgeted, loose) skeleton vs the exactly solved one for the same mouse point", fontsize=12.5, fontweight="bold", y=0.99)
    items = []
    for kind, keys in (("plain", ["vx_T09_B_1", "vx_T12_A_0", "vx_T02_A_2"]), ("rigify", ["vx_T12_B_0"])):
        f = OUT + "vx/caps_%s_v53_vx.npz" % kind
        if not os.path.exists(f): continue
        z = np.load(f)
        for k in keys:
            if k + "|Pshown" in z:
                Ps_, Pe_ = z[k + "|Pshown"].astype(float), z[k + "|Pexact"].astype(float); dd_ = np.linalg.norm(Ps_ - Pe_, axis=1) * 1e3; jn_ = str(z["names"][int(np.argmax(dd_))]).split(":")[-1]
                items.append((kind, k + " (" + jn_ + ")", Ps_, Pe_, z[k + "|mouse"].astype(float), float(z[k + "|mm"][0]), z["parent"]))
    n = len(items)
    for i, (kind, k, Ps, Pe, ms, mm, par) in enumerate(items):
        for r, view in enumerate(("front", "side")):
            ax = fig.add_axes([0.005 + i * 0.99 / n, 0.13 + (1 - r) * 0.41, 0.99 / n - 0.01, 0.40]); ax.set_aspect("equal"); ax.axis("off")
            skel(ax, Pe, par, view, "#e07b00", 2.2, 2); skel(ax, Ps, par, view, "#1f4e9c", 1.4, 3)
            q = proj(ms[None], view)[0]; ax.plot([q[0]], [q[1]], marker="x", color="#d4a017", ms=10, mew=2.4, zorder=4)
            L = lim_of([Ps, Pe, ms[None]], view, 0.08); ax.set_xlim(L[0][0], L[1][0]); ax.set_ylim(L[0][1], L[1][1])
            if r == 0: ax.set_title("%s %s: %.0f mm apart" % (kind, k[3:].replace("_", " "), mm), fontsize=9.5, fontweight="bold")
            ax.text(0.99, 0.01, view, transform=ax.transAxes, ha="right", va="bottom", fontsize=7, color="gray")
    fig.text(0.5, 0.05, "blue = what the window shows (step() under the 25 / 35 ms budget, loose stop rule), orange = the same mouse targets solved exactly (move(), tight). Yellow x = mouse.\n"
             "The dragged joint is on the mouse in both. Plain T09: the wrist swings around the pinned-elbow-to-hand-tip line; plain T12: the head pivots about its dragged top; plain T02: shoulder/elbow; Rigify T12 (out of reach): neck, head, clavicles. Plain frames like this last 100-230 ms.", ha="center", fontsize=9)
    save(fig, "v53r_2_shown_vs_exact.png")


def s_timeline():
    fig, axs = plt.subplots(3, 1, figsize=(14, 9.5), dpi=100, sharex=True); fig.suptitle("plain T12 (head top down, hips + feet pinned), route A, first drag: what the window shows over time", fontsize=12.5, fontweight="bold")
    col = dict(v51="#7f7f7f", v52="#c0392b", v53="#1f4e9c")
    for v in ("v51", "v52", "v53"):
        z = np.load(OUT + "tasks/raw_plain_%s_all.npz" % v); key = "T12|A|0"
        f = {n.split("##")[1]: z[n] for n in z.files if n.startswith(key + "##")}
        t = f["t1"]; axs[0].plot(t, f["live"], "-o", ms=2.5, color=col[v], label=v)
        if "vs_exact" in f: axs[1].plot(t, f["vs_exact"], "-o", ms=2.5, color=col[v], label=v)
        axs[2].plot(t, f["jump"], "-o", ms=2.5, color=col[v], label=v)
        if v == "v53":
            pol = f["kind"] == 2
            for a in axs: a.plot(t[pol], np.zeros(pol.sum()) - 3, "|", color="#2e8b57", ms=8)
            evt = f["ev_t"]; jmp = f["ev_kind"] == 3
            for a in axs:
                for x in evt[jmp]: a.axvline(x, color="#d4a017", lw=1, ls="--")
            gaps = [(evt[k], evt[k + 1]) for k in range(len(evt) - 1) if evt[k + 1] - evt[k] > 60]
            for a in axs:
                for g0, g1 in gaps: a.axvspan(g0, g1, color="#dddddd", zorder=0)
    axs[0].set_ylabel("head top to the LIVE mouse, mm"); axs[1].set_ylabel("whole body: shown vs exact\nfor the same point, mm"); axs[2].set_ylabel("largest move of a non-dragged\njoint in one frame, mm")
    axs[2].set_xlabel("time since press, ms (real clock: mouse events every 16.7 ms, call times measured)")
    for a in axs: a.legend(loc="upper right", fontsize=8); a.grid(alpha=0.3)
    fig.text(0.5, 0.005, "grey band = mouse still (120 ms pause, then the hold before release); dashed yellow = a 65 mm mouse jump; green ticks = polish() calls (v5.3). v5.1 has no exact reference (0 by definition).", ha="center", fontsize=8.5)
    save(fig, "v53r_3_timeline_T12_plain.png")


def s_carry1():
    cols = []
    for kind in ("plain", "rigify"):
        for m in ("rigid", "hang", "room"):
            f = "carry/caps_%s_v53_%s_%s.npz" % (kind, m, m); r = json.load(open(OUT + "carry/r_%s_v53_%s_%s.json" % (kind, m, m)))["carry"][0]
            c = cap(f, "carry_C1"); c["head"] = "%s, %s" % (kind, m.upper()); c["cap"] = "chest tilt %.0f deg\nfree R hand %+.0f mm (up)\nR upper arm vs chest %.0f deg\nslip %.2f mm, pops %d" % (r["chest_tilt_deg"], r["hand_height_mm"]["R"], r["free_arm_vs_chest_deg"]["R_upper"], r["slip_max"], r["pops"]); cols.append(c)
    mesh_panels("v53r_4_carry_hips_sideways.png", "Carry modes: hips 300 mm sideways, left hand pinned (pale = press pose, x = mouse)", cols,
                "rvw.py carry C1, window timing, v5.3, released after a 400 ms hold. Only this kind of drag tilts the chest; the three modes differ only in the free (right) arm.", views=("front",), size=(17, 7.5),
                share=[[0, 1, 2], [3, 4, 5]])


def s_carry2():
    cols = []
    for kind, case in (("plain", "C2"), ("plain", "C3"), ("plain", "C4"), ("rigify", "C3"), ("rigify", "C5")):
        r = [x for x in json.load(open(OUT + "carry/r_%s_v53_rigid_rigid.json" % kind))["carry"] if x["case"].startswith(case)][0]
        c = cap("carry/caps_%s_v53_rigid_rigid.npz" % kind, "carry_" + case); c["head"] = "%s %s" % (kind, r["case"][3:40]); c["cap"] = "chest tilt %.1f deg (all 3 modes identical)\nmiss %.0f mm, slip %.2f mm, pops %d" % (r["chest_tilt_deg"], r["miss"], r["slip_max"], r["pops"]); cols.append(c)
    mesh_panels("v53r_5_carry_trunk_drags.png", "Other trunk drags: the chest is moved, not turned (so Rigid / Hang / Room give the same pose)", cols,
                "rvw.py carry C2-C5, rigid mode shown (hang and room identical to 0.1 mm in arm direction). Pale = press pose, x = mouse. Rigify C5: chest arc with hips pinned stops 125 mm short.", size=(17, 9.5),
                share=[[i] for i in range(5)])


def s_elbow():
    rows = []
    for f in sorted(glob.glob(OUT + "elbow/r_plain_*.json")):
        d = json.load(open(f)); tag = d["opt"].get("tag")
        drs = [x for t in d.get("tasks", []) for x in t["drags"]]
        cr = d.get("cross", [])
        rows.append(dict(tag=tag, elbow=sum(x["pops_elbow"] for x in drs), pops=sum(x["pops"] for x in drs), pin=sum(x["pops_in_reach"] for x in drs), pmax=max(x["pop_max_in_reach"] for x in drs),
                         miss=float(np.mean([x["miss_release_mm"] for x in drs if x["miss_release_mm"] < 20])), cross=max([c["elbow_frame_max_mm"] for c in cr if c["step_mm"] >= 2.5], default=0),
                         crossmiss=max([c["miss_end"] for c in cr], default=0)))
    order = ["base", "sk10", "sk30", "sk100", "sr02"]; rows = sorted(rows, key=lambda r: order.index(r["tag"]) if r["tag"] in order else 99)
    fig, axs = plt.subplots(1, 3, figsize=(15, 5.2), dpi=100); fig.suptitle("Near-straight arm: elbow swing, plain biped, hand tasks T01 T02 T06 T07 T08 T13 x 2 routes + reach-crossing test", fontsize=12, fontweight="bold")
    lab = [r["tag"] for r in rows]; x = np.arange(len(rows))
    axs[0].bar(x, [r["elbow"] for r in rows], color="#1f4e9c"); axs[0].set_title("elbow pops in the tasks (count)"); axs[0].set_xticks(x, lab)
    axs[1].bar(x, [r["cross"] for r in rows], color="#c0392b"); axs[1].set_title("worst elbow move in one frame,\nreach crossing at 2.5 / 6 mm steps (mm)"); axs[1].set_xticks(x, lab)
    axs[2].bar(x, [r["miss"] for r in rows], color="#2e8b57"); axs[2].set_title("mean hand miss at release, in-reach drags (mm)"); axs[2].set_xticks(x, lab)
    for a in axs: a.grid(axis="y", alpha=0.3)
    fig.text(0.5, 0.01, "base = v5.3; skN = PUPPET_STRAIGHT_K=N (elbow prior N+1 x stiffer when the arm is straight, e0 = 1 %); sr02 = PUPPET_SOFT_REACH=0.02. Kit tuning switches, PUPPET_TUNING=1.", ha="center", fontsize=8.5)
    save(fig, "v53r_6_elbow_mitigation.png"); print(json.dumps(rows, indent=0))


if __name__ == "__main__":
    for s in sys.argv[1].split(","): globals()["s_" + s]()
