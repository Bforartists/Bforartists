# SPDX-License-Identifier: GPL-2.0-or-later
# The functions of the sweep (sweep.py runs them, t_restore.py too).
SUBS = json.load(open(os.path.join(W, "local", "subjects", "subjects.json")))
register()
entry = importlib.import_module(ADDON + ".entry")
DEFS = {}


def V(x):
    return Vector(x)


def emit(rec):
    fout.write(json.dumps(rec) + "\n")
    fout.flush()


def clear_session():
    """what the end of a drag clears, plus everything keyed by object name (the next file has the same names)"""
    drop.DropSession().end()
    for name in ("_caches", "_highlights", "_guess_memo", "_skin_memo", "_seed_memo"):
        getattr(drop, name).clear()


def fresh(sid):
    clear_session()
    bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "local", "subjects", sid + ".blend"), load_ui=False)
    DEFS.clear()


def defn_of(part):
    if part not in DEFS:
        DEFS[part] = definition(part)
    return DEFS[part]


def body_of(S):
    ms = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    named = [o for o in ms if "body" in o.name.lower()]
    return max(named or ms, key=lambda o: len(o.data.vertices))


def coords(o):
    n = len(o.data.vertices)
    c = np.empty(n * 3, np.float32)
    o.data.vertices.foreach_get("co", c)
    M = np.array(o.matrix_world)
    return c.reshape(n, 3).astype(np.float64) @ M[:3, :3].T + M[:3, 3]


def targets_of(S, P):
    """dict target -> dict(part, side, places{upper, lower, joint}, truth or None). Without a truth the places come from the mesh's cross sections (coarse)."""
    H = S["height"]
    out = {}
    for part in ("arm", "leg"):
        for side, sg in (("L", 1.0), ("R", -1.0)):
            t = S["truth"].get("%s.%s" % (part, side))
            key = "%s.%s" % (part, side)
            if t:
                r, m = V(t["root"]), V(t["mid"])
                tip = V(t["tip"]) if t["tip"] else m + (m - r)
                places = dict(upper=r.lerp(m, 0.5), lower=m.lerp(tip, 0.5), joint=r.lerp(m, 0.85))
                out[key] = dict(part=part, side=side, places=places, truth=dict(root=r, mid=m, tip=V(t["tip"]) if t["tip"] else None))
                continue
            sel = P[P[:, 0] * sg > 0]
            if not len(sel):
                continue
            places = {}
            if part == "leg":
                for name, zf in (("upper", 0.33), ("lower", 0.14), ("joint", 0.26)):
                    s_ = sel[np.abs(sel[:, 2] - zf * H) < 0.02 * H]
                    if len(s_):
                        places[name] = V(np.median(s_, axis=0).tolist())
            else:
                xm = float(np.abs(sel[:, 0]).max())
                for name, xf in (("upper", 0.55), ("lower", 0.82), ("joint", 0.65)):
                    s_ = sel[(np.abs(np.abs(sel[:, 0]) - xf * xm) < 0.03 * xm) & (sel[:, 2] > 0.35 * H)]
                    if len(s_):
                        places[name] = V(((s_.min(0) + s_.max(0)) / 2).tolist())
            if len(places) == 3:
                out[key] = dict(part=part, side=side, places=places, truth=None)
    T = S["truth"]
    if "arm.L" in T and "arm.R" in T and "leg.L" in T and "leg.R" in T:
        hips = (V(T["leg.L"]["root"]) + V(T["leg.R"]["root"])) / 2
        chest = (V(T["arm.L"]["root"]) + V(T["arm.R"]["root"])) / 2
        out["spine"] = dict(part="spine", side="C", places=dict(upper=hips.lerp(chest, 0.7), lower=hips.lerp(chest, 0.25), joint=hips.lerp(chest, 0.5)),
                            truth=dict(root=hips, tip=chest, mid=None))
    else:
        out["spine"] = dict(part="spine", side="C", places=dict(upper=Vector((0, 0, 0.66 * H)), lower=Vector((0, 0, 0.52 * H)), joint=Vector((0, 0, 0.59 * H))), truth=None)
    return out


def view_for(S, name, side):
    H = S["height"]
    size = max(S["size"])
    if name == "front":
        return HV.MatView("front", Vector((0, 0, H / 2)), False)
    return HV.MatView("three_q_fr" if side != "R" else "three_q_fl", Vector((0, 0, H / 2)), True, dist=max(2.5, 2.5 * size))


def ray(S, view, side, pt):
    v = view_for(S, view, side)
    return v.ray_at(v.project(pt))


def judge(S, T, key, st):
    """the state against the truth of this target"""
    H = S["height"]
    tg = T[key]
    r = dict(found=st.get("kind") == "ok", adjust=bool(st.get("needs_adjust")), reason=(st.get("reason") or "")[:120])
    t = st.get("tube") or {}
    g = st.get("guess") or {}
    r.update(finder=str(t.get("finder", "")), guess=g.get("kind", ""), rule=(st.get("bias") or {}).get("rule", ""), turned=bool((st.get("bias") or {}).get("turned")),
             root_end=t.get("root_end", ""), why_adjust="; ".join((g.get("notes") or {}).get("reasons", [])) if isinstance(g.get("notes"), dict) else "")
    if not r["found"] or len(t.get("joints") or ()) < 2:
        r["outcome"] = "refused"
        r["found"] = False
        return r
    J = [V(j[1]) for j in t["joints"]]
    root, tip = J[0], J[-1]
    mid = J[1]
    if tg["part"] == "leg" and len(J) >= 3:
        tip = J[2]                      # hip, knee, ankle, then the foot bones
    r["joints"] = [[round(x, 4) for x in p] for p in J]
    tr = tg["truth"]
    if tr is None:
        # no ground truth: only what can be said from the shape: which side, and whether the root is the end nearer the trunk
        r["outcome"] = "no truth"
        if tg["part"] != "spine":
            trunk = Vector((0, root.y, root.z))
            r["side_ok"] = (root.x > 0) == (tg["side"] == "L") or abs(root.x) < 0.03 * H
            a, b = J[0], J[-1]
            up = (a - Vector((0, a.y, 0.6 * H))).length <= (b - Vector((0, b.y, 0.6 * H))).length
            r["way_up"] = bool(up)
        else:
            r["way_up"] = tip.z > root.z
        return r
    if tg["part"] == "spine":
        e_root, e_tip = abs(root.z - tr["root"].z) / H, abs(tip.z - tr["tip"].z) / H
        r.update(err_root=round(e_root, 3), err_tip=round(e_tip, 3), way_up=bool(tip.z > root.z))
        r["outcome"] = "swapped" if tip.z < root.z else ("right" if e_root <= 0.12 and e_tip <= 0.15 else "off")
        return r
    ttip = tr["tip"] if tr["tip"] is not None else tr["mid"] + (tr["mid"] - tr["root"])
    d = lambda a, b: (a - b).length / H
    e = dict(err_root=round(d(root, tr["root"]), 3), err_mid=round(d(mid, tr["mid"]), 3), err_tip=round(d(tip, ttip), 3) if tr["tip"] is not None else None)
    r.update(e)
    fwd = d(root, tr["root"]) + d(tip, ttip)
    bwd = d(tip, tr["root"]) + d(root, ttip)
    r["way_up"] = bool(fwd <= bwd)
    # another limb: the chain as a whole lies nearer to another limb of the truth than to the one dropped on
    mine = min(fwd, bwd)
    other = None
    for k2, t2 in T.items():
        if k2 == key or k2 == "spine" or not t2["truth"]:
            continue
        tr2 = t2["truth"]
        tip2 = tr2["tip"] if tr2["tip"] is not None else tr2["mid"] + (tr2["mid"] - tr2["root"])
        s = min(d(root, tr2["root"]) + d(tip, tip2), d(tip, tr2["root"]) + d(root, tip2))
        if s < mine - 0.05 and (other is None or s < other[0]):
            other = (s, k2)
    if other:
        r["outcome"] = "other limb"
        r["other"] = other[1]
    elif not r["way_up"]:
        r["outcome"] = "swapped"
    elif e["err_root"] <= 0.09 and e["err_mid"] <= 0.09 and (e["err_tip"] is None or e["err_tip"] <= 0.12):
        r["outcome"] = "right"
    else:
        r["outcome"] = "off"
    return r


def seg_dist(P, a, b):
    a, b = np.array(a), np.array(b)
    ab = b - a
    t = np.clip(((P - a) @ ab) / max(float(ab @ ab), 1e-12), 0.0, 1.0)
    return np.linalg.norm(P - (a + t[:, None] * ab), axis=1)


def vertex_sets(S, T, P):
    """from the truth: the vertices that clearly belong to each limb (its outer three quarters, within 7 % of the height), and the head"""
    H = S["height"]
    segs = {}
    for k, tg in T.items():
        tr = tg["truth"]
        if not tr or k == "spine":
            continue
        tip = tr["tip"] if tr["tip"] is not None else tr["mid"] + (tr["mid"] - tr["root"])
        a = tr["root"].lerp(tr["mid"], 0.5)
        segs[k] = np.minimum(seg_dist(P, a, tr["mid"]), seg_dist(P, tr["mid"], tip))
    if not segs:
        return {}, None
    D = np.stack(list(segs.values()))
    near = D.argmin(axis=0)
    sets = {k: (near == i) & (D[i] < 0.07 * H) for i, k in enumerate(segs)}
    head = None
    if "spine" in T and T["spine"]["truth"]:
        head = P[:, 2] > T["spine"]["truth"]["tip"].z + 0.09 * H
    return sets, head


def weights_check(body, sets, head, key, deform, rig_name):
    n = len(body.data.vertices)
    idx = {body.vertex_groups[b].index for b in deform if b in body.vertex_groups}
    w = np.zeros(n)
    for v in body.data.vertices:
        for g in v.groups:
            if g.group in idx:
                w[v.index] += g.weight
    out = {}
    if key in sets and sets[key].sum():
        out["limb_weighted"] = round(float((w[sets[key]] >= 0.5).mean()), 3)
        out["limb_unweighted"] = int((w[sets[key]] < 0.05).sum())
        others = [s for k, s in sets.items() if k != key]
        if others:
            o = np.logical_or.reduce(others) & ~sets[key]
            out["other_limbs_taken"] = round(float((w[o] > 0.2).mean()), 3) if o.sum() else 0.0
    if head is not None and head.sum() and key != "spine":
        out["head_taken"] = round(float((w[head] > 0.2).mean()), 3)
    return out


def make(S, key, place, view, sockets):
    T = S["_T"]
    tg = T[key]
    o, d = ray(S, view, tg["side"], tg["places"][place])
    d_ = defn_of(tg["part"])
    dg = bpy.context.evaluated_depsgraph_get()
    return drop.make_state(dg, bpy.context.scene, d_, d_["default"], o, d, sockets=sockets), d_


def counts():
    return dict(objects=len(bpy.data.objects), armatures=len(bpy.data.armatures), meshes=len(bpy.data.meshes), actions=len(bpy.data.actions))


def build_drop(S, T, key, scen, sets, head, rig):
    """one drop into the armature being edited (rig): state, then the release path. -> record"""
    rec = dict(id=S["id"], scen=scen, target=key)
    drop.DropSession().end()
    drop._guess_memo.clear()
    try:
        t0 = time.perf_counter()
        sockets = [s for s in drop.find_sockets(bpy.context.scene, defn_of(T[key]["part"])["plug"]) if s["armature"] == rig.name]
        st, d_ = make(S, key, "upper" if key != "spine" else "joint", "front", sockets)
        st["attach"] = None
        rec.update(judge(S, T, key, st))
        rec["find_ms"] = round((time.perf_counter() - t0) * 1000)
        if st.get("kind") != "ok":
            return rec
        if st.get("flat") is not None:
            rec["outcome"] = "read as flat"
            return rec
        t0 = time.perf_counter()
        drop.prepare_build(bpy.context, st)
        rep = drop.build_from_state(bpy.context, st, d_)
        rec["build_ms"] = round((time.perf_counter() - t0) * 1000)
        rec["bind_ms"] = round(((rep.get("bind") or {}).get("ms", 0)) + ((rep.get("weights") or {}).get("ms", 0)))
        rec["bind"] = (rep.get("bind") or {}).get("mode", "")[:40]
        rec["built"] = True
        rec["mode_after"] = bpy.context.mode
        bpy.ops.object.mode_set(mode='OBJECT')
        body = body_of(S)
        if rep.get("deform_bones") and rep.get("bind") is not None:
            rec["weights"] = weights_check(body, sets, head, key, rep["deform_bones"], rep["armature"])
        bpy.context.view_layer.objects.active = bpy.data.objects[rep["armature"]]
        bpy.ops.object.mode_set(mode='EDIT')
    except Exception as ex:
        rec["error"] = "%s: %s" % (type(ex).__name__, ex)
        rec["traceback"] = traceback.format_exc()[-1200:]
        rec["outcome"] = "error"
        try:
            if bpy.context.mode != 'EDIT_ARMATURE':
                bpy.context.view_layer.objects.active = rig
                bpy.ops.object.mode_set(mode='EDIT')
        except Exception:
            pass
    return rec


def add_armature():
    bpy.ops.bfa_rig.armature_assets_add()
    return bpy.context.edit_object


def hand_leg(S, T):
    """an ordinary armature with a leg made by hand (no kit data), the body bound to it: the hands-on case"""
    H = S["height"]
    tr = T["leg.L"]["truth"] if "leg.L" in T and T["leg.L"]["truth"] else None
    if tr is None:
        return None
    ankle = tr["tip"] if tr["tip"] is not None else tr["mid"] + (tr["mid"] - tr["root"])
    pts = [tr["root"], tr["mid"], ankle, ankle + Vector((0, -0.08 * H, 0))]
    arm = bpy.data.armatures.new("hand_made")
    rig = bpy.data.objects.new("hand_made", arm)
    bpy.context.scene.collection.objects.link(rig)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    prev = None
    for n, a, b in zip(("thigh.L", "shin.L", "foot.L"), pts, pts[1:]):
        e = arm.edit_bones.new(n)
        e.head, e.tail = a, b
        e.parent = prev
        prev = e
    bpy.ops.object.mode_set(mode='OBJECT')
    body = body_of(S)
    body.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    body.select_set(False)
    bpy.ops.object.mode_set(mode='EDIT')
    return rig


