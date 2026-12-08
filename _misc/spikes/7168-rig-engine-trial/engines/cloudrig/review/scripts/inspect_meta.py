"""Dump metarig components/params, depth and size of the file's rig, press Generate once and read the logs."""
import bpy, sys, os
sys.path.insert(0, os.path.dirname(__file__))
import rv_common as C

out_path = C.args()[0]
res = {"addon_enabled": C.enable_addon()}
meta = C.find_meta(); R = C.find_rig()
res["meta"] = meta.name; res["rig"] = R.name
comps = {}
for pb in meta.pose.bones:
    cc = pb.cloudrig_component
    if cc.component_type:
        comps[pb.name] = {"type": cc.component_type, "params": C.rna_dump(cc.params)}
res["components"] = comps
res["generator_params"] = C.rna_dump(meta.cloudrig.generator)
res["generator_params"].pop("logs", None)
res["size_file"] = C.size_report(R)
res["depth_file"] = C.depth_report(R)
res["depth_file_handles_as_hop"] = C.depth_report(R, handles_as_hop=True)
r, ms = C.press_generate(meta)
res["press"] = [str(r), round(ms, 1)]
R2 = C.find_rig()
res["logs"] = C.logs(meta)
res["size_after"] = C.size_report(R2)
res["depth_after"] = {k: v for k, v in C.depth_report(R2).items() if k != "deepest_path"}
C.dump(res, out_path)
print("INSPECT DONE", len(res["logs"]))
