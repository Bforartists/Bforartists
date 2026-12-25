# What it is: one table of the bench numbers: today, the record's two rules, the review's patched variants (#7356 review).
import json,os
S=[("today","../../bench/results/native_auto"),("touch","../bench_copy/results/volume_heat"),("centre","../bench_copy2/results/volume_heat"),("P-centre","out/bench_centre/volume_heat"),("P-touch+core","out/bench_touch_core/volume_heat"),("P-centre+core","out/bench_centre_core/volume_heat")]
M=[("wrong part %",lambda d:100*d["wrong_part"]["mean"],2),("limb follows",lambda d:d["limbs"]["follow_median"],2),("follows worst",lambda d:d["limbs"]["follow_min"],2),("volume change %",lambda d:d["pose_summary"]["segment_volume_change_pct_mean_abs"],1),("stretch p99",lambda d:d["pose_summary"]["stretch_p99"],2),("self hits",lambda d:d["pose_summary"]["new_self_intersections_total"],0),("weight step per 1% height p99",lambda d:d["smoothness"]["change_per_1pct_height_p99"],2),("no weight",lambda d:d["static"]["points_without_weight"],0)]
print("columns: "+" / ".join(n for n,_ in S))
for c in "hand_realistic foot_realistic biped_light biped_light_arm_on_torso biped_light_legs_together quad_dog wing_bird biped_heavy_dressed body_male_realistic body_female_stylized head_stylized biped_light_loose".split():
    print("\n"+c)
    for m,f,k in M:
        r=[]
        for n,p in S:
            try: r.append("%.*f"%(k,f(json.load(open(os.path.join(p,c+".json"))))))
            except Exception as e: r.append("-")
        print("  %-30s"%m+" / ".join(r))
