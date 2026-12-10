"""check_map.straight_at_rest on a map with a threshold above the rest bend (7 deg): the Mixamo elbow (6.3 deg) and knee (5.5 deg) are reported straight"""
import sys, os
CODE = os.environ["PUPPET_CODE"]; sys.path[:0] = [CODE + "/solver", CODE]
import bpy, puppet as pp, check_map
R = pp.Rig(sys.argv[sys.argv.index("--") + 1], os.environ.get("TEMP", "."))
for thr in (3.0, 7.0):
    check_map.STRAIGHT_DEG = thr; rows = check_map.straight_at_rest(R)
    print("STRAIGHT thr", thr, [(r["joint"], r["rest_bend_deg"], r["straight"]) for r in rows])
