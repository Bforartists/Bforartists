"""Spike of a wrapper around CloudRig's Generate button: what could our own code carry across a rebuild.

install(meta, rig)   once, on a freshly generated rig: give every metarig bone a persistent id and store a manifest
                     of what the generator made (constraints, drivers, rotation modes, bbone values).
capture(meta, rig)   before pressing Generate: record everything that differs from the manifest (user edits),
                     all custom property values, NLA, bone-parented children, and metarig renames.
restore(meta, rig, cap)  after pressing: re-apply. Returns a log of what was and was not restored.
"""
import bpy, json, re

UID = "bfa_uid"
BB = ("bbone_segments", "bbone_easein", "bbone_easeout", "bbone_x", "bbone_z", "bbone_handle_type_start", "bbone_handle_type_end")
SKIP = {"rna_type", "type", "is_valid", "active", "error_location", "error_rotation", "is_override_data_editable", "targets",
        "show_expanded", "is_override_data_editable"}


def _manifest(rig):
    m = {"bones": {}, "drivers": []}
    for pb in rig.pose.bones:
        b = pb.bone
        m["bones"][pb.name] = {"rot": pb.rotation_mode, "bb": {k: getattr(b, k) for k in BB},
                               "cons": [c.name for c in pb.constraints]}
    if rig.animation_data:
        m["drivers"] = [[fc.data_path, fc.array_index] for fc in rig.animation_data.drivers]
    return m


def install(meta, rig):
    n = 0
    for pb in meta.pose.bones:
        if UID not in pb.keys():
            n += 1
            pb[UID] = "u%04d" % len(meta.pose.bones) + "_%d" % n
    store(meta, rig)


def store(meta, rig):
    meta["bfa_meta_names"] = json.dumps({pb[UID]: pb.name for pb in meta.pose.bones if UID in pb.keys()})
    meta["bfa_manifest"] = json.dumps(_manifest(rig))


def _ref(idb, rig):
    if idb is None:
        return None
    if idb == rig:
        return "SELF"
    return [type(idb).__name__, idb.name]


def _deref(r, rig):
    if r is None:
        return None
    if r == "SELF":
        return rig
    coll = {"Object": bpy.data.objects}.get(r[0], bpy.data.objects)
    return coll.get(r[1])


def _dump_con(c, rig):
    d = {"type": c.type, "name": c.name, "props": {}}
    for p in c.bl_rna.properties:
        k = p.identifier
        if k in SKIP or p.is_readonly and p.type != 'COLLECTION':
            continue
        v = getattr(c, k)
        if p.type == 'POINTER':
            d["props"][k] = ("ID", _ref(v, rig)) if isinstance(v, bpy.types.ID) or v is None else None
        elif p.type == 'COLLECTION':
            continue
        elif getattr(p, "is_array", False) and p.array_length > 0:
            d["props"][k] = list(v)
        else:
            d["props"][k] = v
    if c.type == 'ARMATURE':
        d["targets"] = [[_ref(t.target, rig), t.subtarget, t.weight] for t in c.targets]
    return d


def _make_con(pb, d, rig, rename):
    c = pb.constraints.new(d["type"])
    c.name = d["name"]
    for k, v in d["props"].items():
        try:
            if isinstance(v, tuple) or (isinstance(v, list) and len(v) == 2 and v[0] == "ID"):
                setattr(c, k, _deref(v[1], rig))
            elif k in ("subtarget", "pole_subtarget") and isinstance(v, str):
                setattr(c, k, rename.get(v, v))
            elif v is not None:
                setattr(c, k, v)
        except Exception:
            pass
    for t in d.get("targets", []):
        nt = c.targets.new()
        nt.target = _deref(t[0], rig); nt.subtarget = rename.get(t[1], t[1]); nt.weight = t[2]
    return c


def _dump_drv(fc, rig):
    dr = fc.driver
    vs = []
    for v in dr.variables:
        ts = []
        for t in v.targets:
            ts.append({"id_type": t.id_type, "id": _ref(t.id, rig), "data_path": t.data_path, "bone_target": t.bone_target,
                       "transform_type": t.transform_type, "transform_space": t.transform_space, "rotation_mode": t.rotation_mode})
        vs.append({"name": v.name, "type": v.type, "targets": ts})
    return {"path": fc.data_path, "index": fc.array_index, "type": dr.type, "expression": dr.expression, "vars": vs}


def _sub_bones(path, rename):
    def rep(m):
        return 'bones["%s"]' % rename.get(m.group(1), m.group(1))
    return re.sub(r'bones\["([^"]+)"\]', rep, path)


def _make_drv(rig, d, rename):
    path = _sub_bones(d["path"], rename)
    try:
        fc = rig.driver_add(path, d["index"])
    except TypeError:
        fc = rig.driver_add(path)
    dr = fc.driver
    dr.type = d["type"]; dr.expression = d["expression"]
    for v in list(dr.variables):
        dr.variables.remove(v)
    for vd in d["vars"]:
        v = dr.variables.new(); v.name = vd["name"]; v.type = vd["type"]
        for t, td in zip(v.targets, vd["targets"]):
            if v.type == 'SINGLE_PROP':
                t.id_type = td["id_type"]
            t.id = _deref(td["id"], rig)
            t.data_path = _sub_bones(td["data_path"], rename)
            t.bone_target = rename.get(td["bone_target"], td["bone_target"])
            t.transform_type = td["transform_type"]; t.transform_space = td["transform_space"]; t.rotation_mode = td["rotation_mode"]
    return fc


def _plain(v):
    if hasattr(v, "to_dict"):
        return None
    if hasattr(v, "to_list"):
        return v.to_list()
    return v


def capture(meta, rig):
    man = json.loads(meta["bfa_manifest"])
    then = json.loads(meta["bfa_meta_names"])
    now = {pb[UID]: pb.name for pb in meta.pose.bones if UID in pb.keys()}
    cap = {"meta_rename": {then[u]: now[u] for u in then if u in now and then[u] != now[u]},
           "props": {}, "rot": {}, "bb": {}, "user_cons": [], "removed_cons": [], "user_drivers": [], "nla": [],
           "children": [], "old_bones": [b.name for b in rig.data.bones], "rig_name": rig.name}
    for pb in rig.pose.bones:
        pr = {k: _plain(pb[k]) for k in pb.keys() if k != UID and _plain(pb[k]) is not None}
        if pr:
            cap["props"][pb.name] = pr
        mb = man["bones"].get(pb.name)
        if mb is None:
            continue
        if pb.rotation_mode != mb["rot"]:
            cap["rot"][pb.name] = pb.rotation_mode
        bb = {k: getattr(pb.bone, k) for k in BB if getattr(pb.bone, k) != mb["bb"][k]}
        if bb:
            cap["bb"][pb.name] = bb
        for c in pb.constraints:
            if c.name not in mb["cons"]:
                cap["user_cons"].append([pb.name, _dump_con(c, rig)])
        names = [c.name for c in pb.constraints]
        cap["removed_cons"] += [[pb.name, n] for n in mb["cons"] if n not in names]
    known = {tuple(x) for x in man["drivers"]}
    if rig.animation_data:
        for fc in rig.animation_data.drivers:
            if (fc.data_path, fc.array_index) not in known:
                cap["user_drivers"].append(_dump_drv(fc, rig))
        for tr in rig.animation_data.nla_tracks:
            t = {"name": tr.name, "mute": tr.mute, "is_solo": tr.is_solo, "lock": tr.lock, "strips": []}
            for s in tr.strips:
                t["strips"].append({k: getattr(s, k) for k in ("name", "frame_start", "frame_end", "action_frame_start", "action_frame_end",
                                                                  "blend_type", "blend_in", "blend_out", "extrapolation", "influence",
                                                                  "use_animated_influence", "mute", "repeat", "scale", "use_reverse",
                                                                  "use_sync_length")}
                                   | {"action": s.action.name if s.action else None,
                                      "slot": s.action_slot.identifier if getattr(s, "action_slot", None) else None})
            cap["nla"].append(t)
        cap["action_extrapolation"] = rig.animation_data.action_extrapolation
        cap["action_blend_type"] = rig.animation_data.action_blend_type
        cap["action_influence"] = rig.animation_data.action_influence
    for o in bpy.data.objects:
        if o.parent == rig and o.parent_type == 'BONE':
            cap["children"].append([o.name, o.parent_bone, [list(r) for r in o.matrix_world]])
    return cap


def name_map(cap, rig):
    """old generated bone name -> new generated bone name, from the metarig renames (stem substitution)."""
    new = set(b.name for b in rig.data.bones)
    rn = {}
    stems = []
    for a, b in cap["meta_rename"].items():
        sa, sb = re.sub(r'\.(L|R)$', '', a), re.sub(r'\.(L|R)$', '', b)
        stems.append((sa, sb))
    for n in cap["old_bones"]:
        if n in new:
            continue
        m = n
        for sa, sb in stems:
            m = re.sub(r'(?<![A-Za-z0-9])' + re.escape(sa) + r'(?![A-Za-z0-9])', sb, m)
        if m != n and m in new:
            rn[n] = m
    return rn


def _actions(rig):
    acts = []
    ad = rig.animation_data
    if ad and ad.action:
        acts.append((ad.action, ad.action_slot))
    if ad:
        for tr in ad.nla_tracks:
            for s in tr.strips:
                if s.action:
                    acts.append((s.action, getattr(s, "action_slot", None)))
    return acts


def restore(meta, rig, cap):
    log = {"renamed_bones": 0, "fcurves_renamed": 0, "nla_tracks": 0, "props_set": 0, "rot": 0, "bb": 0, "cons_added": 0,
           "cons_removed": 0, "drivers_added": 0, "vgroups_renamed": 0, "children_fixed": 0, "failed": []}
    rn = name_map(cap, rig)
    log["renamed_bones"] = len(rn)
    pbs = rig.pose.bones
    ad = rig.animation_data or rig.animation_data_create()
    # NLA first (the strips' actions must get users back)
    if cap["nla"] and not ad.nla_tracks:
        for t in cap["nla"]:
            tr = ad.nla_tracks.new(); tr.name = t["name"]; tr.mute = t["mute"]; tr.lock = t["lock"]
            for s in t["strips"]:
                act = bpy.data.actions.get(s["action"])
                if act is None:
                    log["failed"].append("nla action missing " + str(s["action"])); continue
                st = tr.strips.new(s["name"], int(s["frame_start"]), act)
                if s.get("slot"):
                    sl = act.slots.get(s["slot"])
                    if sl:
                        st.action_slot = sl
                for k in ("action_frame_start", "action_frame_end", "blend_type", "blend_in", "blend_out", "extrapolation",
                          "influence", "use_animated_influence", "mute", "repeat", "scale", "use_reverse", "use_sync_length"):
                    try:
                        setattr(st, k, s[k])
                    except Exception as e:
                        log["failed"].append("nla %s %s" % (k, e))
                st.frame_end = s["frame_end"]
            log["nla_tracks"] += 1
        for k in ("action_extrapolation", "action_blend_type", "action_influence"):
            if k in cap:
                setattr(ad, k, cap[k])
    # F-curve paths of renamed bones
    if rn:
        for act, slot in _actions(rig):
            cbs = []
            for ly in act.layers:
                for stp in ly.strips:
                    for cb in stp.channelbags:
                        cbs.append(cb)
            for cb in cbs:
                for fc in cb.fcurves:
                    np = _sub_bones(fc.data_path, rn)
                    if np != fc.data_path:
                        fc.data_path = np; log["fcurves_renamed"] += 1
                for g in cb.groups:
                    if g.name in rn:
                        g.name = rn[g.name]
    # custom property values (switches): put back whatever the animator had set
    for bn, pr in cap["props"].items():
        nb = rn.get(bn, bn)
        if nb not in pbs:
            log["failed"].append("props bone gone " + bn); continue
        for k, v in pr.items():
            try:
                if k not in pbs[nb].keys() or pbs[nb][k] != v:
                    pbs[nb][k] = v; log["props_set"] += 1
            except Exception as e:
                log["failed"].append("prop %s %s" % (k, e))
    for bn, mode in cap["rot"].items():
        nb = rn.get(bn, bn)
        if nb in pbs:
            pbs[nb].rotation_mode = mode; log["rot"] += 1
    for bn, bb in cap["bb"].items():
        nb = rn.get(bn, bn)
        if nb in pbs:
            for k, v in bb.items():
                try:
                    setattr(pbs[nb].bone, k, v); log["bb"] += 1
                except Exception as e:
                    log["failed"].append("bb %s %s" % (k, e))
    for bn, d in cap["user_cons"]:
        nb = rn.get(bn, bn)
        if nb in pbs:
            _make_con(pbs[nb], d, rig, rn); log["cons_added"] += 1
        else:
            log["failed"].append("con bone gone " + bn)
    for bn, cn in cap["removed_cons"]:
        nb = rn.get(bn, bn)
        if nb in pbs and cn in pbs[nb].constraints:
            pbs[nb].constraints.remove(pbs[nb].constraints[cn]); log["cons_removed"] += 1
    for d in cap["user_drivers"]:
        try:
            _make_drv(rig, d, rn); log["drivers_added"] += 1
        except Exception as e:
            log["failed"].append("driver %s %s" % (d["path"], e))
    # weights: rename vertex groups on meshes bound to this rig
    for o in bpy.data.objects:
        if o.type == 'MESH' and any(m.type == 'ARMATURE' and m.object == rig for m in o.modifiers):
            for vg in o.vertex_groups:
                if vg.name in rn:
                    vg.name = rn[vg.name]; log["vgroups_renamed"] += 1
    for name, pbname, mw in cap["children"]:
        o = bpy.data.objects.get(name)
        if o and o.parent == rig and pbname in rn:
            o.parent_bone = rn[pbname]; log["children_fixed"] += 1
    rig.update_tag()
    bpy.context.view_layer.update()
    log["name_map"] = rn
    return log
