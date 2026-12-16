import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fb, json
m = fb.make_map(subject="probe")
fb.jd(os.environ["TEMP"] + "/m.json", m)
print("JOINTS", len(m["joints"])); 
for n, e in m["joints"].items(): print(" ", n, e.get("parent"), e["bone"], e["end"], e.get("kind"))
print("LIMBS", list(m["limbs"].keys()), "PINS", m["pins"]); print("GUESS", json.dumps(m.get("_guesses"), indent=0)[:1800])
print("FK", {k: v["control"] for k, v in m["fk"].items()}); print("translate", m.get("translate"), "mesh_follow", m.get("mesh_follow"))
R = fb.start(m, "p1"); print("SKEL N", R.S.N, "K", R.K)
