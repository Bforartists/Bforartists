"""Q3: derive deform joint -> control (and the IK/FK switch, IK targets, poles, the translate control) by following the rig's own constraints and drivers. Generic: no bone names are known in advance.
Then compare with the hand map. usage: bforartists -b <copy.blend> --python derive_map.py -- <hand map json> <out json>"""
import bpy, sys, json, re
hand_path, out_path = sys.argv[sys.argv.index("--") + 1:][:2]
H = json.load(open(hand_path))
rig = bpy.data.objects[H["armature"]]  # the only thing taken from the hand map: which armature (the file has one)
arm = rig.data; pb = rig.pose.bones
COPY = {"COPY_TRANSFORMS": "rot+loc", "COPY_ROTATION": "rot", "COPY_LOCATION": "loc", "CHILD_OF": "rot+loc"}
drv = {}
if rig.animation_data:
    for fc in rig.animation_data.drivers:
        m = re.match(r'pose\.bones\["(.+?)"\]\.constraints\["(.+?)"\]\.influence', fc.data_path)
        if m:
            vs = [(t.id.name if t.id else None, t.data_path) for v in fc.driver.variables for t in v.targets]
            drv[(m.group(1), m.group(2))] = dict(expr=fc.driver.expression, type=fc.driver.type, targets=vs, mods=[md.type for md in fc.modifiers], kp=[tuple(k.co) for k in fc.keyframe_points])
def is_control(b): return pb[b].custom_shape is not None
def cons(b): return [c for c in pb[b].constraints if not c.mute]
deform = [b.name for b in arm.bones if b.use_deform]
def follow(b, depth=0, seen=None):
    """leaf sources of bone b: bones with a custom shape reached through copy constraints (or the IK constraint of a mechanism bone). returns list of dicts"""
    seen = seen or set(); out = []
    if b in seen or depth > 8: return out
    seen.add(b)
    for c in cons(b):
        if c.type in COPY and getattr(c, "target", None) == rig and c.subtarget:
            sub = c.subtarget; d = drv.get((b, c.name))
            leaf = dict(via=b, con=c.name, kind=COPY[c.type], target=sub, infl=round(c.influence, 3), driver=d, control=is_control(sub))
            if is_control(sub): out.append(leaf)
            else:
                inner = follow(sub, depth + 1, seen)
                if inner:
                    for x in inner: x = dict(x); x.setdefault("route", []).insert(0, (b, c.name, sub, d)); out.append(x)
                else: leaf["mechanism"] = True; out.append(leaf)
        elif c.type == "IK" and getattr(c, "target", None) == rig:
            out.append(dict(via=b, con=c.name, kind="ik", target=c.subtarget, pole=c.pole_subtarget or None, chain_count=c.chain_count, control=is_control(c.subtarget)))
    if not out and depth > 0:
        # an unconstrained mechanism bone: its parent chain up to the first control (a helper parented to a control)
        p = arm.bones[b].parent
        while p is not None and not is_control(p.name): p = p.parent
        if p is not None: out.append(dict(via=b, kind="parent", target=p.name, control=True))
    return out
res = {}
for b in deform:
    res[b] = follow(b)
# per deform bone. Rule (generic): a copy constraint whose influence is driven by a custom property is the FK route (that property is the IK/FK switch; the FK value is the one that
# makes the driven influence 1). The undriven copy constraint before it is the IK route: its mechanism bone sits in an IK chain (an IK constraint on it or on a child within chain_count),
# whose target and pole are followed to their controls. A bone with one undriven copy route has one control (spine, neck, head, clavicles, the pelvis via its helper).
def ctrl_of(b):  # the bone itself if it is a control, else the first control among its parents (a helper parented to a control)
    while b is not None and not is_control(b): b = arm.bones[b].parent.name if arm.bones[b].parent else None
    return b
def ik_chain_of(b):  # IK constraint that moves mechanism bone b: on b or on a descendant whose chain_count reaches b
    for d in [b] + [c.name for c in arm.bones[b].children_recursive]:
        for c in cons(d):
            if c.type == "IK":
                n, q = c.chain_count or 99, arm.bones[d]; chain = []
                while q is not None and len(chain) < n: chain.append(q.name); q = q.parent
                if b in chain: return c
    return None
def drv_val(expr, v):
    try: return float(eval(expr, {"__builtins__": {}}, {"var": v}))
    except Exception: return None
derived = dict(fk={}, ik_route={}, switch={}, ik_target={}, ik_pole={}, translate=None)
for b, leaves in res.items():
    driven = [x for x in leaves if x.get("driver") or any(c[3] for c in x.get("route", []))]
    plain = [x for x in leaves if x not in driven]
    for x in driven:
        d = x.get("driver") or next(c[3] for c in x.get("route", []) if c[3])
        m = re.match(r'pose\.bones\["(.+?)"\]\["(.+?)"\]', d["targets"][0][1] if d["targets"] else "")
        fkv = 1.0 if drv_val(d["expr"], 1.0) == 1.0 else (0.0 if drv_val(d["expr"], 0.0) == 1.0 else None)
        if m: derived["switch"].setdefault(m.group(1) + "|" + m.group(2), dict(bone=m.group(1), prop=m.group(2), fk=fkv, ik=(None if fkv is None else 1.0 - fkv), deform=[]))["deform"].append(b)
        derived["fk"][b] = ctrl_of(x["target"])
    for x in plain:
        mech = x["route"][0][2] if x.get("route") else x["target"]
        ik = ik_chain_of(mech) if mech in pb else None
        if driven and ik is not None:
            derived["ik_route"][b] = mech; derived["ik_target"][b] = ctrl_of(ik.subtarget); derived["ik_pole"][b] = ctrl_of(ik.pole_subtarget) if ik.pole_subtarget else None
        elif driven and x.get("control"):
            derived["ik_route"][b] = x["target"]          # an IK-side control copied directly (the IK hand, the IK toe): the IK route's extra control
        elif not driven:
            derived["fk"][b] = ctrl_of(x["target"]) if x.get("kind") != "parent" else x["target"]
# translate: the control above the pelvis control, below the root-most control (the master)
roots = [b for b in deform if arm.bones[b].parent is None or arm.bones[b].parent.name not in deform]
for b in roots:
    c = derived["fk"].get(b); chain = []
    p = arm.bones[c].parent if c else None
    while p is not None:
        if is_control(p.name): chain.append(p.name)
        p = p.parent
    derived["translate_candidates"] = chain; derived["translate"] = chain[0] if len(chain) >= 2 else None
sw = derived["switch"]
# compare with the hand map
hj = H["joints"]; hand_fk = {hj[j]["bone"]: e["control"] for j, e in H["fk"].items() if j in hj}
cmp = []
for bone, ctrl in hand_fk.items():
    d = derived["fk"].get(bone); cmp.append(dict(deform=bone, hand=ctrl, derived=d, ok=(d == ctrl)))
hand_ik = {}
for ln, lm in H["limbs"].items():
    hand_ik[ln] = dict(switch=(lm["switch"]["bone"], lm["switch"]["prop"], lm["switch"]["fk"]), target=lm["ik"]["target"]["control"], pole=lm["ik"]["pole"]["control"], extra=lm["ik"].get("extra"))
out = dict(deform_bones=len(deform), deform_parents={b: (arm.bones[b].parent.name if arm.bones[b].parent else None) for b in deform},
           leaves={b: [{k: v for k, v in x.items() if k != "driver"} | ({"driver_expr": x["driver"]["expr"], "driver_targets": x["driver"]["targets"]} if x.get("driver") else {}) for x in L] for b, L in res.items()},
           derived=derived, compare_fk=cmp, n_fk_hand=len(hand_fk), n_fk_ok=sum(1 for c in cmp if c["ok"]), hand_translate=H["translate"]["control"], hand_ik=hand_ik)
json.dump(out, open(out_path, "w"), indent=1, default=lambda o: sorted(o) if isinstance(o, set) else str(o))
print("FK controls right: %d of %d" % (out["n_fk_ok"], len(hand_fk)))
for c in cmp:
    if not c["ok"]: print("  MISS", c)
print("translate derived", derived["translate"], "hand", H["translate"]["control"], "chain", derived.get("translate_candidates"))
print("switch", {k: (v["fk"], v["ik"], len(v["deform"])) for k, v in sw.items()})
print("ik route extra", {k: v for k, v in derived["ik_route"].items()})
print("ik targets", derived["ik_target"]); print("ik poles", derived["ik_pole"])
print("hand ik", hand_ik)
print("deform parents", out["deform_parents"])
