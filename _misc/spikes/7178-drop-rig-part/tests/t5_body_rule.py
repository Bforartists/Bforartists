"""T5: body rule comparison. "largest" (first prototype) against "first_enclosed" (default now).
heavy: clothes shells over the body, drops on the arm joints: which object is chosen, how far the markers are from the joints.
sculpt: BOTH arm meshes visible (as in the launcher's sculpt window): drops on slice centroids of one mesh, which object is chosen, inside rate."""
import sys, os, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import placement
from headless_views import MatView, VIEWS

subject = args()[0]       # heavy | sculpt
dg = bpy.context.evaluated_depsgraph_get()
rng = random.Random(7178)
res = dict(subject=subject, rules={})
if subject == "heavy":
    refs = load_refs("heavy"); body = bpy.data.objects["BIPED Heavy"]; M = body.matrix_world
    J = {k: M @ Vector(refs["L"][k]) for k in ("shoulder", "elbow", "wrist")}
    tpl = dict(root="shoulder", max_thickness=0.35, markers={k: J[k] - J["shoulder"] for k in J})
    focus = M @ Vector((0, 0, 0.9))
    for rule in ("largest", "first_enclosed"):
        placement.BODY_RULE = rule
        n = good = 0; errs = []
        for persp in (False, True):
            for vn in VIEWS:
                v = MatView(vn, focus, persp)
                for k in J:
                    for i in range(4):
                        xy = v.project(J[k]); u = v.world_per_unit(J[k])
                        if i: xy = (xy[0] + rng.uniform(-.007, .007) / u, xy[1] + rng.uniform(-.007, .007) / u)
                        # root = this joint's ray; compare the root marker's object and its error to the joint
                        t = dict(tpl, root=k, markers={kk: J[kk] - J[k] for kk in J})
                        r = placement.place_part(dg, v, xy, t, frame=M.to_3x3())
                        n += 1
                        if r["object"] == body: good += 1
                        if r["markers"]: errs.append((r["markers"][k]["pos"] - J[k]).length * 1000)
        res["rules"][rule] = dict(drops=n, body_chosen=good, root_error_mm=stats(errs))
else:
    names = {"lo": "Mirrored skin modifier mesh__0.001", "hi": "Mirrored skin modifier mesh.001__0.001"}
    objs = {k: bpy.data.objects[v] for k, v in names.items()}
    tpl = dict(root="shoulder", max_thickness=0.35, markers={"shoulder": Vector(), "elbow": Vector((0.275, 0.012, -0.005)), "wrist": Vector((0.505, -0.003, -0.005))})
    info = {}
    for k, o in objs.items():
        ax, length, corners = placement.longest_axis(dg, o)
        mn = Vector((min(c.x for c in corners), min(c.y for c in corners), min(c.z for c in corners)))
        co = [0.0] * (3 * len(o.data.vertices)); o.data.vertices.foreach_get("co", co)
        W = [o.matrix_world @ Vector(co[i:i + 3]) for i in range(0, len(co), 3)]
        info[k] = (ax, length, mn, W)
    def slice_centre(k, t):
        ax, length, mn, W = info[k]
        ac = [(w - mn).dot(ax) for w in W]; a0 = min(ac)
        pts = [w for w, a in zip(W, ac) if a0 + (t - .02) * length <= a <= a0 + (t + .02) * length]
        return sum(pts, Vector()) / len(pts)
    allc = [c for k in objs for c in placement.longest_axis(dg, objs[k])[2]]
    centre = (Vector((min(c.x for c in allc), min(c.y for c in allc), min(c.z for c in allc))) + Vector((max(c.x for c in allc), max(c.y for c in allc), max(c.z for c in allc)))) / 2
    def inside(o, p):
        for sgn in (1, -1):
            if len([h for h in placement.all_hits(dg, p, Vector((sgn, 0, 0)), 50.0) if h["obj"] == o]) % 2 == 0:
                return False
        return True
    for rule in ("largest", "first_enclosed"):
        placement.BODY_RULE = rule
        out = {}
        cnt_all = [0, 0]
        for k, o in objs.items():
            n = right = ins = tot = 0
            for persp in (False, True):
                for vn in VIEWS:
                    v = MatView(vn, centre, persp)
                    for t in (0.15, 0.3, 0.5):
                        P = slice_centre(k, t)
                        xy0 = v.project(P)
                        # the drop must be on the intended mesh at the first hit: skip drops where the first visible surface is the other mesh
                        o_, d_ = v.ray_at(xy0)
                        h0 = placement.all_hits(dg, o_, d_, 1e7)
                        if not h0 or h0[0]["obj"] != o:
                            continue
                        for i in range(3):
                            xy = xy0 if i == 0 else (xy0[0] + rng.uniform(-.01, .01), xy0[1] + rng.uniform(-.01, .01))
                            o2, d2 = v.ray_at(xy); hh = placement.all_hits(dg, o2, d2, 1e7)
                            if hh:
                                cnt_all[0] += 1
                                cnt_all[1] += int(placement.pick_body(dg, hh) == hh[0]["obj"])
                            if not hh or hh[0]["obj"] != o:
                                continue            # aimed past the edge onto the other mesh: that drop belongs to the other mesh
                            r = placement.place_part(dg, v, xy, tpl, orient="longest_axis")
                            n += 1
                            if r["object"] == o: right += 1
                            for m in r["markers"].values():
                                tot += 1; ins += inside(o, m["pos"])
            out[k] = dict(drops_first_hit_on_this_mesh=n, chose_this_mesh=right, markers=tot, inside_this_mesh=ins)
        out["all_drops_chosen_equals_first_hit_object"] = list(cnt_all)
        res["rules"][rule] = out
write_json("body_rule_%s.json" % subject, res)
print("T5 %s: %s" % (subject, json.dumps(res["rules"], default=lambda x: round(x, 2))))
