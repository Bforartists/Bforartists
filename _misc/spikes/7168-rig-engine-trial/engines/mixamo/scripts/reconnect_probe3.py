import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mxlib import *
out = sys.argv[sys.argv.index("--")+1]
CFG = json.load(open("<work>/engines/mixamo/configs/mixamo__biped_light.json"))
enable_addon(); rig = get_rig(); activate(rig); DEF = deform_names(rig)
act = make_action(rig, CFG, True)
base = record(rig, DEF); base2 = record(rig, DEF)
R = {"base_repeat_diff": diff(base, base2)}
bpy.ops.mr.reconnect_rig('EXEC_DEFAULT')
a1 = record(rig, DEF); a2 = record(rig, DEF); a3 = record(rig, DEF)
R["after_reconnect_1st_vs_base"] = diff(base, a1); R["after_reconnect_2nd_vs_base"] = diff(base, a2); R["after_reconnect_3rd_vs_base"] = diff(base, a3)
R["per_frame_2nd"] = {fr: diff({fr: base[fr]}, {fr: a2[fr]}) for fr in base}
R["state"] = action_state(rig)
json.dump(R, open(out, "w"), indent=1, default=str); print("DONE")
R["frame1_by_bone"] = {n: diff({1: {n: base[1][n]}}, {1: {n: a2[1][n]}}) for n in DEF}
R["frame1_nonzero"] = {n: v for n, v in R["frame1_by_bone"].items() if v["max_rotation_deg"] > 0.01 or v["max_translation_mm"] > 0.01}
R["frame11_nonzero"] = {n: diff({11: {n: base[11][n]}}, {11: {n: a2[11][n]}}) for n in DEF if diff({11: {n: base[11][n]}}, {11: {n: a2[11][n]}})["max_rotation_deg"] > 0.01}
json.dump(R, open(out, "w"), indent=1, default=str)
