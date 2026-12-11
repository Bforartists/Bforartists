"""v5.7 review (regression fork, copy of v6_0_window/review/scripts/ov.py): run puppet_window._draw_overlay headless with stand-ins for gpu / blf / view3d_utils / bpy.context (as the v5.5 review's q8_overlay.py).
run(PW, R, tag) -> list of cases. Joints are chosen generically: a branching joint (>= 2 children), a chain joint (1 child), a leaf (no child, an end point if possible).
Checks per case: no exception, texts drawn (hint, legend, title), tinted segments: count, colour / width, endpoints = (joint, child) screen points; blend / depth state restored last."""
import types, sys, json
import numpy as np
from mathutils import Vector


def run(PW, R, tag):
    C = PW.CORE; S = R.S
    LOG = dict(text=[], fills=0, lines=[], state=[])
    real = dict(blf=PW.blf, gpu=PW.gpu, _fill=PW._fill, _lines=PW._lines, v3d=PW.view3d_utils, bpy=PW.bpy)
    FAIL = [0]
    def dims(f, t):
        if FAIL[0] > 0: FAIL[0] -= 1; raise ZeroDivisionError("forced by the review")
        return (7.0 * len(t), 12.0)
    PW.blf = types.SimpleNamespace(size=lambda *a: None, color=lambda *a: None, position=lambda *a: None, draw=lambda f, t: LOG["text"].append(t), dimensions=dims)
    PW.gpu = types.SimpleNamespace(state=types.SimpleNamespace(blend_set=lambda *a: LOG["state"].append(("blend",) + a), depth_test_set=lambda *a: LOG["state"].append(("depth",) + a), viewport_get=lambda: (0, 0, 1400, 900)))
    def _fill(*a, **k): LOG["fills"] += 1
    def _lines(segs, col, width): LOG["lines"].append((list(segs), tuple(col), float(width)))
    PW._fill = _fill; PW._lines = _lines
    up = np.asarray(R.up, float); lat = np.asarray(R.lat, float); h = max(float(R.height_world), 1e-3); sc_ = 700.0 / h
    P0 = np.asarray(R.to_world(R.joint_world()[0])); c0 = P0.mean(axis=0)
    def proj(region, rv3d, v): v = np.asarray(v, float) - c0; return Vector((700 + sc_ * float(v @ lat), 450 + sc_ * float(v @ up)))
    PW.view3d_utils = types.SimpleNamespace(location_3d_to_region_2d=proj, region_2d_to_origin_3d=None, region_2d_to_vector_3d=None)
    ns = types.SimpleNamespace
    region = ns(width=1400, height=900, type='WINDOW', alignment='NONE')
    ctx = ns(area=ns(type='VIEW_3D', regions=[ns(type='TOOLS', width=40, alignment='LEFT', height=900), ns(type='UI', width=300, alignment='RIGHT', height=900), region]),
             region=region, region_data=ns(), object=ns(name=R.map["armature"], mode='POSE'), workspace=None,
             window_manager=ns(puppet_w5=ns(show_overlay=True, show_skeleton=True, highlight_sections=True, surface_drag=True, rotate_section=False, tint_strength=0.6)), preferences=ns(system=ns(ui_scale=1.0)), scene=ns(frame_current=1, tool_settings=ns(use_keyframe_insert_auto=False)))
    PW.bpy = ns(context=ctx, types=real["bpy"].types, data=real["bpy"].data, app=real["bpy"].app, ops=real["bpy"].ops, props=real["bpy"].props, utils=real["bpy"].utils)
    usable0, tool0 = PW.usable, PW.tool_active; PW.usable = lambda c: True; PW.tool_active = lambda c: True
    import traceback as TB; pe0 = TB.print_exc; NTB = [0]
    def pe(*a, **k): NTB[0] += 1
    TB.print_exc = pe
    children = {j: [c for c in range(S.N) if S.parent[c] == j] for j in range(S.N)}
    branch = next((j for j in range(S.N) if len(children[j]) >= 2), None); chain = next((j for j in range(S.N) if len(children[j]) == 1 and S.parent[j] >= 0), None)
    leaf = next((j for j in range(S.N) if not children[j] and S.is_end[j]), next((j for j in range(S.N) if not children[j]), None))
    leaf_ne = next((j for j in range(S.N) if not children[j] and not S.is_end[j]), None)
    names = dict(branch=S.names[branch] if branch is not None else None, chain=S.names[chain] if chain is not None else None, leaf=S.names[leaf] if leaf is not None else None, leaf_not_end=S.names[leaf_ne] if leaf_ne is not None else None)

    def draw(name):
        LOG["text"] = []; LOG["fills"] = 0; LOG["lines"] = []; LOG["state"] = []; err = None
        try: PW._draw_overlay()
        except Exception as e: err = "ESCAPED: " + repr(e)
        Pn = C.joint_positions(); scr = [tuple(proj(None, None, Pn[j])) for j in range(S.N)]
        tints = [l for l in LOG["lines"] if l[2] in (11.0, 6.5) and len(l[0]) == 2]
        bad_ends = []
        for segs, col, w in tints:
            a, b = tuple(segs[0]), tuple(segs[1])
            ja = [j for j in range(S.N) if np.allclose(scr[j], a, atol=1e-6)]; jb = [j for j in range(S.N) if np.allclose(scr[j], b, atol=1e-6)]
            if not ja or not jb or not any(S.parent[y] == x for x in ja for y in jb): bad_ends.append((a, b))
        exp = 0
        for jn, st in C.pins.items():
            j = S.idx[jn]; exp += len(children[j]) * ((1 if (st["stop"] or st["lrot"]) else 0) + (1 if st["rot"] is not None else 0))
        order_ok = all(not (tints[i][2] == 6.5 and tints[i + 1][2] == 11.0) for i in range(len(tints) - 1))
        last_state = [s for s in LOG["state"]][-2:]
        return dict(case=name, err_attr=getattr(C, "_draw_err", None), escaped=err, texts=len(LOG["text"]), has_hint=any(t.startswith("LMB") for t in LOG["text"]), has_legend=any(t.startswith("bone tint") for t in LOG["text"]),
                    has_title=any("research prototype" in t.lower() for t in LOG["text"]), red_error_text=[t for t in LOG["text"] if t.startswith("overlay error")], tints=len(tints), tints_expected=exp,
                    blue=sum(1 for t in tints if t[2] == 11.0), red=sum(1 for t in tints if t[2] == 6.5), blue_first=order_ok, bad_endpoints=bad_ends[:3],
                    tint_cols=sorted(set((round(t[1][3], 2), t[2]) for t in tints)), state_last=last_state, tracebacks_so_far=NTB[0], range_texts=[t for t in LOG["text"] if t.startswith("held") or t.startswith("pin ")])

    out = []
    try:
        C.pins = {}; C.hover = None; C._draw_err = None; C.label = C.label or "label"; C.notes = C.notes or ("note line. " * 40)
        out.append(draw("idle, no pins"))
        if chain is not None: C.pins[S.names[chain]] = dict(loc=None, rot=None, stop=True, lrot=True)
        if branch is not None: C.pins[S.names[branch]] = dict(loc=None, rot=R.joint_world()[1][branch].copy(), stop=True, lrot=False)
        if leaf is not None: C.pins[S.names[leaf]] = dict(loc=R.joint_world()[0][leaf].copy(), rot=None, stop=False, lrot=False)
        if leaf_ne is not None: C.pins[S.names[leaf_ne]] = dict(loc=None, rot=R.joint_world()[1][leaf_ne].copy(), stop=True, lrot=True)
        C.say("test message")
        out.append(draw("idle, lock joint on chain, lock stop + pin rot on branch, pin loc on leaf, lock + pin rot on non-end leaf"))
        C.hover = S.names[branch] if branch is not None else S.names[0]; out.append(draw("hover on the branching joint"))
        C.hover = S.names[leaf] if leaf is not None else S.names[0]; out.append(draw("hover on the leaf"))
        far = int(np.argmax(np.linalg.norm(P0 - P0[0], axis=1)))
        d = C.begin_drag(far); C.hover = S.names[far]; C.active = S.names[far]
        tgt = R.to_world(d.pose0.P[far]) + R.up * 0.05; d.move(tgt); d.target_draw = tgt
        out.append(draw("during a drag (hover = dragged joint)"))
        if chain is not None and S.names[chain] != S.names[far]: d.apply(S.names[chain], "PIN_ROT")
        out.append(draw("during a drag, pin rot switched on mid drag"))
        d.cancel(); C.end_drag(); C.hover = None
        if leaf is not None:  # v5.7 review: pin ranges in the overlay
            jl = S.names[leaf]; C.tracks = {jl: [dict(a=1, b=20, loc=C.pins[jl]["loc"], rot=None, stop=False, lrot=False)]}
            free = next((S.names[j] for j in range(S.N) if S.names[j] not in C.pins), None)
            if free: C.tracks[free] = [dict(a=30, b=40, loc=None, rot=None, stop=True, lrot=True)]
            out.append(draw("pin ranges: leaf held 1-20, a free joint with a range 30-40 (not held at frame 1)")); C.tracks = {}
        FAIL[0] = 3
        for k in range(3): out.append(draw("forced error %d" % (k + 1)))
        out.append(draw("after the error went away"))
    finally:
        PW.blf, PW.gpu, PW._fill, PW._lines, PW.view3d_utils, PW.bpy = real["blf"], real["gpu"], real["_fill"], real["_lines"], real["v3d"], real["bpy"]
        PW.usable, PW.tool_active = usable0, tool0; TB.print_exc = pe0
    for c in out: c["joints"] = names
    return out
