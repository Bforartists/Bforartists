"""V54 probe: pin offset and pin undo, headless. bforartists -b --factory-startup <rig.blend> --python probe_v54.py -- <plain|rigify> <out dir>"""
import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
exec(open(os.path.join(HERE, "tests_headless.py")).read().split("# ---- 1. toggles")[0].replace("RES = dict(", "RES = dict(", 1))

exec(open(os.path.join(HERE, "tests_v54_body.py")).read())
out = run_offsets()
json.dump(dict(kind=KIND, offsets=out), open(os.path.join(OUT, "probe_offsets_%s_%s.json" % (KIND, "v54" if hasattr(C, "save_pins") else "v53")), "w"), indent=1)
for k, v in out.items(): print(KIND, "%-34s pin-vs-rig %6.1f | marker-vs-pin %6.1f | slip after chest drag %6.1f | moved on screen %6.1f" % (k, v["worst"], v["worst_marker_vs_pin"], v["worst_slip"], v["worst_moved"]), {a: round(b, 1) for a, b in v["mm"].items() if b > 0.5})
bpy.ops.wm.quit_blender()
