import json,sys,glob
for f in sorted(glob.glob(sys.argv[1])):
    if f.endswith(".meta.json") or "ref_chains" in f or "first_attempt" in f: continue
    d=json.load(open(f)); c=d["C_cost"]
    print(f.split("/")[-1], "meshes", [(m["name"], m["vertices"]) for m in c["meshes_used"]])
    for v in c["variants"]:
        a=v["armature_only"]; w=v["with_meshes_armature_modifier_only"]
        print("  ", v["name"], "keyed", v["controls_keyed"], "no_effect", v["controls_without_effect"], "locked", v["controls_locked_in_ui"], "mesh_check", w.get("mesh_check"), "frame_all", a["frame_step_all_bones_keyed"]["median_ms"], "full", a["full_reevaluation_step"]["median_ms"])
