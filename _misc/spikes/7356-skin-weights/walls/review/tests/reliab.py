# What it is: separation on the touching bench cases over grid offsets, turns, cube sizes and wall_eps, and how much the rest of the body changes (issue #7356).
# Must never: change bench data.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
sys.path.insert(0, os.path.join(WALLS, "..", "bench"))
from benchlib import cases as C, metrics as M, skeleton as SK, extra as X
from mathutils import Matrix, Vector, kdtree
a = args(); cases, variants, plan = a[0].split(","), a[1].split(","), a[2]
V = {"core": CORE, "surf": SURF, "gate": GATE, "full": FULL, "fix": FIX, "over": dict(SURF, overlap=1.5), "over3": dict(SURF, overlap=3.0), "eps.25": dict(SURF, wall_eps=.25)}
for name in cases:
    c = C.load(name); bones = c["bones"]; pn = c["part_names"]; co = np.vstack([p.co for p in c["pieces"]]); home = np.concatenate([p.home for p in c["pieces"]]); allowed = np.vstack([p.allowed for p in c["pieces"]]); base_res = {}
    # contact = points within 1 % of height of a part that is not joined to theirs, measured straight, once
    def solve(ex, turn=None):
        m = Matrix.Identity(3) if turn is None else Matrix.Rotation(np.radians(turn[0]), 3, Vector(turn[1]).normalized()); m = np.array(m); reset()
        arm = SK.build_armature([dict(b, head=list(m @ np.array(b["head"])), tail=list(m @ np.array(b["tail"])), z_axis=list(m @ np.array(b["z_axis"]))) for b in bones])
        obs = [mesh(p.co @ m.T, p.faces, p.name) for p in c["pieces"]]; bpy.context.view_layer.update()
        r = volume_heat.compute_weights(obs, arm, dict(ex, keep=True, write=False)); d = r["_data"]
        return d["weights"][:, [d["names"].index(b["name"]) for b in bones]].astype(np.float32), r
    for vn in variants:
        rows, ref = [], None
        for tag, ex, t in ([("base", {}, None)] + {"base": [], "grid": [("off .25", dict(grid_offset=(.25,) * 3), None), ("off .5", dict(grid_offset=(.5,) * 3), None), ("off .5 x", dict(grid_offset=(.5, 0, 0)), None), ("off 0 .25 .5", dict(grid_offset=(0, .25, .5)), None),
                 ("turn 7", {}, (7, (0, 0, 1))), ("turn 7 tilt", {}, (7, (1, .5, 1))), ("turn 15 tilt", {}, (15, (.3, 1, .2))), ("turn 30", {}, (30, (0, 0, 1))), ("turn 30 tilt", {}, (30, (1, .5, 1))), ("turn 45 x", {}, (45, (1, 0, 0)))],
                 "eps": [("eps %g" % e, dict(wall_eps=e), None) for e in (0, .005, .1, .25)], "res": [("res x%g" % k, dict(k=k), None) for k in (.5, .7, .85, 1.15)]}[plan]):
            ex = dict(ex)
            if "k" in ex: ex = dict(resolution=int(round(rows[0][3] * ex.pop("k"))), max_cubes=3000000)
            w, r = solve(dict(V[vn], **ex), t)
            _, un, ok = X.split_wrong(w, bones, pn, home, allowed, c["kind"]); wp = M.wrong_part(w, bones, pn, home, allowed, c["kind"])[0]["pairs"]
            leak = {"arm": wp.get("torso_takes_arm", {}).get("mean", 0), "digit": wp.get("neighbour_digit", {}).get("mean", 0), "leg": max([wp[k]["mean"] for k in wp if k.startswith("other_leg")] or [0])}
            ref = w if ref is None else ref; moved = float((0.5 * np.abs(w - ref).sum(1) > .1).mean() * 100)
            tb = np.array([X.PT.part_of(b["name"], c["kind"]) for b in bones]); arm = np.isin(tb, ["arm.L", "arm.R"])
            bad = int((w[home == pn.index("torso")][:, arm].sum(1) > .5).sum()) if "torso" in pn else 0
            rows.append((tag, leak, moved, r["resolution"])); say(case=name, variant=vn, run=tag, unrelated_points_over_10pct=int((un > .1).sum()), digit=100 * leak["digit"], leg=100 * leak["leg"], torso_from_arm=100 * leak["arm"], torso_points_led_by_arm=bad, changed_against_base=moved, res=r["resolution"], sec=r["seconds"])
