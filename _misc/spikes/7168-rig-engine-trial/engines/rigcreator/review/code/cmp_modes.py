# Compare deform world matrices between modes, pose by pose. Plain Python (no Blender). args: <out dir>
import json, sys, math, os
D = sys.argv[1]
M = {m: json.load(open(os.path.join(D, "modes_%s.json" % m))) for m in ("off", "addon", "standin", "rawpath")}

def mat(f): return [f[0:4], f[4:8], f[8:12], f[12:16]]
def rot_deg(a, b):
    A = mat(a); B = mat(b)
    def axes(X):
        cols = []
        for j in range(3):
            c = [X[i][j] for i in range(3)]; n = math.sqrt(sum(x * x for x in c)) or 1; cols.append([x / n for x in c])
        return cols
    ca, cb = axes(A), axes(B); worst = 0
    for j in range(3):
        d = max(-1, min(1, sum(ca[j][i] * cb[j][i] for i in range(3)))); worst = max(worst, math.degrees(math.acos(d)))
    return worst
def diff(p, q):
    mm = 0; deg = 0; n01 = 0; worst = None
    for b in p:
        a, c = p[b], q[b]
        d = math.dist([a[3], a[7], a[11]], [c[3], c[7], c[11]]) * 1000
        r = rot_deg(a, c)
        if d > mm: mm = d; worst = b
        deg = max(deg, r); n01 += d > 0.1
    return round(mm, 3), round(deg, 3), n01, worst
rows = {}
poses = list(M["addon"]["poses"].keys())
for p in poses:
    A = M["addon"]["poses"][p]["deform"]
    rows[p] = {"addon_vs_off": diff(A, M["off"]["poses"][p]["deform"]),
               "addon_vs_standin": diff(A, M["standin"]["poses"][p]["deform"]),
               "addon_vs_rawpath": diff(A, M["rawpath"]["poses"][p]["deform"])}
# does the switch act? (within a mode)
def within(m, a, b): return diff(M[m]["poses"][a]["deform"], M[m]["poses"][b]["deform"])
sw = {}
for m in ("addon", "standin", "rawpath", "off"):
    sw[m] = {"arm_follow_0_vs_1": within(m, "arm_follow_0", "arm_follow_1"), "arm_follow_1_vs_4": within(m, "arm_follow_1", "arm_follow_4"),
             "leg_follow_0_vs_1": within(m, "leg_follow_0", "leg_follow_1"), "leg_follow_0_vs_2": within(m, "leg_follow_0", "leg_follow_2"),
             "eyes_0_vs_2": within(m, "eyes_0", "eyes_2"), "eyes_1_vs_2": within(m, "eyes_1", "eyes_2"),
             "pole_on_vs_off": within(m, "ik", "ik_pole_off"), "stretch_on_vs_off_far": within(m, "ik_far_stretch_on", "ik_far_stretch_off"),
             "fingers_master_vs_rest": within(m, "rest", "fingers_master_ik"), "pole_follow_toggle_vs_ik": within(m, "ik", "ik_pole_follow_toggled")}
res = {"columns": "max mm, max deg, bones over 0.1 mm, worst bone", "pose_vs_addon": rows, "switch_effect_within_mode": sw,
       "rewritten_paths": M["rawpath"].get("rewritten_paths"),
       "group_after_differs_addon_vs_standin": {k: (M["addon"]["group_after"][k], M["standin"]["group_after"].get(k)) for k in M["addon"]["group_after"] if M["addon"]["group_after"][k] != M["standin"]["group_after"].get(k)}}
json.dump(res, open(os.path.join(D, "modes_compare.json"), "w"), indent=1)
for p, r in rows.items(): print("%-24s off %-40s standin %-40s rawpath %s" % (p, r["addon_vs_off"], r["addon_vs_standin"], r["addon_vs_rawpath"]))
for m, d in sw.items():
    print(m); [print("   ", k, v) for k, v in d.items()]
print("group diff", res["group_after_differs_addon_vs_standin"])
