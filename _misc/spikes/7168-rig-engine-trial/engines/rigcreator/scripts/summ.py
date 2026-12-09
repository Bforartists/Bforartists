import json, sys
def g(d, *ks):
    for k in ks:
        if d is None: return None
        d = d.get(k) if isinstance(d, dict) else None
    return d
for f in sys.argv[1:]:
    d = json.load(open(f)); print("=====", d["id"], "run_s", d.get("run_seconds"))
    A = d["A_size"]; print("size", {k: A[k] for k in ("bones","deform_bones","bendy_bones_segments_gt1","constraints_total","bone_collections","widget_objects","bones_with_custom_shape","text_blocks_count","ik_constraints")})
    print("constraints", A["constraints_by_type"]); print("drivers", {k: A["drivers"][k] for k in ("total","on_object","on_armature_data","simple_expression_or_builtin","python_expression_needs_script","invalid_with_scripts_disabled")}, "props", A["custom_properties_on_bones"])
    print("non-rest-in-file", d["bones_with_non_rest_pose_in_file"]["count"])
    B = d["B_levels_summary"]; print("depth", B)
    lp = d["B_depth"]["levels_parents_free"]; print("hops hist", lp["histogram_hops"], "example", lp["longest_example"])
    print("depsgraph", g(d,"B_depth","depsgraph_serial_ops","constraint_ik_driver_ops","max_ops"), g(d,"B_depth","depsgraph_serial_ops","bone_eval_ops","max_ops"))
    D = d["D_no_script"]["driver_tests"]; print("drivers verdicts", D["verdicts"] if "verdicts" in D else D.get("summary"))
    for v in d["C_cost"]["variants"]:
        print("variant", v["name"], "keyed", v["controls_keyed"], "no_effect", v.get("controls_without_effect"), "locked", v.get("controls_locked_in_ui"), "mesh_check", v.get("mesh_check"))
        print("   effect", [(c["bone"], c["channel"], c["deform_bones_moved"]) for c in v["controls_effect"]])
    E = d["E_F_roundtrip"]; print("E/F", json.dumps(E["variants"])[:600])
