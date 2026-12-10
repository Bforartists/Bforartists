"""R55 (item 2): the overlay's bone tints and the error report, with stand-ins for gpu / blf / view3d_utils / bpy.context (no window in -b), as the v5.5 review's q8_overlay.py.
Counts the tinted segments and records their endpoints (screen pixels) and the joint names for 3 cases; then forces an exception in the draw to see the console traceback (once) and the red "overlay error" text.
bforartists -b <copy> --python q8_tints.py -- <code dir> <kind> <out dir> <tag>"""
import sys, os, json, types, io, contextlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
from mathutils import Vector
import r5
A = sys.argv[sys.argv.index("--") + 1:]
CODE, KIND, OUT, TAG = A[0], A[1], A[2], A[3]
G = r5.init(CODE, KIND, OUT); C, R, S, J, PW = G["C"], G["R"], G["S"], G["J"], G["PW"]
LOG = dict(text=[], fills=0, lines=[], colors=[])
PW.blf = types.SimpleNamespace(size=lambda *a: None, color=lambda *a: LOG["colors"].append(a), position=lambda *a: None, draw=lambda f, t: LOG["text"].append(t), dimensions=lambda f, t: (7.0 * len(t), 12.0))
PW.gpu = types.SimpleNamespace(state=types.SimpleNamespace(blend_set=lambda *a: None, depth_test_set=lambda *a: None, viewport_get=lambda: (0, 0, 1400, 900)))
PW._fill = lambda *a, **k: LOG.__setitem__("fills", LOG["fills"] + 1)
PW._lines = lambda segs, col, width: LOG["lines"].append((list(segs), tuple(col), float(width)))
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
P = C.joint_positions(); scr = {n: (round(float(proj(None, None, P[i]).x), 1), round(float(proj(None, None, P[i]).y), 1)) for i, n in enumerate(S.names)}
kids = lambda jn: [S.names[c] for c in range(S.N) if S.parent[c] == S.idx[jn]]


def draw(name, expect):
    LOG["text"] = []; LOG["fills"] = 0; LOG["lines"] = []; LOG["colors"] = []; C._draw_err = None
    PW._draw_overlay()
    tinted = [(s_, c_, w_) for s_, c_, w_ in LOG["lines"] if c_ in (PW.TINT_BLUE, PW.TINT_RED)]
    skel = [w_ for s_, c_, w_ in LOG["lines"] if c_ == (0.1, 0.1, 0.12, 0.55)]
    rows = [dict(color="blue" if c_ == PW.TINT_BLUE else "red", width=w_, alpha=c_[3], from_px=s_[0], to_px=s_[1]) for s_, c_, w_ in tinted]
    ends = lambda p: [n for n, xy in scr.items() if abs(xy[0] - p[0]) < 0.06 and abs(xy[1] - p[1]) < 0.06]
    for r in rows: r["from_joint"] = ends(r["from_px"]); r["to_joint"] = ends(r["to_px"])
    d = dict(case=name, expected=expect, tinted_count=len(tinted), blue=sum(1 for r in rows if r["color"] == "blue"), red=sum(1 for r in rows if r["color"] == "red"), skeleton_line_width=skel[:1], error=C._draw_err,
             legend_line_drawn=any(t.startswith("bone tint:") for t in LOG["text"]), texts=len(LOG["text"]), segments=rows)
    print(TAG, json.dumps(d, default=str), flush=True); return d


out = dict(code=CODE, kind=KIND, cases=[])
E = lambda jn: dict(loc=None, rot=None, stop=False, lrot=False)
leaf = [n for n in S.names if not kids(n)]
# case 1: LOCK stop on the right elbow (one child)
elbow = J["elbow_R"]; C.pins = {elbow: dict(loc=None, rot=None, stop=True, lrot=False)}
out["cases"].append(draw("1: LOCK stop on %s (one child %s)" % (elbow, kids(elbow)), "1 blue segment %s -> %s" % (elbow, kids(elbow))))
# case 2: PIN rotation on the chest (several children), a PIN location on a foot (dot only, no segment)
chest = J["chest"]; C.pins = {chest: dict(loc=None, rot=np.eye(3), stop=False, lrot=False), J["foot_L"]: dict(loc=np.zeros(3), rot=None, stop=False, lrot=False)}
out["cases"].append(draw("2: PIN rotation on %s (children %s) + PIN location on foot_L (no tint)" % (chest, kids(chest)), "%d red segments, none for the foot pin" % len(kids(chest))))
# case 3: LOCK joint + PIN rotation on the hips (several children: both tints), a LOCK on a leaf joint (no segment: marker only)
hips = J["hips"]; lf = [n for n in leaf if n != hips][0]
C.pins = {hips: dict(loc=None, rot=np.eye(3), stop=True, lrot=True), lf: dict(loc=None, rot=None, stop=True, lrot=False)}
out["cases"].append(draw("3: LOCK joint + PIN rotation on %s (children %s), LOCK on leaf joint %s" % (hips, kids(hips), lf), "%d blue + %d red segments, none for the leaf" % (len(kids(hips)), len(kids(hips)))))
# error path: a broken overlay must print the traceback once and draw the red text
def boom(*a, **k): raise ZeroDivisionError("forced test error")
PW.tinted_segments_real = PW.tinted_segments; PW.tinted_segments = boom
buf = io.StringIO(); errtxt = []
with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
    for k in range(3):
        LOG["text"] = []; LOG["colors"] = []; PW._draw_overlay(); errtxt.append(([t for t in LOG["text"] if "overlay error" in t], list(LOG["colors"])))
printed = buf.getvalue()
out["error_path"] = dict(texts_drawn_per_call=[x[0] for x in errtxt], red_color_set=[any(c[:4] == (0, 1.0, 0.2, 0.15) or tuple(round(v, 2) for v in c[1:4]) == (1.0, 0.2, 0.15) for c in x[1]) for x in errtxt],
                         traceback_printed_times=printed.count("Traceback (most recent call last)"), printed_head=printed[:300], core_err=C._draw_err)
PW.tinted_segments = PW.tinted_segments_real
LOG["text"] = []; PW._draw_overlay(); out["error_path"]["recovered_after_fix"] = dict(err=C._draw_err, overlay_error_text=[t for t in LOG["text"] if "overlay error" in t])
print(TAG, json.dumps(out["error_path"], default=str), flush=True)
PW.bpy = real_bpy
r5.dumpj("q8_tints_%s_%s.json" % (KIND, TAG), out)
bpy.ops.wm.quit_blender()
