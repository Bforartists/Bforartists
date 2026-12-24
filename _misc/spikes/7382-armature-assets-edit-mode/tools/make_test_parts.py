# SPDX-License-Identifier: GPL-2.0-or-later
"""Makes the four test parts of #7324 as plain armatures, in hand-made style (no recipes), each in its own .blend in ../blend:
  test_part_arm.blend    an FK/IK arm: deform chain, IK target, pole, a twist bone, a bone that spans the wrist, a Stretch To and a Limit Distance bone, one driver, custom shapes, colours,
                         custom properties, bone collections, and the #7179 rig description tags. Made straight in a T pose (the common way): the bend plane comes from the pole.
  test_part_tail.blend   six bones in a curve with an IK constraint and a Damped Track helper
  test_part_torso.blend  hips, two spine bones, chest; two short socket bones at the shoulders
  test_part_leg_rigify.blend  the left leg cut from the Rigify test rig copy (needs ../blend/rigify_biped_light.blend)
Run: bforartists -b --factory-startup --python make_test_parts.py [-- arm tail torso leg]   (default: all four). Plain Python in Blender, no GPU."""
import bpy, os, sys, json, math, re
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, W)
import bfa_rigging
from bfa_rigging import build as build_part, contract as C, refit
BLEND = os.path.join(W, "blend")
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
which = args or ["arm", "tail", "torso", "leg"]


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def shape(name, kind="circle"):
    me = bpy.data.meshes.new(name)
    if kind == "circle":
        n = 16
        vs = [(math.cos(2 * math.pi * i / n) * 0.5, 0, math.sin(2 * math.pi * i / n) * 0.5) for i in range(n)]
        me.from_pydata(vs, [(i, (i + 1) % n) for i in range(n)], [])
    elif kind == "box":
        vs = [(x, y, z) for x in (-0.5, 0.5) for y in (0, 1) for z in (-0.5, 0.5)]
        ed = [(0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7)]
        me.from_pydata(vs, ed, [])
    else:
        vs = [(0.5, 0, 0), (-0.5, 0, 0), (0, 0.5, 0), (0, -0.5, 0), (0, 0, 0.5), (0, 0, -0.5)]
        me.from_pydata(vs, [(0, 2), (2, 1), (1, 3), (3, 0), (0, 4), (4, 1), (1, 5), (5, 0), (2, 4), (4, 3), (3, 5), (5, 2)], [])
    return bpy.data.objects.new(name, me)          # never linked into a scene: custom shapes live as data


def make_rig(name, loc=(0, 0, 0)):
    arm = bpy.data.armatures.new(name)
    rig = bpy.data.objects.new(name, arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    rig.location = loc
    return rig, arm


def edit_bones(rig, specs):
    """specs: name -> (head, tail, parent, dict(deform, coll, roll_z, connect)); roll_z: the direction the bone's Z axis should point to"""
    bpy.ops.object.mode_set(mode='EDIT')
    eb = rig.data.edit_bones
    for n, (h, t, par, o) in specs.items():
        e = eb.new(n)
        e.head, e.tail = Vector(h), Vector(t)
        if o.get("z"):
            e.align_roll(Vector(o["z"]))
        e.use_deform = bool(o.get("deform"))
    for n, (h, t, par, o) in specs.items():
        if par:
            eb[n].parent = eb[par]
            eb[n].use_connect = bool(o.get("connect"))
    bpy.ops.object.mode_set(mode='OBJECT')
    cols = {}
    for n, (h, t, par, o) in specs.items():
        cn = o.get("coll")
        if cn:
            if cn not in cols:
                cols[cn] = rig.data.collections.new(cn)
            cols[cn].assign(rig.data.bones[n])
    return cols


def make_arm():
    fresh()
    rig, arm = make_rig("Arm FKIK")
    S = (0.20, 0.0, 1.40)
    E = (0.48, 0.012, 1.40)           # a slight bend: below the straight limit (3 %), so the pole decides the plane
    Wr = (0.74, 0.0, 1.40)
    T = (0.84, 0.0, 1.40)
    mid = lambda a, b: tuple((x + y) / 2 for x, y in zip(a, b))
    up = (0, -1, 0)          # the bones' Z axis points to the front, so their X axis is -Z: the same hinge as a recipe arm, and the elbow flexes inside the IK limit 0..160 degrees
    pole = (E[0], E[1] + 0.30, E[2])
    sp = {
        "fk_upper.L": (S, E, None, dict(coll="FK", z=up)), "fk_fore.L": (E, Wr, "fk_upper.L", dict(coll="FK", z=up, connect=True)), "fk_hand.L": (Wr, T, "fk_fore.L", dict(coll="FK", z=up, connect=True)),
        "ik_upper.L": (S, E, None, dict(coll="MCH", z=up)), "ik_fore.L": (E, Wr, "ik_upper.L", dict(coll="MCH", z=up, connect=True)), "ik_hand_m.L": (Wr, T, "ik_fore.L", dict(coll="MCH", z=up, connect=True)),
        "ik_hand.L": (Wr, T, None, dict(coll="IK", z=up)), "pole.L": (pole, (pole[0], pole[1], pole[2] + 0.05), None, dict(coll="IK", z=up)),
        "DEF-upper.L": (S, E, None, dict(deform=True, coll="DEF", z=up)), "DEF-fore.L": (E, Wr, "DEF-upper.L", dict(deform=True, coll="DEF", z=up, connect=True)),
        "DEF-hand.L": (Wr, T, "DEF-fore.L", dict(deform=True, coll="DEF", z=up, connect=True)),
        "DEF-fore_twist.L": (mid(E, Wr), Wr, "DEF-fore.L", dict(deform=True, coll="DEF", z=up)),
        "span.L": (mid(E, Wr), mid(Wr, T), "DEF-fore.L", dict(coll="MCH", z=up)),                       # a bone across the wrist: head in the forearm, tail in the hand
        "stretch.L": (E, Wr, "ik_upper.L", dict(coll="MCH", z=up)), "clamp.L": ((S[0], S[1], S[2] + 0.05), (S[0], S[1], S[2] + 0.12), "fk_upper.L", dict(coll="MCH", z=up)),
    }
    cols = edit_bones(rig, sp)
    cols["FK"].is_visible, cols["IK"].is_visible, cols["MCH"].is_visible = True, True, False
    pb = rig.pose.bones
    # constraints
    ik = pb["ik_fore.L"].constraints.new('IK')
    ik.target, ik.subtarget, ik.pole_target, ik.pole_subtarget = rig, "ik_hand.L", rig, "pole.L"
    ik.chain_count, ik.use_tail, ik.use_stretch, ik.iterations = 2, True, False, 500
    pb["ik_fore.L"].lock_ik_y = pb["ik_fore.L"].lock_ik_z = True
    pb["ik_fore.L"].use_ik_limit_x, pb["ik_fore.L"].ik_min_x, pb["ik_fore.L"].ik_max_x = True, 0.0, math.radians(160)
    pb["ik_upper.L"].ik_stretch = pb["ik_fore.L"].ik_stretch = 0.1
    cr = pb["ik_hand_m.L"].constraints.new('COPY_ROTATION')
    cr.target, cr.subtarget, cr.target_space, cr.owner_space, cr.name = rig, "ik_hand.L", 'WORLD', 'WORLD', "hand_follows_target"
    for d, f, i in (("DEF-upper.L", "fk_upper.L", "ik_upper.L"), ("DEF-fore.L", "fk_fore.L", "ik_fore.L"), ("DEF-hand.L", "fk_hand.L", "ik_hand_m.L")):
        c1 = pb[d].constraints.new('COPY_TRANSFORMS'); c1.target, c1.subtarget, c1.name = rig, f, "FK"
        c2 = pb[d].constraints.new('COPY_TRANSFORMS'); c2.target, c2.subtarget, c2.name = rig, i, "IKFK"
    tw = pb["DEF-fore_twist.L"].constraints.new('COPY_ROTATION')
    tw.target, tw.subtarget, tw.use_x, tw.use_z, tw.target_space, tw.owner_space, tw.mix_mode, tw.influence, tw.name = rig, "DEF-hand.L", False, False, 'LOCAL', 'LOCAL', 'ADD', 0.5, "twist"
    st = pb["stretch.L"].constraints.new('STRETCH_TO')
    st.target, st.subtarget, st.name = rig, "ik_hand.L", "stretch"
    st.rest_length = arm.bones["stretch.L"].length
    ld = pb["clamp.L"].constraints.new('LIMIT_DISTANCE')
    ld.target, ld.subtarget, ld.name = rig, "ik_hand.L", "clamp"
    ld.distance = (Vector(arm.bones["clamp.L"].head_local) - Vector(arm.bones["ik_hand.L"].head_local)).length
    # custom property, driver, shapes, colours
    pb["ik_hand.L"]["ik"] = 1.0
    pb["ik_hand.L"].id_properties_ui("ik").update(min=0.0, max=1.0, description="IK/FK slider, 1 = IK, 0 = FK", default=1.0)
    pb["fk_upper.L"]["note"] = "hand made"
    for d in ("DEF-upper.L", "DEF-fore.L", "DEF-hand.L"):
        fc = rig.driver_add('pose.bones["%s"].constraints["IKFK"].influence' % d)
        dr = fc.driver
        dr.type = 'SUM'
        var = dr.variables.new()
        var.name, var.type = "v", 'SINGLE_PROP'
        var.targets[0].id = rig
        var.targets[0].data_path = 'pose.bones["ik_hand.L"]["ik"]'
    circle, box, sph = shape("WGT-circle", "circle"), shape("WGT-box", "box"), shape("WGT-sphere", "sphere")
    for n in ("fk_upper.L", "fk_fore.L", "fk_hand.L"):
        pb[n].custom_shape = circle
        pb[n].color.palette = 'THEME03'
    pb["ik_hand.L"].custom_shape = box
    pb["ik_hand.L"].use_custom_shape_bone_size = False
    pb["ik_hand.L"].custom_shape_scale_xyz = (0.2, 0.2, 0.2)
    pb["ik_hand.L"].color.palette = 'THEME01'
    pb["pole.L"].custom_shape = sph
    pb["pole.L"].color.palette = 'THEME01'
    # the rig description (#7179): the same data a recipe-built arm carries, written with the kit's own function
    arm["bfa_rig_version"], arm["bfa_rig_prov"], arm["bfa_rig_source"] = 1, "hand", "hand"
    D = dict(kind="arm", side="L", collection="Arm.L", pin="ik_hand.L", switch=dict(bone="ik_hand.L", path='["ik"]', fk=0.0, reset=1.0), plug="limb_root", controls=[
        dict(bone="fk_upper.L", joint="shoulder", deform="DEF-upper.L", index=0, takes="rot", mode="fk", role="joint"),
        dict(bone="fk_fore.L", joint="elbow", deform="DEF-fore.L", index=1, takes="rot", mode="fk", role="joint"),
        dict(bone="fk_hand.L", joint="wrist", deform="DEF-hand.L", index=2, takes="rot", mode="fk", role="joint"),
        dict(bone="ik_hand.L", joint="wrist", deform="DEF-hand.L", index=2, takes="both", mode="ik", role="joint", ik_target="ik_hand_m.L"),
        dict(bone="pole.L", joint="elbow", deform="DEF-fore.L", index=1, takes="loc", mode="ik", role="pole")])
    build_part.write_description(arm, dict(description=D, sockets_out=[]), "driver", seed=7324)
    bpy.context.view_layer.update()
    # the contract by the first guess, then the extras the artist would add
    c = C.guess_from_armature(rig, "Hand-built arm")
    c["label"], c["kind"] = "Hand arm", "arm"
    c["id"] = c["variants"][0]["id"] = "hand_arm"
    c["variants"][0]["label"] = "Hand-built arm"
    c["builder"]["payload"] = dict(description=refit.describe_source(rig))
    c["plug"] = dict(joint=c["variants"][0]["joints"][0]["id"], accepts=["limb_root"])
    C.write(rig, c)
    out = os.path.join(BLEND, "test_part_arm.blend")
    bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
    print("MADE", out, [j["id"] for j in c["variants"][0]["joints"]], c["kind"])


def make_tail():
    fresh()
    rig, arm = make_rig("Tail Six")
    pts = [(0, 0.10, 1.00)]
    ang = 0.0
    for i in range(6):                 # six bones of 0.15 m curving down in the Y/Z plane
        ang += math.radians(14)
        p = pts[-1]
        pts.append((0.0, p[1] + 0.15 * math.cos(ang), p[2] - 0.15 * math.sin(ang)))
    sp = {}
    for i in range(6):
        sp["tail_%d" % (i + 1)] = (pts[i], pts[i + 1], ("tail_%d" % i) if i else None, dict(deform=True, coll="Tail", z=(1, 0, 0), connect=bool(i)))
    sp["tail_ctl"] = (pts[6], (pts[6][0], pts[6][1] + 0.05, pts[6][2]), None, dict(coll="Ctl", z=(1, 0, 0)))
    sp["tail_look"] = (pts[3], (pts[3][0], pts[3][1] + 0.08, pts[3][2]), "tail_2", dict(coll="Ctl", z=(1, 0, 0)))
    edit_bones(rig, sp)
    pb = rig.pose.bones
    ik = pb["tail_6"].constraints.new('IK')
    ik.target, ik.subtarget, ik.chain_count, ik.use_tail, ik.name = rig, "tail_ctl", 6, True, "tail_ik"
    ik.use_stretch = False
    dt = pb["tail_look"].constraints.new('DAMPED_TRACK')
    dt.target, dt.subtarget, dt.name = rig, "tail_ctl", "look"
    pb["tail_ctl"].custom_shape = shape("WGT-tail-box", "box")
    arm["bfa_rig_version"], arm["bfa_rig_prov"], arm["bfa_rig_source"] = 1, "hand", "hand"
    c = C.guess_from_armature(rig, "Tail")
    c["builder"]["payload"] = dict(description=None)
    C.write(rig, c)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(BLEND, "test_part_tail.blend"), compress=True)
    print("MADE tail", c["kind"], [j["id"] for j in c["variants"][0]["joints"]], c["variants"][0]["finder"].get("proportions"))


def make_torso():
    fresh()
    rig, arm = make_rig("Torso Simple")
    zs = [0.95, 1.05, 1.18, 1.32, 1.46]
    sp = {}
    names = ["pelvis", "spine_1", "spine_2", "chest"]
    for i, n in enumerate(names):
        sp[n] = ((0, 0, zs[i]), (0, 0, zs[i + 1]), names[i - 1] if i else None, dict(deform=True, coll="Spine", z=(0, 1, 0), connect=bool(i)))
    sp["shoulder_sock.L"] = ((0.17, 0, 1.40), (0.20, 0, 1.40), "chest", dict(coll="Sockets", z=(0, 1, 0)))
    sp["shoulder_sock.R"] = ((-0.17, 0, 1.40), (-0.20, 0, 1.40), "chest", dict(coll="Sockets", z=(0, 1, 0)))
    edit_bones(rig, sp)
    arm["bfa_rig_version"], arm["bfa_rig_prov"], arm["bfa_rig_source"] = 1, "hand", "hand"
    c = C.guess_from_armature(rig, "Torso")
    v = c["variants"][0]
    v["sockets"] = [dict(id="shoulder_l", bone="shoulder_sock.L", end="head", kind="limb_root", side="L", dir=[1, 0, 0], own=True),
                    dict(id="shoulder_r", bone="shoulder_sock.R", end="head", kind="limb_root", side="R", dir=[-1, 0, 0], own=True)]
    c["kind"], c["label"] = "spine", "Torso"
    c["plug"] = dict(joint="", accepts=[])
    c["sides"]["mode"] = "C"
    c["builder"]["payload"] = dict(description=None)
    C.write(rig, c)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(BLEND, "test_part_torso.blend"), compress=True)
    print("MADE torso", [j["id"] for j in v["joints"]], c["variants"][0]["finder"]["use"])


LEG_PAT = re.compile(r"(thigh|shin|foot|toe|heel|leg|knee|ankle|ball)", re.I)


def make_leg():
    src_path = os.path.join(BLEND, "rigify_biped_light.blend")
    bpy.ops.wm.open_mainfile(filepath=src_path)
    rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name.startswith("RIG")]
    src = rigs[0]
    left = [b.name for b in src.data.bones if re.search(r"[._]L(\.|$)", b.name) or b.name.endswith(".L") or b.name.endswith("_L")]
    seeds = [n for n in left if LEG_PAT.search(n) and not re.search(r"(arm|hand|finger|thumb|palm|shoulder|breast|face|eye)", n, re.I)]
    keep, left_out = refit.bone_closure(src, seeds, LEG_PAT)
    n_src = len(src.data.bones)
    n_drv = len(src.animation_data.drivers) if src.animation_data else 0
    rig, stats = refit.extract_armature(src, keep, "Leg Rigify L")
    stats["source_drivers"] = n_drv
    print("CUT", len(src.data.bones), "->", len(rig.data.bones), "stats", stats, "left out", sorted(left_out)[:12], len(left_out))
    # the cut object goes to its own file: remove everything else (the shapes the cut bones use stay)
    shapes = {pbn.custom_shape for pbn in rig.pose.bones if pbn.custom_shape is not None}
    for o in list(bpy.data.objects):
        if o != rig and o not in shapes:
            bpy.data.objects.remove(o)
    c = C.guess_from_armature(rig, "Rigify leg")
    c["label"], c["kind"], c["id"] = "Rigify leg", "leg", "rigify_leg"
    # the artist's choice: hip, knee, ankle and toe tip (the guess keeps the ball of the foot as a fifth joint, a bend of the chain)
    c["variants"][0]["joints"] = [dict(id=i, label=C.label_from_id(i), bone=b, end=e) for i, b, e in
                                  (("hip", "DEF-thigh.L", "head"), ("knee", "DEF-thigh.L.001", "tail"), ("ankle", "DEF-shin.L.001", "tail"), ("toe_tip", "DEF-toe.L", "tail"))]
    c["variants"][0]["id"] = "rigify_leg"
    c["builder"]["payload"] = dict(description=refit.describe_source(rig), cut=dict(from_bones=n_src, kept=len(rig.data.bones), left_out=sorted(left_out)[:40], stats=stats))
    C.write(rig, c)
    bpy.context.scene.collection.objects.link(rig) if rig.name not in bpy.context.scene.objects else None
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(BLEND, "test_part_leg_rigify.blend"), compress=True)
    print("MADE leg", [(j["id"], j["bone"], j["end"]) for j in c["variants"][0]["joints"]])


for w in which:
    {"arm": make_arm, "tail": make_tail, "torso": make_torso, "leg": make_leg}[w]()
