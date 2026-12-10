"""T4b: every driver of the built rig file uses only what the census says works with auto-run off.
  <program> -b -Y --factory-startup <rig.blend> --python t4b_rig_drivers.py -- <census.json> <out.json>
Also reads the driven values at the switch positions (parent 0,1,2 and ik 0, 0.5, 1) from the evaluated constraints.
"""
import bpy, sys, json

argv = sys.argv[sys.argv.index("--") + 1:]
census = json.load(open(argv[0]))
simple_expr = {c["expression"] for c in census["cases"] if c["class"] == "simple"}
rig = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
pb = rig.pose.bones
res = {"program": bpy.app.version_string, "drivers": []}
for fc in rig.animation_data.drivers:
    d = fc.driver
    ok_kind = d.type in ('SUM', 'AVERAGE', 'MIN', 'MAX') or (d.type == 'SCRIPTED' and d.is_simple_expression and d.is_valid)
    in_census = d.type != 'SCRIPTED' or d.expression in simple_expr
    res["drivers"].append({"path": fc.data_path, "type": d.type, "expression": d.expression, "is_simple_expression": d.is_simple_expression,
                           "is_valid": d.is_valid, "variable_types": [v.type for v in d.variables], "kind_allowed": ok_kind,
                           "expression_in_census_simple_set": in_census})
res["all_drivers_in_works_set"] = all(x["kind_allowed"] and x["expression_in_census_simple_set"] for x in res["drivers"])
res["autoexec_fail_after_load"] = bpy.app.autoexec_fail


def evalweights():
    bpy.context.view_layer.update()
    ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
    out = {}
    c = ev.pose.bones["ik_hand.L"].constraints.get("parent_switch")
    if c:
        out["weights"] = [round(t.weight, 6) for t in c.targets]
        out["targets"] = [t.subtarget for t in c.targets]
    out["ikfk_influence"] = {n: round(ev.pose.bones[n].constraints["IKFK"].influence, 6) for n in ("DEF-upper_arm.L", "DEF-forearm.L", "DEF-hand.L")}
    return out


ik = pb["ik_hand.L"]
res["driven_values"] = {}
for k in (0, 1, 2):
    ik["parent"] = k
    rig.update_tag()
    res["driven_values"]["parent=%d" % k] = evalweights()
for v in (0.0, 0.5, 1.0):
    ik["ik"] = v
    rig.update_tag()
    res["driven_values"]["ik=%s" % v] = evalweights()
want = {"parent=0": [1, 0, 0], "parent=1": [0, 1, 0], "parent=2": [0, 0, 1]}
res["parent_weights_as_expected"] = all(res["driven_values"][k]["weights"] == w for k, w in want.items()) if "weights" in res["driven_values"]["parent=0"] else None
res["ik_influence_as_expected"] = all(all(abs(x - v) < 1e-6 for x in res["driven_values"]["ik=%s" % v]["ikfk_influence"].values()) for v in (0.0, 0.5, 1.0))
json.dump(res, open(argv[1], "w"), indent=1)
print("T4b", bpy.app.version_string, "drivers", len(res["drivers"]), "all_in_works_set", res["all_drivers_in_works_set"],
      "parent_weights_ok", res["parent_weights_as_expected"], "ikfk_ok", res["ik_influence_as_expected"], "autoexec_fail", bpy.app.autoexec_fail)
