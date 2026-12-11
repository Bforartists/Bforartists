"""v5.7 (A1, A4, B1): section highlight build cost / draw-data size, the 3D section handler and the pixel overlay with stand-ins for gpu / blf / view3d_utils / bpy.context (no GL context in -b), error path, sidebar layout.
bforartists -b <rig> --python a_overlay.py -- <code> <plain|rigify> <out dir> <tag>"""
import sys, os, json, types, io, contextlib, time
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/v57"))
import numpy as np, bpy
from mathutils import Vector
import v57h as H
from r5 import G
import r5
A = sys.argv[sys.argv.index("--") + 1:]; KIND, OUT, TAG = A[1], A[2], A[3]
H.init(KIND, OUT, register=True); C, R, S, J, PW, V57 = G["C"], G["R"], G["S"], G["J"], G["PW"], G["V57"]
ns = types.SimpleNamespace; out = dict(kind=KIND)
def pr(k, v): out[k] = v; print(TAG, k, json.dumps(r5.r2(v, 3), default=str), flush=True)
vd = H.view_dir()
# ---- build cost and draw data size per joint --------------------------------------------------------------------------------------------------------
sk = C.skin; off = V57.section_offset(R); rows = []; tref = []
for rep_ in range(5):
    sk.invalidate(); t0 = time.perf_counter(); sk.refresh(); tref.append((time.perf_counter() - t0) * 1e3)
for j in range(S.N):
    t0 = time.perf_counter(); p, w = sk.section(j, off); ms = (time.perf_counter() - t0) * 1e3
    if len(w): rows.append(dict(joint=S.names[j], tris=len(w) // 3, ms=round(ms, 3), bytes=sk.data_bytes(j, off)))
tot = sum(r["ms"] for r in rows)
pr("1 build", dict(mesh_vertices=int(sum(len(it["world"]) for it in sk.items)), refresh_ms_median=float(np.median(tref)), refresh_ms_max=max(tref), sections=len(rows), section_build_ms_each_max=max(r["ms"] for r in rows), section_build_ms_all=tot,
                   data_bytes_largest=max(r["bytes"] for r in rows), data_bytes_all=sum(r["bytes"] for r in rows), largest=sorted(rows, key=lambda r: -r["bytes"])[:3]))
# ---- the 3D handler with a stand-in GPU ----------------------------------------------------------------------------------------------------------------
LOG = dict(batches=0, draws=0, states=[], cols=[])
class Batch:
    def __init__(s, shader, kind, data): s.n = len(data["pos"]); LOG["batches"] += 1; LOG["cols"].append(data["color"].shape if "color" in data else None)
    def draw(s, sh): LOG["draws"] += 1
shader = ns(bind=lambda: None, uniform_float=lambda *a: None)
PW.gpu = ns(state=ns(blend_set=lambda v: LOG["states"].append(("blend", v)), depth_test_set=lambda v: LOG["states"].append(("depth", v)), depth_mask_set=lambda v: LOG["states"].append(("mask", v)), viewport_get=lambda: (0, 0, 1400, 900)), shader=ns(from_builtin=lambda n: shader))
PW.batch_for_shader = lambda sh, kind, data: Batch(sh, kind, data)
PW.blf = ns(size=lambda *a: None, color=lambda *a: None, position=lambda *a: None, draw=lambda f, t: LOG.setdefault("text", []).append(t), dimensions=lambda f, t: (7.0 * len(t), 12.0))
up = np.asarray(R.up, float); lat = np.asarray(R.lat, float)
def proj(region, rv3d, v): v = np.asarray(v, float); return Vector((700 + 300 * float(v @ lat), 100 + 300 * float(v @ up)))
PW.view3d_utils = ns(location_3d_to_region_2d=proj, region_2d_to_origin_3d=None, region_2d_to_vector_3d=None)
region = ns(width=1400, height=900, type='WINDOW', alignment='NONE')
P_ = ns(show_overlay=True, show_skeleton=True, highlight_sections=True, surface_drag=True, tint_strength=0.6, rotate_section=False)
ctx = ns(area=ns(type='VIEW_3D', regions=[ns(type='TOOLS', width=40, alignment='LEFT', height=900), ns(type='UI', width=300, alignment='RIGHT', height=900), region]), region=region, region_data=ns(), object=ns(name=R.map["armature"], mode='POSE'), workspace=None,
         window_manager=ns(puppet_w5=P_), preferences=ns(system=ns(ui_scale=1.0)), scene=ns(tool_settings=ns(use_keyframe_insert_auto=False), frame_current=5))
real_bpy = PW.bpy; PW.bpy = ns(context=ctx, types=real_bpy.types, data=real_bpy.data, app=real_bpy.app, ops=real_bpy.ops, props=real_bpy.props, utils=real_bpy.utils)
C.pins = {}; C.tracks = {}; C.toggle(J["foot_L"], "PIN_LOC"); C.toggle(J["hand_R"], "LOCK_STOP"); C.toggle(J["hand_R"], "PIN_ROT")
C.tracks = {J["foot_L"]: [dict(a=1, b=24, loc=np.zeros(3), rot=None, stop=False, lrot=False)]}
hit = H.pick_at(H.section_point(S.idx[J["chest"]], vd), vd); C.hover = None; C.hover_sec = hit["joint"]
def run3d(n=1):
    LOG.update(batches=0, draws=0, states=[]); t0 = time.perf_counter()
    for _ in range(n): PW._draw_sections()
    return (time.perf_counter() - t0) * 1e3 / n
C.sec_draw.cache.clear(); first = run3d(); b1 = LOG["batches"]; cached = run3d(50); b2 = LOG["batches"]
sk.invalidate(); C.sec_draw.cache.clear(); rebuilt = run3d()
pr("2 section handler", dict(entries=len(V57.section_entries(C, hit["joint"], None, 0.6)), first_draw_ms_data_and_batches_built=first, batches_built_first=b1, cached_draw_ms=cached, batches_built_when_cached=b2 - 0 if False else LOG["batches"], rebuilt_after_pose_change_ms=rebuilt,
                              state_calls_last=LOG["states"][-3:], err=C.sec_err, colour_array_shapes=LOG["cols"][:3]))
# the GPU state is always restored, also when the handler raises
sk_ref = C.skin; C.skin = None; LOG["states"] = []; buf = io.StringIO()
with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
    for _ in range(3): PW._draw_sections()
C.skin = sk_ref
pr("3 section error path", dict(traceback_printed_times=buf.getvalue().count("Traceback (most recent call last)"), sec_err=C.sec_err, last_states=LOG["states"][-3:]))
PW._draw_sections(); pr("3b recovered", dict(sec_err=C.sec_err))
# ---- pixel overlay: range text, skin drag line, hint line ----------------------------------------------------------------------------------------------
LOG["text"] = []; PW._draw_overlay(); txt = LOG["text"]
pr("4 overlay texts", dict(count=len(txt), range_text=[t for t in txt if t.startswith("held") or t.startswith("pin ")], hint=[t for t in txt if t.startswith("LMB drag")], err=C._draw_err))
sk.invalidate()
pose, its, ctrls, key, fm = C.get_pose(); plan = V57.plan_surface(S, r5.rigP_world(), hit["joint"], hit["hit"], "auto")
d = C.begin_drag(plan["dj"], surf=dict(J=hit["joint"], hit=hit["hit"], view=vd, plan=plan)); d.surface_move(d.surf.P0 + lat * 0.1, "auto"); d.target_draw_rig = d.surf.P0 - R.to_world(d.offP[d.surf.J]) + lat * 0.1
LOG["text"] = []; PW._draw_overlay(); txt = LOG["text"]; ents = V57.section_entries(C, None, d.surf.J, 0.6)
pr("5 during a skin drag", dict(skin_drag_line=[t for t in txt if t.startswith("skin drag")], err=C._draw_err, entries=[(S.names[j], rgb) for j, rgb, a in ents]))
d.cancel(); C.end_drag()
# ---- sidebar ---------------------------------------------------------------------------------------------------------------------------------------------------
class Lay:
    def __init__(self, log, tag="root"): self.log = log; self.tag = tag; self.enabled = True; self.use_property_split = True
    def label(self, text="", **k): self.log.append(("label", self.tag, text))
    def prop(self, data, name, text=None, **k): self.log.append(("prop", self.tag, name))
    def operator(self, idname, text="", **k): self.log.append(("operator", self.tag, idname)); return ns(what="", joint="", index=0)
    def separator(self, **k): pass
    def box(self): return Lay(self.log, "box")
    def column(self, **k): return Lay(self.log, self.tag)
    def row(self, **k): return Lay(self.log, self.tag)
PW.bpy = real_bpy; PW.tool_active = lambda c: True
ctx2 = ns(window_manager=bpy.context.window_manager, scene=bpy.context.scene, workspace=None); log = []
C.tracks = {J["foot_L"]: [dict(a=1, b=24, loc=np.zeros(3), rot=None, stop=False, lrot=False)]}
PW.VIEW3D_PT_puppet_w5.draw(ns(layout=Lay(log)), ctx2)
props = [t for k, tag, t in log if k == "prop"]; ops = [t for k, tag, t in log if k == "operator"]
pr("6 sidebar", dict(has=dict(highlight_sections="highlight_sections" in props, surface_drag="surface_drag" in props, rotate_section="rotate_section" in props, tint_strength="tint_strength" in props, hold_method="hold_method" in props, bake_step="bake_step" in props,
                           bake_on_leave="bake_on_leave" in props), operators=sorted(set(o for o in ops if o.startswith("puppet."))), range_rows=[t for k, tag, t in log if k == "label" and "24" in str(t)]))
r5.dumpj("a_overlay_%s.json" % KIND, out)
