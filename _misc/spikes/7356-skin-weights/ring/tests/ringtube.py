# What it is: the finished joint ring on the two bone tube (issue #7356): width per ring radius against the
#   target, picture of a bent joint at five radii, and the child/parent radius rule.
# Must never: save .blend files.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import draw, metrics
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tube.py")).read().split("def main():")[0])

FACTORS = (0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 2.8, 3.5, 4.5)


def main():
    rows, series = {}, []
    for R in RADII:
        ob, arm = two_bone(R)
        s = ring_heat.Session([ob], arm, dict(resolution=int(round(4 / R * 8))))
        body = s.joints[0]["body"]
        for f in FACTORS:
            info = s.drag("b", f * body, local=False, write=False)
            w = s.weights()
            x, y = profile(w, s.points)
            s.write(w)
            sh, _, _ = shape(ob, arm)
            target = vh_ring.TODAY_WIDTH * f * body
            rows.setdefault(R, {})[f] = dict(width_over_R=width(x, y) / R, target_over_R=target / R, seconds=info["total_s"],
                                             sum_error=float(np.abs(w.sum(1) - 1).max()), released=int(len(s.released)),
                                             monotonic=bool((np.diff(y) > -2e-3).all()), mid=float(np.interp(0, x, y)), **sh)
            print(R, f, {k: round(float(v), 4) for k, v in rows[R][f].items()}, flush=True)
            if R == 0.25 and f in (0.25, 0.5, 1.0, 2.0, 4.5):
                series.append(("ring %g x" % f, x, y, False))
        rows[R]["radius_written"] = [float(arm.data.bones["b"].head_radius), float(arm.data.bones["a"].tail_radius)]
    ob, arm = two_bone(0.25)
    auto_weights([ob], arm)
    x, y = profile(normalised(read_weights([ob], ["a", "b"])), np.array([v.co[:] for v in ob.data.vertices]))
    series.append(("today", x, y, False))
    draw.plot(os.path.join(PICS, "ring_tube_ramp.png"), series, "x along tube", "weight b",
              title="one ring, two bone tube radius 0.25")
    # picture: the bent joint at five radii and today's
    imgs = []
    for f in (0.25, 0.5, 1.0, 2.0, 4.5, None):
        ob, arm = two_bone(0.25, rings=96)
        if f is None:
            auto_weights([ob], arm)
            w = normalised(read_weights([ob], ["a", "b"]))
        else:
            s = ring_heat.Session([ob], arm, dict(resolution=128, ring_scale=f))
            w = s.weights()
            s.write(w)
        ob.data.calc_loop_triangles()
        tris = np.array([t.vertices[:] for t in ob.data.loop_triangles])
        metrics.bend(arm, "b", 90, (0, 1, 0))
        posed = metrics.evaluated(ob)
        keep = tris[(np.abs(np.array([v.co[0] for v in ob.data.vertices]))[tris] < 1.1).all(1)]
        used = np.unique(keep)
        remap = np.full(len(posed), -1)
        remap[used] = np.arange(len(used))
        img = draw.render(posed[used], remap[keep], draw.heat(w[:, 1])[used], "front", 420)
        draw.text(img, 6, 6, "today" if f is None else "ring %g x" % f)
        imgs.append(img)
    draw.png(os.path.join(PICS, "ring_bent_tube.png"), draw.side_by_side(*imgs))
    # child radius against parent tail: which one counts
    ob, arm = two_bone(0.25)
    arm.data.bones["a"].tail_radius, arm.data.bones["b"].head_radius = 0.6, 0.2
    s = ring_heat.Session([ob], arm, dict(radii="keep"))
    rows["disagreement"] = {"used": s.radii[0], "reported": s.radius_disagreements}
    print(rows["disagreement"])
    save_json("ring_tube.json", rows)


main()
