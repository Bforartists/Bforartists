import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import score_gen as SG
mv = json.load(open(SG.R + "mirror_variants_mixamo_runs.json"))
fixk = "plane=estimated + central=nearest"
tags = ["repro2", "xbot_base", "xbot_scale1", "xbot_scale100", "xbot_s001_rotz37", "xbot_yup", "xbot_fbx001", "xbot_fbx100", "xbot_pose", "xbot_pose_s1_rotz200",
        "archer_f1", "archer_f40", "archer_noanim", "ch29bd_f1", "ch29bd_f30", "ch29_f1", "run_f1", "run_f35", "run_noanim", "lola_f1", "rumba_f1", "rumba_f30", "rumba_noanim"]
print("| run | bones tracked | evals | s | A strict | A in list | B | body ok | mirror truth pairs v1 | mirror with plane+central rule | C | measurer hash equal | independent snapshot equal |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for t in tags:
    row, o = SG.score(t)
    m1 = mv["v1 frozen (as scored in the first report)"].get(t); m2 = mv[fixk].get(t)
    print("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (t, row["deform"], row["evals"], row["sec"], row["A"], row["Aq"], row["B"] if row["B"] is not None else "n/a", row["body_ok"], m1[0] if m1 else "-", m2[0] if m2 else "-", row["C"], row["unchanged"], row["snap_equal"]))
