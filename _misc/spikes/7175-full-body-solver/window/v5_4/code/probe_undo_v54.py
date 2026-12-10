"""V54 probe: pin undo (feet after Ctrl+Z), headless. bforartists -b --factory-startup <rig.blend> --python probe_undo_v54.py -- <plain|rigify> <out dir>"""
import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
exec(open(os.path.join(HERE, "tests_headless.py")).read().split("# ---- 1. toggles")[0].replace("RES = dict(", "RES = dict(", 1))

exec(open(os.path.join(HERE, "tests_v54_body.py")).read())
out = run_undo()
json.dump(dict(kind=KIND, **out), open(os.path.join(OUT, "probe_undo_%s_%s.json" % (KIND, "v54" if HAS_V54 else "v53")), "w"), indent=1, default=str)
for k, v in out.items(): print(KIND, k, json.dumps(v, default=lambda o: float(o) if hasattr(o, "item") else str(o)))
bpy.ops.wm.quit_blender()
