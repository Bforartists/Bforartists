import json, numpy as np, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle
base = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_3/")
# ---- item 2: per-step movement of the joint groups, thigh pull, before (v6.2 behaviour) and with the experimental graceful limits (soft zone only)
def load(lab, rg): return {r["name"]: r for r in json.load(open(base + "tests/p63/out/%s/r_%s_v53_%s.json" % (lab, rg, rg)))["pulls"]}
cols = dict(hips="#1b6ca8", spine="#3a9d5d", chest="#c4a000", neckhead="#d95f02", shoulders="#7570b3", arms="#e7298a", legs="#666666")
for rg in ("rigify", "plain"):
    A = load("pull_base62", rg)["thighOut_free"]; B = load("zoneonly2", rg)["thighOut_free"]
    fig, ax = plt.subplots(1, 2, figsize=(11, 3.8), sharey=True)
    for a, r, t in ((ax[0], A, "before: v6.2 (graceful limits off)"), (ax[1], B, "soft zone before the stop (experiment, off by default)")):
        for g, c in cols.items(): a.plot(r["groups"][g]["step"], color=c, label=g, lw=1.4)
        a.set_title(t, fontsize=10); a.set_xlabel("mouse step (10 mm each)"); a.grid(alpha=.3)
    ax[0].set_ylabel("movement per mouse step (mm)"); ax[1].legend(fontsize=8, ncol=2); fig.suptitle("Thigh pulled past its limit, nothing pinned, %s rig" % rg); fig.tight_layout(); fig.savefig(base + "pictures/p63_thigh_pull_%s.png" % rg, dpi=110); plt.close(fig)
# ---- item 4: dots, labels, hover (drawn with matplotlib from the same numbers as the code; NOT rendered by Blender)
RED = (0.93, 0.18, 0.12); BLUE = (0.16, 0.38, 0.95); YEL = (1.0, 0.9, 0.2); ORA = (1.0, 0.55, 0.0)
REC = dict(loc=(0.88, 0.10, 0.62), rot=(0.74, 0.22, 0.90), lock=(0.05, 0.72, 0.72))
def dot(a, x, y, s, hov, new, alpha=1.0):
    m = s * 1.35
    if hov:
        if new: a.add_patch(Circle((x, y), 8.5 * m, fc=YEL + (0.26 * alpha,), ec=(0.1, 0.1, 0.1, 0.45 * alpha), lw=1.2))
        else: a.add_patch(Circle((x, y), 12 * m, fc=YEL + (0.5,), ec=(0.1, 0.1, 0.1, 0.9), lw=2.0))
    r1, r2 = ((3.4 + 1.1 * alpha, 2.3 + 1.2 * alpha) if new else ((5.5, 4.0) if hov else (3.4, 2.3)))
    a.add_patch(Circle((x, y), r1 * m, fc=(.05, .05, .05))); a.add_patch(Circle((x, y), r2 * m, fc=YEL if hov else (.95, .95, .95)))
fig, ax = plt.subplots(1, 2, figsize=(9, 3.4))
for a, new, t in ((ax[0], False, "hover highlight before"), (ax[1], True, "after (faded in, 100 percent)")):
    a.set_xlim(0, 120); a.set_ylim(0, 40); a.set_aspect("equal"); a.set_facecolor((.55, .58, .62)); a.set_title(t, fontsize=10); a.set_xticks([]); a.set_yticks([])
    dot(a, 20, 20, 1.0, False, new); dot(a, 60, 20, 1.0, True, new, 1.0); dot(a, 100, 20, 1.0, False, new)
    if new:
        for k, al in enumerate((0.0, 0.5)): dot(a, 30 + 0 * k, 5, 1.0, False, new)
fig.tight_layout(); fig.savefig(base + "pictures/p63_hover_before_after.png", dpi=110); plt.close(fig)
fig, ax = plt.subplots(figsize=(8, 3.2)); ax.set_xlim(0, 100); ax.set_ylim(0, 40); ax.set_aspect("equal"); ax.set_facecolor((.55, .58, .62)); ax.set_xticks([]); ax.set_yticks([])
items = [("loc live", RED, "d"), ("loc recorded", REC["loc"], "d"), ("rot live", RED, "r"), ("rot recorded", REC["rot"], "r"), ("lock live", BLUE, "s"), ("lock recorded", REC["lock"], "s")]
for k, (t, c, kind) in enumerate(items):
    x = 8 + 16 * k
    for sc, y in ((1.0, 26), (0.5, 10)):
        if kind == "d": ax.add_patch(Circle((x, y), 4.6 * sc * 1.35 * .5, fc="white", alpha=.9)); ax.add_patch(Circle((x, y), 3.6 * sc * 1.35 * .5, fc=c))
        elif kind == "r": ax.add_patch(Circle((x, y), 13 * sc * .5, fc="none", ec="white", lw=3.0 * sc)); ax.add_patch(Circle((x, y), 13 * sc * .5, fc="none", ec=c, lw=2.0 * sc))
        else: ax.add_patch(Rectangle((x - 3 * sc, y - 3 * sc), 6 * sc, 6 * sc, fc=c, ec="white", lw=1.0 * sc))
    ax.text(x, 36, t, ha="center", fontsize=7)
ax.text(2, 1.5, "contact label before: 'contact 12-30'   after: '12-30' / '12-'", fontsize=8)
fig.tight_layout(); fig.savefig(base + "pictures/p63_marker_colours.png", dpi=110); plt.close(fig)
# distinguishability: CIELAB distance between all the marker colours and the selection / active colours
def lab(c):
    c = np.array(c, float); l = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4); M = np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]]); X = M @ l / np.array([.9505, 1, 1.089])
    f = np.where(X > .008856, np.cbrt(X), 7.787 * X + 16 / 116); return np.array([116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])])
names = dict(pin_live=RED, loc_rec=REC["loc"], rot_rec=REC["rot"], lock_live=BLUE, lock_rec=REC["lock"], hover_yellow=YEL, drag_orange=ORA)
out = {}; ks = list(names)
for i in range(len(ks)):
    for j in range(i + 1, len(ks)): out["%s ~ %s" % (ks[i], ks[j])] = round(float(np.linalg.norm(lab(names[ks[i]]) - lab(names[ks[j]]))), 1)
json.dump(out, open(base + "tests/p63/out/colour_distances.json", "w"), indent=1); print(json.dumps(out, indent=1))
