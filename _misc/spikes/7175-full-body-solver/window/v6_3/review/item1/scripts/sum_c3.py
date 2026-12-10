import json, sys
for f in sys.argv[1:]:
    d = json.load(open(f)); print(f)
    for r in d["rows"]: print(" %-10s %-9s ask %4.0f slip %8.3f  par %-14s world %6.2f local %6.2f | J world %6.2f local %6.2f cw %s/%s moved %6.1f %s" % (r["bone"], r["cfg"], r["asked"], r["pin_slip_mm"], r["par"], r["par_world_deg"], r["par_local_deg"], r["J_world_deg"], r["J_local_deg"], r["cw_bone"], r["cw_orient"], r["moved_mm"], r["top"]))
