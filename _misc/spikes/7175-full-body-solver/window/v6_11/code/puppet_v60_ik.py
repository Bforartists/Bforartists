"""V60: the IK based methods. M1 the rig's own IK (switching FK -> IK by itself), M2 a native IK holder (Empty in the collection `Puppet Contacts` + IK constraint with keyed influence + ordinary pose keys at the range
ends from the puppet's solve), M2-long for chains of 4+ bones (two prototypes: "a" Spline IK on a curve whose few control points are hooks, "b" plain IK over the whole chain with per-bone IK stiffness).
Everything the tool adds is recorded in the armature object's ID property (puppet_v60.STATE_KEY) and taken back exactly when the contact goes."""
import re, json, math
import numpy as np
import bpy
import puppet_v57 as V57
import puppet_v60 as V60
from puppet_v60 import SLOTS, TOL_V, rec_key

COLL = "Puppet Contacts"; CON_IK = "Puppet Contact IK"; CON_SP = "Puppet Contact Spline"
STIFF = [0.0]                        # M2-long "b": IK stiffness of the chain bones (tuned by the measurement)
LONG_ITER = 500


# ======================================================================================================================================================
# which method
# ======================================================================================================================================================
def chain_bones(E, c, others=()):
    """bones from the tip bone toward the root, up to: the chain start, a branching bone, the bone of another contact's joint, the limb's own length (hand / foot: 2)"""
    core = E.core; R = core.R; S = R.S; jn = c["jn"]; j = S.idx[jn]; tip = V57.tip_bone(R, j)
    if tip is None: return None, []
    held = set()
    for o in others:
        if o["jn"] != jn and o["jn"] in S.idx and o["kind"] in ("loc", "rot"):
            t_ = V57.tip_bone(R, S.idx[o["jn"]])
            if t_: held.add(t_)
    cap = 99
    for lm in R.limbs.values():
        if jn in lm["joints"][2:3]: cap = 2          # a hand or a foot: its limb (2 bones: forearm / shin + hand / foot)
        elif jn in lm["joints"][1:2]: cap = 2
    chain = [tip]; b = R.bones[tip]
    while len(chain) < min(cap, 40):
        p = b.parent
        if p is None or b.name in held or len(p.children) > 1: break
        chain.append(p.name); b = p
    return tip, chain


def other_ik(R, chain, mine=()):
    """a bone of the chain (or a bone whose chain would include it) already has an IK constraint that is not ours"""
    for bn in chain:
        for k in R.pb[bn].constraints:
            if k.type in ('IK', 'SPLINE_IK') and not k.name.startswith(CON_IK) and not k.name.startswith(CON_SP): return True
    return False


def choose(E, c):
    core = E.core; R = core.R; jn = c["jn"]
    ln = V57.ik_limb_of(core, jn)
    if ln is not None and limb_usable(R, ln): return "RIG_IK"
    if V57.holders_blocked(core) is not None: return "KEYS"
    others = [o for o in E.holding() if o["jn"] != jn]
    tip, chain = chain_bones(E, c, others)
    if tip is None or other_ik(R, chain): return "KEYS"
    # chain overlap with the chain of another holder contact (the one with the smaller joint name keeps it)
    for o in others:
        if o["kind"] != "loc": continue
        t2, ch2 = chain_bones(E, o, [x for x in others if x is not o] + [c])
        if t2 is not None and set(ch2) & set(chain) and o["jn"] < jn and not (V60.FORCE_METHOD[0] is not None): return "KEYS"
    return "HOLDER_LONG" if len(chain) >= 4 else "HOLDER"


def limb_usable(R, ln):
    lm = R.limbs[ln]; ikd = lm.get("ik") or {}
    return bool(ikd.get("target") and lm.get("switch"))


# ======================================================================================================================================================
# records
# ======================================================================================================================================================
def mute_holders(core, on):
    """the tool's own IK constraints are switched off while the puppet solves / drags (they would pull against it) and on again after"""
    E = core.contacts; R = core.R; n = 0
    st = E.load()
    for rk, r in st["rec"].items():
        for bn, cn in r.get("cons", []):
            pb = R.pb.get(bn)
            if pb is not None and cn in pb.constraints and pb.constraints[cn].mute != bool(on): pb.constraints[cn].mute = bool(on); n += 1
    if n: R.ob.update_tag(); R.vl.update()
    return n


def mute_all(ctx, on): return mute_holders(ctx.core, on)


def _remove_fcurve_by_path(ob, dps):
    n = 0
    for fc, ow in V57.all_fcurves(ob):
        if fc.data_path in dps:
            try: ow.remove(fc); n += 1
            except Exception: pass
    return n


def take_back_record(ctx, st, rk):
    """exactly what the tool added for this contact goes: constraints, their influence curves, the Empty(s), curve, IK stiffness back to the values the rig had. Returns True when there was a record"""
    r = st["rec"].pop(rk, None)
    if r is None: return False
    R = ctx.R; ob = R.ob
    _remove_fcurve_by_path(ob, set(r.get("curves", [])))
    for bn, cn in r.get("cons", []):
        pb = R.pb.get(bn)
        if pb is not None and cn in pb.constraints: pb.constraints.remove(pb.constraints[cn])
    for bn, v in r.get("stiff", {}).items():
        pb = R.pb.get(bn)
        if pb is not None: pb.ik_stiffness_x, pb.ik_stiffness_y, pb.ik_stiffness_z = v
    for nm in r.get("objects", []):
        o = bpy.data.objects.get(nm)
        if o is not None:
            act = o.animation_data.action if o.animation_data else None; data = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if act is not None and act.users == 0: bpy.data.actions.remove(act)
            if data is not None and getattr(data, "users", 1) == 0:
                try: bpy.data.curves.remove(data)
                except Exception: pass
    for nm in r.get("actions", []):
        a = bpy.data.actions.get(nm)
        if a is not None and a.users == 0: bpy.data.actions.remove(a)
    cl = bpy.data.collections.get(COLL)
    if cl is not None and st.get("coll_created") and not cl.objects: bpy.data.collections.remove(cl); st["coll_created"] = False
    R.vl.update(); return True


def remove_record(ctx, st, rk):
    """the contact is gone: its record, and the generated keys inside its old span, go"""
    r = st["rec"].get(rk)
    if r is not None:
        import puppet_v60_build as B
        B.take_out_generated(ctx, r["a"] - 1, (r["e"] if r.get("e") is not None else r["a"]) + 1)
        if r.get("method") == "LAYER":
            import puppet_v60_layer as LAY
            LAY.clear_range(ctx, r["a"] - 1, (r["e"] if r.get("e") is not None else r["a"]) + 1 + max(LAY.EASE[0], r.get("rel", 0)))   # V611 (B1b): the removed contact's keys by the length it was baked with
    return take_back_record(ctx, st, rk)


def remove_all_records(core):
    """tests / 'remove everything the tool built': used by the tests only"""
    import puppet_v60_build as B
    E = core.contacts; st = E.load(); ctx = B.make_ctx(core, bpy.context.scene.frame_current, [], [], [])
    for rk in list(st["rec"]): remove_record(ctx, st, rk)
    E.save(st)


# ======================================================================================================================================================
# writing keys
# ======================================================================================================================================================
def _user_key_at(fc, f):
    for q in fc.keyframe_points:
        if abs(q.co.x - f) < 1e-3 and q.type != 'GENERATED': return q
    return None


def end_keys(ctx, k, frames, only=None):
    """GENERATED keys at the given frames from the puppet's solve (pins of all contacts held), on the channels that must change and have no key of the animator's there. Returns the number of keys"""
    import puppet_v60_build as B
    n = 0; R = ctx.R
    for f in frames:
        r = B.solve_at(ctx, float(f))
        if r is None: continue
        for ctrl in ctx.controls:
            if only is not None and ctrl not in only: continue
            for slot in (0, {"QUATERNION": 1, "AXIS_ANGLE": 3}.get(R.pb[ctrl].rotation_mode, 2), 4):
                v = B.cont_value(r["snap"][ctrl][slot], r["base"][ctrl][slot], slot); b = np.asarray(r["base"][ctrl][slot], float)
                if np.abs(v - b).max() <= TOL_V: continue
                dp = 'pose.bones["%s"].%s' % (ctrl, SLOTS[slot])
                for i in range(len(v)):
                    fc, fresh = B.get_curve(ctx, dp, i, ctrl)
                    if fresh and len(fc.keyframe_points) == 0:
                        for af in (k["a"] - 1, (k["e"] if k["e"] is not None else k["a"]) + 1): fc.keyframe_points.insert(af, float(ctx.static[ctrl][slot][i]), options={'FAST'}, keyframe_type='GENERATED')
                    if _user_key_at(fc, f) is not None: continue
                    fc.keyframe_points.insert(f, float(v[i]), options={'FAST'}, keyframe_type='GENERATED'); n += 1; fc.update()
    return n


def key_influence(R, bone, cname, k, cap_frame):
    """influence 0 on the frame before the contact, 1 from its first to its last held frame, 0 on the first free frame (linear ramps of one frame: the in and out are eased by the end keys that equal the IK pose)"""
    pb = R.pb[bone]; con = pb.constraints[cname]; dp = 'pose.bones["%s"].constraints["%s"].influence' % (bone, cname); a, e, b = k["a"], k["e"], k["b"]; sc = bpy.context.scene
    # V60b (item 8 retime): constant steps, no ramps: 0 on the frame before the contact, 1 from its first frame, 0 from the off key. The seen pose is keyed on both switch frames (key_seen_pose), so FK and IK agree there and nothing pops;
    # and when the animator moves the contact keys in the Dope Sheet, each influence key moves with its neighbour (a ramp key on the last held frame stayed behind)
    pts = [(a - 1, 0.0), (a, 1.0)]
    if b is not None: pts.append((b, 0.0))
    for f, v in pts:
        con.influence = v; con.keyframe_insert("influence", frame=f, group=bone, keytype='GENERATED')
    for fc, _ in V57.all_fcurves(R.ob):
        if fc.data_path == dp:
            for q in fc.keyframe_points: q.interpolation = 'CONSTANT'
            fc.update()
    con.influence = 1.0
    return dp


def get_collection(st):
    cl = bpy.data.collections.get(COLL)
    if cl is None:
        cl = bpy.data.collections.new(COLL); bpy.context.scene.collection.children.link(cl); st["coll_created"] = True
    return cl


# ======================================================================================================================================================
# M2: plain IK holder, long chains (b)
# ======================================================================================================================================================
def build_holder(ctx, st, k, style):
    E, R = ctx.E, ctx.R; jn = k["jn"]; others = [o for o in ctx.cons if o["jn"] != jn]
    tip, chain = chain_bones(E, k, others)
    if tip is None or other_ik(R, chain): raise RuntimeError("no holder possible: " + ("no bone ends at the joint" if tip is None else "the bones already have an IK constraint"))
    n = len(chain); rk = rec_key(k); name = "%s %d" % (CON_IK, k["a"]); pl = E.plants[k.key()]["loc"]
    cl = get_collection(st)
    e = bpy.data.objects.new("PuppetContact_%s_%d" % (jn.replace(":", "_"), k["a"]), None); e.empty_display_type = 'SPHERE'; e.empty_display_size = 0.03 * R.height_world; cl.objects.link(e); e.location = tuple(R.to_world(pl))
    pbn = R.pb[tip]; con = pbn.constraints.new('IK'); con.name = name; con.target = e; con.chain_count = n; con.use_tail = True; con.use_stretch = False
    rec = dict(jn=jn, kind=k["kind"], a=k["a"], b=k["b"], e=k["e"], method="HOLDER_LONG" if style.startswith("long") else "HOLDER", empty=e.name, objects=[e.name], cons=[[tip, name]], chain=chain, curves=[], stiff={}, style=style)
    if style == "long_b":
        con.iterations = LONG_ITER
        for bn in chain:
            pb = R.pb[bn]; rec["stiff"][bn] = [pb.ik_stiffness_x, pb.ik_stiffness_y, pb.ik_stiffness_z]
            pb.ik_stiffness_x = pb.ik_stiffness_y = pb.ik_stiffness_z = STIFF[0]
    else: con.iterations = 100
    rec["curves"].append(key_influence(R, tip, name, k, None))
    st["rec"][rk] = rec
    nk = end_keys(ctx, k, [k["a"]])   # V60b: the seen pose at a is keyed by the switch itself (key_seen_pose); the end key at the last held frame is not needed any more
    R.vl.update(); return dict(style=style, chain=n, end_keys=nk, tip=tip)


def build(ctx, st, m, cons):
    """build the contacts of one method. A contact whose method cannot be built is held by M3 instead (reported)"""
    import puppet_v60_build as B
    E = ctx.E; out = dict(contacts=[], failed=[]); fall = []
    for k in cons:
        if k["kind"] != "loc": fall.append(k); continue
        try:
            if m == "RIG_IK": info = build_m1(ctx, st, k)
            elif m == "HOLDER_LONG" and V60.M2_LONG[0] == "a": info = build_long_a(ctx, st, k)
            else: info = build_holder(ctx, st, k, "long_b" if m == "HOLDER_LONG" else "plain")
            out["contacts"].append((k["jn"], k["a"], info))
        except Exception as ex:
            import traceback; traceback.print_exc()
            out["failed"].append((k["jn"], k["a"], repr(ex))); take_back_record(ctx, st, rec_key(k)); fall.append(k)
    if fall:
        for k in fall: E.methods[k.key()] = "KEYS"
        out["fallback_m3"] = B.build_m3(ctx, fall)
    for k in cons:
        if E.methods.get(k.key()) != "KEYS":
            B_, _ = B, 0
    # measure with the constraints working
    mute_all(ctx, False)
    try:
        out["hold_mm"] = {}
        for k in cons:
            if E.methods.get(k.key()) == "KEYS" or k["kind"] != "loc": continue
            frames = [k["a"] + 0.5 * i for i in range(0, 2 * (k["e"] - k["a"]) + 1)]
            w, f = E.distance_to_plant(k, frames); out["hold_mm"][k["jn"]] = (w, f)
    finally: mute_all(ctx, True)
    return out


def build_m1(ctx, st, k):
    """# V60b (P2): M1, the IK-start case: the limb is in IK on every held frame; the rig's own IK control (and pole) get GENERATED keys from the puppet's solve at the first and the last held frame, the first one CONSTANT, so the control stands still in between.
    A limb that is in FK on a held frame is NOT switched yet (the automatic FK -> IK switch with the snaps is not built): raises, the contact falls to the next method"""
    import puppet_v60_build as B
    E, R, core = ctx.E, ctx.R, ctx.core; ln = V57.ik_limb_of(core, k["jn"])
    if ln is None: raise RuntimeError("the map knows no IK control for this joint")
    for f in range(k["a"], k["e"] + 1):
        B.set_time(ctx, float(f)); R.vl.update()
        if R.limb_mode_found(ln) != "ik": raise RuntimeError("the limb is in FK on frame %d: the automatic FK -> IK switch is not built" % f)
    lm = R.limbs[ln]; ctrl = lm["ik"]["target"]["control"]; pole = ((lm["ik"].get("pole") or {}).get("control"))
    only = {c for c in (ctrl, pole) if c}
    nk = end_keys(ctx, k, sorted({k["a"], k["e"]}), only=only)
    for fc, _ in V57.all_fcurves(R.ob):
        m = V60.RE_CH.match(fc.data_path)
        if m and m.group(1) in only:
            for q in fc.keyframe_points:
                if abs(q.co.x - k["a"]) < 1e-3 and q.type == 'GENERATED': q.interpolation = 'CONSTANT'
            fc.update()
    st["rec"][rec_key(k)] = dict(jn=k["jn"], kind=k["kind"], a=k["a"], b=k["b"], e=k["e"], method="RIG_IK", cons=[], objects=[], curves=[])
    return dict(style="rig_ik", control=ctrl, pole=pole, end_keys=nk)
def build_long_a(ctx, st, k): raise RuntimeError("M2-long (a) is not built yet")
