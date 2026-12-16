"""T1: do ray casts hit triangles from both sides (entry and exit)? How good is the centre against the reference bone axes?"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import placement

subject = args()[0]          # light | heavy
refs = load_refs(subject)
dg = bpy.context.evaluated_depsgraph_get()
body = bpy.data.objects["BIPED Light" if subject == "light" else "BIPED Heavy"]
M = body.matrix_world
J = {k: M @ Vector(v) for k, v in refs["L"].items() if v}
res = dict(subject=subject, body=body.name, body_world_offset=list(M.translation))

# check the rig's mesh vertices equal the body's (so the rig's joints are valid in the body's local space)
if subject == "light":
    rv = refs["mesh_verts"]
    ev = body.data.vertices
    res["vertex_identity_max_mm"] = max((Vector(rv[i]) - ev[i].co).length for i in range(len(ev))) * 1000
    res["rig_object_rotation_identity"] = all(abs(refs["matrix_world"][i][j] - (1 if i == j else 0)) < 1e-6 for i in range(3) for j in range(3))

D = dict(front=Vector((0, 1, 0)), top=Vector((0, 0, -1)))
rows = []
if subject == "light":
    cases = []
    for seg, (a, b) in (("upper_arm", ("shoulder", "elbow")), ("forearm", ("elbow", "wrist"))):
        for t in (0.2, 0.4, 0.6, 0.8):
            for dn in ("front", "top"):
                cases.append((seg, t, dn, J[a], J[b]))
    for z in (1.0, 1.15, 1.3, 1.4):
        cases.append(("torso", z, "front", Vector((M.translation.x, M.translation.y, z)), Vector((M.translation.x, M.translation.y, z + 0.1))))
    for seg, t, dn, a, b in cases:
        p = a + (b - a) * (t if seg != "torso" else 0)
        d = D[dn]
        o = p - d * 3.0
        hits = placement.all_hits(dg, o, d, 8.0)
        two_sided = [round(h["normal"].dot(d), 3) for h in hits]
        c, en, ex, th, obj, conf = placement.thickness_centre(dg, o, d, 8.0)
        row = dict(segment=seg, t=t, dir=dn, hits=len(hits), normal_dot_dir=two_sided, entry_front_facing=bool(hits and hits[0]["normal"].dot(d) < 0),
                   exit_back_facing=bool(len(hits) > 1 and hits[1]["normal"].dot(d) > 0), confident=conf, thickness_mm=th * 1000)
        if c is not None and ex is not None:
            if seg == "torso":
                row["centre_to_body_axis_mm"] = ((c.x - M.translation.x) ** 2 + (c.y - M.translation.y) ** 2) ** 0.5 * 1000
            else:
                dist, frac = seg_dist(c, a, b) if False else seg_dist(c, J["shoulder" if seg == "upper_arm" else "elbow"], J["elbow" if seg == "upper_arm" else "wrist"])
                row["centre_to_segment_mm"] = dist * 1000
        rows.append(row)
    res["rows"] = rows
    ok = [r for r in rows if r["hits"] >= 2]
    res["summary"] = dict(rays=len(rows), rays_with_entry_and_exit=len(ok),
                          entry_front_and_exit_back_facing=sum(1 for r in rows if r["entry_front_facing"] and r["exit_back_facing"]),
                          arm_centre_to_segment_mm=stats([r["centre_to_segment_mm"] for r in rows if "centre_to_segment_mm" in r]),
                          torso_centre_to_axis_mm=stats([r["centre_to_body_axis_mm"] for r in rows if "centre_to_body_axis_mm" in r]),
                          hit_counts=sorted(set(r["hits"] for r in rows)))
else:
    # 10 rays through the heavy biped's arm (front view), all surfaces listed
    cases = []
    for seg, (a, b) in (("upper_arm", ("shoulder", "elbow")), ("forearm", ("elbow", "wrist"))):
        for t in (0.15, 0.35, 0.5, 0.65, 0.85):
            cases.append((seg, t, J[a] + (J[b] - J[a]) * t, J[a], J[b]))
    for seg, t, p, a, b in cases:
        d = Vector((0, 1, 0))
        o = p - d * 3.0
        hits = placement.all_hits(dg, o, d, 8.0)
        c, en, ex, th, obj, conf = placement.thickness_centre(dg, o, d, 8.0)
        # alternative rule for comparison: outermost surface to outermost surface
        outer = ((hits[0]["location"] + hits[-1]["location"]) / 2) if len(hits) > 1 else None
        row = dict(segment=seg, t=t, hits=len(hits), hit_objects=[h["obj"].name for h in hits], rule_body=obj.name if obj else None,
                   confident=conf, thickness_mm=th * 1000)
        if c is not None and ex is not None:
            row["body_rule_centre_to_segment_mm"] = seg_dist(c, a, b)[0] * 1000
        if outer is not None:
            row["outermost_rule_centre_to_segment_mm"] = seg_dist(outer, a, b)[0] * 1000
            row["outermost_thickness_mm"] = (hits[-1]["location"] - hits[0]["location"]).length * 1000
        rows.append(row)
    res["rows"] = rows
    res["summary"] = dict(rays=len(rows), hit_counts=sorted(set(r["hits"] for r in rows)),
                          rays_with_more_than_two_hits=sum(1 for r in rows if r["hits"] > 2),
                          body_rule_mm=stats([r["body_rule_centre_to_segment_mm"] for r in rows if "body_rule_centre_to_segment_mm" in r]),
                          outermost_rule_mm=stats([r["outermost_rule_centre_to_segment_mm"] for r in rows if "outermost_rule_centre_to_segment_mm" in r]),
                          body_rule_chose=sorted(set(r["rule_body"] for r in rows if r["rule_body"])))
write_json("t1_raycast_%s.json" % subject, res)
print("T1 %s: %s" % (subject, json.dumps(res["summary"])))
if subject == "light":
    print("T1 identity:", res.get("vertex_identity_max_mm"), res.get("rig_object_rotation_identity"))
