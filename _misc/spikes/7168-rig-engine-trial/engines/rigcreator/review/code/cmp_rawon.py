import json, sys, os
sys.argv = [sys.argv[0], sys.argv[1]]
D = sys.argv[1]
exec(open(os.path.join(os.path.dirname(__file__), "cmp_modes.py")).read().split("rows = {}")[0].replace('for m in ("off", "addon", "standin", "rawpath")', 'for m in ("addon", "rawpath_addon_on")'))
for p in M["addon"]["poses"]:
    print("%-24s %s" % (p, diff(M["addon"]["poses"][p]["deform"], M["rawpath_addon_on"]["poses"][p]["deform"])))
