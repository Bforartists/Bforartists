"""v5.7 review, Feature A item 4 (reviewer's own): the two draw handlers with stand-ins for gpu / blf / batch_for_shader / view3d_utils / bpy.context:
_draw_sections (POST_VIEW, the tint) and _draw_overlay (POST_PIXEL) in idle, hover on a joint, hover on a section, joint drag, surface drag in auto / twist / trackball, pins + locks, highlight off,
forced errors (skin refresh raising), and a map without a mesh. Checks: nothing escapes, texts always drawn (hint, title, the skin drag line), the right entries / colours, batches built per redraw,
the last GPU state calls (depth mask, blend, depth test), the traceback printed once, the red section error text and that it clears.
bforartists -b <copy> --python a_overlay.py -- <code> <kind> <out> <tag> [nomesh=1]"""
import sys, os, json, types, traceback as TB
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, bpy
from mathutils import Vector
import a_common as A
A_ = sys.argv[sys.argv.index("--") + 1:]; CODE, KIND, OUT, TAG = A_[0], A_[1], A_[2], A_[3]; OPT = dict(a.split("=", 1) for a in A_[4:] if "=" in a)
NOMESH = OPT.get("nomesh") == "1"
G = A.init(KIND, CODE, OUT, map_edit=(lambda m: dict(m, meshes=[])) if NOMESH else None); C, R, S, J, PW, V57, r5 = G["C"], G["R"], G["S"], G["J"], G["PW"], G["V57"], G["r5"]
LOG = dict(text=[], state=[], batches=[], drawn=0)
real = dict(blf=PW.blf, gpu=PW.gpu, bfs=PW.batch_for_shader, _fill=PW._fill, _lines=PW._lines, v3d=PW.view3d_utils, bpy=PW.bpy, usable=PW.usable, tool=PW.tool_active)
class Bt:
    def __init__(self, n): self.n = n
    def draw(self, sh): LOG["drawn"] += 1
def bfs(sh, kind, data):
    pos = np.asarray(data["pos"]); col = np.asarray(data.get("color", np.zeros((len(pos), 4))))
    LOG["batches"].append((kind, len(pos), tuple(np.round(col[0][:3], 3)) if len(col) else None, float(col[:, 3].max()) if len(col) else None, bool(np.all(np.isfinite(pos)))))
    return Bt(len(pos))
st_ = types.SimpleNamespace(blend_set=lambda *a: LOG["state"].append(("blend",) + a), depth_test_set=lambda *a: LOG["state"].append(("depth",) + a), depth_mask_set=lambda *a: LOG["state"].append(("mask",) + a), viewport_get=lambda: (0, 0, 1400, 900), line_width_set=lambda *a: None, point_size_set=lambda *a: None)
PW.gpu = types.SimpleNamespace(state=st_, shader=types.SimpleNamespace(from_builtin=lambda n: "SH_" + n))
PW.batch_for_shader = bfs
PW.blf = types.SimpleNamespace(size=lambda *a: None, color=lambda *a: None, position=lambda *a: None, draw=lambda f, t: LOG["text"].append(t), dimensions=lambda f, t: (7.0 * len(t), 12.0))
PW._fill = lambda *a, **k: None; PW._lines = lambda *a, **k: None
cam = A.Cam(yaw=28)
def proj(region, rv3d, v): x = cam.px(np.asarray(v, float))[0]; return Vector((float(x[0]), float(x[1])))
PW.view3d_utils = types.SimpleNamespace(location_3d_to_region_2d=proj, region_2d_to_origin_3d=lambda r, v, xy: Vector(cam.ray(*xy)[0]), region_2d_to_vector_3d=lambda r, v, xy: Vector(cam.ray(*xy)[1]))
ns = types.SimpleNamespace; region = ns(width=1400, height=900, type='WINDOW', alignment='NONE')
WMP = ns(show_overlay=True, show_skeleton=True, highlight_sections=True, surface_drag=True, rotate_section=False, tint_strength=0.6, hide_bones=True)
ctx = ns(area=ns(type='VIEW_3D', regions=[ns(type='TOOLS', width=40, alignment='LEFT', height=900), ns(type='UI', width=300, alignment='RIGHT', height=900), region]), region=region, region_data=ns(view_rotation=None),
         object=ns(name=R.map["armature"], mode='POSE'), workspace=None, window_manager=ns(puppet_w5=WMP), preferences=ns(system=ns(ui_scale=1.0)), scene=ns(frame_current=1, tool_settings=ns(use_keyframe_insert_auto=False)))
PW.bpy = ns(context=ctx, types=real["bpy"].types, data=real["bpy"].data, app=real["bpy"].app, ops=real["bpy"].ops, props=real["bpy"].props, utils=real["bpy"].utils)
PW.usable = lambda c: True; PW.tool_active = lambda c: True
NTB = [0]; pe0 = TB.print_exc
def pe(*a, **k): NTB[0] += 1
TB.print_exc = pe
out = []


def draw(name):
    LOG["text"] = []; LOG["state"] = []; LOG["batches"] = []; LOG["drawn"] = 0; esc = []
    for f in (PW._draw_sections, PW._draw_overlay):
        try: f()
        except Exception as e: esc.append(f.__name__ + ": " + repr(e))
    sec_state = [s for s in LOG["state"]]
    d = dict(case=name, escaped=esc, texts=len(LOG["text"]), title=any("research prototype" in t.lower() for t in LOG["text"]), hint=any(t.startswith("LMB") for t in LOG["text"]),
             skin_line=[t for t in LOG["text"] if t.startswith("skin drag")][:1], sec_error_text=[t for t in LOG["text"] if t.startswith("section highlight error")][:1], tint_batches=[b for b in LOG["batches"] if b[0] == 'TRIS' and b[2] is not None],
             drawn=LOG["drawn"], sec_err=C.sec_err, tracebacks=NTB[0], state_calls=len(sec_state), last_state=sec_state[-3:], built_total=C.sec_draw.n_built, cache=len(C.sec_draw.cache))
    out.append(d); print(TAG, json.dumps(d, default=str)[:700], flush=True); return d


try:
    r5.reset("fk"); C.pins = {}; C.tracks = {}; C.hover = None; C.hover_sec = None
    draw("idle, no pins")
    for k in ("foot_L", "foot_R"): C.toggle(J[k], "PIN_LOC")
    C.toggle(J["elbow_L"], "LOCK_JOINT"); C.toggle(J["hand_R"], "PIN_ROT")
    draw("idle, pins (feet loc, right hand rot) and a lock (left elbow)")
    draw("idle again (cache)")
    C.hover = J["hand_L"]; draw("hover on a joint dot")
    C.hover = None; C.hover_sec = S.idx[J["chest"]]; draw("hover on the chest section")
    C.hover_sec = S.idx[J["uarm_R"]]; draw("hover on the upper arm section")
    WMP.highlight_sections = False; draw("highlight off"); WMP.highlight_sections = True
    WMP.tint_strength = 0.0; draw("tint strength 0"); WMP.tint_strength = 0.6
    # a joint drag
    C.hover = J["hand_L"]; C.hover_sec = None; j = S.idx[J["hand_L"]]; d = C.begin_drag(j); t = R.to_world(d.pose0.P[j]) + A.unit(R.up) * 0.05; d.move(t); d.target_draw = t
    draw("joint drag of the left hand"); d.cancel(); C.end_drag()
    # surface drags in the three modes
    for mode in ("auto", "twist", "trackball"):
        pix, hit = A.section_pixel(cam, S.idx[J["uarm_R"]], t_along=0.4)
        plan = V57.plan_surface(S, C.joint_positions(), hit["joint"], hit["hit"], mode); C.hover = None; C.hover_sec = None
        d = C.begin_drag(plan["dj"], surf=dict(J=hit["joint"], hit=hit["hit"], view=cam.view, plan=plan)); off = R.to_world(d.offP[hit["joint"]])
        for k in range(1, 4):
            T = hit["hit"] - A.unit(R.up) * 0.03 * k; d.surface_move(T + off, mode); d.target_draw_rig = T; C.surf_mode = mode
            n0 = C.sec_draw.n_built; dd = draw("surface drag of the right upper arm, %s, move %d" % (mode, k)); dd["built_this_redraw"] = C.sec_draw.n_built - n0
        n0 = C.sec_draw.n_built; dd = draw("same, redraw without a pose change"); dd["built_this_redraw"] = C.sec_draw.n_built - n0
        d.cancel(); C.end_drag()
    # forced errors: the skin refresh raises three times, then works again
    orig = C.skin.refresh; cnt = [3]
    def bad(force=False):
        if cnt[0] > 0: cnt[0] -= 1; raise ZeroDivisionError("forced by the review")
        return orig(force)
    C.skin.refresh = bad; C.hover_sec = S.idx[J["chest"]]
    for k in range(3): draw("forced section error %d" % (k + 1))
    C.skin.refresh = orig; draw("after the error went away")
    # pick error path in the hover operator: a raising skin pick must not escape (the operator code is called through its invoke with a stand-in event)
    C.skin.refresh = lambda force=False: (_ for _ in ()).throw(RuntimeError("forced pick error"))
    ev = ns(mouse_region_x=700, mouse_region_y=500, ctrl=False)
    ctx2 = ns(region=region, region_data=ns(), area=ns(tag_redraw=lambda: None), window_manager=ns(puppet_w5=WMP), preferences=ns(system=ns(ui_scale=1.0)), workspace=ns(status_text_set=lambda *a: None))
    try: r = PW.PUPPET_OT_hover.invoke(ns(), ctx2, ev); out.append(dict(case="hover operator with a raising pick", returned=str(r), sec_err=C.sec_err, escaped=[]))
    except Exception as e: out.append(dict(case="hover operator with a raising pick", escaped=[repr(e)]))
    C.skin.refresh = orig
except Exception:
    out.append(dict(case="SCRIPT ERROR", tb=TB.format_exc()))
finally:
    PW.blf, PW.gpu, PW.batch_for_shader, PW._fill, PW._lines, PW.view3d_utils, PW.bpy, PW.usable, PW.tool_active = real["blf"], real["gpu"], real["bfs"], real["_fill"], real["_lines"], real["v3d"], real["bpy"], real["usable"], real["tool"]
    TB.print_exc = pe0
A.dumpj("a_overlay_%s%s%s.json" % (KIND, "_nomesh" if NOMESH else "", "_patch" if "code_patch" in CODE else ""), dict(kind=KIND, nomesh=NOMESH, cases=out)); print("DONE", TAG)
