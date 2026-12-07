"""measure.py - find a rig's controls by measuring them. GENERIC: no rig names, no bone names, no per-rig branches.

Two parts.
  collect(rig, ...)  runs inside Blender. Nudges every candidate control channel a little, evaluates the depsgraph,
                     records for every deform bone how it moved (world rotation delta, head translation), restores.
  analyse(data)      pure numpy. Turns the response data into: FK rotator per deform bone, body control, IK controls,
                     locks, mirror pairs, switches. Can be re-run offline on a saved collection.

Nothing is added to the rig and everything is restored. state_hash() proves it.
Bone names are used only as dictionary keys and in the output, never in a rule.
"""
import bpy, math, time, re, json, hashlib, sys
import numpy as np
from mathutils import Matrix, Quaternion, Euler, Vector

VERSION = "v2"

# ----------------------------------------------------------------------------------------------------------------- hashing
def _idprop(v):
    try:
        if hasattr(v, "to_dict"): return {k: _idprop(x) for k, x in v.to_dict().items()}
        if hasattr(v, "to_list"): return [_idprop(x) for x in v.to_list()]
    except Exception:
        pass
    if isinstance(v, (int, float, str, bool)) or v is None: return v
    try: return [_idprop(x) for x in v]
    except Exception: return repr(v)

def _props(idb):
    out = {}
    for k in idb.keys():
        try: out[k] = _idprop(idb[k])
        except Exception as e: out[k] = "unreadable"
    return out

def _fc_sig(fc):
    return [fc.data_path, fc.array_index, fc.mute, [tuple(round(x, 9) for x in kp.co) for kp in fc.keyframe_points]]

def _action_fcurves(act):
    """fcurves of an action in both the legacy (Action.fcurves) and the layered (5.x: layers/strips/channelbags) API"""
    if hasattr(act, "fcurves"): return list(act.fcurves)
    out = []
    for layer in getattr(act, "layers", []):
        for strip in layer.strips:
            for bag in getattr(strip, "channelbags", []): out += list(bag.fcurves)
    return out

def _anim_sig(idb):
    ad = idb.animation_data
    if ad is None: return None
    sig = dict(action=ad.action.name if ad.action else None, nla=[(t.name, t.mute, [(s.name, s.frame_start, s.frame_end) for s in t.strips]) for t in ad.nla_tracks],
               drivers=[(fc.data_path, fc.array_index, fc.driver.type, fc.driver.expression, [(v.name, v.type, [(t.id.name if t.id else None, t.data_path, t.bone_target, t.transform_type) for t in v.targets]) for v in fc.driver.variables]) for fc in ad.drivers])
    if ad.action: sig["fcurves"] = [_fc_sig(fc) for fc in _action_fcurves(ad.action)]
    return sig

def state_hash(rig):
    """sha256 over: every pose channel, custom properties (pose bone, object, armature), constraints, animation/driver state,
    object transform and hide flags of every object. Returns (hexdigest, dict of sub-hashes)."""
    parts = {}
    pose = []
    for pb in rig.pose.bones:
        pose.append([pb.name, pb.rotation_mode, tuple(pb.location), tuple(pb.rotation_quaternion), tuple(pb.rotation_euler), tuple(pb.rotation_axis_angle), tuple(pb.scale),
                     tuple(pb.lock_location), tuple(pb.lock_rotation), tuple(pb.lock_scale), pb.lock_rotation_w, pb.lock_rotations_4d])
    parts["pose_channels"] = pose
    parts["pose_bone_props"] = {pb.name: _props(pb) for pb in rig.pose.bones if len(pb.keys())}
    parts["object_props"] = _props(rig)
    parts["armature_props"] = _props(rig.data)
    parts["constraints"] = [[pb.name, c.name, c.type, c.influence, c.mute, getattr(c, "enabled", None)] for pb in rig.pose.bones for c in pb.constraints]
    parts["anim_object"] = _anim_sig(rig)
    parts["anim_data"] = _anim_sig(rig.data)
    parts["objects"] = {o.name: [tuple(tuple(r) for r in o.matrix_world), o.hide_viewport, o.hide_render, o.hide_select, o.parent.name if o.parent else None, o.type] for o in bpy.data.objects}
    parts["scene"] = [bpy.context.scene.frame_current, bpy.context.scene.frame_subframe]
    parts["bones_selected_hidden"] = [[b.name, b.hide, getattr(b, 'select', None), getattr(b, 'select_head', None), getattr(b, 'select_tail', None)] for b in rig.data.bones]
    parts["pose_position"] = rig.data.pose_position
    sub = {k: hashlib.sha256(json.dumps(v, sort_keys=True, default=repr).encode()).hexdigest() for k, v in parts.items()}
    return hashlib.sha256(json.dumps(sub, sort_keys=True).encode()).hexdigest(), sub

# ----------------------------------------------------------------------------------------------------------------- driver graph
_RE_BONE_PROP = re.compile(r'^pose\.bones\["((?:[^"\\]|\\.)*)"\]\["((?:[^"\\]|\\.)*)"\]$')
_RE_ID_PROP = re.compile(r'^\["((?:[^"\\]|\\.)*)"\]$')
_RE_INFL = re.compile(r'^pose\.bones\["((?:[^"\\]|\\.)*)"\]\.constraints\["((?:[^"\\]|\\.)*)"\]\.(influence|mute|enabled)$')
_RE_POSE_CH = re.compile(r'^pose\.bones\["((?:[^"\\]|\\.)*)"\]\.(location|rotation_euler|rotation_quaternion|rotation_axis_angle|scale)$')

def _unesc(s): return s.replace('\\"', '"').replace('\\\\', '\\')

def driver_graph(rig):
    """Returns dict with:
       reads  : list of dict(src=('prop', owner_kind, owner, name) | ('xform', bone, transform_type, space), driven=path string, kind of driven, driver index)
       infl   : set of (bone, constraint) whose influence/mute is driven
       driven_channels : set of (bone, 'location'|'rotation_*'|'scale', index) driven by a driver."""
    reads = []; infl = set(); dch = set()
    for owner_kind, owner in (("object", rig), ("armature", rig.data)):
        ad = owner.animation_data
        if not ad: continue
        for fc in ad.drivers:
            m = _RE_INFL.match(fc.data_path)
            if m: infl.add((_unesc(m.group(1)), _unesc(m.group(2))))
            m2 = _RE_POSE_CH.match(fc.data_path)
            if m2: dch.add((_unesc(m2.group(1)), m2.group(2), fc.array_index))
            for v in fc.driver.variables:
                for t in v.targets:
                    if t.id is None: continue
                    if v.type == 'SINGLE_PROP':
                        mp = _RE_BONE_PROP.match(t.data_path or ""); mi = _RE_ID_PROP.match(t.data_path or "")
                        if mp: src = ("prop", "bone", (t.id.name, _unesc(mp.group(1))), _unesc(mp.group(2)))
                        elif mi: src = ("prop", "id", (t.id.name,), _unesc(mi.group(1)))
                        else: continue
                    elif v.type == 'TRANSFORMS' and t.bone_target:
                        src = ("xform", t.id.name, t.bone_target, t.transform_type)
                    else: continue
                    reads.append(dict(src=src, driven=fc.data_path, driver_owner=owner_kind, expr=fc.driver.expression if fc.driver.type == 'SCRIPTED' else fc.driver.type))
    return dict(reads=reads, infl=infl, driven_channels=dch)

def find_switch_sources(rig, dg):
    """Sources (custom properties or bone transform channels read by drivers) that reach a constraint influence/mute within 3 hops.
    Returns list of dict(src, driven_influences=[(bone, constraint)], hops)."""
    reads = dg["reads"]
    # driven custom property paths -> list of source keys that drive it
    def drv_target_key(path):
        mp = _RE_BONE_PROP.match(path)
        if mp: return ("bone", _unesc(mp.group(1)), _unesc(mp.group(2)))
        mi = _RE_ID_PROP.match(path)
        if mi: return ("id", _unesc(mi.group(1)))
        return None
    # index: source -> driven paths
    by_src = {}
    for r in reads: by_src.setdefault(r["src"], []).append(r)
    def src_key_of_prop(key):    # inverse: a driven property path as a source tuple
        if key[0] == "bone": return ("prop", "bone", (rig.name, key[1]), key[2])
        return None
    out = []
    for src, rs in by_src.items():
        infl = set(); seen = {src}; frontier = [src]; hops = 0
        for hop in range(1, 4):
            nxt = []
            for s in frontier:
                for r in by_src.get(s, []):
                    m = _RE_INFL.match(r["driven"])
                    if m: infl.add((_unesc(m.group(1)), _unesc(m.group(2))))
                    k = drv_target_key(r["driven"])
                    if k:
                        for cand in list(by_src.keys()):
                            if cand[0] == "prop" and cand[3] == (k[2] if k[0] == "bone" else k[1]) and ((k[0] == "bone" and cand[1] == "bone" and cand[2][1] == k[1]) or (k[0] == "id" and cand[1] == "id")):
                                if cand not in seen: seen.add(cand); nxt.append(cand)
            frontier = nxt
            if infl and not nxt: break
        if infl: out.append(dict(src=src, influences=sorted(infl), n_drivers=len(rs)))
    return out

# ----------------------------------------------------------------------------------------------------------------- measurer
def _rot_axis(i): return Vector([1.0 if j == i else 0.0 for j in range(3)])

def rotvecs(Ra, Rb):
    """world-free rotation vectors of Ra @ Rb^T (arrays n,3,3). Small angles."""
    Rd = np.einsum('nij,nkj->nik', Ra, Rb)
    tr = Rd[:, 0, 0] + Rd[:, 1, 1] + Rd[:, 2, 2]
    v = np.stack([Rd[:, 2, 1] - Rd[:, 1, 2], Rd[:, 0, 2] - Rd[:, 2, 0], Rd[:, 1, 0] - Rd[:, 0, 1]], 1) / 2
    s = np.linalg.norm(v, axis=1); c = (tr - 1) / 2
    ang = np.arctan2(s, c)
    return v / np.maximum(s, 1e-14)[:, None] * ang[:, None]

class Measurer:
    def __init__(self, rig, rot_step=0.05, loc_frac=0.01, hide_meshes=True, two_sided=False, adaptive_sign=True, log=print):
        self.rig = rig; self.rot_step = rot_step; self.loc_frac = loc_frac; self.hide_meshes = hide_meshes
        self.two_sided = two_sided; self.adaptive_sign = adaptive_sign; self.log = log
        self.vl = bpy.context.view_layer
        self.n_evals = 0; self.t_eval = 0.0; self.t_total0 = time.perf_counter()
        self.pb = rig.pose.bones; self.pb_names = [p.name for p in self.pb]
        self.pb_index = {n: i for i, n in enumerate(self.pb_names)}

    # ---- setup
    def setup(self, extra_bones=None):
        rig = self.rig
        t0 = time.perf_counter()
        deform = {b.name for b in rig.data.bones if b.use_deform}
        self.meshes = []; weighted = set(); n_weight_verts = 0
        for ob in bpy.data.objects:
            if ob.type != 'MESH': continue
            uses = any(m.type == 'ARMATURE' and m.object == rig for m in ob.modifiers) or (ob.parent == rig and ob.parent_type == 'ARMATURE')
            if not uses: continue
            self.meshes.append(ob)
            gname = {vg.index: vg.name for vg in ob.vertex_groups}
            found = set()
            for v in ob.data.vertices:
                for g in v.groups:
                    if g.weight > 1e-4: found.add(g.group)
            weighted |= {gname[i] for i in found if gname.get(i) in deform}
        self.deform_flagged = len(deform)
        if not self.meshes:     # no mesh at all: fall back to the flag
            weighted = set(deform); self.weight_source = "use_deform flag only (no mesh bound to this armature)"
        else: self.weight_source = "use_deform and weight>0 in %d mesh object(s)" % len(self.meshes)
        # a use_deform bone that carries weighted deform bones below it but has no weights itself still moves part of the character: keep it as pass-through
        anc = set()
        for n in weighted:
            p = rig.data.bones[n].parent
            while p is not None:
                if p.use_deform and p.name not in weighted: anc.add(p.name)
                p = p.parent
        self.n_passthrough = len(anc)
        self.passthrough = sorted(anc)
        weighted = weighted | anc
        self.extra = [n for n in (extra_bones or []) if n in self.pb_index and n not in weighted]
        weighted = weighted | set(self.extra)    # bones the caller asks to track (e.g. a given joint bone that is not a weighted deform bone)
        self.deform_names = [n for n in self.pb_names if n in weighted]
        self.deform_idx = np.array([self.pb_index[n] for n in self.deform_names])
        self.nd = len(self.deform_names)
        # deform tree: nearest deform ancestor
        dset = set(self.deform_names); self.dparent = []
        for n in self.deform_names:
            p = rig.data.bones[n].parent
            while p is not None and p.name not in dset: p = p.parent
            self.dparent.append(self.deform_names.index(p.name) if p else -1)
        # rig transform
        W = np.array(rig.matrix_world)
        sc = np.linalg.norm(W[:3, :3], axis=0)
        self.Wscale = float(sc.mean()); self.Wn = W[:3, :3] / sc[None, :]; self.Wt = W[:3, 3]
        self.W = W
        # drivers
        self.dg_info = driver_graph(rig)
        # mesh hide
        self.mesh_hide_saved = [(o, o.hide_viewport) for o in self.meshes]
        self.t_setup = time.perf_counter() - t0

    def hide_on(self):
        self.hidden_ok = []
        if self.hide_meshes:
            for o in self.meshes:
                try: o.hide_viewport = True; self.hidden_ok.append(o)
                except Exception: pass         # e.g. a linked (non-overridden) mesh object cannot be changed: it stays visible
    def hide_off(self):
        for o, v in self.mesh_hide_saved:
            if o in getattr(self, "hidden_ok", []): o.hide_viewport = v

    # ---- evaluation
    def evaluate(self):
        t0 = time.perf_counter()
        self.vl.update()
        ev = self.rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
        n = len(ev.pose.bones)
        if not hasattr(self, "_buf") or self._buf.size != n * 16: self._buf = np.empty(n * 16, dtype=np.float32)
        ev.pose.bones.foreach_get("matrix", self._buf)
        M = self._buf.reshape(n, 4, 4).transpose(0, 2, 1)       # RNA raw order is column major
        self.n_evals += 1; self.t_eval += time.perf_counter() - t0
        self.last_full = M
        return M[self.deform_idx].astype(np.float64)

    def pose_of(self, M):
        """(R n,3,3 unit columns, heads n,3 world)"""
        R = M[:, :3, :3]; R = R / np.maximum(np.linalg.norm(R, axis=1), 1e-12)[:, None, :]
        H = (M[:, :3, 3] * 1.0) @ self.W[:3, :3].T + self.Wt
        return R, H

    def influences(self, items):
        ev = self.rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
        out = []
        for b, c in items:
            try: out.append(ev.pose.bones[b].constraints[c].influence)
            except Exception: out.append(None)
        return out

    # ---- candidates
    def candidates(self):
        dch = self.dg_info["driven_channels"]
        cands = []; stats = dict(total=len(self.pb), all_locked=0, no_channel_after_driver_filter=0)
        for p in self.pb:
            rot_ok = [not p.lock_rotation[i] for i in range(3)]
            loc_ok = [(not p.lock_location[i]) and not p.bone.use_connect for i in range(3)]
            rmode = {"QUATERNION": "rotation_quaternion", "AXIS_ANGLE": "rotation_axis_angle"}.get(p.rotation_mode, "rotation_euler")
            rot_dr = [(p.name, rmode, i) in dch or (p.name, rmode, i + 1) in dch for i in range(3)]
            loc_dr = [(p.name, "location", i) in dch for i in range(3)]
            if not any(rot_ok) and not any(loc_ok): stats["all_locked"] += 1
            rot_ok = [a and not d for a, d in zip(rot_ok, rot_dr)]
            loc_ok = [a and not d for a, d in zip(loc_ok, loc_dr)]
            if not any(rot_ok) and not any(loc_ok):
                if not (not any([not p.lock_rotation[i] for i in range(3)]) and not any([not p.lock_location[i] for i in range(3)])): stats["no_channel_after_driver_filter"] += 1
                continue
            cands.append(dict(name=p.name, rot=rot_ok, loc=loc_ok))
        stats["candidates"] = len(cands)
        return cands, stats

    # ---- nudging
    def _save(self, p):
        return (tuple(p.location), tuple(p.rotation_quaternion), tuple(p.rotation_euler), tuple(p.rotation_axis_angle))
    def _restore(self, p, s):
        p.location = s[0]; p.rotation_quaternion = s[1]; p.rotation_euler = s[2]; p.rotation_axis_angle = s[3]

    def _apply(self, p, kind, i, d):
        if kind == 'rot':
            qd = Quaternion(_rot_axis(i), d)
            m = p.rotation_mode
            if m == 'QUATERNION':
                p.rotation_quaternion = Quaternion(p.rotation_quaternion) @ qd
            elif m == 'AXIS_ANGLE':
                aa = p.rotation_axis_angle; ax = Vector((aa[1], aa[2], aa[3]))
                q0 = Quaternion(ax if ax.length > 1e-9 else Vector((0, 0, 1)), aa[0])
                ang_axis = (q0 @ qd).to_axis_angle()
                p.rotation_axis_angle = (ang_axis[1], ang_axis[0][0], ang_axis[0][1], ang_axis[0][2])
            else:
                e0 = p.rotation_euler
                R = e0.to_matrix() @ Matrix.Rotation(d, 3, 'XYZ'[i])
                p.rotation_euler = R.to_euler(e0.order, e0)
        else:
            loc = list(p.location); loc[i] += d; p.location = loc

    def baseline(self):
        M0 = self.evaluate(); M1 = self.evaluate()
        R0, H0 = self.pose_of(M0); R1, H1 = self.pose_of(M1)
        self.noise_rot = float(np.abs(rotvecs(R1, R0)).max()); self.noise_pos = float(np.abs(H1 - H0).max())
        return R0, H0

    def height(self, H0):
        # armature-space heads and tails of deform bones, world scale; "up" = world Z
        bones = self.rig.data.bones
        T = np.array([self.W[:3, :3] @ np.array(bones[n].tail_local) + self.Wt for n in self.deform_names])
        Hh = np.array([self.W[:3, :3] @ np.array(bones[n].head_local) + self.Wt for n in self.deform_names])
        z = np.concatenate([Hh[:, 2], T[:, 2]])
        return float(z.max() - z.min()), Hh, T

    def nudge(self, ci_name, kind, axis, R0, H0, step, sign=1):
        """Nudge one channel, evaluate, restore. Returns (rot[nd,3] world, dpos[nd,3] world)."""
        p = self.pb[ci_name]; s = self._save(p)
        self._apply(p, kind, axis, sign * step)
        M = self.evaluate()
        self._restore(p, s)
        R, H = self.pose_of(M)
        rv = rotvecs(R, R0) @ self.Wn.T            # armature-space axial vector -> world
        return rv.astype(np.float32), (H - H0).astype(np.float32)

    # ---- the measurement pass
    def run_pass(self, cands, R0, H0, height, channels=("rot", "loc"), state_id=0, only=None, progress=None):
        """returns list of response records and arrays"""
        loc_step_local = self.loc_frac * height / self.Wscale
        self.evaluate(); Mfull = self.last_full.astype(np.float64).copy()      # the state this pass starts from: control frames
        recs = []; ROT = []; DP = []
        eps_all = max(self.eps_t / max(self.Wscale, 1e-9), 1e-6)
        for n, c in enumerate(cands):
            if only is not None and c["name"] not in only: continue
            for kind in channels:
                for i in range(3):
                    if not c[kind][i]: continue
                    step = self.rot_step if kind == 'rot' else loc_step_local
                    rv, dp = self.nudge(c["name"], kind, i, R0, H0, step, +1)
                    n_all = int((np.abs(self.last_full[:, :3, :] - Mfull[:, :3, :]).max(axis=(1, 2)) > eps_all).sum())
                    sign = +1
                    moved = (np.abs(rv).max() > self.eps_r) or (np.abs(dp).max() > self.eps_t)
                    if self.adaptive_sign and not moved:
                        rv2, dp2 = self.nudge(c["name"], kind, i, R0, H0, step, -1)
                        if (np.abs(rv2).max() > self.eps_r) or (np.abs(dp2).max() > self.eps_t):
                            rv, dp, sign = rv2, dp2, -1; moved = True
                            n_all = int((np.abs(self.last_full[:, :3, :] - Mfull[:, :3, :]).max(axis=(1, 2)) > eps_all).sum())
                    col = Mfull[self.pb_index[c["name"]]][:3, i]; ax = self.Wn @ (col / max(np.linalg.norm(col), 1e-12))
                    rec = dict(ctrl=c["name"], kind=kind, axis=i, sign=sign, step=step, state=state_id, moved=bool(moved), n_all_moved=n_all, world_axis=[float(x) for x in ax])
                    if self.two_sided and sign == +1:
                        rvm, dpm = self.nudge(c["name"], kind, i, R0, H0, step, -1)
                        rec["antisym_rot"] = float(np.abs(rv + rvm).max()); rec["antisym_pos"] = float(np.abs(dp + dpm).max()); rec["rot_minus_max"] = float(np.abs(rvm).max())
                    # response measured for sign s: store as if +1 (divide sign) so analyse() sees a linear response
                    ROT.append(rv * sign); DP.append(dp * sign); recs.append(rec)
            if progress and n % 100 == 0: progress(n, len(cands))
        return recs, (np.array(ROT, dtype=np.float32) if ROT else np.zeros((0, self.nd, 3), np.float32)), (np.array(DP, dtype=np.float32) if DP else np.zeros((0, self.nd, 3), np.float32))

    # ---- switches
    def switch_candidates(self):
        """Custom-property / bone-transform sources read by drivers that reach a constraint influence. Not by name."""
        srcs = find_switch_sources(self.rig, self.dg_info)
        out = []
        for s in srcs:
            src = s["src"]
            if src[0] != "prop":
                out.append(dict(src=src, kind="xform", influences=s["influences"], n_drivers=s["n_drivers"])); continue
            _, ok, owner, name = src
            idb = None
            try:
                if ok == "bone": idb = self.rig.pose.bones[owner[1]] if owner[0] == self.rig.name else None
                else: idb = self.rig if owner[0] == self.rig.name else (self.rig.data if owner[0] == self.rig.data.name else None)
            except Exception: idb = None
            if idb is None or name not in idb.keys(): continue
            v = idb[name]
            if not isinstance(v, (int, float)): continue      # bool counts as int
            lo, hi = 0.0, 1.0
            try:
                ui = idb.id_properties_ui(name).as_dict()
                lo = ui.get("min", ui.get("soft_min", 0)); hi = ui.get("max", ui.get("soft_max", 1))
            except Exception: pass
            out.append(dict(src=src, kind="prop", owner_kind=ok, owner=owner, name=name, value=v, lo=lo, hi=hi, influences=s["influences"], n_drivers=s["n_drivers"], is_int=isinstance(v, int), is_bool=isinstance(v, bool)))
        return out

    def _prop_obj(self, sw):
        return self.pb[sw["owner"][1]] if sw["owner_kind"] == "bone" else (self.rig if sw["owner"][0] == self.rig.name else self.rig.data)

    def alt_value(self, sw):
        v, lo, hi = sw["value"], sw["lo"], sw["hi"]
        if isinstance(v, bool): return (not v)
        alt = hi if abs(v - lo) <= abs(v - hi) else lo
        if alt == v: alt = lo if v == hi else hi
        return int(alt) if sw["is_int"] else float(alt)

    def switch_effect(self, sw, R0, H0):
        """Flip one property alone to its alternative value; record the evaluated influences of its driven constraints in both states and whether any deform bone moved."""
        o = self._prop_obj(sw); name = sw["name"]; v0 = o[name]; alt = self.alt_value(sw)
        items = sw["influences"]
        self.evaluate(); infl0 = self.influences(items)
        o[name] = alt; self.rig.update_tag(); M = self.evaluate(); infl1 = self.influences(items)
        R, H = self.pose_of(M); moved = float(np.abs(H - H0).max()); rot = float(np.abs(rotvecs(R, R0)).max())
        o[name] = v0; self.rig.update_tag(); self.evaluate()
        return dict(alt=alt, infl_default=infl0, infl_alt=infl1, moved_max_pos=moved, moved_max_rot=rot, changes_influence=bool(any(a is not None and b is not None and abs(a - b) > 1e-6 for a, b in zip(infl0, infl1))))

    def orphan_props(self, known):
        """numeric custom properties on pose bones/object/armature not read by any driver: do they move a deform bone when flipped?"""
        return []

# ----------------------------------------------------------------------------------------------------------------- collect
def collect(rig, rot_step=0.05, loc_frac=0.01, hide_meshes=True, two_sided=False, do_switch_states=True, only_controls=None, log=print, extra_bones=None):
    """Full measurement of one armature object. Returns (meta dict, arrays dict)."""
    t_start = time.perf_counter()
    h0, sub0 = state_hash(rig)
    m = Measurer(rig, rot_step, loc_frac, hide_meshes, two_sided, True, log)
    m.setup(extra_bones)
    cands, cstats = m.candidates()
    m.hide_on()
    try:
        R0, H0 = m.baseline()
        height, Hh, Tt = m.height(H0)
        m.eps_r = max(2e-5, 20 * m.noise_rot); m.eps_t = max(1e-6 * height, 20 * m.noise_pos)
        meta = dict(version=VERSION, rig=rig.name, n_pose_bones=len(m.pb), n_deform_flagged=m.deform_flagged, n_deform_weighted=m.nd, n_extra_tracked=len(m.extra), extra_tracked=m.extra, n_deform_passthrough=m.n_passthrough, deform_passthrough=m.passthrough, weight_source=m.weight_source,
                    deform=[dict(name=n, parent=m.dparent[i], head=[float(x) for x in Hh[i]], tail=[float(x) for x in Tt[i]]) for i, n in enumerate(m.deform_names)],
                    height=height, rot_step=rot_step, loc_frac=loc_frac, loc_step_world=loc_frac * height, rig_scale=m.Wscale, noise_rot=m.noise_rot, noise_pos=m.noise_pos,
                    eps_r=m.eps_r, eps_t=m.eps_t, candidate_stats=cstats, hide_meshes=hide_meshes, n_meshes=len(m.meshes), two_sided=two_sided, weight_seconds=m.t_setup)
        # controls table (all pose bones that are candidates)
        ctl = []
        coll_vis = {}
        for c in cands:
            p = m.pb[c["name"]]; b = p.bone
            ctl.append(dict(name=c["name"], rot=c["rot"], loc=c["loc"], rotation_mode=p.rotation_mode, lock_rot=list(p.lock_rotation), lock_loc=list(p.lock_location),
                            lock_scale=list(p.lock_scale), hide=bool(b.hide), visible_collections=any(col.is_visible for col in b.collections) if len(b.collections) else True,
                            custom_shape=p.custom_shape is not None, n_constraints=len(p.constraints), deform=b.use_deform, parent=b.parent.name if b.parent else None,
                            head=[float(x) for x in (m.W[:3, :3] @ np.array(b.head_local) + m.Wt)], connected=bool(b.use_connect)))
        meta["controls"] = ctl
        # all pose bones with their lock info for excluded-candidate audit
        meta["all_bones"] = [dict(name=p.name, deform=p.bone.use_deform, tail=[float(x) for x in (m.W[:3, :3] @ np.array(p.bone.tail_local) + m.Wt)], lock_rot=list(p.lock_rotation), lock_loc=list(p.lock_location), connected=bool(p.bone.use_connect),
                                  custom_shape=p.custom_shape is not None, parent=p.bone.parent.name if p.bone.parent else None,
                                  head=[float(x) for x in (m.W[:3, :3] @ np.array(p.bone.head_local) + m.Wt)]) for p in m.pb]
        # ---- state 0: the file as it is
        t0 = time.perf_counter()
        prog = lambda n, N: log("   state0 %d/%d  evals=%d  %.1fs" % (n, N, m.n_evals, time.perf_counter() - t0)) if n else None
        recs0, ROT0, DP0 = m.run_pass(cands, R0, H0, height, state_id=0, only=only_controls, progress=prog)
        meta["pass0_seconds"] = time.perf_counter() - t0
        meta["states"] = {"0": dict(desc="file default", H0=H0.tolist() if False else None)}
        arrays = dict(rot=ROT0, dpos=DP0, R0=R0.astype(np.float32), H0=H0.astype(np.float32))
        all_recs = list(recs0); all_rot = [ROT0]; all_dp = [DP0]
        # ---- switches
        sw_out = []
        if do_switch_states:
            sws = m.switch_candidates()
            for sw in sws:
                if sw["kind"] == "prop":
                    try: sw.update(m.switch_effect(sw, R0, H0))
                    except Exception as e: sw["error"] = repr(e)
            # state 1: every property switch that changes an influence is flipped at once
            flips = [sw for sw in sws if sw["kind"] == "prop" and sw.get("changes_influence")]
            meta["switch_candidates_total"] = len(sws); meta["switch_flips"] = len(flips)
            if flips:
                saved = [(sw, m._prop_obj(sw)[sw["name"]]) for sw in flips]
                for sw in flips: m._prop_obj(sw)[sw["name"]] = m.alt_value(sw)
                rig.update_tag()
                try:
                    R1, H1 = m.pose_of(m.evaluate())
                    t1 = time.perf_counter()
                    recs1, ROT1, DP1 = m.run_pass(cands, R1, H1, height, state_id=1, only=only_controls, progress=lambda n, N: log("   state1 %d/%d evals=%d" % (n, N, m.n_evals)) if n else None)
                    meta["pass1_seconds"] = time.perf_counter() - t1
                    all_recs += recs1; all_rot.append(ROT1); all_dp.append(DP1)
                    arrays["H0_state1"] = H1.astype(np.float32); arrays["R0_state1"] = R1.astype(np.float32)
                    # attribution: for controls whose live status or response changes between state 0 and 1, flip one switch at a time
                    live0 = {}; live1 = {}
                    for rec, rv, dp in zip(recs0, ROT0, DP0):
                        live0[rec["ctrl"]] = live0.get(rec["ctrl"], False) or rec["moved"]
                    for rec in recs1: live1[rec["ctrl"]] = live1.get(rec["ctrl"], False) or rec["moved"]
                    changed = {n for n in live0 if live0[n] != live1.get(n, False)}
                    meta["live_changers"] = sorted(changed)
                    for sw in flips: m._prop_obj(sw)[sw["name"]] = [v for s_, v in saved if s_ is sw][0]
                    rig.update_tag()
                    for k, sw in enumerate(flips):
                        o = m._prop_obj(sw); v0 = o[sw["name"]]; o[sw["name"]] = m.alt_value(sw); rig.update_tag()
                        Rk, Hk = m.pose_of(m.evaluate())
                        recsk, ROTk, DPk = m.run_pass([c for c in cands if c["name"] in changed], Rk, Hk, height, channels=("rot",), state_id=2 + k, progress=None)
                        o[sw["name"]] = v0; rig.update_tag()
                        all_recs += recsk; all_rot.append(ROTk); all_dp.append(DPk)
                        arrays["H0_state%d" % (2 + k)] = Hk.astype(np.float32); arrays["R0_state%d" % (2 + k)] = Rk.astype(np.float32)
                        sw["state_id"] = 2 + k
                finally:
                    for sw, v in saved: m._prop_obj(sw)[sw["name"]] = v
                    rig.update_tag()
            for sw in sws:
                d = dict(sw); d["src"] = list(map(lambda x: x if not isinstance(x, tuple) else list(x), sw["src"])); sw_out.append(d)
        meta["switches"] = sw_out
        arrays["rot"] = np.concatenate(all_rot) if all_rot else ROT0; arrays["dpos"] = np.concatenate(all_dp) if all_dp else DP0
        meta["responses"] = all_recs
        # cost
        m.evaluate()
    finally:
        m.hide_off()
        bpy.context.view_layer.update()
    h1, sub1 = state_hash(rig)
    meta["hash_before"] = h0; meta["hash_after"] = h1; meta["unchanged"] = (h0 == h1)
    meta["hash_parts_changed"] = [k for k in sub0 if sub0[k] != sub1[k]]
    meta["cost"] = dict(evaluations=m.n_evals, eval_seconds=m.t_eval, total_seconds=time.perf_counter() - t_start, per_eval_ms=1000 * m.t_eval / max(1, m.n_evals))
    return meta, arrays

# ----------------------------------------------------------------------------------------------------------------- analysis (numpy only)
def _subtree(dparent):
    n = len(dparent); ch = [[] for _ in range(n)]
    for i, p in enumerate(dparent):
        if p >= 0: ch[p].append(i)
    sub = [None] * n
    def walk(i):
        s = [i]
        for c in ch[i]: s += walk(c)
        return s
    for i in range(n): sub[i] = np.array(walk(i)) if True else None
    return sub, ch

def analyse(meta, arrays, ratio_band=(0.8, 1.25), pivot_good=0.01, pivot_ok=0.08, rigid_tol=0.25, axis_min=0.9, depth_pref=-1, depth_pref_body=1, order="shape,ik,carry,pivot,dof,mixed,nmoved,nall,depth,state,pivotv,ratio", list_cap=12, geo_carry=False, anc_tie=False, body_anc=False, mirror_tail=False, pole_ang=0.02, geo2=False, geo3=False, keyed=None, twin=False, ik_excuse=False, mirror_twin=False, anc_tie_deform=False):
    """Derive the description from the response data. Returns dict."""
    D = meta["deform"]; nd = len(D); dparent = [d["parent"] for d in D]; names = [d["name"] for d in D]
    sub, children = _subtree(dparent)
    Hd = np.array([d['head'] for d in D]); Td = np.array([d['tail'] for d in D])
    H = meta["height"]; R_ = meta["responses"]; ROT = arrays["rot"]; DP = arrays["dpos"]
    # REVIEW twin: deform bones with the same head AND tail (within 1% of height) where neither is in the other's deform subtree = one anatomical bone split in two
    twins = {i: [] for i in range(nd)}
    if twin:
        _sub0, _ = _subtree(dparent)
        for i in range(nd):
            for j in range(nd):
                if i != j and np.linalg.norm(Hd[i] - Hd[j]) < 0.01 * H and np.linalg.norm(Td[i] - Td[j]) < 0.01 * H and j not in set(_sub0[i].tolist()) and i not in set(_sub0[j].tolist()):
                    twins[i].append(j)
    eps_r, eps_t = meta["eps_r"], meta["eps_t"]
    ctrl_info = {c["name"]: c for c in meta["controls"]}
    heads0 = {};
    def heads_for(state):
        key = "H0" if state == 0 else "H0_state%d" % state
        return arrays[key] if key in arrays else arrays["H0"]
    depth = {}
    allb = {b["name"]: b for b in meta["all_bones"]}
    def bdepth(n):
        d = 0; p = allb[n]["parent"]
        while p: d += 1; p = allb[p]["parent"]
        return d
    def is_anc(a, b):      # pose-bone a is a (strict) ancestor of pose-bone b
        p = allb[b]["parent"]
        while p:
            if p == a: return True
            p = allb[p]["parent"]
        return False
    def anc_pick(q, get_ctrl, get_nall, same):
        """BFA-X anc_tie: if the best entry has an ancestor entry whose response is the same except for the bones between them (n_all larger by at most the chain length), the child is only a duplicate handle of its parent: take the parent (repeat upward)."""
        if not q: return q
        best = q[0]; changed = True
        while changed:
            changed = False
            for x in q[1:]:
                if get_ctrl(x) != get_ctrl(best) and is_anc(get_ctrl(x), get_ctrl(best)) and same(x, best) and get_nall(x) - get_nall(best) <= bdepth(get_ctrl(best)) - bdepth(get_ctrl(x)):
                    best = x; changed = True; break
        return [best] + [x for x in q if x is not best]
    # per response: summary
    resp = []
    for ri, r in enumerate(R_):
        rot = ROT[ri]; dp = DP[ri]
        ang = np.linalg.norm(rot, axis=1); disp = np.linalg.norm(dp, axis=1)
        moved = (ang > eps_r) | (disp > eps_t)
        resp.append(dict(i=ri, ang=ang, disp=disp, moved=moved, nmoved=int(moved.sum())))
    out = dict(version=VERSION)
    # ---------------- translation: body control, IK controls
    loc_resp = []
    for ri, r in enumerate(R_):
        if r["kind"] != "loc": continue
        rs = resp[ri]
        if rs["nmoved"] == 0: continue
        delta = r["step"] * meta["rig_scale"]            # world distance of a 1:1 move
        ratio_all = rs["disp"] / delta
        moved = rs["moved"]
        # rigidly translated: displacement ~ delta, rotation ~ 0
        rigid = (np.abs(ratio_all - 1) < 0.2) & (rs["ang"] < max(eps_r * 5, 0.02 * 1.0))
        loc_resp.append(dict(i=ri, ctrl=r["ctrl"], axis=r["axis"], state=r["state"], nmoved=rs["nmoved"], n_rigid=int(rigid.sum()), frac_rigid=float(rigid.sum() / nd), moved=moved, rigid=rigid, ratio=ratio_all, ang=rs["ang"]))
    body = {}
    for lr in loc_resp:
        e = body.setdefault(lr["ctrl"], dict(ctrl=lr["ctrl"], union=np.zeros(nd, bool), per_state={}, n_all=[], chans=set()))
        e["union"] |= lr["rigid"]; e["chans"].add(lr["axis"]); e["n_all"].append(R_[lr["i"]].get("n_all_moved", 0))
        e["per_state"][lr["state"]] = max(e["per_state"].get(lr["state"], 0.0), lr["frac_rigid"])
    body_list = []
    for cn, e in body.items():
        body_list.append(dict(ctrl=cn, frac_union=float(e["union"].mean()), n_union=int(e["union"].sum()), per_state={str(k): round(v, 3) for k, v in e["per_state"].items()}, channels=sorted(e["chans"]),
                              n_all_moved=int(np.median(e["n_all"])), depth=bdepth(cn), frac_rigid_max=float(e["union"].mean()), state=0))
    mx = max([e["frac_union"] for e in body_list], default=0)
    # body control: of the controls whose translation carries >= 90% of the best coverage (over all switch states) rigidly, the one that also drags the fewest rig bones
    # (a world root drags every control and IK target, the body control does not), then the deeper one, then one with a custom shape
    big = [e for e in body_list if e["frac_union"] >= 0.9 * mx and e["frac_union"] > 0]
    big.sort(key=lambda e: (e["n_all_moved"], depth_pref_body * e["depth"], 0 if ctrl_info.get(e["ctrl"], {}).get("custom_shape") else 1))
    rest = [e for e in body_list if e not in big]; rest.sort(key=lambda e: -e["frac_union"])
    if body_anc: big = anc_pick(big, lambda e: e['ctrl'], lambda e: e['n_all_moved'], lambda x, y: True)
    out["body_ranking"] = (big + rest)[:8]
    # IK controls: translating the control moves a chain END by about the nudge while the chain ROOT head stays (< 20% of the nudge) and
    # the bones in between rotate. A pole: the end stays (< 15%), the chain bends.
    ikl = []
    for lr in loc_resp:
        mv = lr["moved"]; nm = lr["nmoved"]
        if nm == 0: continue
        ratio = lr["ratio"]; ang = lr["ang"]
        best = None
        for e in np.where(mv)[0]:
            chain = []; p = dparent[e]
            while p >= 0 and ang[p] > eps_r * 5 and len(chain) < 6:
                chain.append(p); p = dparent[p]
            if not chain: continue
            root = chain[-1]; rroot = ratio[root]
            if ratio[e] >= 0.5 and rroot < 0.2:
                if len(chain) < 2: continue
                # IK bends a chain in opposite senses (upper bone one way, lower bone the other) so that the end reaches the target; an aim/tweak helper bends it one way
                rv = ROT[lr["i"]][chain]; pa = np.linalg.svd(rv, full_matrices=False)[2][0]; proj = rv @ pa
                big = np.abs(proj) > 0.2 * np.abs(proj).max()
                if not (proj[big].max() > 0 > proj[big].min()): continue
                kind = "ik_end"
            elif ratio[e] < 0.15 and rroot < 0.15 and ang[chain[0]] > pole_ang:
                kind = "pole"
            else: continue
            if best is None or len(chain) > len(best[1]): best = (e, chain, kind)
        if best:
            ikl.append(dict(ctrl=lr["ctrl"], state=lr["state"], axis=lr["axis"], end=names[best[0]], chain=[names[x] for x in best[1]], kind=best[2], rotated=[names[x] for x in np.where(ang > eps_r * 5)[0]], n_moved=nm, end_ratio=float(ratio[best[0]])))
    out["ik_candidates"] = ikl
    ik_ctrl = {(i['ctrl'], i['state']) for i in ikl if i['kind'] == 'ik_end'}
    ik_driven = {}
    for i in ikl:
        if i['kind'] == 'ik_end': ik_driven.setdefault(i['state'], set()).update([i['end']] + i['chain'] + i['rotated'])
    # ---------------- FK rotators per deform bone
    cand_by_bone = {i: [] for i in range(nd)}
    by_ctrl_state = {}
    for ri, r in enumerate(R_):
        if r["kind"] != "rot": continue
        by_ctrl_state.setdefault((r["ctrl"], r["state"]), []).append(ri)
    for (cn, st), ris in by_ctrl_state.items():
        n_unlocked = sum(1 for k in range(3) if ctrl_info[cn]["rot"][k]) if cn in ctrl_info else len(ris)
        for ri in ris:
            r = R_[ri]; rs = resp[ri]
            if rs["nmoved"] == 0: continue
            step = r["step"]; rot = ROT[ri]; dp = DP[ri]
            ang = rs["ang"]
            for b in np.where(ang > max(0.2 * step, eps_r * 5))[0]:       # bones that rotate noticeably
                ratio = ang[b] / step
                s2 = 2 * math.sin(min(ang[b], 3.0) / 2)
                pivot = float(np.linalg.norm(dp[b]) / s2)                  # distance of the bone head from the rotation axis
                S = sub[b]
                inS_b = np.zeros(nd, bool); inS_b[S] = True
                kids = S[S != b]
                if geo_carry:      # BFA-X: the bone's anatomical successors (deform bones whose head sits at this bone's tail) count as its children even when the rig parents them elsewhere
                    succ = [j for j in range(nd) if j != b and j not in set(S.tolist()) and np.linalg.norm(Hd[j] - Td[b]) < 0.02 * H]
                    for j in succ: kids = np.concatenate([kids, sub[j]])
                    kids = np.unique(kids)
                if twin and twins[b]:
                    for j in twins[b]: kids = np.concatenate([kids, sub[j]])
                    kids = np.unique(kids)
                if ik_excuse and len(kids):      # REVIEW: children an IK chain drives in this state are not expected to follow an FK rotation
                    drv = ik_driven.get(st, set())
                    kids = np.array([k for k in kids if names[k] not in drv], dtype=int)
                if len(kids):
                    diff = np.linalg.norm(rot[kids] - rot[b], axis=1)
                    rig_frac = float((diff < rigid_tol * step).mean())
                else: rig_frac = 1.0
                succ_ok = None
                if geo2 or geo3:      # BFA-X geo2: the deform bones whose head sits at this bone's tail but are not its tree children (the rig parents them elsewhere) must turn with it, else it is not the control of this joint
                    succ = [j for j in range(nd) if j != b and not inS_b[j] and np.linalg.norm(Hd[j] - Td[b]) < 0.02 * H]
                    if succ: succ_ok = bool(all(np.linalg.norm(rot[j] - rot[b]) < rigid_tol * step for j in succ))
                nmov = rs["nmoved"]
                inS = np.zeros(nd, bool); inS[S] = True
                n_out = int((rs["moved"] & ~inS).sum())
                axis_v = rot[b] / max(ang[b], 1e-12); axis = axis_v.tolist()
                adot = float(np.dot(axis_v, np.array(r["world_axis"])))
                cand_by_bone[b].append(dict(ctrl=cn, state=st, ch=r["axis"], axis_dot=adot, n_all=int(r.get("n_all_moved", 0)), ratio=float(ratio), pivot=pivot, rigid_frac=rig_frac, n_kids=int(len(kids)), nmoved=int(nmov), n_out=n_out, axis=axis, n_unlocked=n_unlocked, succ_ok=succ_ok))
    fk = {}
    for b in range(nd):
        L = cand_by_bone[b]
        # group channels per (control, state)
        g = {}
        for e in L: g.setdefault((e["ctrl"], e["state"]), []).append(e)
        summ = []
        for (cn, st), es in g.items():
            ratios = [e["ratio"] for e in es]; pivs = [e["pivot"] for e in es]
            good = [e for e in es if ratio_band[0] <= e["ratio"] <= ratio_band[1] and e["pivot"] <= pivot_ok * H and e["axis_dot"] >= axis_min]
            if not good:
                summ.append(dict(ctrl=cn, state=st, qualifies=False, ratio=float(np.median(ratios)), pivot=float(np.median(pivs)), channels=sorted(e["ch"] for e in es),
                                 rigid_frac=float(np.median([e["rigid_frac"] for e in es])), nmoved=int(np.median([e["nmoved"] for e in es])), n_kids=es[0]["n_kids"]))
                continue
            rigf = float(np.median([e["rigid_frac"] for e in good])); nm = int(np.median([e["nmoved"] for e in good])); nall = int(np.median([e["n_all"] for e in good]))
            piv = float(np.median([e["pivot"] for e in good])); ra = float(np.median([e["ratio"] for e in good]))
            nk = good[0]["n_kids"]
            carries = (nk == 0) or (rigf >= 0.5)
            sk = [e['succ_ok'] for e in good if e['succ_ok'] is not None]
            if geo2 and sk: carries = bool(all(sk))
            succfail = 1 if (sk and not all(sk)) else 0
            mixed = len(good) < min(good[0]["n_unlocked"], 3)
            summ.append(dict(ctrl=cn, state=st, qualifies=True, n_all=nall, ratio=ra, pivot=piv, rigid_frac=rigf, nmoved=nm, n_kids=nk, carries_children=bool(carries),
                             mixed=bool(mixed), succfail=succfail, channels=sorted(e["ch"] for e in good), n_out=int(np.median([e["n_out"] for e in good]))))
        q = [s for s in summ if s["qualifies"]]
        def feats(s):
            return dict(ik=(1 if (s["ctrl"], s["state"]) in ik_ctrl else 0) + (1 if names[b] in ik_driven.get(s["state"], ()) else 0),
                        carry=0 if s["carries_children"] else 1, pivot=0 if s["pivot"] <= pivot_good * H else 1, dof=-len(s["channels"]), mixed=1 if s["mixed"] else 0,
                        nmoved=s["nmoved"], nall=s["n_all"], shape=0 if ctrl_info.get(s["ctrl"], {}).get("custom_shape") else 1, depth=depth_pref * bdepth(s["ctrl"]),
                        state=s["state"], pivotv=s["pivot"], ratio=abs(s["ratio"] - 1),
                        vis=0 if ctrl_info.get(s["ctrl"], {}).get("visible_collections", True) else 1, hid=1 if ctrl_info.get(s["ctrl"], {}).get("hide") else 0, anc=bdepth(s["ctrl"]), succ=s.get("succfail", 0), ncons=ctrl_info.get(s["ctrl"], {}).get("n_constraints", 0),
                        keyed=0 if (keyed is not None and s["ctrl"] in keyed) else 1,
                        present=0 if (ctrl_info.get(s["ctrl"], {}).get("custom_shape") or (ctrl_info.get(s["ctrl"], {}).get("visible_collections", True) and not ctrl_info.get(s["ctrl"], {}).get("hide"))) else 1)
        ORDER = order.split(",")
        def key(s):
            f = feats(s); return tuple(f[o] for o in ORDER)
        q.sort(key=key)
        if anc_tie_deform and q and ctrl_info.get(q[0]["ctrl"], {}).get("deform"):      # REVIEW: only when the chosen control is itself a deform bone
            q = anc_pick(q, lambda x: x['ctrl'], lambda x: x['n_all'], lambda x, y: x['nmoved'] == y['nmoved'] and x['state'] == y['state'] and x['carries_children'] == y['carries_children'] and ctrl_info.get(x['ctrl'], {}).get('custom_shape') and ctrl_info.get(y['ctrl'], {}).get('custom_shape'))
        if anc_tie: q = anc_pick(q, lambda x: x['ctrl'], lambda x: x['n_all'], lambda x, y: x['nmoved'] == y['nmoved'] and x['state'] == y['state'] and x['carries_children'] == y['carries_children'] and ctrl_info.get(x['ctrl'], {}).get('custom_shape') and ctrl_info.get(y['ctrl'], {}).get('custom_shape'))
        # coupling candidates: moves the bone about its own head with a ratio outside the band
        cpl = [s for s in summ if not s["qualifies"] and s["pivot"] <= pivot_ok * H and 0.2 <= s["ratio"] <= 5 and s["rigid_frac"] >= 0.5]
        cpl.sort(key=lambda s: (s["nmoved"], s["pivot"]))
        fk[names[b]] = dict(best=q[0] if q else None, qualifying=[dict(ctrl=x["ctrl"], state=x["state"], nmoved=x["nmoved"], carries=x["carries_children"], pivot=x["pivot"], ratio=x["ratio"], shape=bool(ctrl_info.get(x["ctrl"], {}).get("custom_shape"))) for x in q[:int(list_cap)]], runners_up=q[1:4], ties=sorted({s["ctrl"] for s in q[1:] if key(s)[:min(8, len(ORDER))] == key(q[0])[:min(8, len(ORDER))] and s["ctrl"] != q[0]["ctrl"]}) if q else [],
                            coupled=cpl[:3], n_qualifying=len(q))
    out["fk"] = fk
    # ---------------- locks / dead channels
    locks = {}
    for c in meta["controls"]:
        locks[c["name"]] = dict(lock_rot=c["lock_rot"], lock_loc=c["lock_loc"], lock_scale=c["lock_scale"])
    resp_by_ctrl = {}
    for ri, r in enumerate(R_):
        resp_by_ctrl.setdefault((r["ctrl"], r["state"]), []).append((ri, r))
    dead = {}
    for (cn, st), L in resp_by_ctrl.items():
        if st != 0: continue
        d = [(r["kind"], r["axis"]) for ri, r in L if not r["moved"]]
        one_sided = [(r["kind"], r["axis"]) for ri, r in L if r["sign"] == -1]
        dead[cn] = dict(dead_unlocked=d, only_negative=one_sided, n_channels=len(L), n_live=sum(1 for ri, r in L if r["moved"]))
    out["locks"] = locks; out["channel_liveness_state0"] = dead
    # ---------------- mirror pairs (controls) via mirrored responses
    out["mirror"] = _mirror(meta, arrays, resp, R_, names, eps_r, eps_t, mirror_tail, mirror_twin)
    return out

def _mirror(meta, arrays, resp, R_, names, eps_r, eps_t, mirror_tail=False, mirror_twin=False):
    D = meta["deform"]; nd = len(D)
    Hh = np.array([d["head"] for d in D]); Tt = np.array([d["tail"] for d in D])
    x0 = float((Hh[:, 0].max() + Hh[:, 0].min()) / 2)
    tol = 0.02 * meta["height"]
    mir = np.full(nd, -1); mir_all = [[] for _ in range(nd)]
    for i in range(nd):
        p = Hh[i].copy(); p[0] = 2 * x0 - p[0]
        d = np.linalg.norm(Hh - p, axis=1); dh = d.copy()
        if mirror_tail:      # BFA-X: bones that share a head (a finger root and a hand) are told apart by their mirrored tail as well
            q_ = Tt[i].copy(); q_[0] = 2 * x0 - q_[0]; d = d + np.linalg.norm(Tt - q_, axis=1)
        j = int(d.argmin())
        if dh[j] < tol and (j != i or abs(Hh[i, 0] - x0) < tol): mir[i] = j
        if mirror_twin:      # REVIEW: every bone at the minimal distance is a mirror target (twins that share head and tail)
            mir_all[i] = [k for k in range(nd) if d[k] <= d[j] + 1e-4 * meta["height"] and dh[k] < tol and (k != i or abs(Hh[i, 0] - x0) < tol)]
    # per control (state 0): set of bones moved by its rotation channels and the response signature
    sig = {}
    for ri, r in enumerate(R_):
        if not resp[ri]["nmoved"] or r["state"] > 1: continue          # v2: the global states 0 and 1 count (v1: state 0 only; per-switch states are one-sided and break the symmetry) (v1 used state 0 only, so FK controls that are dead in the default IK state were never paired)
        sig.setdefault(r["ctrl"], []).append(ri)
    ctrls = {c["name"]: c for c in meta["controls"]}
    sets = {}
    for cn, ris in sig.items():
        s = np.zeros(nd, bool)
        for ri in ris: s |= resp[ri]["moved"]
        sets[cn] = s
    pairs = []; used = set()
    names_c = sorted(sets, key=lambda n: ctrls[n]["head"][0])
    for a in names_c:
        if a in used: continue
        ha = np.array(ctrls[a]["head"]); pa = ha.copy(); pa[0] = 2 * x0 - pa[0]
        if abs(ha[0] - x0) < tol: continue
        sa = sets[a]
        mapped = np.zeros(nd, bool)
        for i in np.where(sa)[0]:
            if mir[i] >= 0: mapped[mir[i]] = True
            if mirror_twin: mapped[mir_all[i]] = True
        best = None
        for b in sets:
            if b == a or b in used: continue
            hb = np.array(ctrls[b]["head"])
            dist = float(np.linalg.norm(hb - pa))
            if dist > tol * 2: continue
            sb = sets[b]; u = (mapped | sb).sum(); j = (mapped & sb).sum() / u if u else 0
            # v2 (prompted by sky: v1 paired a toe control with an instep control of the other side): of the partners with the same response set, take the one whose head is nearest to the mirrored head
            if j >= 0.8 and (best is None or dist < best[2]): best = (b, j, dist)
        if best:
            b = best[0]; used |= {a, b}
            # channel map: reflect response of a under x-mirror, find the matching channel of b
            chmap = []
            for ria in sig[a]:
                ra = R_[ria]
                if ra["kind"] != "rot": continue
                va = arrays["rot"][ria]; vm = np.zeros_like(va)
                for i in range(nd):
                    if mir[i] >= 0: vm[mir[i]] = va[i] * np.array([1, -1, -1])
                bestc = None
                for rib in sig[best[0]]:
                    rb = R_[rib]
                    if rb["kind"] != "rot": continue
                    vb = arrays["rot"][rib]
                    for sgn in (1, -1):
                        err = float(np.abs(vb - sgn * vm).max()) / (meta["rot_step"] + 1e-9)
                        if bestc is None or err < bestc[2]: bestc = (rb["axis"], sgn, err)
                if bestc: chmap.append(dict(axis_a=ra["axis"], axis_b=bestc[0], sign=bestc[1], err=bestc[2]))
            pairs.append(dict(a=a, b=b, jaccard=float(best[1]), channel_map=chmap))
    return dict(axis_x=x0, pairs=pairs, n_deform_mirrored=int((mir >= 0).sum()), n_deform=nd)
