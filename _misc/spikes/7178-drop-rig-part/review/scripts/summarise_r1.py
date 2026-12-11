"""Ranges of the R1 numbers by view group (plain Python). args: <r1 json> [template name]"""
import json, sys
d = json.load(open(sys.argv[1]))
tname = sys.argv[2] if len(sys.argv) > 2 else "asset"
groups = {"frontal (front, back, low 20 up, high 30 down, yaw 15, yaw 30)": ("front", "back", "low_front_20up", "high_front_30down", "front_yaw15", "front_yaw30"),
          "top": ("top",), "three-quarter (45 degrees, 3 views)": ("q_front_charleft", "q_front_charright", "q_back_charleft"),
          "yaw 60": ("front_yaw60",), "side (along the arm, from the right)": ("side_along_left_arm", "side_from_right")}
J = ("shoulder", "elbow", "wrist")
aims = []
for gname, vs in groups.items():
    for mode in ("ortho", "persp5m", "persp2.5m"):
        rows = [d["table"]["%s|%s|%s" % (tname, mode, v)] for v in vs]
        fl = [r["floor"][j]["total"] for r in rows for j in J if r["floor"][j]]
        med = [r["jitter"][j]["median"] for r in rows for j in J]
        mx = [r["jitter"][j]["max"] for r in rows for j in J]
        st = {}
        for r in rows:
            for k, v in r["states"].items():
                st[k] = st.get(k, 0) + v
            aims.append(r["aim_mm_median"])
        print("%-58s %-9s floor %5.1f-%6.1f  median %5.1f-%6.1f  max %5.1f-%6.1f  %s" % (gname, mode, min(fl), max(fl), min(med), max(med), min(mx), max(mx), st))
aims.sort()
print("aim error median over views: %.1f mm (range of per-view medians %.1f-%.1f)" % (aims[len(aims) // 2], aims[0], aims[-1]))
