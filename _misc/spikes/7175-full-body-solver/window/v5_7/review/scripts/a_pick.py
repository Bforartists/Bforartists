"""v5.7 review, Feature A item 1 (reviewer's own): picking. A pixel grid over the character in several views; every ray goes through the tool's pick (Core.skin_ray -> SkinMap.pick) and through an
independent truth: numpy ray / triangle test against the evaluated mesh, the weight per joint at the hit = barycentric interpolation of the vertex weights (read here, folded to joints through the
map's mesh_follow), truth joint = argmax. Also: what a press there would start (plan_surface: rot / child / joint), pick time, unmapped weight, the scene variants of case=... (modifiers, hidden, ...).
bforartists -b <copy> --python a_pick.py -- <code> <kind> <out> <tag> [case=base|subsurf1|subsurf2|mirror|mask|twomesh|jacket|hidden_eye|hidden_vp|boneprop|nomesh|missing] [step=8]"""
import sys, os, json, math, time, traceback
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
from mathutils import Vector
import a_common as A
A_ = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A_[0], A_[1], A_[2], A_[3]; OPT = dict(a.split("=", 1) for a in A_[4:] if "=" in a)
CASE = OPT.get("case", "base"); STEP = int(OPT.get("step", 8))
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE' and any(m.type == 'ARMATURE' and m.object == o for b in bpy.data.objects if b.type == 'MESH' for m in b.modifiers)]
arm = arm[0] if arm else None
body = [o for o in bpy.data.objects if o.type == 'MESH' and len(o.vertex_groups) > 3][0]
res = dict(kind=KIND, case=CASE, code=CODE, step=STEP)


def restack(ob, add):
    """put the modifiers `add` ([(type, name, setup)]) BEFORE the armature modifier (an armature modifier is removed and added again after them)"""
    am = [m for m in ob.modifiers if m.type == 'ARMATURE'][0]; ao, an = am.object, am.name; ob.modifiers.remove(am)
    for t, n, setup in add: m = ob.modifiers.new(n, t); setup(m)
    m = ob.modifiers.new(an, 'ARMATURE'); m.object = ao


def before():
    """scene variant (on the copy of the rig)"""
    global EXTRA
    EXTRA = None
    if CASE in ("subsurf1", "subsurf2"):
        lv = 1 if CASE == "subsurf1" else 2; ss = [m for m in body.modifiers if m.type == 'SUBSURF']
        if ss: ss[0].show_viewport = True; ss[0].levels = lv
        else: m = body.modifiers.new("Subdivision", 'SUBSURF'); m.levels = lv
    elif CASE == "mirror":
        import bmesh
        bm = bmesh.new(); bm.from_mesh(body.data); x = [v for v in bm.verts if v.co.x < -1e-4]; bmesh.ops.delete(bm, geom=x, context='VERTS'); bm.to_mesh(body.data); bm.free()
        def mset(m): m.use_axis[0] = True; m.use_mirror_vertex_groups = True; m.use_clip = True; m.merge_threshold = 0.001
        restack(body, [('MIRROR', "Mirror", mset)])
    elif CASE == "mask":
        hg = [g.name for g in body.vertex_groups if "Head" in g.name or g.name in ("DEF-spine.006", "head")]
        m = body.modifiers.new("Mask", 'MASK'); m.mode = 'VERTEX_GROUP'; m.vertex_group = hg[0]; m.invert_vertex_group = True; res["mask_group"] = hg[0]
    elif CASE in ("twomesh", "jacket"):
        o2 = body.copy(); o2.data = body.data.copy(); o2.name = "REVIEW SECOND MESH"; bpy.context.scene.collection.objects.link(o2)
        if CASE == "twomesh": o2.matrix_world = body.matrix_world.copy(); o2.location = tuple(np.array(o2.location) + np.array([0.6, 0.0, 0.0]))
        else:
            for v in o2.data.vertices: v.co = v.co * 1.0
            sh = o2.modifiers.new("Displace", 'DISPLACE'); sh.strength = 0.02     # a 'jacket': the same skin pushed 2 cm out, NOT in the map
        EXTRA = o2.name
    elif CASE == "hidden_eye": body.hide_set(True)
    elif CASE == "hidden_vp": body.hide_viewport = True
    elif CASE == "boneprop":
        me = bpy.data.meshes.new("REVIEW PROP"); import bmesh; bm = bmesh.new(); bmesh.ops.create_cube(bm, size=0.12); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new("REVIEW PROP", me); bpy.context.scene.collection.objects.link(o)
        hb = [b.name for b in arm.data.bones if "Head" in b.name and "Top" not in b.name] or [b.name for b in arm.data.bones if b.name in ("head", "ORG-spine.006", "DEF-spine.006")]
        o.parent = arm; o.parent_type = 'BONE'; o.parent_bone = hb[0]; bpy.context.view_layer.update()
        o.matrix_world = __import__("mathutils").Matrix.Translation(arm.matrix_world @ arm.data.bones[hb[0]].head_local + Vector((0, -0.25, 0.1))); EXTRA = o.name; res["prop_bone"] = hb[0]
    bpy.context.view_layer.update()


def map_edit(m):
    if CASE in ("twomesh", "boneprop") and EXTRA: m["meshes"] = list(m["meshes"]) + [EXTRA]
    if CASE == "nomesh": m["meshes"] = []
    if CASE == "missing": m["meshes"] = list(m["meshes"]) + ["REVIEW NO SUCH MESH"]
    if CASE == "jacket" and EXTRA: m["meshes"] = [x for x in m["meshes"] if x != EXTRA]
    if CASE in ("twomesh", "boneprop") and EXTRA: m["meshes"] = list(dict.fromkeys(m["meshes"]))
    return m


before()
G = A.init(KIND, CODE, OUT, map_edit=map_edit)
C, R, S, V57 = G["C"], G["R"], G["S"], G["V57"]
res["meshes_in_map"] = list(R.map["meshes"])


def truth_tables():
    """per mesh of the map (and the jacket): world triangles, per-corner weights per joint (own read of the evaluated mesh's vertex groups, folded through mesh_follow)"""
    dg = bpy.context.evaluated_depsgraph_get(); b2j = {b: S.idx[j] for b, j in R.map["mesh_follow"].items() if j in S.idx}; out = []
    names = list(R.map["meshes"]) + ([EXTRA] if CASE == "jacket" else [])
    for n in names:
        ob = bpy.data.objects.get(n)
        if ob is None: continue
        ev = ob.evaluated_get(dg); me = ev.data; nv = len(me.vertices)
        co = np.empty(nv * 3, np.float32); me.vertices.foreach_get("co", co); Mo = np.array(ob.matrix_world); X = co.reshape(-1, 3).astype(float) @ Mo[:3, :3].T + Mo[:3, 3]
        me.calc_loop_triangles(); tri = np.array([t.vertices[:] for t in me.loop_triangles], int)
        W = np.zeros((nv, S.N)); un = np.zeros(nv); gname = {g.index: g.name for g in ob.vertex_groups}
        for v in me.vertices:
            for g in v.groups:
                jj = b2j.get(gname.get(g.group))
                if jj is None: un[v.index] += g.weight
                else: W[v.index, jj] += g.weight
        out.append(dict(name=n, X=X, tri=tri, W=W, unmapped=un, jacket=(n == EXTRA and CASE == "jacket"), visible=bool(ob.visible_get())))
    return out


def ray_tris(o, d, X, tri):
    """Moller-Trumbore against all triangles: (t, tri index, u, v) of the nearest hit or None"""
    v0 = X[tri[:, 0]]; e1 = X[tri[:, 1]] - v0; e2 = X[tri[:, 2]] - v0; p = np.cross(d, e2); det = (e1 * p).sum(1); ok = np.abs(det) > 1e-12; inv = np.where(ok, 1.0 / np.where(ok, det, 1), 0)
    s = o - v0; u = (s * p).sum(1) * inv; q = np.cross(s, e1); v = (q * d).sum(1) * inv if False else (q @ d) * inv; t = (e2 * q).sum(1) * inv
    m = ok & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & (t > 1e-6)
    if not m.any(): return None
    k = np.where(m)[0][np.argmin(t[m])]; return float(t[k]), int(k), float(u[k]), float(v[k])


out_views = []
try:
    T = truth_tables(); res["unmapped_weight_share"] = {t["name"]: float(t["unmapped"].sum() / max(t["unmapped"].sum() + t["W"].sum(), 1e-9)) for t in T}
    res["mesh_vertices"] = {t["name"]: len(t["X"]) for t in T}; res["visible"] = {t["name"]: t["visible"] for t in T}
    yaws = [0, 28, 90, 180] if CASE == "base" else [28, 90]
    for yaw in yaws:
        cam = A.Cam(yaw=yaw, pitch=6); P = C.joint_positions(); scr = cam.px(P); allX = np.concatenate([t["X"] for t in T]) if T else P
        bb = cam.px(allX); x0, y0 = bb.min(0) - 10; x1, y1 = bb.max(0) + 10
        n = agree = tool_hit = truth_hit = only_tool = only_truth = errs = 0; dis = []; tms = []; kinds = {}; lowpick = 0; per_sec = {}; jacket_first = 0; margins = []
        for y in np.arange(y0, y1, STEP):
            for x in np.arange(x0, x1, STEP):
                o, d = cam.ray(x, y); tt = time.perf_counter()
                try: h = C.skin_ray(o, d)
                except Exception as e: errs += 1; h = None; res.setdefault("errors", []).append(repr(e)) if len(res.get("errors", [])) < 3 else None
                tms.append((time.perf_counter() - tt) * 1e3)
                best = None
                for t in T:
                    r = ray_tris(o, d, t["X"], t["tri"])
                    if r is not None and (best is None or r[0] < best[0][0]): best = (r, t)
                if best is not None and best[1]["jacket"]:
                    jacket_first += 1; best = None
                    for t in T:
                        if t["jacket"]: continue
                        r = ray_tris(o, d, t["X"], t["tri"])
                        if r is not None and (best is None or r[0] < best[0][0]): best = (r, t)
                tj = None
                if best is not None:
                    (tt_, k, u, v), t = best; a, b, c = t["tri"][k]; w = (1 - u - v) * t["W"][a] + u * t["W"][b] + v * t["W"][c]; truth_hit += 1
                    tj = int(np.argmax(w)) if w.max() > 0.05 else None
                if h is not None: tool_hit += 1
                if h is None and best is None: continue
                n += 1
                if (h is None) != (best is None): only_tool += h is not None; only_truth += best is not None; continue
                pj = h["joint"]
                if pj == tj: agree += 1
                else:
                    ws = np.sort(w)[::-1]; margins.append(float(ws[0] - ws[1]))
                    dis.append(dict(px=[round(float(x)), round(float(y))], picked=S.names[pj] if pj is not None else None, truth=S.names[tj] if tj is not None else None, w_picked_at_point=round(float(w[pj]), 3) if pj is not None else None, w_truth=round(float(w.max()), 3), margin=round(float(ws[0] - ws[1]), 3)))
                    if pj is not None and w[pj] < 0.3: lowpick += 1
                if pj is not None:
                    pl = V57.plan_surface(S, P, pj, h["hit"], "auto"); kinds[pl["kind"]] = kinds.get(pl["kind"], 0) + 1
                    ps = per_sec.setdefault(S.names[pj], dict(n=0, child=0, rot=0, joint=0)); ps["n"] += 1; ps[pl["kind"]] += 1
                    dd = np.linalg.norm(scr - np.array([x, y]), axis=1); ps["near_dot_18px"] = ps.get("near_dot_18px", 0) + int(dd.min() <= 18)
        out_views.append(dict(yaw=yaw, rays_on_character=n, agree=agree, agree_pct=round(100.0 * agree / max(n - only_tool - only_truth, 1), 1), tool_hit=tool_hit, truth_hit=truth_hit, only_tool_hits=only_tool, only_truth_hits=only_truth,
                              pick_errors=errs, pick_ms_median=round(float(np.median(tms)), 3), pick_ms_max=round(float(max(tms)), 2), disagree=len(dis), disagree_margin_median=round(float(np.median(margins)), 3) if margins else None,
                              disagree_margin_max=round(float(max(margins)), 3) if margins else None, picked_joint_weight_below_0_3=lowpick, examples=dis[:5], press_kinds=kinds,
                              child_share_by_section={k: round(v["child"] / v["n"], 2) for k, v in sorted(per_sec.items()) if v["n"] >= 5}, pixels_by_section={k: v["n"] for k, v in sorted(per_sec.items())},
                              jacket_first_hits=jacket_first))
        print(TAG, CASE, json.dumps(out_views[-1])[:900], flush=True)
    # cost of the pieces on this mesh
    sk = C.skin; t0 = time.perf_counter(); sk.items = [dict(name=it["name"], topo=None, Wj=None, tri=None, tri_poly=None) for it in sk.items]; sk.invalidate(); sk.refresh(); first = (time.perf_counter() - t0) * 1e3
    tr = []
    for k in range(5): sk.invalidate(); t0 = time.perf_counter(); sk.refresh(); tr.append((time.perf_counter() - t0) * 1e3)
    res["cost"] = dict(first_refresh_ms=round(first, 2), refresh_ms_median=round(float(np.median(tr)), 2))
except Exception:
    res["error"] = traceback.format_exc()[-1500:]; print(res["error"])
# the section draw with a stand-in GPU on this case (no exception, entries)
try:
    import types
    LOGD = dict(built=0, drawn=0, state=[])
    class Bt:
        def draw(self, sh): LOGD["drawn"] += 1
    gpu_ = types.SimpleNamespace(shader=types.SimpleNamespace(from_builtin=lambda n: "SH"), state=types.SimpleNamespace(blend_set=lambda *a: LOGD["state"].append(("blend",) + a), depth_test_set=lambda *a: LOGD["state"].append(("depth",) + a), depth_mask_set=lambda *a: LOGD["state"].append(("mask",) + a)))
    def bfs(sh, kind, data): LOGD["built"] += 1; assert len(data["pos"]) == len(data["color"]); return Bt()
    C.pins = {S.names[0]: dict(loc=np.zeros(3), rot=None, stop=False, lrot=False)}
    ent = V57.section_entries(C, 1, None, 0.6); V57.SectionDraw().draw(C.skin, ent, 0.6, V57.section_offset(R), gpu_, bfs); res["section_draw"] = dict(ok=True, entries=len(ent), built=LOGD["built"], drawn=LOGD["drawn"], last_state=LOGD["state"][-3:])
except Exception:
    res["section_draw"] = dict(ok=False, error=traceback.format_exc()[-800:])
res["views"] = out_views
A.dumpj("a_pick_%s_%s%s.json" % (KIND, CASE, "_patch" if "code_patch" in CODE else ""), res)
print("DONE", TAG)
