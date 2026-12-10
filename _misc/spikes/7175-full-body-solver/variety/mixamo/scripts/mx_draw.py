"""pictures for the Mixamo round, drawn from caps_*.npz (evaluated rig mesh) with the kit's drawr.py functions (copied exec). ghost = start, solid = end, yellow x = mouse target, red dots = pins held in the last drag.
usage: python mx_draw.py <sheetname> <out png> <title> <npz> key1,key2,... [captions json]"""
import sys, os, json
src = open((__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5_3/scripts/drawr.py")).read().split('if __name__')[0]
exec(src)
PIC = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/mixamo/pictures/"); os.makedirs(PIC, exist_ok=True)
def panel(fig, x, w, c, views, lim):          # VAR: drawr.panel plus pin marks
    F = c["F"]
    for r, view in enumerate(views):
        h = 0.80 / len(views)
        ax = fig.add_axes([x, 0.14 + (len(views) - 1 - r) * (h + 0.005), w - 0.006, h]); ax.set_aspect("equal"); ax.axis("off")
        if c.get("X0") is not None: mesh(ax, c["X0"], F, view, GHOST, 1, shade=False)
        mesh(ax, c["X1"], F, view, SOLID, 2)
        if c.get("P1") is not None:
            xy = proj(c["P1"], view); par = c["par"]; ax.add_collection(LineCollection([[xy[par[k]], xy[k]] for k in range(1, len(par)) if par[k] >= 0], colors="#1b2838", linewidths=0.6, zorder=3))
        if c.get("pins") is not None and len(c["pins"]):
            q = proj(c["pins"], view); ax.scatter(q[:, 0], q[:, 1], s=26, c="#d02020", edgecolors="white", linewidths=0.8, zorder=5)
        if c.get("tgt") is not None: q = proj(c["tgt"][None], view)[0]; ax.plot([q[0]], [q[1]], marker="x", color="#d4a017", ms=9, mew=2.2, zorder=4)
        lo, hi = lim[view]; ax.set_xlim(lo[0], hi[0]); ax.set_ylim(lo[1], hi[1])
        if r == 0: ax.set_title(c["head"], fontsize=9.5, fontweight="bold")
        ax.text(0.99, 0.01, view, transform=ax.transAxes, ha="right", va="bottom", fontsize=7, color="gray")
    fig.text(x + 0.003, 0.13, c.get("cap", ""), fontsize=7.8, family="monospace", va="top")
def save(fig, name):
    buf = io.BytesIO(); fig.savefig(buf, format="png", dpi=100); plt.close(fig)
    im = Image.open(buf).convert("RGB").quantize(colors=64); p = PIC + name; im.save(p, optimize=True)
    kb = os.path.getsize(p) // 1024; print(name, kb, "KB"); assert kb < 400, name
if __name__ == "__main__":
    name, title, npz, keys = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4].split(",")
    caps = json.load(open(sys.argv[5])) if len(sys.argv) > 5 else {}
    z = np.load(npz); cols = []
    for k in keys:
        d = dict(F=z["FACES"], par=z["parent"], X0=(z[k + "|X0"].astype(float) if (k + "|X0" in z and z[k + "|X0"].ndim == 2) else None), X1=z[k + "|X1"].astype(float), P1=z[k + "|P1"].astype(float) if k + "|P1" in z else None,
                 tgt=z[k + "|target"].astype(float) if k + "|target" in z else None, pins=z[k + "|pins"].astype(float) if k + "|pins" in z else None)
        d["head"] = k; d["cap"] = caps.get(k, ""); cols.append(d)
    sheet(name, title, cols, "pale ghost = start pose, blue = end pose, dark lines = puppet joints, red dots = pins held, yellow x = last mouse target. Drawn from the evaluated rig mesh (headless).", group=len(cols), size=(max(8, 3.6 * len(cols)), 10))
