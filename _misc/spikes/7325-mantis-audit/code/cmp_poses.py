# SPDX-License-Identifier: GPL-3.0-or-later
# Compares the pose-matrix JSON files of t_d_poses.py (plain Python, no Blender). Prints the largest
# element difference per pose and the largest bone-head translation difference in millimetres.
import json, sys, glob, os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/results"
base = json.load(open(R.replace("results", "blend") + "/d_make_bfa.json"))
ref = base["addon_on"]


def diff(a, b):
    worst_el, worst_mm, wb = 0.0, 0.0, ""
    per = {}
    for pose in a:
        m = 0.0; mm = 0.0
        for bone in a[pose]:
            A, B = a[pose][bone], b[pose][bone]
            for r in range(4):
                for c in range(4):
                    m = max(m, abs(A[r][c] - B[r][c]))
            mm = max(mm, 1000 * max(abs(A[r][3] - B[r][3]) for r in range(3)))
        per[pose] = (round(m, 9), round(mm, 6))
    return per


rows = [("same process, add-on disabled", base["addon_off_same_process"])]
for f in sorted(glob.glob(R + "/d_check_*.json")):
    rows.append((os.path.basename(f)[8:-5], json.load(open(f))["poses"]))
for name, p in rows:
    d = diff(ref, p)
    print("%-40s max element diff %.3g, max head diff %.3g mm  | %s" % (name, max(v[0] for v in d.values()), max(v[1] for v in d.values()), d))
print()
for f in sorted(glob.glob(R + "/d_check_*.json")):
    i = json.load(open(f))["inspect"]
    print(os.path.basename(f), {k: i[k] for k in ("autoexec_fail", "texts", "node_groups", "handlers", "addons_enabled", "mantis_module_loaded", "id_props_object")})
    print("   drivers", [(x[1], x[2], x[3], x[4]) for x in i["driver_summary"]])
print("on:", base["inspect_on"]["handlers"], "off same process:", base["inspect_off_same_process"]["handlers"], base["inspect_off_same_process"]["mantis_module_loaded"])
