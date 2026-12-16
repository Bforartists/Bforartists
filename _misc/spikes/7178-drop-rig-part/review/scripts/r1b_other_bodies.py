"""R1b: the asset template (light biped's arm) dropped on human bodies with OTHER proportions and poses
(the prototype was only measured on the two bipeds, whose arm joints are identical).
args: <subject e.g. body_male_realistic> <out json>"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_common import *
sys.path.insert(0, CODE)
import placement
import bfa_rig_drop as rd

subject, out_path = argv()[0], argv()[1]
pretty = {"body_male_realistic": "Body Male - Realistic", "body_female_realistic": "Body Female - Realistic",
          "body_male_stylized": "Body Male - Stylized", "body_female_stylized": "Body Female - Stylized"}[subject]
body = bpy.data.objects["GEO-" + subject]
ref = rig_joints(os.path.join(RIGS, "rigify__%s.blend" % subject), "RIG " + pretty, "RGF GEO-" + subject)
base = [Vector(v.co) for v in body.data.vertices]
R = dict(subject=subject)
R["frames"] = dict(max_vertex_diff_local_mm=max((a - b).length for a, b in zip(base, ref["verts"])) * 1000 if len(base) == len(ref["verts"]) else "count differs",
                   mesh_from_arm_is_identity=all(abs(ref["mesh_from_arm"][i][j] - (1.0 if i == j else 0.0)) < 1e-6 for i in range(4) for j in range(4)),
                   body_rot_scale_identity=body.matrix_world.to_3x3() == Matrix.Identity(3))
MW = body.matrix_world
JL = {s: {k: ref["mesh_from_arm"] @ v for k, v in ref["J"][s].items()} for s in "LR"}
J = {s: {k: MW @ v for k, v in JL[s].items()} for s in "LR"}
up = JL["L"]["elbow"] - JL["L"]["shoulder"]
fo = JL["L"]["wrist"] - JL["L"]["elbow"]
R["arm"] = dict(upper_len_m=up.length, fore_len_m=fo.length, upper_droop_deg=math.degrees(math.atan2(-up.z, up.x)),
                fore_droop_deg=math.degrees(math.atan2(-fo.z, fo.x)), shoulder_local=JL["L"]["shoulder"])
with bpy.data.libraries.load(os.path.join(WORK, "assets", "rig_parts.blend"), link=False) as (src, dst):
    dst.objects = ["Part Arm"]
defn = rd.definition_from_object(dst.objects[0])
tpl = rd.template_from(defn)
R["template_upper_len_m"] = tpl["markers"]["elbow"].length
R["template_fore_len_m"] = (tpl["markers"]["wrist"] - tpl["markers"]["elbow"]).length
bpy.data.objects.remove(dst.objects[0])
dg = bpy.context.evaluated_depsgraph_get()
ev = body.evaluated_get(dg)
target = MW @ Vector((0, 0, JL["L"]["shoulder"].z * 0.85))
rows = {}
for orient in (None, "longest_axis"):
    for mname, mk in (("ortho", dict(persp=False)), ("persp5m", dict(persp=True, dist=5.0))):
        for vname in ("front", "back", "top", "q_front_charleft", "q_front_charright", "low_front_20up"):
            cd, uph = view_set()[vname]
            view = PixView(target, cd, uph, **mk)
            r = placement.place_part(dg, view, view.project(J["L"]["shoulder"]), tpl, target=body, orient=orient)
            e = {k: (MW.inverted() @ m["pos"] - JL["L"][k]).length * 1000 for k, m in r["markers"].items()}
            ins = {k: is_inside(ev, m["pos"])[0] for k, m in r["markers"].items()}
            rows["%s|%s|%s" % (orient or "frame", mname, vname)] = dict(state=r["state"], side=r.get("side"), err_mm=e, inside=ins,
                                                                        confident={k: m["confident"] for k, m in r["markers"].items()})
R["rows"] = rows
dump(out_path, R)
print("R1b", subject, R["frames"], {k: round(v, 3) if isinstance(v, float) else v for k, v in R["arm"].items() if k != "shoulder_local"})
for k, r in rows.items():
    print("  %-34s %-9s %s inside %s" % (k, r["state"], {j: round(v) for j, v in r["err_mm"].items()}, "".join("y" if v else "n" for v in r["inside"].values())))
