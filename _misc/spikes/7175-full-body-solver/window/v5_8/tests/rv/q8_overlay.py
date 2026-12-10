"""Q8: the overlay draw function of puppet_window.py run headless with stand-ins for gpu / blf / view3d_utils / bpy.context (no window: -b has no GPU drawing).
Counts what is drawn (text lines, discs) with and without a hovered joint, during a drag, and records Core._draw_err. Proves the hover-label bug (v5.5 line 850) and its fix.
bforartists -b <copy> --python q8_overlay.py -- <code dir> <kind> <out dir> <tag>"""
import sys, os, json, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
from mathutils import Vector
import r5
A = sys.argv[sys.argv.index("--") + 1:]
CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]
G = r5.init(CODE, KIND, OUT); C, R, S, J, PW = G["C"], G["R"], G["S"], G["J"], G["PW"]
LOG = dict(text=[], fills=0, lines=0)
PW.blf = types.SimpleNamespace(size=lambda *a: None, color=lambda *a: None, position=lambda *a: None, draw=lambda f, t: LOG["text"].append(t), dimensions=lambda f, t: (7.0 * len(t), 12.0))
PW.gpu = types.SimpleNamespace(state=types.SimpleNamespace(blend_set=lambda *a: None, depth_test_set=lambda *a: None, viewport_get=lambda: (0, 0, 1400, 900)))
def _fill(*a, **k): LOG["fills"] += 1
def _lines(*a, **k): LOG["lines"] += 1
PW._fill = _fill; PW._lines = _lines
up = np.asarray(R.up, float); lat = np.asarray(R.lat, float)
def proj(region, rv3d, v): v = np.asarray(v, float); return Vector((700 + 300 * float(v @ lat), 100 + 300 * float(v @ up)))
PW.view3d_utils = types.SimpleNamespace(location_3d_to_region_2d=proj, region_2d_to_origin_3d=None, region_2d_to_vector_3d=None)
ns = types.SimpleNamespace
region = ns(width=1400, height=900, type='WINDOW', alignment='NONE')
ctx = ns(area=ns(type='VIEW_3D', regions=[ns(type='TOOLS', width=40, alignment='LEFT', height=900), ns(type='UI', width=300, alignment='RIGHT', height=900), region]),
         region=region, region_data=ns(), object=ns(name=R.map["armature"], mode='POSE'), workspace=None,
         window_manager=ns(puppet_w5=ns(show_overlay=True, show_skeleton=True)), preferences=ns(system=ns(ui_scale=1.0)), scene=ns(tool_settings=ns(use_keyframe_insert_auto=False)))
real_bpy = PW.bpy
PW.bpy = ns(context=ctx, types=real_bpy.types, data=real_bpy.data, app=real_bpy.app, ops=real_bpy.ops, props=real_bpy.props, utils=real_bpy.utils)
C.label = "label"; C.notes = "note line one. " * 30


def draw(name):
    LOG["text"] = []; LOG["fills"] = 0; LOG["lines"] = 0; C._draw_err = None
    PW._draw_overlay()
    return dict(case=name, texts=len(LOG["text"]), fills=LOG["fills"], lines=LOG["lines"], error=C._draw_err, has_hint=any(t.startswith("LMB drag") for t in LOG["text"]),
                has_title=any("research prototype" in t for t in LOG["text"]), has_msg=any("held away" in t for t in LOG["text"]), first_texts=LOG["text"][:3])


out = dict(code=CODE, cases=[])
C.hover = None; out["cases"].append(draw("no joint hovered"))
C.toggle(J["foot_L"], "PIN_LOC"); C.toggle(J["foot_R"], "PIN_LOC"); C.say("2 pins held away from their joints (test message)")
out["cases"].append(draw("no joint hovered, pins, message"))
C.hover = J["hand_R"]; out["cases"].append(draw("hand_R hovered (no pin)"))
C.hover = J["foot_L"]; out["cases"].append(draw("foot_L hovered (pinned)"))
d = C.begin_drag(S.idx[J["hand_R"]]); C.hover = J["hand_R"]; C.active = J["hand_R"]
d.move(R.to_world(d.pose0.P[S.idx[J["hand_R"]]]) + R.up * 0.05); d.target_draw = R.to_world(d.pose0.P[S.idx[J["hand_R"]]]) + R.up * 0.05
out["cases"].append(draw("during a drag (hover = dragged joint, as invoke() sets it)"))
d.cancel(); C.end_drag()
PW.bpy = real_bpy
for c in out["cases"]: print(TAG, json.dumps(c, default=str), flush=True)
r5.dumpj("q8_overlay_%s_%s.json" % (KIND, TAG), out)
bpy.ops.wm.quit_blender()
