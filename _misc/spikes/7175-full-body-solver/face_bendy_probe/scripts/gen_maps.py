import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, fb, json
tag, out = sys.argv[sys.argv.index("--") + 1:][:2]
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
m = fb.make_map(arm=arm, subject=tag); json.dump(m, open(out, "w"), indent=1); print("MAP", tag, len(m["joints"]), arm.name)
