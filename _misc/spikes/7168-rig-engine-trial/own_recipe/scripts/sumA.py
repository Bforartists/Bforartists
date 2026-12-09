import json,glob,sys,os
for f in sorted(glob.glob("results/h_*.json")):
    d=json.load(open(f))
    if "A_size" not in d: continue
    A=d["A_size"]; B=d["B_levels_summary"]; D=d["D_no_script"]["driver_tests"]
    print(os.path.basename(f))
    print("  A keys:",{k:A[k] for k in A if k in("bones","deform_bones","bendy_bones","constraints","constraint_types","drivers","custom_properties_on_bones","text_blocks")} )
    print("  B:",B)
    print("  B example:", d["B_depth"]["levels_parents_free"].get("example_path") )
    print("  D:", {k:D[k] for k in D if k in("summary","verdicts")} if isinstance(D,dict) else D)
