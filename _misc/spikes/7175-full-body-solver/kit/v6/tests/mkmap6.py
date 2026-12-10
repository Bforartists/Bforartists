"""write the kit's automatic map (automap.auto_map) of the open file: -- <out json>"""
import sys, os, json
CODE = os.environ.get("PUPPET_CODE"); sys.path[:0] = [CODE + "/solver", CODE]
import bpy, automap
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; meshes = [o.name for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' for m in o.modifiers)]
m = automap.auto_map(arm, meshes, sys.argv[sys.argv.index("--") + 2] if len(sys.argv) > sys.argv.index("--") + 2 else "auto")
json.dump(m, open(sys.argv[sys.argv.index("--") + 1], "w"), indent=1); print("WROTE", sys.argv[sys.argv.index("--") + 1], "joints", len(m["joints"]))
