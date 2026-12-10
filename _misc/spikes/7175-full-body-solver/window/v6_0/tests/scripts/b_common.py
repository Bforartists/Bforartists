"""review v5.7, Feature B (pins over time): shared helpers of the reviewer's own b_*.py scripts. Uses the builder's r5.py only to build the Core (read-only import); all measuring is here.
init(code, kind): kind plain | rigify (ORG read map, as -Rig rigify) | tube (tentacle T12 review map). Registers the window module (handlers, operators) so undo / redo / operators work headless."""
import sys, os, json, math, time
sys.path.insert(0, (__import__("os").environ.get("PUPPET_WORK", ".") + "/window/v6_0/tests/rv"))
import numpy as np, bpy
from mathutils import Matrix, Vector
import r5
from r5 import G

TUBE_MAP = (__import__("os").environ.get("PUPPET_WORK", ".") + "/variety/tube/review/maps/T12__tilt30.json")
TOOL = [True]


def init(code, kind, out):
    if kind == "tube":
        code = code.replace("\\", "/"); sys.path.insert(0, code)
        import puppet as pp, puppet_window as PW
        C = PW.CORE; PW.register(TUBE_MAP, os.environ.get("TEMP", out), mode="keep", solver="PUPPET"); R = C.R; S = R.S; C.init_snap = C.snap_all(); C.save_pins()
        G.update(pp=pp, PW=PW, C=C, R=R, S=S, KIND="tube", OUT=out, CODE=code, MAP=TUBE_MAP, Mo=np.array(R.ob.matrix_world)[:3, :3],
                 J={"tip": "t12.tip", "t06": "t06", "t09": "t09", "base": "t01"}, CT={"body": "t01"})
    else:
        r5.init(code, kind, out, register=True)
    import puppet_v57 as V57
    PW = G["PW"]; G["V57"] = V57
    PW.puppet_tool_now = lambda: TOOL[0]; PW._push_later = lambda msg: bpy.ops.ed.undo_push(message=msg)
    G["INIT"] = G["C"].init_snap
    return G


def sc(): return bpy.context.scene
def at(f): sc().frame_set(f); G["R"].rebind(); G["R"].vl.update()
def P_(): return r5.rigP_world()
def D_(): G["R"].rebind(); return G["R"].joint_world()[1].copy()
def lat(): R = G["R"]; return np.cross(R.up, R.fwd)
def jx(k): return G["S"].idx[G["J"].get(k, k)]


def keyctrl(c, f, paths=("location", "rotation_quaternion", "rotation_euler")):
    pb = G["R"].pb[c]
    for dp in paths:
        if dp == "rotation_quaternion" and pb.rotation_mode != 'QUATERNION': continue
        if dp == "rotation_euler" and pb.rotation_mode in ('QUATERNION', 'AXIS_ANGLE'): continue
        pb.keyframe_insert(data_path=dp, frame=f)


def curves(full=False):
    """every rig control f-curve: key -> [(frame, value, interpolation, type[, handles])]"""
    V57 = G["V57"]; d = {}
    for fc, _ in V57.rig_fcurves(G["C"]):
        d["%s|%d" % (fc.data_path, fc.array_index)] = [(round(float(k.co.x), 4), round(float(k.co.y), 6), k.interpolation, k.type) + ((tuple(round(x, 5) for x in k.handle_left), tuple(round(x, 5) for x in k.handle_right), k.handle_left_type, k.handle_right_type) if full else ()) for k in fc.keyframe_points]
    return d


def curves_diff(a, b):
    ks = set(a) | set(b); return sorted(k for k in ks if a.get(k) != b.get(k))


def all_obj_fcurves(ob):
    return G["V57"].all_fcurves(ob)


def reset(mode="fk"):
    C = G["C"]; V57 = G["V57"]
    try: V57.remove_holders(C)
    except Exception: pass
    for o in [o for o in bpy.data.objects if o.name.startswith("PuppetHold")]: bpy.data.objects.remove(o, do_unlink=True)
    for k in [k for k in G["R"].ob.keys() if k.startswith("_puppet_bake") or k.startswith("_puppet_ik") or k.startswith("_puppet_hold") or k.startswith("puppet_pin_")]: del G["R"].ob[k]
    C.pins = {}; C.tracks = {}
    if G["KIND"] == "tube":
        C.restore_all(G["INIT"]); G["R"].clear_animation(); G["R"].rebind()
        for a in list(bpy.data.actions): bpy.data.actions.remove(a)
        sc().frame_set(1); C.save_pins()
    else: r5.reset(mode)
    C.tracks = {}; C.pins = {}; C.mem = None; C.wp = tuple(a.copy() for a in G["R"].joint_world()); C.save_pins()


def autokey(on): sc().tool_settings.use_keyframe_insert_auto = bool(on)


def pin_range(jn, a, b, what="PIN_LOC", whats=None):
    """switch the pin on at frame a and off at frame b+1 with Auto key on (as the animator does)"""
    C = G["C"]; autokey(True); at(a)
    for w in (whats or [what]): C.toggle(jn, w)
    if b is not None:
        at(b + 1)
        for w in (whats or [what]): C.toggle(jn, w)
    return [dict(r) for r in C.tracks.get(jn, [])]


def tracks_plain():
    C = G["C"]; return {jn: [(r["a"], r["b"], r["loc"] is not None, r["rot"] is not None, bool(r["stop"]), bool(r["lrot"]), None if r["loc"] is None else [round(float(x), 6) for x in r["loc"]]) for r in rs] for jn, rs in C.tracks.items()}


def mm(a, b): return float(np.linalg.norm(np.asarray(a) - np.asarray(b)) * 1e3)


def rotdeg(A, B):
    M = np.asarray(B) @ np.asarray(A).T; return math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(M) - 1) / 2))))


def series(frames):
    """joint positions (world, scene units) per frame"""
    out = {}
    for f in frames: at(f); out[f] = P_()
    return out


def series_D(frames):
    out = {}
    for f in frames: at(f); out[f] = D_()
    return out


def bone_heads(frames):
    """every pose bone head and tail in world space per frame (plain Blender data, no tool)"""
    out = {}; ob = G["R"].ob; Mw = np.array(ob.matrix_world)
    for f in frames:
        at(f); out[f] = np.array([list((Mw @ np.append(np.array(p.head), 1))[:3]) + list((Mw @ np.append(np.array(p.tail), 1))[:3]) for p in ob.pose.bones])
    return out


def dump(name, obj): r5.dumpj(name, obj)


def log(tag, name, d):
    print(tag, name, json.dumps(r5.r2(d, 3), default=str), flush=True)


def drag_measure(jn, total, n=12, autokey_=False):
    """drag joint jn by world vector total in n moves; per-move joint positions; returns first-move step per joint (mm) and the result"""
    o = r5.drag(jn, total, n=n, autokey=autokey_)
    return o


def unregister_and_strip():
    """the tool fully gone: unregister, the pin-range properties and curves and every _puppet* ID property removed"""
    PW = G["PW"]; R = G["R"]; ob = R.ob; V57 = G["V57"]
    PW.unregister()
    for fc, ow in V57.all_fcurves(ob):
        if fc.data_path.startswith('["puppet_pin_'): ow.remove(fc)
    for k in [k for k in ob.keys() if k.startswith("puppet_pin") or k.startswith("_puppet")]: del ob[k]
    handlers = sum(1 for lst in (bpy.app.handlers.depsgraph_update_post, bpy.app.handlers.frame_change_post, bpy.app.handlers.undo_post) for f in lst if "puppet" in getattr(f, "__module__", ""))
    return handlers


def reregister():
    PW = G["PW"]; PW.register(G["MAP"], os.environ.get("TEMP", G["OUT"]), mode="keep", solver="PUPPET"); C = PW.CORE; G.update(C=C, R=C.R, S=C.R.S); C.init_snap = G["INIT"]; C.R.rebind(); C.load_pins()
    PW.puppet_tool_now = lambda: TOOL[0]; return C
