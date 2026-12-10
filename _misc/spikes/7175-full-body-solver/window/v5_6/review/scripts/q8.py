"""v5.6 review, item 2 on the plain / Rigify test rig: ov.run (overlay with stand-ins).
bforartists -b <copy> --python q8.py -- <code dir> <plain|rigify> <out dir> <tag>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, r5, ov
A = sys.argv[sys.argv.index("--") + 1:]
CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]
G = r5.init(CODE, KIND, OUT)
res = dict(code=CODE, kind=KIND, cases=ov.run(G["PW"], G["R"], TAG))
for c in res["cases"]: print(TAG, json.dumps(c, default=str), flush=True)
r5.dumpj("q8_%s.json" % TAG, res)
bpy.ops.wm.quit_blender()
