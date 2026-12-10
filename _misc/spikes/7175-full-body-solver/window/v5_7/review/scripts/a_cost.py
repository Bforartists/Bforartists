"""v5.7 review, Feature A item 1 cost (reviewer's own): the plain biped's mesh subdivided (subdivision applied, weights interpolated) to about 10k / 42k / 170k vertices.
Measures the tool's own pieces per redraw and per pose change: SkinMap.refresh (first build with the weight table, then positions + normals + BVH), the BVH alone, section arrays,
SectionDraw.draw with a stand-in GPU (numpy + batch data), pick, and one surface drag (solver step + Blender's evaluation + the redraw's section work per mouse move).
bforartists -b <copy of plain> --python a_cost.py -- <code> plain <out> <tag> level=3"""
import sys, os, json, math, time, types
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
from mathutils.bvhtree import BVHTree
import a_common as A
A_ = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A_[0], A_[1], A_[2], A_[3]; OPT = dict(a.split("=", 1) for a in A_[4:] if "=" in a)
LV = int(OPT.get("level", 3))
body = [o for o in bpy.data.objects if o.type == 'MESH'][0]; res = dict(level=LV, code=CODE)


def heavy():
    if LV <= 0: return
    am = [m for m in body.modifiers if m.type == 'ARMATURE'][0]; am.show_viewport = False
    ss = body.modifiers.new("rv_sub", 'SUBSURF'); ss.levels = LV; ss.subdivision_type = 'CATMULL_CLARK'
    dg = bpy.context.evaluated_depsgraph_get(); ev = body.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
    body.modifiers.remove(ss); old = body.data; body.data = me; am.show_viewport = True; bpy.context.view_layer.update()
    res["vertices"] = len(me.vertices); res["faces"] = len(me.polygons); res["deform_groups_kept"] = sum(1 for v in me.vertices[:2000] if len(v.groups) > 0) / min(2000, len(me.vertices))


t0 = time.perf_counter(); heavy(); res["make_heavy_s"] = round(time.perf_counter() - t0, 2)
res.setdefault("vertices", len(body.data.vertices))
G = A.init(KIND, CODE, OUT); C, R, S, J, V57, r5 = G["C"], G["R"], G["S"], G["J"], G["V57"], G["r5"]
sk = C.skin
def ms(f, *a, n=1):
    out = []
    for _ in range(n): t = time.perf_counter(); f(*a); out.append((time.perf_counter() - t) * 1e3)
    return out
# first refresh (weight table + triangles + BVH)
sk.items = [dict(name=it["name"], topo=None, Wj=None, tri=None, tri_poly=None) for it in sk.items]; sk.invalidate()
res["first_refresh_ms"] = round(ms(sk.refresh)[0], 1)
# refresh after a pose change (positions, normals, BVH): the depsgraph handler invalidates, the next ask rebuilds
def pose_change(k=[0]):
    k[0] += 1; pb = R.pb[J["elbow_L"]]; pb.rotation_mode = pb.rotation_mode; pb.rotation_quaternion = (math.cos(0.05 * (k[0] % 7)), math.sin(0.05 * (k[0] % 7)), 0, 0) if pb.rotation_mode == 'QUATERNION' else pb.rotation_quaternion
    if pb.rotation_mode != 'QUATERNION': pb.rotation_euler = (0.05 * (k[0] % 7), 0, 0)
    t = time.perf_counter(); R.vl.update(); return (time.perf_counter() - t) * 1e3
ev_ms = []; rf_ms = []
for i in range(8): ev_ms.append(pose_change()); sk.invalidate(); rf_ms += ms(sk.refresh)
res["blender_eval_per_pose_change_ms_median"] = round(float(np.median(ev_ms)), 2)
res["refresh_after_pose_change_ms"] = dict(median=round(float(np.median(rf_ms)), 2), max=round(max(rf_ms), 2))
dg = bpy.context.evaluated_depsgraph_get(); res["bvh_alone_ms_median"] = round(float(np.median(ms(lambda: BVHTree.FromObject(body, dg), n=5))), 2)
# section arrays
sec = []; sizes = {}
for j in range(S.N):
    sk._sec = {}; t = time.perf_counter(); p, w = sk.section(j, 0.002); sec.append((time.perf_counter() - t) * 1e3); sizes[S.names[j]] = int(sk.data_bytes(j, 0.002))
res["section_ms"] = dict(median=round(float(np.median(sec)), 2), max=round(max(sec), 2), all=round(sum(sec), 1))
res["section_bytes"] = dict(largest=max(sizes.values()), largest_joint=max(sizes, key=sizes.get), all=sum(sizes.values()))
# stand-in GPU: SectionDraw.draw (cache hit / miss)
LOG = dict(built=0, drawn=0, bytes=0)
class Bt:
    def draw(self, sh): LOG["drawn"] += 1
def bfs(sh, kind, data): LOG["built"] += 1; LOG["bytes"] += data["pos"].nbytes + data["color"].nbytes; return Bt()
gpu_ = types.SimpleNamespace(shader=types.SimpleNamespace(from_builtin=lambda n: "SH"), state=types.SimpleNamespace(blend_set=lambda *a: None, depth_test_set=lambda *a: None, depth_mask_set=lambda *a: None))
SD = V57.SectionDraw(); C.pins = {J["foot_L"]: dict(loc=np.zeros(3), rot=None, stop=False, lrot=False), J["foot_R"]: dict(loc=np.zeros(3), rot=None, stop=False, lrot=False), J["hips"]: dict(loc=np.zeros(3), rot=None, stop=False, lrot=False)}
ent_hover = V57.section_entries(C, S.idx[J["chest"]], None, 0.6); ent_drag = V57.section_entries(C, None, S.idx[J["chest"]], 0.6)
off = V57.section_offset(R)
res["draw_first_ms"] = round(ms(SD.draw, sk, ent_hover, 0.6, off, gpu_, bfs)[0], 2)
res["draw_cached_ms_median"] = round(float(np.median(ms(SD.draw, sk, ent_hover, 0.6, off, gpu_, bfs, n=10))), 3)
pc = []
for i in range(6): pose_change(); sk.invalidate(); pc += ms(SD.draw, sk, ent_drag, 0.6, off, gpu_, bfs)
res["draw_after_pose_change_ms"] = dict(median=round(float(np.median(pc)), 2), max=round(max(pc), 2), entries=len(ent_drag), batch_bytes_per_redraw=int(LOG["bytes"] / max(LOG["built"], 1) * len(ent_drag)))
# pick (valid map) and hover after a pose change
cam = A.Cam(yaw=28); P = C.joint_positions(); x, y = cam.px(P[S.idx[J["chest"]]])[0]; o, d = cam.ray(x, y + 10)
res["pick_valid_ms_median"] = round(float(np.median(ms(C.skin_ray, o, d, n=20))), 3)
hp = []
for i in range(5): pose_change(); sk.invalidate(); hp += ms(C.skin_ray, o, d)
res["hover_after_pose_change_ms_median"] = round(float(np.median(hp)), 2)
# one surface drag of the chest: per mouse move the solver step, Blender's evaluation of the moved rig (inside move) and what the redraw of the sections costs then
C.pins = {}; r5.reset("fk"); C.toggle(J["hips"], "PIN_LOC")
pix, hit = A.section_pixel(cam, S.idx[J["chest"]], t_along=0.3)
if hit is not None:
    plan = V57.plan_surface(S, C.joint_positions(), hit["joint"], hit["hit"], "auto")
    d = C.begin_drag(plan["dj"], surf=dict(J=hit["joint"], hit=hit["hit"], view=cam.view, plan=plan)); offs = R.to_world(d.offP[hit["joint"]]); lat = np.cross(A.unit(R.up), A.unit(R.fwd))
    st = []; rd = []
    for k in range(1, 13):
        T = hit["hit"] + lat * 0.012 * k + offs; t = time.perf_counter(); d.surface_move(T, "auto"); st.append((time.perf_counter() - t) * 1e3)
        sk.invalidate(); ent = V57.section_entries(C, None, hit["joint"], 0.6); rd += ms(SD.draw, sk, ent, 0.6, off, gpu_, bfs)
    d.cancel(); C.end_drag()
    res["surface_drag"] = dict(plan=plan["kind"], step_ms_median=round(float(np.median(st)), 2), redraw_sections_ms_median=round(float(np.median(rd)), 2), redraw_sections_ms_max=round(max(rd), 2),
                               per_move_total_ms_median=round(float(np.median(np.array(st) + np.array(rd))), 2))
A.dumpj("a_cost_L%d.json" % LV, res); print(TAG, json.dumps(res)); print("DONE", TAG)
