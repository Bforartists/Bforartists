import json, sys
O = (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/review/kit/out/feel/")
lb = sys.argv[1]; rigs = ["plain", "rigify", "mixamo", "cloudrig"]
R = {rg: json.load(open(O + "%s_%s.json" % (lb, rg)))["rows"] for rg in rigs}
def f(rg, k, key): 
    v = R[rg].get(k, {}).get(key); return "-" if v is None else v
print("a) chest skin 120 mm in front, pulled sideways, hips pinned (feet pinned in brackets): twist deg / lean deg / grab point short of mouse mm / head travel mm / largest sample mm")
for L in (50, 100, 150):
    for rg in rigs:
        k = "FA%d_chest_skin_side_hips" % L; k2 = "FA%d_chest_skin_side_feet" % L
        print("| %d | %s | %s / %s / %s / %s / %s | [feet] %s / %s / %s / %s / %s |" % (L, rg, f(rg, k, "chest_twist_deg"), f(rg, k, "chest_lean_deg"), f(rg, k, "miss_mm"), f(rg, k, "HeadTop_moved_mm"), f(rg, k, "largest_sample_move_mm"), f(rg, k2, "chest_twist_deg"), f(rg, k2, "chest_lean_deg"), f(rg, k2, "miss_mm"), f(rg, k2, "HeadTop_moved_mm"), f(rg, k2, "largest_sample_move_mm")))
print("b) hips 100 forward, chest pinned: hips travel / pin slip / largest sample (joint) / miss")
for rg in rigs: k = "FB_hips_fwd100_chestpinned"; print("| %s | %s | %s | %s (%s) | %s |" % (rg, f(rg, k, "Hips_moved_mm"), f(rg, k, "pin_slip_mm"), f(rg, k, "largest_sample_move_mm"), f(rg, k, "largest_joint"), f(rg, k, "miss_mm")))
print("c) chest joint 100 forward, hips pinned: bend share per spine joint (fwd) / chest travel / head travel / head per 100 mm chest / largest sample / miss / chest lean / head lean")
for rg in rigs: k = "FC_chest_fwd100_hips"; print("| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (rg, f(rg, k, "bend_fwd_share"), f(rg, k, "Spine2_moved_mm"), f(rg, k, "HeadTop_moved_mm"), f(rg, k, "head_per_100mm_chest"), f(rg, k, "largest_sample_move_mm"), f(rg, k, "miss_mm"), f(rg, k, "chest_lean_deg"), f(rg, k, "head_lean_deg")))
