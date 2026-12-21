"""re_cache.py - V611 (RE) NEW FILE: the session cache that makes re-entering the Puppet tool near instant.

WHY: the tool ENDS when another toolbar tool is chosen or Pose Mode is left (face_bridge.end_tool) and choosing it again used to run the whole start: the face / finger influence scan
(face_grab.scan_steps: every control is nudged and the skin measured, 2.5 s on the body rigs), look.prime_weights, the World topology. All of that depends on the RIG (bones, constraints,
drivers, skin meshes, weights, modifiers) and NOT on the current pose, so it is kept here, keyed by a cheap fingerprint of everything it depends on.

WHAT IS CACHED (per armature object name, at most MAX_RIGS = 4 rigs, least recently used goes first; everything is dropped on File > Open / New / Revert):
  scan   the face_grab.Scan (names, W matrix, channels, masses)          depends on: arm + ctl + every target mesh + opt
  world  topology of the World (tris, offs, N, names)                     depends on: the meshes + opt (+ modifier stack)
  The weight caches of look.py (_GW, _wc) are cleared whenever a mesh part of the fingerprint changed (they were keyed by name and counts only, so painted weights were never seen).

THE FINGERPRINT (fingerprint(rig, objs) -> dict of digests; every part separately so that only what changed is rebuilt):
  arm   bone structure: name, parent, connect, deform, hide, bbone settings, rest head / tail / matrix_local, bone collections, the rig object's rotation and scale (not its place)
  ctl   per pose bone: rotation mode, channel locks, custom shape name, constraints (type, name, mute, influence, target, subtarget), drivers (path, type, expression, variables),
        the custom property values that drivers read (an IK / FK switch changes what a control moves), the bone collections' visibility
  mesh  per target mesh: name, vertex / polygon counts, vertex group names, rest positions (numpy hash), vertex weights (sorted per vertex and group, one python pass over the vertices), modifier stack with its
        main settings, shape key values, parent, rotation and scale of the object
  opt   the tool's own options the scan reads: skip / extra control names of the bridge, FG_* environment, Simplify state at the time (always the tool's 0)
NOT in it: the current pose (bone channels), the frame, pins, selection. A reused scan was measured in the pose of the FIRST entry (or of the last rebuild): exactly how the old tool
used it for the whole session, so no behaviour changes for the user; the body solver and pins read the current pose anyway (puppet_window.tool_sync -> check_pins, Core.mem = None).

DEBUG SWITCH: env RE_VERIFY=1 makes every cache HIT also run a fresh scan after the tool is ready and report the largest difference of the W matrix and of the control list
(S["re_verify"], printed as `RE| verify ...`). With an unchanged pose the difference is 0; after the user posed the difference is the (small) pose dependence of the measurement.
RE_OFF=1 switches the cache off (the old behaviour: used for the before-numbers).
"""
import bpy, os, time, hashlib, re
import numpy as np
from collections import OrderedDict

MAX_RIGS = 4
CACHE = OrderedDict()   # rig object name -> dict(fp=..., scan=Scan, world=(names, offs, tris, N), head_h=...)
PH = {}                 # phase name -> ms of the last start (face_grab.invoke / scan_slice fill it)
_T = [0.0]
STATS = dict(hits=0, misses=0, partial=0, fp_ms=0.0, last="")


def enabled(): return os.environ.get("RE_OFF") != "1"
def verify_on(): return os.environ.get("RE_VERIFY") == "1"


def ph_start(): PH.clear(); _T[0] = time.perf_counter(); STATS["t0"] = _T[0]
def ph(name):
    """phase timer: ms since the last mark (or since ph_start), stored under `name`"""
    t = time.perf_counter(); PH[name] = PH.get(name, 0.0) + (t - _T[0]) * 1e3; _T[0] = t


def clear(why=""):
    """drop every cached rig (file load, tests)"""
    CACHE.clear(); STATS["last"] = "cleared " + why


# ------------------------------------------------------------------ fingerprint
def _h(*parts):
    m = hashlib.blake2b(digest_size=12)
    for p in parts: m.update(p if isinstance(p, (bytes, bytearray)) else repr(p).encode())
    return m.hexdigest()


def _rs(obj):
    """rotation and scale of an object's OWN transform (matrix_basis and the parent inverse), no translation, rounded. Not matrix_world: a skin object parented to a bone (the eyes on the head bone) has a
    world matrix that follows the POSE, and the pose is not part of the fingerprint. Moving the character does not change what a control moves; turning it changes the face floor of the scan."""
    out = []
    for M in (obj.matrix_basis, obj.matrix_parent_inverse): out.extend(round(M[i][j], 4) for i in range(3) for j in range(3))
    return tuple(out)


_PROP_RE = re.compile(r'\["(.+?)"\]')


def _arm_part(rig):
    A = rig.data; B = A.bones; n = len(B); bufs = []
    for prop, k, dt in (("matrix_local", 16, np.float32), ("head_local", 3, np.float32), ("tail_local", 3, np.float32), ("bbone_segments", 1, np.int32), ("bbone_easein", 1, np.float32), ("bbone_easeout", 1, np.float32),
                        ("bbone_x", 1, np.float32), ("bbone_z", 1, np.float32), ("use_connect", 1, np.bool_), ("use_deform", 1, np.bool_), ("hide", 1, np.bool_), ("length", 1, np.float32)):
        buf = np.empty(n * k, dt); B.foreach_get(prop, buf); bufs.append(buf.tobytes())   # foreach_get: one call per property instead of 700 bones x 17 attribute reads (9 ms -> 1 ms on the Rigify bodies)
    names = [b.name for b in B]; par = [b.parent.name if b.parent else "" for b in B]
    hnd = [(b.bbone_handle_type_start, b.bbone_handle_type_end, b.bbone_custom_handle_start.name if b.bbone_custom_handle_start else "", b.bbone_custom_handle_end.name if b.bbone_custom_handle_end else "") for b in B]
    cols = [(c.name, [b.name for b in c.bones]) for c in A.collections_all]
    return _h(names, par, hnd, cols, *bufs, _rs(rig))


def _ctl_part(rig):
    rows = []; read = {}   # read: pose bone name -> property names that a driver of this rig reads from it
    ad = rig.animation_data
    drv = []
    if ad:
        for fc in ad.drivers:
            d = fc.driver; vs = []
            for v in d.variables:
                for t in v.targets:
                    vs.append((v.name, v.type, t.id.name if t.id else "", t.bone_target, t.data_path, t.transform_type, t.transform_space, t.rotation_mode))
                    if v.type == 'SINGLE_PROP' and t.id == rig:
                        mt = re.match(r'pose\.bones\["(.+?)"\]\["(.+?)"\]', t.data_path or "")
                        if mt: read.setdefault(mt.group(1), set()).add(mt.group(2))
            drv.append((fc.data_path, fc.array_index, d.type, d.expression, fc.mute, tuple(vs)))
    for pb in rig.pose.bones:
        cons = tuple((c.type, c.name, c.mute, round(c.influence, 4), getattr(getattr(c, "target", None), "name", ""), getattr(c, "subtarget", "")) for c in pb.constraints)
        props = tuple((k, round(float(pb[k]), 4)) for k in sorted(read.get(pb.name, ())) if k in pb and isinstance(pb[k], (int, float)))
        rows.append((pb.name, pb.rotation_mode, tuple(pb.lock_location), tuple(pb.lock_rotation), pb.custom_shape.name if pb.custom_shape else "", cons, props))
    cols = tuple((c.name, c.is_visible_effectively) for c in rig.data.collections_all)
    return _h(rows, drv, cols)


_MOD_KEYS = ("levels", "render_levels", "thickness", "offset", "object", "vertex_group", "show_viewport", "use_vertex_group", "factor", "iterations", "segments", "width", "count", "use_apply_on_spline")


def _weights_hash(ob):
    """hash of all vertex group weights of a mesh: the only way to read them is a python loop over the vertices (16 ms for 45 000 weights on body_female_real). Tried and dropped: reusing the last hash while
    the Mesh got no depsgraph update (a pose change never updates the Mesh, painting does) - but the tool's own Simplify switch on entry and exit updates meshes with a Multires / Subsurf too, so the gate
    needed a flush around every toggle in the exit path; 20 ms were not worth a cache that could be stale. In C++ the dvert array is hashed in well under a millisecond."""
    me = ob.data; nv = len(me.vertices); gname = [g.name for g in ob.vertex_groups]; gi = []; gw = []; cnt = []
    for v in me.vertices:   # one pass (17 ms on the 10 k vertex body, three comprehensions took 35)
        x = v.groups; cnt.append(len(x))
        for g in x: gi.append(g.group); gw.append(g.weight)
    cnt = np.array(cnt, np.int64); key = np.repeat(np.arange(nv, dtype=np.int64), cnt) * (len(gname) + 1) + np.array(gi, np.int64); o = np.argsort(key, kind="stable")   # order of the groups inside one vertex is not content (removing and re-adding a weight puts the group last): sort by (vertex, group)
    return _h(key[o].tobytes(), np.array(gw, np.float32)[o].tobytes())


def _mesh_part(ob):
    """digest of one target mesh (everything the scan reads from it)"""
    me = ob.data; nv = len(me.vertices); co = np.empty(nv * 3, np.float32); me.vertices.foreach_get("co", co)
    gname = [g.name for g in ob.vertex_groups]
    wh = _weights_hash(ob)
    mods = tuple((m.type, m.name, m.show_viewport, tuple((k, getattr(getattr(m, k), "name", getattr(m, k))) for k in _MOD_KEYS if hasattr(m, k) and not callable(getattr(m, k)))) for m in ob.modifiers)
    sk = me.shape_keys; skp = tuple((k.name, round(k.value, 4), k.mute) for k in sk.key_blocks) if sk else ()
    return _h(ob.name, me.name, nv, len(me.polygons), gname, co.tobytes(), wh, mods, skp, ob.parent.name if ob.parent else "", ob.parent_type, ob.parent_bone, _rs(ob))


def _opt_part():
    import face_grab as fg
    B = fg.BRIDGE or {}
    return _h(sorted(B.get("skip", ())), sorted(B.get("extra", ())), os.environ.get("FG_SHOW"), os.environ.get("FG_TOP"), os.environ.get("FG_FILE"), os.environ.get("FG_ARMATURE"))


def fingerprint(rig, objs):
    """{'arm': digest, 'ctl': digest, 'mesh': {object name: digest}, 'opt': digest} ; ms into STATS['fp_ms']"""
    t = time.perf_counter()
    fp = dict(arm=_arm_part(rig), ctl=_ctl_part(rig), opt=_opt_part()); t1 = time.perf_counter(); fp["mesh"] = {o.name: _mesh_part(o) for o in objs}
    STATS["fp_ms"] = (time.perf_counter() - t) * 1e3; STATS["fp_mesh_ms"] = (time.perf_counter() - t1) * 1e3; return fp


def same_rig(a, b): return a["arm"] == b["arm"] and a["ctl"] == b["ctl"] and a["opt"] == b["opt"]


def lookup(rig, fp):
    """The cache entry of this rig when its fingerprint is unchanged (a HIT: the scan is reused), else None (a MISS). Meshes whose part changed make the world and the weight caches stale
    even when nothing else did: those are dropped here (STATS['last'] says which part)."""
    e = CACHE.get(rig.name)
    if e is None: STATS["misses"] += 1; STATS["last"] = "miss: first entry of this rig"; return None
    old = e["fp"]; why = [k for k in ("arm", "ctl", "opt") if old[k] != fp[k]]
    chg = sorted(n for n in set(old["mesh"]) | set(fp["mesh"]) if old["mesh"].get(n) != fp["mesh"].get(n))
    if chg:
        why.append("mesh " + ",".join(chg)); weights_stale()   # painted weights / edited mesh: the weight caches of look.py go too
    if why:
        CACHE.pop(rig.name, None); STATS["misses"] += 1; STATS["last"] = "miss: changed " + "; ".join(why); return None
    CACHE.move_to_end(rig.name); STATS["hits"] += 1; STATS["last"] = "hit"
    return e


def weights_stale():
    import look
    look._GW.clear(); look._wc.clear()


def store(rig, fp, **kw):
    CACHE[rig.name] = dict(fp=fp, **kw); CACHE.move_to_end(rig.name)
    while len(CACHE) > MAX_RIGS: CACHE.popitem(last=False)


# ------------------------------------------------------------------ verify (debug switch)
def verify(op, rig, sc_cached):
    """RE_VERIFY=1: scan again now (blocking, with the pose as it is) and compare with the reused scan: largest difference of W and of the joint data (names, channel kinds, strength).
    Returns a dict; also printed as `RE| verify ...`."""
    import face_grab as fg
    fresh = fg.run_scan(rig, op.world, op.S["head_h"]); a, b = sc_cached, fresh
    out = dict(same_names=a.names == b.names, n_cached=len(a.names), n_fresh=len(b.names), w_max_diff=None, strength_max_rel=None, chans_same=None)
    if out["same_names"]:
        out["w_max_diff"] = float(np.abs(a.W - b.W).max()) if a.W.size else 0.0
        out["strength_max_rel"] = float(max((abs(x - y) / max(abs(y), 1e-9) for x, y in zip(a.strength, b.strength)), default=0.0))
        out["chans_same"] = [[repr(c) for c in cs] for cs in a.chans] == [[repr(c) for c in cs] for cs in b.chans]
    print("RE| verify", out, flush=True); return out


@bpy.app.handlers.persistent
def _on_load(*a): clear("file load")


def install():
    """once per session (face_bridge.start): the cache is dropped when another file is loaded"""
    bpy.app.handlers.load_pre[:] = [h for h in bpy.app.handlers.load_pre if getattr(h, "__name__", "") != "_on_load"] + [_on_load]
