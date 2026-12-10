"""REVIEW v6.1: which call marks the ACTION as updated during plain frame changes (the live handler then re-reads everything)? -- <out> <kind>"""
import sys, os, json, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy, rv
A = sys.argv[sys.argv.index("--") + 1:]; OUT, KIND = A[0], A[1]
G = rv.init(KIND, OUT); C, R, PW = G["C"], G["R"], G["PW"]
import puppet_v61_live as LIVE
sc = bpy.context.scene; rec = []
def spy(scene, depsgraph=None):
    try:
        if depsgraph is not None and depsgraph.id_type_updated('ACTION'):
            st = [("%s:%d %s" % (os.path.basename(f.filename), f.lineno, f.name)) for f in traceback.extract_stack()[:-1] if "puppet" in f.filename or "rv" in f.filename][-6:]
            rec.append(dict(frame=sc.frame_current, ids=[(u.id.name, type(u.id).__name__, u.is_updated_transform, u.is_updated_geometry) for u in depsgraph.updates][:8], stack=st))
    except Exception as e: rec.append(repr(e))
bpy.app.handlers.depsgraph_update_post.insert(0, spy)
rv.leave(); PW.tool_sync(); rec.clear()
for f in range(sc.frame_start, sc.frame_end + 1): sc.frame_set(f)
rv.log("ACTION_FLAGS", len(rec));
for r in rec[:6]: rv.log(json.dumps(r, default=str))
rv.dumpj("diag_action_%s.json" % KIND, rec)
