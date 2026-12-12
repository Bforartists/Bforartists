# SPDX-License-Identifier: GPL-2.0-or-later
"""Review H1: the non-destructive rules on the light biped, one case per run (-- <case> [optin]). The release path is followed as the add-on does it: make_state at the left
forearm (front, orthographic); a confident state builds at once (build_from_state, as the drop's confirm does); a doubtful one opens the adjust session (begin_drop) and Build is
pressed with the defaults the session set (apply_session). 'optin' ticks Skin before Build. Everything the rule protects is compared exactly before and after, also on a second
object that shares the mesh. Cases: plain, weights_nomod, mod_nogroups, locked, shapekey, linked, subsurf, mirror_subsurf, override."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rc import *
case = args()[0]
optin = len(args()) > 1 and args()[1] == "optin"
src = os.path.join(BLEND, "mesh__biped_light.blend")
res = dict(case=case, optin=optin)
if case == "override":
    # a library file with the body (a copy in the review folder), linked into a new file and overridden
    lib = os.path.join(R, "blend", "lib_light.blend")
    if not os.path.exists(lib):
        bpy.ops.wm.open_mainfile(filepath=src)
        bpy.data.libraries.write(lib, {bpy.data.objects["BIPED Light"]}, fake_user=True)
    bpy.ops.wm.read_homefile(use_empty=True)
    with bpy.data.libraries.load(lib, link=True) as (src_d, dst_d):
        dst_d.objects = ["BIPED Light"]
    lo = dst_d.objects[0]
    bpy.context.scene.collection.objects.link(lo)
    ov = lo.override_create(remap_local_usages=True)
    sc = bpy.context.scene.collection
    if ov not in list(sc.objects):
        sc.objects.link(ov)
    if lo in list(sc.objects) and lo != ov:
        sc.objects.unlink(lo)
    bpy.context.view_layer.update()
    print("OVERRIDE objects in view layer", [o.name for o in bpy.context.view_layer.objects], ov.library, ov.override_library, ov.data.library)
    body = ov
    res["override"] = dict(obj_is_override=body.override_library is not None, data_library=getattr(body.data.library, "filepath", None), data_editable=not body.data.is_editable if hasattr(body.data, "is_editable") else None)
else:
    bpy.ops.wm.open_mainfile(filepath=src)
    body = bpy.data.objects["BIPED Light"]
register_all()
d = defn()
REF = json.load(open(os.path.join(BLEND, "ref_light.json")))
J = {k: body.matrix_world @ Vector(v) for k, v in REF["L"].items() if v}
twin = None
me = body.data
if case in ("weights_nomod", "locked"):
    import random
    random.seed(1)
    for gname in ("Other_upper", "Other_fore", "Other_body"):
        vg = body.vertex_groups.new(name=gname)
    for v in me.vertices:
        p = body.matrix_world @ v.co
        if p.x > 0.15:
            body.vertex_groups["Other_upper" if p.x < 0.47 else "Other_fore"].add([v.index], round(random.uniform(0.2, 1.0), 3), 'REPLACE')
        else:
            body.vertex_groups["Other_body"].add([v.index], 1.0, 'REPLACE')
    if case == "locked":
        for g in body.vertex_groups:
            g.lock_weight = True
elif case == "mod_nogroups":
    arm = bpy.data.armatures.new("Other"); ao = bpy.data.objects.new("Other Rig", arm); bpy.context.scene.collection.objects.link(ao)
    m = body.modifiers.new("Armature", 'ARMATURE'); m.object = ao
elif case == "shapekey":
    body.shape_key_add(name="Basis")
    k = body.shape_key_add(name="Smile")
    for i, kp in enumerate(k.data):
        kp.co = kp.co + Vector((0, -0.01, 0.0)) if i % 7 == 0 else kp.co
    k.value = 0.5
elif case == "linked":
    twin = body.copy()                 # a linked duplicate: same mesh data
    twin.name = "BIPED Light twin"
    twin.location.x += 2.0
    bpy.context.scene.collection.objects.link(twin)
elif case in ("subsurf", "mirror_subsurf"):
    if case == "mirror_subsurf":
        mm = body.modifiers.new("Mirror", 'MIRROR'); mm.use_bisect_axis[0] = True; mm.use_clip = True
    s = body.modifiers.new("Subdivision", 'SUBSURF'); s.levels = 1
bpy.context.view_layer.update()
for o in bpy.context.view_layer.objects:
    o.select_set(False)
before = obj_snapshot(body)
before_twin = obj_snapshot(twin) if twin else None
mid = (J["elbow"] + J["wrist"]) / 2
view = View((0, 1, 0), focus=mid)
st = state_at(d, "arm", mid, view)
g = st.get("guess") or {}
res["state"] = dict(kind=st["kind"], reason=st.get("reason"), guess=g.get("kind"), text=g.get("text"), needs_adjust=st.get("needs_adjust"),
                    skin=(g.get("notes") or {}).get("skin"))
print("STATE", json.dumps(res["state"], default=str))
ctx = bpy.context
try:
    if st["kind"] != "ok":
        res["path"] = "nothing (not ok)"
    elif st.get("needs_adjust"):
        res["path"] = "adjust"
        A.begin_drop(ctx, st, d)
        wm = ctx.window_manager
        res["session_defaults"] = dict(parent=wm.bfa_rig_adj_parent, skin=wm.bfa_rig_adj_skin, skin_info=A.ADJ.get("skin_info"))
        if optin:
            wm.bfa_rig_adj_skin = True
        res["apply_text"] = A.apply_session(ctx)
        A.end_session(ctx)
    else:
        res["path"] = "confident: built at once"
        rep = drop.build_from_state(ctx, st, d)
        res["bind"] = (rep.get("bind") or {}).get("mode")
except Exception as ex:
    import traceback; traceback.print_exc()
    res["error"] = repr(ex)
after = obj_snapshot(body)
res["diff"] = diff_snap(before, after)
res["untouched"] = not res["diff"]
if twin:
    at = obj_snapshot(twin)
    res["twin_diff"] = diff_snap(before_twin, at)
    res["twin_untouched"] = not res["twin_diff"]
res["groups_after"] = [g.name for g in body.vertex_groups]
res["mods_after"] = [(m.name, m.type) for m in body.modifiers]
# weights of the groups that existed before: changed entries (by name)
if before["groups"]:
    names_b = [g[0] for g in before["groups"]]
    idx_a = {g.name: g.index for g in body.vertex_groups}
    ch = 0
    for vi, v in enumerate(body.data.vertices):
        wa = {gg.group: gg.weight for gg in v.groups}
        for gi, (gn, _i, _l) in enumerate(before["groups"]):
            wb = dict((k, float(w)) for k, w in before["weights"][vi]).get(gi, 0.0)
            if abs(wa.get(idx_a.get(gn, -1), 0.0) - wb) > 0.0:
                ch += 1
    res["old_group_entries_changed"] = ch
    res["locks_after"] = [(g.name, g.lock_weight) for g in body.vertex_groups if g.name in names_b]
print("RESULT", json.dumps({k: v for k, v in res.items() if k not in ("diff", "twin_diff")}, default=str)[:3000])
print("DIFF keys", list(res["diff"].keys()), "TWIN", list((res.get("twin_diff") or {}).keys()))
if case == "override":
    tmpf = os.path.join(R, "tmp", "h1_override_saved.blend")
    bpy.ops.wm.save_as_mainfile(filepath=tmpf, copy=True)
    bpy.ops.wm.open_mainfile(filepath=tmpf)
    b2 = [o for o in bpy.data.objects if o.type == 'MESH'][0]
    res["after_reload"] = dict(groups=[g.name for g in b2.vertex_groups], mods=[(m.name, m.type, getattr(getattr(m, 'object', None), 'name', None)) for m in b2.modifiers], parent=b2.parent.name if b2.parent else None)
    print("RELOAD", res["after_reload"])
    os.remove(tmpf)
write("h1_%s%s" % (case, "_optin" if optin else ""), res)
