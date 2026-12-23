"""plain Blender: reopen the posed files and compare every shown point with what our build saved. -- <folder>"""
import bpy, sys, os, json, glob
import numpy as np
from mathutils import Vector
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = os.path.join(R, sys.argv[-1])
import ast
src = open(os.path.join(R, "hard", "rlib.py")).read(); t = ast.parse(src)
f = [n for n in t.body if isinstance(n, ast.FunctionDef) and n.name == "points"]
exec(compile(ast.Module(f, []), "points", "exec"))
w = {}
for p in sorted(glob.glob(os.path.join(D, "*.blend"))):
    bpy.ops.wm.open_mainfile(filepath=p); a = json.load(open(p[:-6] + ".json")); b = points()
    w[os.path.basename(p)[:-6]] = max(np.linalg.norm(np.array(a[k]) - b[k], axis=1).max() * 1000 if k in b and len(b[k]) == len(a[k]) else 1e9 for k in a)
print("RES", bpy.app.version_string, "files", len(w), "worst difference mm", max(w.values()), {k: round(v, 3) for k, v in w.items() if v > 0.01})
