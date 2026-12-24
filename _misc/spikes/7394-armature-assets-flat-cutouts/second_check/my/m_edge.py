# SPDX-License-Identifier: GPL-2.0-or-later
"""Refusals and odd set-ups on the second check's characters. Every case is caught on its own.  -> results/edge.json"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rlib import *
import gen
OUT = {}
def note(name, **kw):
    OUT[name] = kw; say(name, "|", ", ".join("%s=%s" % (k, v) for k, v in kw.items()))
def case(f):
    try:
        if not ARGS or any(a in f.__name__ for a in ARGS): f()
    except Exception as ex:
        note(f.__name__ + " EXCEPTION", ex=repr(ex)); print(traceback.format_exc())
    if A.active(): A.end_session(bpy.context)
    return f
def mid(T, limb, i=1, f=.5):
    v = list(T["joints"][limb].values()); return Vector(v[i]).lerp(Vector(v[i + 1]), f)
def drop_at(T, limb, i=1, f=.5, d=None):
    p = mid(T, limb, i, f)
    if d is None: return state("arm" if "arm" in limb else "leg", *ray(p, T))
    d = Vector(d).normalized(); return state("arm" if "arm" in limb else "leg", p - d * 20, d)
def brief(st, T=None, limb=None):
    m = st.get("flat")
    if m is None: return "%s: %s" % ("refused" if st.get("flat_refused") else "not flat, kind " + str(st.get("kind")) + "/" + str((st.get("guess") or {}).get("kind")), st.get("flat_refused") or st.get("reason"))
    return "%s ask %s%s" % (m["slots"], m["ask"], " worst %.1f%%" % (100 * max(errors(FU.world_joints(m), T, limb).values())) if T else "")

@case
def hidden():
    for how in ("eye", "viewport", "collection", "select"):
        T = open_case("chibi"); h = bpy.data.objects["Hand_L"]
        if how == "eye": h.hide_set(True)
        elif how == "viewport": h.hide_viewport = True
        elif how == "select": h.hide_select = True
        else:
            c = bpy.data.collections.new("Off"); bpy.context.scene.collection.children.link(c); c.objects.link(h); bpy.data.collections["Character"].objects.unlink(h)
            bpy.context.view_layer.layer_collection.children["Off"].hide_viewport = True
        fresh(); note("hidden_" + how, hand=brief(drop_at(T, "arm.L", 2), T, "arm.L"), forearm=brief(drop_at(T, "arm.L"), T, "arm.L"))

@case
def linked():
    for mode in ("link", "override"):
        T = json.load(open(os.path.join(HERE, "blend", "chibi.json")))
        bpy.ops.wm.read_factory_settings(use_empty=True); fresh()
        with bpy.data.libraries.load(os.path.join(HERE, "blend", "chibi.blend"), link=True) as (a, b): b.collections = ["Character"]
        c = bpy.data.collections["Character"]
        if mode == "link": bpy.context.scene.collection.children.link(c)
        else:
            bpy.context.scene.collection.children.link(c); bpy.context.view_layer.update()
            c2 = c.override_hierarchy_create(bpy.context.scene, bpy.context.view_layer, do_fully_editable=True)
            if c.name in bpy.context.scene.collection.children: bpy.context.scene.collection.children.unlink(c)
        fresh(); st = drop_at(T, "arm.L"); n0 = len(bpy.data.objects)
        try:
            rep, rig = build(st, "arm", True, T, "arm.L"); r = "built, pieces %s, parents %s" % (list(rep["flat_attach"]["pieces"]), [o.parent.name if o.parent else None for o in bpy.context.scene.objects if o.name in ("UpArm_L", "LoArm_L", "Hand_L")])
        except Exception as ex: r = "RAISES " + repr(ex)[:200]
        note("linked_" + mode, state=brief(st), build=r, objects_left_over=len(bpy.data.objects) - n0)

@case
def instanced():
    T = json.load(open(os.path.join(HERE, "blend", "chibi.json")))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(os.path.join(HERE, "blend", "chibi.blend"), link=True) as (a, b): b.collections = ["Character"]
    e = bpy.data.objects.new("inst", None); e.instance_type = 'COLLECTION'; e.instance_collection = bpy.data.collections["Character"]; bpy.context.scene.collection.objects.link(e)
    fresh(); note("collection_instance", state=brief(drop_at(T, "arm.L")))

@case
def empty_image():
    T = open_case("chibi"); im = bpy.data.images["UpArm_L"]; im.pixels.foreach_set(np.zeros(im.size[0] * im.size[1] * 4, np.float32)); im.update(); fresh()
    note("empty_picture", on_it=brief(drop_at(T, "arm.L", 0)), next_piece=brief(drop_at(T, "arm.L", 1), T, "arm.L"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_plane_add(size=2, rotation=(math.pi / 2, 0, 0)); im = bpy.data.images.new("e", 64, 64, alpha=True); im.pixels.foreach_set(np.zeros(64 * 64 * 4, np.float32)); bpy.context.object.data.materials.append(gen.material("e", im, "mix")); fresh()
    note("empty_picture_alone", state=brief(state("arm", Vector((0, -20, 0)), Vector((0, 1, 0)))))

@case
def reference():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    e = bpy.data.objects.new("ref", None); e.empty_display_type = 'IMAGE'; e.data = bpy.data.images.new("r", 64, 64); e.rotation_euler = (math.pi / 2, 0, 0); bpy.context.scene.collection.objects.link(e); fresh()
    note("reference_empty_alone", state=brief(state("arm", Vector((0, -20, 0)), Vector((0, 1, 0)))))
    T = open_case("chibi"); e = bpy.data.objects.new("ref", None); e.empty_display_type = 'IMAGE'; e.data = bpy.data.images.new("r", 64, 64); e.empty_display_size = 6; e.location = (0, -1, 0); e.rotation_euler = (math.pi / 2, 0, 0); bpy.context.scene.collection.objects.link(e); fresh()
    note("reference_with_character", beside=brief(state("arm", Vector((1.5, -20, 1)), Vector((0, 1, 0)))), on_arm=brief(drop_at(T, "arm.L"), T, "arm.L"))

@case
def planes():
    for nm, rot in (("floor", (0, 0, 0)), ("wall", (math.pi / 2, 0, 0))):
        bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.mesh.primitive_plane_add(size=10, rotation=rot); fresh()
        d = Vector((0, .5, -1)) if nm == "floor" else Vector((0, 1, 0))
        note("bare_" + nm, **{k: brief(state(k, -d.normalized() * 20, d.normalized())) for k in ("arm", "leg", "spine")})
    T = open_case("chibi"); bpy.ops.mesh.primitive_plane_add(size=20, rotation=(math.pi / 2, 0, 0), location=(0, 2, 0)); fresh()
    note("character_with_backdrop", beside=brief(state("arm", Vector((1.5, -20, 1)), Vector((0, 1, 0)))), arm=brief(drop_at(T, "arm.L"), T, "arm.L"), leg=brief(drop_at(T, "leg.L"), T, "leg.L"))
    bpy.data.objects["Plane"].location.y = -.0; bpy.data.objects["Plane"].scale = (.05, .05, .05); fresh()

@case
def modifiers():
    for md in ("MIRROR", "SOLIDIFY", "SUBSURF"):
        T = open_case("ape")          # rebuilt as n-gon cutouts: only the left half, joined into one mesh
        c, opt = gen.make("ape"); coll = bpy.data.collections["Character"]
        for o in list(coll.objects): bpy.data.objects.remove(o)
        obs = []
        for n, (poly, y, col, piv) in c.p.items():
            if n.endswith("_R"): continue
            ob, M = gen.cutout("m_" + n, poly, y, col, coll, (0, 0)); ob.matrix_world = M; obs.append(ob)
        bpy.context.view_layer.update()
        with bpy.context.temp_override(active_object=obs[0], object=obs[0], selected_objects=obs, selected_editable_objects=obs): bpy.ops.object.join()
        ob = obs[0]; m = ob.modifiers.new("x", md)
        if md == "SOLIDIFY": m.thickness = .01
        fresh()
        for limb in ("arm.L", "arm.R"):
            st = drop_at(T, limb)
            r = brief(st, T, limb) if st.get("flat") else brief(st)
            if st.get("flat"):
                a0 = points()
                try:
                    rep, rig = build(st, "arm", True, T, limb); r += " BUILT %s" % list(rep["flat_attach"]["pieces"].values())
                    set_ik(rig, 0.0); rest = points(); fk = [b for b in rep["bones"] if "fk" in b.lower()][0]; pb = rig.pose.bones[fk]; pb.rotation_mode = 'XYZ'; pb.rotation_euler = (0, 0, .5); bpy.context.view_layer.update()
                    now = points(); k = next(iter(rest)); dd = np.linalg.norm(now[k] - rest[k], axis=1) if len(now[k]) == len(rest[k]) else None
                    if dd is not None:
                        mv = rest[k][dd > .001]; r += " moved x %.2f..%.2f" % (mv[:, 0].min(), mv[:, 0].max()) if len(mv) else " NOTHING MOVED"
                except Exception as ex: r += " BUILD RAISES " + repr(ex)[:160]
                if A.active(): A.end_session(bpy.context)
            note("modifier_%s_%s" % (md, limb), r=r)

def par_test(name, setup, T0="chibi", limb="arm.L"):
    for rep_ in (True, False):
        T = open_case(T0); setup(T); fresh()
        p0, q0 = points(), parents(); st = drop_at(T, limb)
        if st.get("flat") is None: note(name, state=brief(st)); return
        A.begin_drop(bpy.context, st, defn(limb[:3])); q = FU.parent_questions(); A.end_session(bpy.context)
        rep, rig = build(st, limb[:3], rep_, T, limb); p1 = points()
        set_ik(rig, 0.0); rest = points(); fk = [b for b in rep["bones"] if "fk" in b.lower()][:2]
        for b in fk: rig.pose.bones[b].rotation_mode = 'XYZ'; rig.pose.bones[b].rotation_euler = (.0, 0, .6)
        bpy.context.view_layer.update(); now = points()
        mv = {o: round(float(np.linalg.norm(now[o] - rest[o], axis=1).max()) * 1000) for o in T["own"][limb]}
        others = round(max(float(np.linalg.norm(now[o] - rest[o], axis=1).max()) * 1000 for o in rest if o not in T["own"][limb]), 3)
        sh = max(np.abs(np.sort(np.linalg.svd(np.array(bpy.data.objects[o].evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world)[:3, :3])[1]) - np.sort(np.linalg.svd(SV[o])[1])).max() for o in T["own"][limb]) if name == "p_scaled" else 0
        for b in fk: rig.pose.bones[b].rotation_euler = (0, 0, 0)
        set_ik(rig, 1.0)
        drop.remove_last_built(); p2, q2 = points(), parents()
        note(name + ("_replace" if rep_ else "_keep"), asked=len(q), build_moved_mm=round(far(p0, p1) * 1000, 3), kept=rep["flat_attach"]["kept"], posed_mm=mv, others_mm=others, removed_mm=round(far(p0, p2) * 1000, 4),
             differs=[(n, [i for i, (x, y) in enumerate(zip(q0[n], q2[n])) if x != y]) for n in q0 if q0[n] != q2[n]], shear=round(float(sh), 6))
SV = {}
def P(child, par, bone=None):
    ch, p = bpy.data.objects[child], bpy.data.objects[par]; bpy.context.view_layer.update(); mw = ch.matrix_world.copy(); ch.parent = p
    if bone: ch.parent_type = 'BONE'; ch.parent_bone = bone; base = p.matrix_world @ p.pose.bones[bone].matrix @ Matrix.Translation((0, p.pose.bones[bone].length, 0))
    else: base = p.matrix_world
    ch.matrix_parent_inverse = base.inverted() @ mw @ ch.matrix_basis.inverted(); bpy.context.view_layer.update()
def s_chain(T): P("Hand_L", "LoArm_L"); P("LoArm_L", "UpArm_L"); P("UpArm_L", "Torso")
def s_empty(T):
    e = bpy.data.objects.new("ctrl", None); bpy.context.scene.collection.objects.link(e); e.location = (.3, .2, .9); e.rotation_euler = (.2, .5, .1); e.scale = (1.5, 1, .7)
    for n in ("UpArm_L", "LoArm_L", "Hand_L"): P(n, "ctrl")
def s_bone(T):
    a = bpy.data.armatures.new("Mine"); o = bpy.data.objects.new("Mine", a); bpy.context.scene.collection.objects.link(o); bpy.context.view_layer.objects.active = o; bpy.ops.object.mode_set(mode='EDIT')
    b = a.edit_bones.new("B"); b.head = (.2, 0, .6); b.tail = (.3, 0, .3); bpy.ops.object.mode_set(mode='OBJECT'); o.pose.bones["B"].rotation_mode = 'XYZ'; o.pose.bones["B"].rotation_euler = (.3, .2, .1); bpy.context.view_layer.update()
    for n in ("UpArm_L", "LoArm_L", "Hand_L"): P(n, "Mine", "B")
def s_childof(T, inv=True):
    e = bpy.data.objects.new("tgt", None); bpy.context.scene.collection.objects.link(e); e.location = (.3, .1, .5); bpy.context.view_layer.update()
    for n in ("UpArm_L", "LoArm_L", "Hand_L"):
        c = bpy.data.objects[n].constraints.new('CHILD_OF'); c.target = e; c.inverse_matrix = e.matrix_world.inverted()
def s_childof_moved(T): s_childof(T); bpy.data.objects["tgt"].location.x += .05; bpy.data.objects["tgt"].rotation_euler.y = .1; bpy.context.view_layer.update()
def s_anim(T):
    for n in ("UpArm_L", "LoArm_L", "Hand_L"):
        o = bpy.data.objects[n]; o.keyframe_insert("location", frame=1); o.location.x += .3; o.keyframe_insert("location", frame=20)
    bpy.context.scene.frame_set(1)
def s_scaled(T):
    s_empty(T); bpy.data.objects["ctrl"].rotation_euler = (0, .5, 0); bpy.context.view_layer.update()
    for n in T["own"]["arm.L"]: SV[n] = np.array(bpy.data.objects[n].matrix_world)[:3, :3]
def s_fake(T): bpy.data.objects["LoArm_L"].data.use_fake_user = True
def s_delta(T):
    for n in ("UpArm_L", "LoArm_L", "Hand_L"): o = bpy.data.objects[n]; o.delta_location = o.location; o.location = (0, 0, 0)
for nm, fn in (("p_none", lambda T: None), ("p_chain", s_chain), ("p_empty", s_empty), ("p_bone", s_bone), ("p_childof", s_childof), ("p_childof_moved", s_childof_moved), ("p_anim", s_anim), ("p_scaled", s_scaled), ("p_delta", s_delta)):
    def g(nm=nm, fn=fn): par_test(nm, fn)
    g.__name__ = nm; case(g)
def p_fake(): par_test("p_fake_user", s_fake, "two_piece")
case(p_fake)

@case
def oblique():
    for c in ("chibi", "two_piece", "run_left"):
        T = open_case(c); r = {}
        for deg in (0, 20, 40, 60, 75, 180):
            a = math.radians(deg); L = []
            for limb in ("arm.L", "leg.L"):
                flat.clear(); st = drop_at(T, limb, 1, .5, (math.sin(a), math.cos(a), -.1 if deg not in (0, 180) else 0)); m = st.get("flat")
                L.append("%.1f%%" % (100 * max(errors(FU.world_joints(m), T, limb).values())) if m else brief(st)[:60])
            r["deg%d" % deg] = L
        note("oblique_" + c, **r)

@case
def atlas():
    for c in ("two_piece", "face"):
        T = open_case(c); obs = [o for o in bpy.context.scene.objects if o.type == 'MESH']; ims = [o.data.materials[0].node_tree for o in obs]; ims = [next(n.image for n in t.nodes if n.type == 'TEX_IMAGE') for t in ims]
        H = max(i.size[1] for i in ims); W_ = sum(i.size[0] + 4 for i in ims); px = np.zeros((H, W_, 4), np.float32); x = 0; at = bpy.data.images.new("atlas", W_, H, alpha=True)
        for o, i in zip(obs, ims):
            w, h = i.size; b = np.empty(w * h * 4, np.float32); i.pixels.foreach_get(b); px[:h, x:x + w] = b.reshape(h, w, 4)
            for l in o.data.uv_layers[0].data: l.uv = ((x + l.uv[0] * w) / W_, l.uv[1] * h / H)
            next(n for n in o.data.materials[0].node_tree.nodes if n.type == 'TEX_IMAGE').image = at; x += w + 4
        at.pixels.foreach_set(px.ravel()); fresh()
        st = drop_at(T, "arm.L"); F = st["flat"]["F"] if st.get("flat") else flat.scene_of(bpy.context.evaluated_depsgraph_get(), bpy.context.scene, np.array((0, -1, 0)))
        note("sprite_sheet_" + c, arm=brief(st, T, "arm.L"), leg=brief(drop_at(T, "leg.L"), T, "leg.L"), objects=len(obs), pieces_read=len(F.pieces), lost=sorted(set(o.name for o in obs) - {p.obj for p in F.pieces}))

@case
def two_apart():
    T = open_case("two_close"); 
    for o in bpy.context.scene.objects:
        if o.name.startswith("B_"): o.location.x += .3
    for l, j in T["joints"].items():
        if l.startswith("B_"):
            for p in j.values(): p[0] += .3
    fresh(); r = {}
    for limb in ("A_arm.L", "A_leg.L", "B_arm.L", "B_leg.L", "A_arm.R", "B_arm.R"):
        rep, rig = build(drop_at(T, limb), "arm" if "arm" in limb else "leg", True, T, limb); r[limb] = rig.name + "/" + rep["part_collection"]
    note("two_characters_apart", **r)

@case
def far_sides():
    T = open_case("chibi")
    for o in bpy.context.scene.objects: o.location.x += 5
    for j in T["joints"].values():
        for p in j.values(): p[0] += 5
    fresh(); r = {}
    for limb in ("arm.L", "arm.R", "leg.L", "leg.R"):
        rep, rig = build(drop_at(T, limb), limb[:3], True, T, limb); r[limb] = rep["part_collection"]
    note("character_5m_to_the_side_names", **r)
dump("edge.json", OUT)

@case
def backdrop_sizes():
    for w in (3, 8, 20, 60):
        T = open_case("chibi"); bpy.ops.mesh.primitive_plane_add(size=w, rotation=(math.pi / 2, 0, 0), location=(0, .5, .5)); fresh(); t = time.perf_counter()
        a = drop_at(T, "arm.L"); ms = (time.perf_counter() - t) * 1000
        note("backdrop_%dm" % w, first_ms=round(ms), arm=brief(a, T, "arm.L"), leg=brief(drop_at(T, "leg.L"), T, "leg.L"), beside=brief(state("arm", Vector((.9, -20, .5)), Vector((0, 1, 0)))),
             spine=(lambda s: s["flat"]["chosen"] if s.get("flat") else brief(s))(state("spine", Vector((0, -20, .5)), Vector((0, 1, 0)))))

@case
def two_with_backdrop():
    T = open_case("two_close")
    for o in bpy.context.scene.objects:
        if o.name.startswith("B_"): o.location.x += .3
    for l, j in T["joints"].items():
        if l.startswith("B_"):
            for p in j.values(): p[0] += .3
    bpy.ops.mesh.primitive_plane_add(size=5, rotation=(math.pi / 2, 0, 0), location=(.5, .5, .8)); fresh(); r = {}
    for limb in ("A_arm.L", "B_arm.L", "B_leg.R"):
        rep, rig = build(drop_at(T, limb), "arm" if "arm" in limb else "leg", True, T, limb); r[limb] = rig.name + "/" + rep["part_collection"]
    note("two_characters_one_backdrop", **r)
dump("edge.json", OUT)
