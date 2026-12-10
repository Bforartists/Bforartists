"""V61w (item 1): skin drag through the window's own event path. -- <out> [tag]. rv.init(kind) with kind from env P61_KIND (plain|rigify|tentacle|steps)."""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import types
import numpy as np, bpy, rv, ev61
A = sys.argv[sys.argv.index("--") + 1:]; OUT = A[0]; KIND = os.environ.get("P61_KIND", "plain"); AK = os.environ.get("P61_AK", "0") == "1"
G = rv.init(KIND, OUT); C, R, S, PW = G["C"], G["R"], G["S"], G["PW"]
P = C.joint_positions().copy(); cam = ev61.Cam(R, P, yaw=0.0); region, rv3d = ev61.install(PW, cam); ctx = ev61.Ctx(G, region, rv3d)
Pw_ = bpy.context.window_manager.puppet_w5; Pw_.surface_drag = True; Pw_.show_badges = True; rv.autokey(AK)
scr = [cam.to2(p) for p in P]
# candidate skin points: evaluated mesh vertices projected, at least 45 px away from every joint dot
dg = bpy.context.evaluated_depsgraph_get(); pts = []
for mn in R.map["meshes"]:
    ob = bpy.data.objects[mn].evaluated_get(dg); me = ob.data; M = np.array(ob.matrix_world)
    vs = np.array([v.co[:] for v in me.vertices]); w = vs @ M[:3, :3].T + M[:3, 3]
    for i in np.random.RandomState(1).permutation(len(w))[:4000]:
        x, y = cam.to2(w[i])
        if min(math.hypot(x - a, y - b) for a, b in scr) > 45.0: pts.append((x, y))
rs = np.random.RandomState(7); order = rs.permutation(len(pts)); res = []; tries = 0
for idx in order:
    if len(res) >= 8 or tries > 200: break
    tries += 1; mx, my = [float(round(c)) for c in pts[idx]]; o, v = cam.ray(mx, my); hit = C.skin_ray(np.array(o), np.array(v))
    if hit is None or hit["joint"] is None: continue
    # hover first (the keymap's MOUSEMOVE item), then the press
    e = ev61.ev('MOUSEMOVE', 'NOTHING', mx, my); nm, cl, _ = ev61.dispatch(PW, ctx, e); r_h = ev61.make_op(cl).invoke(ctx, e) if cl else None
    hov = C.hover_sec; dnow = min(math.hypot(cam.to2(q)[0] - mx, cam.to2(q)[1] - my) for q in C.joint_positions()); hit2 = C.skin_hit(region, rv3d, mx, my); before = C.joint_positions().copy(); snap = C.snap_all()
    rv.log('REPEAT', [ (lambda h: None if h is None else h['joint'])(C.skin_hit(region, rv3d, mx, my)) for _ in range(3)], 'frame', bpy.context.scene.frame_current, C.skin.frame, C.skin.geo_valid, C.skin.bvh_valid)
    _orig = C.skin_hit; LOGH = []
    def _w(*a, **k): h = _orig(*a, **k); LOGH.append(None if h is None else h['joint']); return h
    C.skin_hit = _w
    nm, r, op, fin = ev61.run_drag(PW, ctx, mx, my, (mx + 60.0, my + 40.0), rest=rv.rest)
    C.skin_hit = _orig; after = C.joint_positions().copy(); moved = float(np.linalg.norm(after - before, axis=1).max() * 1e3)
    res.append(dict(px=(round(mx), round(my)), hit_joint=S.names[hit["joint"]].split(":")[-1], hover_sec=(S.names[hov].split(":")[-1] if hov is not None else None), key_goes_to=nm, invoke=sorted(r) if r else None,
                    dot_dist_px=round(dnow, 1), hit_at_press=(S.names[hit2['joint']].split(':')[-1] if hit2 and hit2['joint'] is not None else None), surf_in_drag=(getattr(op.d,'surf',None) is not None) if op and hasattr(op,'d') else None, pickj=C.pick(region, rv3d, mx, my, PW.DOT_PX, C.joint_positions()), skin_hit_calls=LOGH, surface=bool(getattr(op, "surface", False)) if op else None, finish=sorted(fin) if fin else None, max_joint_move_mm=round(moved, 1)))
    C.restore_all(snap); C.drag = None; C.dirty = True; R.rebind(); R.vl.update(); C.skin.invalidate(); C.hover = None; C.hover_sec = None
    rv.log("SKIN", KIND, res[-1])
ok = [x for x in res if x["invoke"] == ["RUNNING_MODAL"] and x["surface"] and x["max_joint_move_mm"] > 5.0]
rv.log("SKIN_RESULT", KIND, "ak" if AK else "noak", "%d of %d skin presses posed" % (len(ok), len(res)))
rv.dumpj("skin_%s.json" % KIND, dict(kind=KIND, autokey=AK, n=len(res), posed=len(ok), rows=res))
