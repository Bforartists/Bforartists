import bpy, sys, os, json
a = sys.argv[sys.argv.index("--")+1:]
out = {}
out["ver"] = bpy.app.version_string
import numpy; out["numpy"] = numpy.__version__
import addon_utils
try:
    out["rigify"] = addon_utils.enable("rigify", default_set=False, persistent=False) is not None
except Exception as e: out["rigify"] = repr(e)
for p in a:
    try:
        bpy.ops.wm.open_mainfile(filepath=p, load_ui=False, use_scripts=False)
        out[p] = "ok objs=%d arms=%d" % (len(bpy.data.objects), len(bpy.data.armatures))
    except Exception as e:
        out[p] = "FAIL " + str(e).splitlines()[0][:100]
print("PROBE", json.dumps(out, indent=1))
