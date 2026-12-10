"""pop statistics from the raw per-frame arrays of the task runs (rv52r.py tasks). usage: python popstats.py <out dir> [vers]
pop rule (as the builder's): move frame: mouse <= 50 mm and non-dragged joint change > max(5 x mouse, 3 mm), or mouse <= 10 mm and a joint turns > 4 deg;
settle frame (v5.2 timer): non-dragged change > max(5 x the dragged joint's own change, 3 mm), or a turn > 4 deg while the dragged joint moves <= 10 mm.
in reach = the dragged joint is within 10 mm of the mouse in that frame; lagging = v5.2 has not solved the newest mouse target yet; out of reach = the rest."""
import sys, glob, os
import numpy as np
OD = sys.argv[1]; VERS = sys.argv[2].split(",") if len(sys.argv) > 2 else ["v51", "v52"]
res = {}
for f in glob.glob(os.path.join(OD, "raw_*.npz")):
    b = os.path.basename(f)[4:-4].split("_"); kind, ver = b[0], b[1]
    if ver not in VERS: continue
    z = np.load(f); keys = sorted(set(k.split("##")[0] for k in z.files))
    for key in keys:
        g = lambda n: z[key + "##" + n]
        kd = g("kind"); m = g("mouse"); j = g("jump"); dg = g("deg"); dj = g("djmove"); miss = g("miss"); ag = g("at_goal") if key + "##at_goal" in z.files else np.ones(len(kd), bool)
        st = kd == 0
        mm = np.where(st, dj, m)
        bad = np.where(st, (j > np.maximum(5 * dj, 3.0)) | ((dj <= 10) & (dg > 4.0)), ((m <= 50) & (j > np.maximum(5 * m, 3.0))) | ((m <= 10) & (dg > 4.0)))
        where = np.where(miss < 10, 0, np.where(~ag, 2, 1))
        r = res.setdefault((kind, ver), dict(frames=0, pops=[0, 0, 0], big10=[0, 0, 0], big30=[0, 0, 0], moveframes=0, settleframes=0, pops_settle=0, task=dict()))
        r["frames"] += len(kd); r["settleframes"] += int(st.sum())
        for i in np.where(bad)[0]:
            w = int(where[i]); r["pops"][w] += 1
            if j[i] > 10: r["big10"][w] += 1
            if j[i] > 30: r["big30"][w] += 1
            if st[i]: r["pops_settle"] += 1
            t = key.split("|")[0]; r["task"].setdefault(t, [0, 0, 0]); r["task"][t][w] += 1
for (kind, ver), r in sorted(res.items()):
    print("%-6s %-6s frames %5d (settle %5d) | pops in reach / out of reach / lagging: %s | > 10 mm: %s | > 30 mm: %s | pops on settle frames %d" % (kind, ver, r["frames"], r["settleframes"], r["pops"], r["big10"], r["big30"], r["pops_settle"]))
    print("        per task (in, out, lag):", " ".join("%s:%s" % (t, v) for t, v in sorted(r["task"].items())))
