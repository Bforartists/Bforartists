import json, sys
for s in sys.argv[1:]:
    d = json.load(open((__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/results/matrix_%s_base.json") % s))
    print("==", s, d["roles"], "L", d["L"])
    print("start    drag pins              kind dir  reach  dlt  miss  slip  | moved root/mid/tip | rigDev | bendMaxShare cv total | pops stepms")
    for r in d["rows"]:
        m = r["moved"]
        print("%-8s %-4s %-16s %-4s %-5s %-5s %4d %5.1f %5.2f | %5.0f %5.0f %5.0f | %5.0f | %.2f %.2f %5.1f | %d %.1f" % (r["start"], r["dragged"], "+".join(r["pins"]) or "-", r["root_pin_kind"] or "", r["dir"], "Y" if r["reachable"] else "n", r["delta_mm"], r["miss_mm"], r["pin_slip_max_mm"], m["root"], m["mid"], m["tip"], r["rigid_dev_mm"], r["bend_max_share"], r["bend_cv"], r["bend_total"], r["pops"], r["step_ms_med"]))
