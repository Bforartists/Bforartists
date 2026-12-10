import json, glob, hashlib, os, re
import numpy as np
W = (__import__("os").environ.get("PUPPET_WORK", ".") + "/kit/v5/"); R = W + "results/"
def J(p): return json.load(open(R + p))
def G(p): return json.load(open(glob.glob(R + p)[0]))
S1 = J("SUMMARY_STAGE1.json"); CL = J("SUMMARY_CLOUDRIG_STAGE1.json"); S2 = J("SUMMARY_STAGE2_main.json"); SE = J("SUMMARY_E.json"); EX = J("SUMMARY_STAGE2_EXTRA.json"); T = J("_tables.json")
KC41 = J("KIT_COMPARE_v4_1_v5.json")
def f(x, n=1): return ("%." + str(n) + "f") % x
def sha(p): return hashlib.sha256(open(W + p, "rb").read()).hexdigest()[:16]
qk = S1["quatkeys"]; nc = S1["newcurve"]; sd = S1["smalldrag_rigify"]; cT = CL["T"]; cL = CL["LIKOR"]; rg = S2["rigify"]; pl = S2["plain"]
N = {}
N["sh1"] = sha("code_stage1/puppet.py"); N["shf"] = sha("code/puppet.py"); N["shs"] = sha("code/solver/solve_puppet.py")
N["moves41"] = f(cT["moves_ik_rest"]["v4_1"]["20"], 2); N["movesv5"] = f(cT["moves_ik_rest"]["v5"]["20"], 2); N["mv1"] = f(cT["regress_v5"]["hand1mm_ik_rest"], 4)
N["rcb330"] = f(qk["rcbody_v4_1"]["by_D_frame11"]["330"]["vs_hand_mm"], 0); N["rcb400"] = f(qk["rcbody_v4_1"]["by_D_frame11"]["400"]["vs_hand_mm"], 0); N["rcb5"] = f(max(qk["rcbody_v5"]["by_D_frame11"][d]["vs_hand_mm"] for d in ("330", "400")), 3)
N["nc41"] = f(nc["v4_1"][0]["mesh_change_at_or_beyond_neighbour_keys_mm"], 1); N["nc5"] = f(nc["v5"][0]["mesh_change_at_or_beyond_neighbour_keys_mm"], 1)
N["sd01_v5"] = f(sd["v5"]["0.1mm"]["controls_changed_median"], 0); N["sd01_41"] = f(sd["v4_1"]["0.1mm"]["controls_changed_median"], 0); N["sd01_v5_max"] = f(sd["v5"]["0.1mm"]["controls_changed_max"], 0); N["sd01_41_max"] = f(sd["v4_1"]["0.1mm"]["controls_changed_max"], 0)
N["sdn_v5"] = f(sd["v5"]["normal(>50mm)"]["controls_changed_median"], 1); N["sdn_41"] = f(sd["v4_1"]["normal(>50mm)"]["controls_changed_median"], 1)
N["s1pup"] = f(rg["S1"]["puppet"]["free_worst"], 0); N["s1old"] = f(rg["S1"]["old"]["free_worst"], 0)
for k, d, sfx in (("rigify", rg, ""), ("plain", pl, "_pl")):
    N["tpm" + sfx] = f(d["_timing"]["puppet"]["step_median_of_medians"], 0); N["tom" + sfx] = f(d["_timing"]["old"]["step_median_of_medians"], 0); N["tpw" + sfx] = f(d["_timing"]["puppet"]["step_worst"], 0); N["tow" + sfx] = f(d["_timing"]["old"]["step_worst"], 0)
N["solve_p"] = f(rg["_timing"]["puppet"]["solve_median_of_medians"], 0); N["solve_pw"] = f(rg["_timing"]["puppet"]["solve_worst"], 0); N["solve_o"] = f(rg["_timing"]["old"]["solve_median_of_medians"], 0); N["solve_ow"] = f(rg["_timing"]["old"]["solve_worst"], 0)
def hid(v, full):
    d = G("cloudrig/regress_%s_Tb.json" % v)["rows"]
    x = [y["basis_turn_deg"] for r in d if "error" not in r for y in r["overridden_written"].values() if (y["influence"] >= 0.999) == full]
    return f(max(x or [0]), 1)
for v, k in (("v3", "v3"), ("v4_1", "v41"), ("v5", "v5")): N["hidden_full_" + k] = hid(v, True); N["hidden_part_" + k] = hid(v, False)
N["T_worse_v3"] = str(cT["rows_v5_worse_than_v3_by_over_0.5mm"]); N["T_worse_v3_max"] = f(cT["worst_increase_v5_vs_v3"][1], 2); N["T_better_v3"] = str(cT["rows_v5_better_than_v3_by_over_0.5mm"]); N["T_better_41"] = str(cT["rows_v5_better_than_v4_1_by_over_0.5mm"])
N["L_worse_v3"] = str(cL["rows_v5_worse_than_v3_by_over_0.5mm"]); N["L_worse_v3_max"] = f(cL["worst_increase_v5_vs_v3"][1], 2); N["L_better_v3"] = str(cL["rows_v5_better_than_v3_by_over_0.5mm"])
N["L_worse_41"] = str(cL["rows_v5_worse_than_v4_1_by_over_0.5mm"]); N["L_worse_41_max"] = f(cL["worst_increase_v5_vs_v4_1"][1], 2)
N["rc360"] = f(qk["rc_v5"]["by_D_frame11"]["360"]["vs_hand_mm"], 0)
N["pin_inc"] = f(S1["pinned_rigify"]["v5_minus_v4_1"]["pin_increase_max"][0], 3); N["kc_pinned"] = str(KC41["pinned"]["differing"])
N["dk_41"] = f(S1["dragkeys"]["v4_1"]["worst_outside_mm"], 0); N["dk_v5"] = f(S1["dragkeys"]["v5"]["worst_outside_mm"], 0)
e = SE["rigify"]; ep = SE["plain"]
N["e1pin"] = "%s (old) and %s (puppet)" % (f(e["E1|old"]["PIN_rot"]["vs_none_mm"], 0), f(e["E1|puppet"]["PIN_rot"]["vs_none_mm"], 0))
N["e2"] = "%s (Rigify) and %s (plain)" % (f(e["E2|puppet"]["LOCK_both"]["vs_none_mm"], 0), f(ep["E2|puppet"]["LOCK_both"]["vs_none_mm"], 0)); N["e2b"] = "%s (Rigify) and %s (plain)" % (f(e["E2b|puppet"]["LOCK_both"]["vs_none_mm"], 0), f(ep["E2b|puppet"]["LOCK_both"]["vs_none_mm"], 0))
N["e3old"] = f(e["E3|old"]["LOCK_stop"]["vs_none_mm"], 0); N["e3pup"] = f(e["E3|puppet"]["LOCK_stop"]["vs_none_mm"], 0)
N["along_same"] = "miss %s mm both ways on Rigify with the old solver" % f(e["along"][0]["toe_joint_pin_miss"], 1); N["e4bmiss"] = f(e["along"][0]["toe_joint_pin_miss"], 1)
api = EX["api"]["rigify"]
N["api_map"] = "%s / %s" % (f(api[0]["map_on_vs_explicit_mm"], 1), f(api[1]["map_on_vs_explicit_mm"], 1)); N["api_press"] = "%s / %s" % (f(api[0]["toggled_at_press_vs_explicit_mm"], 1), f(api[1]["toggled_at_press_vs_explicit_mm"], 1)); N["api_mid"] = "%s / %s" % (f(api[0]["toggled_mid_drag_vs_none_mm"], 2), f(api[1]["toggled_mid_drag_vs_none_mm"], 2))
N["plain_s1_head_old"] = f(pl["S1"]["old"]["head_worst"], 0)
x = EX["rigify"]; xp = EX["plain"]
N["n10hips"] = f(x["N10_hips_down_300_puppet"]["hips"], 0); N["n10hand"] = f(x["N10_hips_down_300_puppet"]["right_hand_tip"], 0); N["n10handp"] = f(xp["N10_hips_down_300_puppet"]["right_hand_tip"], 0); N["n10miss"] = f(x["N10_hips_down_300_puppet"]["miss"], 1)
N["s6old_feet"] = f(x["S6_T2_old"]["foot_L"], 0); N["s6old_head"] = f(x["S6_T2_old"]["head"], 0); N["s6pup_chest"] = f(x["S6_T2_puppet"]["chest"], 0); N["s6pup_feet"] = f(x["S6_T2_puppet"]["foot_L"], 0); N["s6pup_head"] = f(x["S6_T2_puppet"]["head"], 0)
N["n5old"] = f(rg["N5"]["old"]["free_worst"], 0); N["n1miss"] = f(rg["N1"]["puppet"]["miss_worst"], 1)
tp = G("puppet_rig_touch/*.json"); N["touch_p"] = f(tp["worst_mesh_mm"], 3)
rows = G("puppet_rig_smalldrag/*.json")["rows"]; N["sd_p0"] = "max %d controls changed over %d drags" % (max(r["controls_changed"] for r in rows if r["size_mm"] <= 0.001), sum(1 for r in rows if r["size_mm"] <= 0.001))
ncp = G("puppet_rig_newcurve/*.json")["rows"]; N["nc_p"] = f(max(r["mesh_change_at_or_beyond_neighbour_keys_mm"] for r in ncp), 1)
a = G("final_rig_pinned/*.json")["rows"]; b = G("puppet_rig_pinned/*.json")["rows"]
for role, k in (("hand", "h"), ("hips", "hi")):
    ra = [r for r in a if r["role"] == role]; rb = [r for r in b if r["role"] == role]; ma = np.array([r["dragged_joint_miss_mm"] for r in ra]); mb = np.array([r["dragged_joint_miss_mm"] for r in rb])
    N["pin_%s_med" % k] = f(np.median(mb), 2); N["pin_%s_med_old" % k] = f(np.median(ma), 2); N["pin_%s_w" % k] = str(int((mb - ma > 5).sum())); N["pin_%s_b" % k] = str(int((ma - mb > 5).sum()))
N["pin_pw_old"] = f(max(r["pinned_joints_moved_mm_max"] for r in a), 1); N["pin_pw"] = f(max(r["pinned_joints_moved_mm_max"] for r in b), 1)
pics = glob.glob(W + "pictures/*.png"); N["pic_max"] = str(max(os.path.getsize(p) for p in pics) // 1024); N["pic_n"] = str(len(pics))
# per scenario text
NOTE = json.load(open(W + "scripts/notes5.json")); lines = []
for sn in ["S%d" % i for i in range(1, 9)] + ["N%d" % i for i in range(1, 11)]:
    r_, p_ = rg[sn], pl[sn]
    def seg(d): return "free parts %s mm -> %s mm, target miss %s -> %s mm, pins moved %s -> %s mm" % (f(d["old"]["free_worst"], 0), f(d["puppet"]["free_worst"], 0), f(d["old"]["miss_worst"], 1), f(d["puppet"]["miss_worst"], 1), f(d["old"]["pin_worst"], 2), f(d["puppet"]["pin_worst"], 2))
    lines.append("- **%s** (%s). Rigify: %s. Plain: %s. Pictures `rigify_%s.png`, `plain_%s.png`." % (sn, NOTE[sn], seg(r_), seg(p_), sn, sn))
extra = {"S3": " Only the arm moves; nothing else (0 mm).", "S5": " Both solvers give the same weight shift; the three targets that cannot be reached with hands and feet fixed are missed by both.", "S7": " Only the leg moves.",
         "N10": " The body drops with the hips; the free arms stay behind (floating): see 4.5.", "S6": " The body leans instead of swinging on its hips.", "N5": " Only the kicking leg moves."}
lines = [l + extra.get(l.split("**")[1], "") for l in lines]
N["S2TEXT_"] = "\n".join(lines)
parts = open(W + "scripts/report_head.tpl", encoding="utf-8").read() + "\n" + "\n".join(open(W + "scripts/report_stage1.tpl", encoding="utf-8").read().splitlines()[1:]) + "\n" + open(W + "scripts/report_stage2.tpl", encoding="utf-8").read()
parts = parts.replace("{{S2TEXT}}", N["S2TEXT_"])
parts = re.sub(r"\{\{T:([a-z0-9_]+)\}\}", lambda m: T[m.group(1)] if m.group(1) in T else "(table %s missing)" % m.group(1), parts)
miss = []
def rn(m):
    if m.group(1) in N: return N[m.group(1)]
    miss.append(m.group(1)); return "??"
parts = re.sub(r"\{\{n:([A-Za-z0-9_.]+)\}\}", rn, parts)
open(W + "PUPPET_REPORT_V5.md", "w", encoding="utf-8").write(parts)
print("missing placeholders:", sorted(set(miss)), "chars", len(parts))
json.dump(N, open(R + "_report_numbers.json", "w"), indent=1)
