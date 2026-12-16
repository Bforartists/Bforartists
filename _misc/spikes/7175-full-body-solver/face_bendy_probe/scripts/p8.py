import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fb, json, check_map
m = fb.make_map(subject="x"); R = fb.start(m, "p8"); print("ARMSCAN", len(R._cbones), check_map.override_scan(R), "roots", [n for n, e in m["joints"].items() if e.get("parent") is None], "translate", m["translate"], "fk", list(m["fk"]))
