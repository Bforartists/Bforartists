"""REVIEW v6.1, check A: what a left press does in each window version, over a grid of screen points covering the character.
-- <out> <kind> <tag>   env PUPPET_CODE = the version's code dir.
Per point the branch the press takes (read with the version's own pick / skin_hit), then for a sample of points per class the version's REAL
PUPPET_OT_drag.invoke (+ modal moves + release) through Blender's keymap rules (evr.handle): hover MOUSEMOVE first, then the press."""
import sys, os, json, math, time, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
import evr
A = sys.argv[sys.argv.index("--") + 1:]; OUT, KIND, TAG = A[0], A[1], A[2]
os.makedirs(OUT, exist_ok=True)
PW, C, R, arm, mp = evr.init(KIND, os.environ.get("TEMP", OUT))
Pw_ = bpy.context.window_manager.puppet_w5; Pw_.surface_drag = True
if hasattr(Pw_, "show_badges"): Pw_.show_badges = False
cam = evr.Cam(R, R.map["meshes"]); region, rv3d = evr.install(PW, cam)
res = dict(kind=KIND, tag=TAG, code=evr.CODE, scales={})
P = C.joint_positions().copy(); scr = np.array([cam.to2(p) for p in P])
# grid over the projected mesh bbox
dg = bpy.context.evaluated_depsgraph_get(); pts = []
for mn in R.map["meshes"]:
    ob = bpy.data.objects[mn]
    if not ob.visible_get(): continue
    me = ob.evaluated_get(dg).data; M = np.array(ob.matrix_world); vs = np.array([v.co[:] for v in me.vertices]); w = vs @ M[:3, :3].T + M[:3, 3]
    pts.append(np.array([cam.to2(x) for x in w[::max(1, len(w) // 3000)]]))
pts = np.concatenate(pts); lo = pts.min(0) - 30; hi = pts.max(0) + 30
STEP = 6
xs = np.arange(lo[0], hi[0], STEP); ys = np.arange(lo[1], hi[1], STEP)
for sc in (1.0, 1.5, 2.0):
    cls = dict(dot=0, skin=0, near_joint_no_skin=0, nothing=0); samples = dict(dot=[], skin=[], near_joint_no_skin=[])
    for x in xs:
        for y in ys:
            j = C.pick(region, rv3d, x, y, PW.DOT_PX * sc, P)
            if j is not None: cls["dot"] += 1; samples["dot"].append((x, y)); continue
            o, v = cam.ray(x, y); h = C.skin_ray(np.array(o), np.array(v))
            if h is not None and h["joint"] is not None: cls["skin"] += 1; samples["skin"].append((x, y)); continue
            j2 = C.pick(region, rv3d, x, y, PW.PICK_PX, P)
            if j2 is not None: cls["near_joint_no_skin"] += 1; samples["near_joint_no_skin"].append((x, y))
            else: cls["nothing"] += 1
    onchar = cls["dot"] + cls["skin"]
    res["scales"][str(sc)] = dict(counts=cls, share_on_character=dict(dot=round(cls["dot"] / max(onchar, 1), 3), skin=round(cls["skin"] / max(onchar, 1), 3)), samples={})
    # the real operator on a sample of each class
    rs = random.Random(3); ctx = evr.Ctx(arm, region, rv3d, scale=sc); OPS = evr.opclasses(PW)
    for k, lst in samples.items():
        rows = []
        for (x, y) in rs.sample(lst, min(6, len(lst))):
            snap = C.snap_all(); before = C.joint_positions().copy()
            evr.handle(PW, ctx, evr.ev('MOUSEMOVE', 'NOTHING', x, y), OPS)            # hover first
            tried = evr.handle(PW, ctx, evr.ev('LEFTMOUSE', 'PRESS', x, y), OPS)
            got = [(t[0], t[1]) for t in tried]; moved = 0.0; surf = None
            last = tried[-1] if tried else None
            if last and last[0] == "puppet.drag" and last[1] == ['RUNNING_MODAL']:
                op = last[2]; surf = bool(getattr(op, "surface", False))
                for s in range(1, 9): op.modal(ctx, evr.ev('MOUSEMOVE', 'NOTHING', x + 7.5 * s, y + 5 * s))
                d = op.d; n = 0
                while d.pending and n < 200: d.settle(); n += 1
                op.modal(ctx, evr.ev('LEFTMOUSE', 'RELEASE', x + 60, y + 40))
                moved = float(np.linalg.norm(C.joint_positions() - before, axis=1).max() * 1e3)
            C.restore_all(snap); C.drag = None; C.dirty = True; R.rebind(); R.vl.update(); C.skin.invalidate(); C.hover = None; C.hover_sec = None
            rows.append(dict(px=(round(x), round(y)), tried=got, surface=surf, moved_mm=round(moved, 1)))
        res["scales"][str(sc)]["samples"][k] = rows
    print("SKIN_STORY", TAG, KIND, sc, cls, res["scales"][str(sc)]["share_on_character"], flush=True)
    for k, rows in res["scales"][str(sc)]["samples"].items():
        print("   ", k, [(r["tried"][-1][1] if r["tried"] else None, r["surface"], r["moved_mm"]) for r in rows], flush=True)
json.dump(res, open(os.path.join(OUT, "skin_story_%s_%s.json" % (TAG, KIND)), "w"), indent=1, default=str)
