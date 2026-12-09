"""Spike: a rebuild wrapper around Rigify's Generate button (bpy.ops.pose.rigify_generate), written from outside Rigify.

What it does around one press:
  before  1. metarig renames: every metarig bone carries a stable id (Bone custom property 'bfa_uid'); the last
             generation's {uid: name} table sits in the rig as JSON data (no script). A uid whose name changed is a rename.
          2. derived-name map: every generated bone whose name contains the old metarig base name gets the new base
             name; the generated bones are renamed BEFORE the press with Blender's own bone rename, which also fixes
             F-curve paths in every action, driver paths, vertex groups of meshes deformed by the rig, constraint
             subtargets in other objects and child objects' parent bone.
          3. snapshot: assigned action + slot + blend settings, NLA tracks and strips, all actions get a temporary fake
             user; user drivers and user constraints; pose-bone custom property values (switches); rotation modes;
             unkeyed pose channels; bone settings Rigify writes (bbone segments/handles/easing, inherit modes).
  press   4. the button itself.
  after   5. new baseline = what Rigify produced (stored in the rig as JSON for the next press).
          6. restore with a three-way rule: a value is put back only where the user had changed it away from what
             Rigify produced last time (baseline). With no baseline (first wrapped press) every difference is restored.
          7. animation data put back; temporary fake users removed.
Not handled: re-fitting weights after a proportion change; weights for added deform bones; edit-mode (rest) edits
of generated bones; edits inside Rigify's own constraints (influence, spaces)."""
import bpy, json, re, uuid, time

BASE_KEY = "bfa_rigify_baseline"
BONE_PROPS = ("bbone_segments", "bbone_handle_type_start", "bbone_handle_type_end", "bbone_easein", "bbone_easeout",
              "bbone_x", "bbone_z", "inherit_scale", "use_inherit_rotation", "use_deform", "hide")
PB_PROPS = ("rotation_mode", "ik_stretch", "lock_ik_x", "lock_ik_y", "lock_ik_z", "custom_shape_scale_xyz")
SIDE = re.compile(r"^(.*?)([._-][LlRr](?:\.\d+)?)?$")


# ------------------------------------------------------------------------------------------- helpers
def _val(v):
    try:
        return list(v) if not isinstance(v, (str, int, float, bool)) else v
    except TypeError:
        return v


def ensure_uids(meta):
    for b in meta.data.bones:
        if "bfa_uid" not in b:
            b["bfa_uid"] = uuid.uuid4().hex[:12]
    return {b["bfa_uid"]: b.name for b in meta.data.bones}


def base_name(n):
    m = SIDE.match(n)
    return m.group(1), m.group(2) or ""


RX = re.compile(r'^(?:(ORG|MCH|DEF)-)?(.*?)([._-][tTbB])?([._-][lLrR])?(?:\.(\d+))?$')  # = rigify.utils.naming.split_name
TOK = re.compile(r"[_-]")


def derived_map(gen_names, renames, meta_old_names):
    """renames: {old metarig name: new}. Rigify derives names as <ORG|MCH|DEF->[extra_]<base>[_suffix]<side><.number>
    (utils.naming.make_derived_name). For each generated name find the metarig bone it derives from: the metarig base
    must appear as a run of '_'-separated tokens in the generated base, side letters equal, number equal (preferred) or
    absent on the metarig bone; the longest such base wins (front_thigh beats thigh). If that bone was renamed, swap
    the token run for the new base and take the new side/number. A heuristic: checked after the press."""
    metas = [(n, RX.match(n).groups()) for n in meta_old_names]
    out = {}
    for g in gen_names:
        pre, gb, gz, gs, gn = RX.match(g).groups()
        gt = TOK.split(gb)
        best = None
        for n, (_, mb, mz, ms, mn) in metas:
            if (mz or "") != (gz or "") or (ms or "") != (gs or ""):
                continue
            if mn is not None and mn != gn:
                continue
            mt = TOK.split(mb)
            hit = [i for i in range(len(gt) - len(mt) + 1) if gt[i:i + len(mt)] == mt]
            if not hit:
                continue
            score = (mn is not None and mn == gn, len(mb))
            if best is None or score > best[0]:
                best = (score, n, hit[0], len(mt))
        if best is None or best[1] not in renames:
            continue
        _, n, i, k = best
        _, nb, nz, ns, nn = RX.match(renames[n]).groups()
        seps = re.findall(r"[_-]", gb)
        toks = gt[:i] + [nb] + gt[i + k:]
        sep = seps[:i] + seps[i + k - 1:] if k else seps
        base = toks[0] + "".join(s + t for s, t in zip(sep, toks[1:]))
        num = gn if (RX.match(n).groups()[4] is None) else nn
        out[g] = (pre + "-" if pre else "") + base + (nz or "") + (ns or "") + ("." + num if num else "")
    return out


def driver_sig(fc):
    d = fc.driver
    return {"data_path": fc.data_path, "index": fc.array_index, "type": d.type, "expression": d.expression,
            "use_self": d.use_self,
            "vars": [{"name": v.name, "type": v.type,
                      "targets": [{"id_type": t.id_type, "id": t.id.name if t.id else None, "data_path": t.data_path,
                                   "bone_target": t.bone_target, "transform_type": t.transform_type,
                                   "transform_space": t.transform_space, "rotation_mode": t.rotation_mode}
                                  for t in list(v.targets)[:(2 if v.type in ('ROTATION_DIFF', 'LOC_DIFF') else 1)]]}
                     for v in d.variables]}


def make_driver(owner, sig):
    try:
        fc = owner.driver_add(sig["data_path"], sig["index"])
    except Exception:
        fc = owner.driver_add(sig["data_path"])
    if isinstance(fc, list):
        fc = fc[sig["index"]]
    while fc.modifiers:
        fc.modifiers.remove(fc.modifiers[0])
    d = fc.driver
    d.type = sig["type"]
    d.expression = sig["expression"]
    d.use_self = sig["use_self"]
    for vs in sig["vars"]:
        v = d.variables.new()
        v.name, v.type = vs["name"], vs["type"]
        for t, ts in zip(v.targets, vs["targets"]):
            if v.type == 'SINGLE_PROP':
                t.id_type = ts["id_type"]
            if ts["id"]:
                coll = bpy.data.armatures if ts["id_type"] == 'ARMATURE' else bpy.data.objects
                t.id = coll.get(ts["id"])
            t.data_path, t.bone_target = ts["data_path"], ts["bone_target"]
            t.transform_type, t.transform_space, t.rotation_mode = ts["transform_type"], ts["transform_space"], ts["rotation_mode"]
    return fc


def con_props(c):
    out = {}
    for p in c.bl_rna.properties:
        if p.is_readonly or p.identifier in ("rna_type", "name", "type", "is_valid", "error_location", "error_rotation"):
            continue
        v = getattr(c, p.identifier)
        if isinstance(v, bpy.types.ID):
            out[p.identifier] = ("ID", v.name)
        elif p.type in ('POINTER', 'COLLECTION'):
            continue
        else:
            out[p.identifier] = _val(v)
    if c.type == 'ARMATURE':
        out["__targets"] = [(t.target.name if t.target else None, t.subtarget, t.weight) for t in c.targets]
    return out


def make_con(pb, name, ctype, props):
    c = pb.constraints.new(ctype)
    c.name = name
    for k, v in props.items():
        if k == "__targets":
            for tn, sub, w in v:
                t = c.targets.new()
                t.target = bpy.data.objects.get(tn) if tn else None
                t.subtarget, t.weight = sub, w
            continue
        try:
            if isinstance(v, tuple) and v and v[0] == "ID":
                setattr(c, k, bpy.data.objects.get(v[1]))
            else:
                setattr(c, k, v)
        except Exception:
            pass
    return c


def anim_state(idb):
    ad = idb.animation_data
    if not ad:
        return None
    st = {"action": ad.action.name if ad.action else None,
          "slot": ad.action_slot.identifier if getattr(ad, "action_slot", None) else None,
          "blend": ad.action_blend_type, "influence": ad.action_influence, "extrapolation": ad.action_extrapolation,
          "use_nla": ad.use_nla, "tracks": []}
    for tr in ad.nla_tracks:
        t = {"name": tr.name, "mute": tr.mute, "is_solo": tr.is_solo, "lock": tr.lock, "strips": []}
        for s in tr.strips:
            t["strips"].append({k: _val(getattr(s, k)) for k in (
                "name", "frame_start", "frame_end", "action_frame_start", "action_frame_end", "blend_type",
                "extrapolation", "influence", "use_animated_influence", "repeat", "scale", "mute", "use_reverse",
                "blend_in", "blend_out", "use_sync_length")})
            t["strips"][-1]["action"] = s.action.name if s.action else None
            t["strips"][-1]["slot"] = s.action_slot.identifier if getattr(s, "action_slot", None) else None
        st["tracks"].append(t)
    return st


def _slot(act, ident):
    if act and ident:
        for sl in act.slots:
            if sl.identifier == ident:
                return sl
    return None


def put_anim(idb, st):
    if not st:
        return
    ad = idb.animation_data or idb.animation_data_create()
    for t in st["tracks"]:
        tr = ad.nla_tracks.new()
        tr.name = t["name"]
        for s in t["strips"]:
            act = bpy.data.actions.get(s["action"])
            if act is None:
                continue
            ns = tr.strips.new(s["name"], int(s["frame_start"]), act)
            sl = _slot(act, s.get("slot"))
            if sl is not None:
                try:
                    ns.action_slot = sl
                except Exception:
                    pass
            for k in ("action_frame_start", "action_frame_end", "frame_start", "frame_end", "blend_type", "extrapolation",
                      "influence", "use_animated_influence", "repeat", "scale", "mute", "use_reverse", "blend_in",
                      "blend_out", "use_sync_length"):
                try:
                    setattr(ns, k, s[k])
                except Exception:
                    pass
        tr.mute, tr.lock = t["mute"], t["lock"]
        if t["is_solo"]:
            tr.is_solo = True
    if st["action"]:
        act = bpy.data.actions.get(st["action"])
        ad.action = act
        sl = _slot(act, st["slot"])
        if sl is not None:
            ad.action_slot = sl
    ad.action_blend_type, ad.action_influence = st["blend"], st["influence"]
    ad.action_extrapolation, ad.use_nla = st["extrapolation"], st["use_nla"]


def rig_state(R):
    """what Rigify writes and a user may change afterwards"""
    s = {"bone": {}, "pb": {}, "props": {}, "pose": {}, "drivers": {}, "cons": {}}
    for b in R.data.bones:
        s["bone"][b.name] = {k: _val(getattr(b, k)) for k in BONE_PROPS}
    for pb in R.pose.bones:
        s["pb"][pb.name] = {k: _val(getattr(pb, k)) for k in PB_PROPS}
        s["props"][pb.name] = {k: _val(pb[k]) for k in pb.keys()
                               if not k.startswith("_") and isinstance(pb[k], (int, float, bool, str))}
        s["pose"][pb.name] = {"location": list(pb.location), "rotation_quaternion": list(pb.rotation_quaternion),
                              "rotation_euler": list(pb.rotation_euler), "rotation_axis_angle": list(pb.rotation_axis_angle),
                              "scale": list(pb.scale)}
        s["cons"][pb.name] = [(c.name, c.type) for c in pb.constraints]
    for tag, owner in (("ob", R), ("ar", R.data)):
        if owner.animation_data:
            for fc in owner.animation_data.drivers:
                s["drivers"]["%s|%s|%d" % (tag, fc.data_path, fc.array_index)] = 1
    return s


# ------------------------------------------------------------------------------------------- wrapper
def generate(meta, log=None):
    t0 = time.perf_counter()
    log = log if log is not None else {}
    R = meta.data.rigify_target_rig
    base = json.loads(R[BASE_KEY]) if (R is not None and BASE_KEY in R) else None
    log["had_baseline"] = base is not None
    uids = ensure_uids(meta)
    renames = {}
    if base:
        for u, old in base.get("meta_uids", {}).items():
            if u in uids and uids[u] != old:
                renames[old] = uids[u]
    log["metarig_renames"] = renames
    if R is None:
        bpy.ops.pose.rigify_generate()
        R = meta.data.rigify_target_rig
        R[BASE_KEY] = json.dumps({"meta_uids": uids, "state": rig_state(R)})
        return R
    # 2. pre-rename the generated bones with Blender's rename (fixes paths, groups, children)
    back = {v: k for k, v in renames.items()}
    dmap = derived_map([b.name for b in R.data.bones], renames,
                       [back.get(b.name, b.name) for b in meta.data.bones]) if renames else {}
    for old, new in dmap.items():
        if old in R.data.bones and new not in R.data.bones:
            R.data.bones[old].name = new
    log["generated_bones_pre_renamed"] = len(dmap)
    log["derived_map"] = dict(dmap)

    def mp(n):
        return dmap.get(n, n)
    if base:  # baseline names follow the rename too
        st = base["state"]
        for k in ("bone", "pb", "props", "pose", "cons"):
            st[k] = {mp(n): v for n, v in st[k].items()}
    # 3. snapshot
    before = rig_state(R)
    anim = {"ob": anim_state(R), "ar": anim_state(R.data)}
    fake = [a for a in bpy.data.actions if not a.use_fake_user]
    for a in fake:
        a.use_fake_user = True
    user_drv = {}
    for tag, owner in (("ob", R), ("ar", R.data)):
        if owner.animation_data:
            for fc in owner.animation_data.drivers:
                user_drv["%s|%s|%d" % (tag, fc.data_path, fc.array_index)] = (tag, driver_sig(fc))
    user_con = {}
    for pb in R.pose.bones:
        for i, c in enumerate(pb.constraints):
            user_con[(pb.name, c.name)] = (i, c.type, con_props(c))
    # 4. press
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    meta.hide_viewport = False
    meta.hide_set(False)
    bpy.context.view_layer.objects.active = meta
    meta.select_set(True)
    tp = time.perf_counter()
    r = bpy.ops.pose.rigify_generate()
    log["press_ms"] = round((time.perf_counter() - tp) * 1000, 1)
    log["press_result"] = str(r)
    R = meta.data.rigify_target_rig
    # 5. new baseline
    after = rig_state(R)
    old = base["state"] if base else None
    newnames = set(b.name for b in R.data.bones)
    log["derived_names_missing_after_press"] = sorted(n for n in dmap.values() if n not in newnames)
    restored, conflicts = [], []

    def want(cat, n, k, cur_before):
        """restore cur_before if the user changed it (three-way) and Rigify did not change its own output"""
        if old is None:
            return True
        ob = old.get(cat, {}).get(n, {}).get(k, None)
        nb = after[cat].get(n, {}).get(k, None)
        if ob is None:
            return False                    # bone or value unknown to the baseline: Rigify's output wins
        if cur_before == ob:
            return False                    # user did not touch it
        if nb != ob:
            conflicts.append((cat, n, k))   # both changed: keep the user's edit, report it
        return True

    for n, d in before["bone"].items():
        if n not in R.data.bones:
            continue
        b = R.data.bones[n]
        for k, v in d.items():
            if after["bone"][n][k] != v and want("bone", n, k, v):
                try:
                    setattr(b, k, v); restored.append(("bone", n, k))
                except Exception:
                    pass
    for n, d in before["pb"].items():
        if n not in R.pose.bones:
            continue
        pb = R.pose.bones[n]
        for k, v in d.items():
            if after["pb"][n][k] != v and want("pb", n, k, v):
                try:
                    setattr(pb, k, v); restored.append(("pb", n, k))
                except Exception:
                    pass
    for n, d in before["props"].items():          # switch values: always the user's (they are animation state)
        if n not in R.pose.bones:
            continue
        pb = R.pose.bones[n]
        for k, v in d.items():
            if k in pb.keys() and pb[k] != v:
                pb[k] = v; restored.append(("prop", n, k))
    for n, d in before["pose"].items():           # unkeyed pose (keyed channels are overwritten by the action)
        if n not in R.pose.bones:
            continue
        pb = R.pose.bones[n]
        for k, v in d.items():
            if list(getattr(pb, k)) != v:
                setattr(pb, k, v)
    # user drivers: missing after the press and not Rigify's (not in the baseline; first press: owner path resolves)
    nd = 0
    for key, (tag, sig) in user_drv.items():
        if key in after["drivers"]:
            continue
        if old is not None and key in old.get("drivers", {}):
            continue                                # Rigify's own driver that Rigify no longer makes
        owner = R if tag == "ob" else R.data
        try:
            make_driver(owner, sig); nd += 1
        except Exception as e:
            conflicts.append(("driver", key, repr(e)[:80]))
    # user constraints: present before, missing after, not in the baseline
    nc = 0
    for (bn, cn), (i, ctype, props) in user_con.items():
        if bn not in R.pose.bones or cn in R.pose.bones[bn].constraints:
            continue
        if old is not None and [cn, ctype] in [list(x) for x in old["cons"].get(bn, [])]:
            continue
        if old is None and (cn, ctype) in [tuple(x) for x in after["cons"].get(bn, [])]:
            continue
        pb = R.pose.bones[bn]
        c = make_con(pb, cn, ctype, props)
        try:
            pb.constraints.move(len(pb.constraints) - 1, min(i, len(pb.constraints) - 1))
        except Exception:
            pass
        nc += 1
    # 7. animation
    for tag, owner in (("ob", R), ("ar", R.data)):
        put_anim(owner, anim[tag])
    for a in fake:
        a.use_fake_user = False
    R[BASE_KEY] = json.dumps({"meta_uids": uids, "state": after})
    bpy.context.view_layer.update()
    log.update({"restored": len(restored), "restored_examples": restored[:12], "conflicts_kept_user_value": conflicts[:12],
                "user_drivers_recreated": nd, "user_constraints_recreated": nc,
                "wrapper_total_ms": round((time.perf_counter() - t0) * 1000, 1)})
    return R
