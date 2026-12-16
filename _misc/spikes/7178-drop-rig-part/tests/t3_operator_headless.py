"""T3: the operator's non-UI parts, headless: asset file, definition reading, shelf poll logic, placement from the asset,
marker creation, right-hand mirror, socket snap, preview geometry data, handler leak, remove markers."""
import sys, os, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import placement
import bfa_rig_drop as rd
from headless_views import MatView

R = dict(checks={}, numbers={})
def check(name, ok, info=None):
    R["checks"][name] = dict(ok=bool(ok), info=info)
    print("  [%s] %s %s" % ("PASS" if ok else "FAIL", name, "" if info is None else info))

rd.register()
ASSET = os.path.join(ROOT, "assets", "rig_parts.blend")
# 1. asset file
with bpy.data.libraries.load(ASSET, link=False, assets_only=True) as (src, dst):
    R["numbers"]["asset_objects_in_file"] = list(src.objects)
    dst.objects = list(src.objects)
part = bpy.data.objects["Part Arm"]
tags = [t.name for t in part.asset_data.tags]
check("asset has tag bfa_rig_part", "bfa_rig_part" in tags, tags)
check("asset custom properties", all(k in part for k in ("bfa_part_kind", "bfa_part_markers", "bfa_part_root", "bfa_part_recipe")),
      dict(kind=part["bfa_part_kind"], markers=part["bfa_part_markers"], root=part["bfa_part_root"], recipe_chars=len(part["bfa_part_recipe"])))
check("asset has a custom preview", part.preview is not None)
defn = rd.definition_from_object(part)
R["numbers"]["template_offsets_m"] = {k: list(v) for k, v in defn["offsets"].items()}
check("template offsets match the light biped arm (shoulder->elbow 0.275, ->wrist 0.505)", abs(defn["offsets"]["elbow"].x - 0.275) < 1e-4 and abs(defn["offsets"]["wrist"].x - 0.505) < 1e-4)
# 2. shelf poll logic on stand-ins (an AssetRepresentation cannot be made in Python)
def stub(id_type, tag_names):
    return types.SimpleNamespace(id_type=id_type, metadata=types.SimpleNamespace(tags=[types.SimpleNamespace(name=t) for t in tag_names]))
sh = rd.VIEW3D_AST_bfa_rig_parts
check("asset_poll accepts the part (object + tag)", sh.asset_poll(stub('OBJECT', tags)))
check("asset_poll rejects a plain object", not sh.asset_poll(stub('OBJECT', [])))
check("asset_poll rejects another id type", not sh.asset_poll(stub('ACTION', tags)))
check("shelf registered", hasattr(bpy.types, "VIEW3D_AST_bfa_rig_parts"))
check("operator registered", hasattr(bpy.ops.bfa_rig, "drop_part") and hasattr(bpy.ops.bfa_rig, "remove_markers"))
# 3. definition resolution by properties
d1, n1 = rd.resolve_definition(bpy.context, "LOCAL", "", "Object/Part Arm")
check("resolve LOCAL by properties", n1 == "Part Arm" and d1["names"] == ["shoulder", "elbow", "wrist"])
lib = bpy.context.preferences.filepaths.asset_libraries.new(name="Rig Parts", directory=os.path.join(ROOT, "assets"))
d2, n2 = rd.resolve_definition(bpy.context, "CUSTOM", "Rig Parts", "rig_parts.blend/Object/Part Arm")
check("resolve CUSTOM library file by properties (append, read, remove)", n2 == "Part Arm" and d2["offsets"]["wrist"].x > 0.5 and "Part Arm" not in [o.name for o in bpy.data.objects if o.library is None and o != part] )
n_obj = len(bpy.data.objects); rd.read_definition_from_file(ASSET, "Part Arm")
check("cached definition leaves no objects behind", len(bpy.data.objects) == n_obj)
bpy.context.preferences.filepaths.asset_libraries.remove(lib)
# 4. placement from the asset on the light biped, markers
body = bpy.data.objects["BIPED Light"]
if body.name not in bpy.context.scene.objects:
    bpy.context.scene.collection.objects.link(body)
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
refs = load_refs("light"); M = body.matrix_world
tpl = rd.template_from(defn)
focus = M @ Vector((0, 0, 0.9))
out = {}
for side in "LR":
    J = {k: M @ Vector(refs[side][k]) for k in ("shoulder", "elbow", "wrist")}
    view = MatView("front", focus, True)
    r = placement.place_part(dg, view, view.project(J["shoulder"]), tpl)
    e = {k: (r["markers"][k]["pos"] - J[k]).length * 1000 for k in J}
    out[side] = dict(side=r["side"], state=r["state"], error_mm=e)
    check("front perspective drop on the %s shoulder lands: side %s, all markers within 15 mm" % (side, side), r["side"] == side and max(e.values()) < 15, {k: round(v, 1) for k, v in e.items()})
R["numbers"]["asset_drop_errors"] = out
r = placement.place_part(dg, MatView("front", focus, True), MatView("front", focus, True).project(M @ Vector(refs["L"]["shoulder"])), tpl)
mset = rd.create_markers(bpy.context, r, defn, body.name, "Part Arm")
kids = sorted(c.name for c in mset.children)
check("marker set created: parent + 3 sphere empties named MK arm.L <marker>", mset.name == "Markers arm.L" and kids == ["MK arm.L elbow", "MK arm.L shoulder", "MK arm.L wrist"] and all(c.empty_display_type == 'SPHERE' and abs(c.empty_display_size - 0.025) < 1e-9 for c in mset.children), kids)
check("markers sit in collection 'Rig Markers'", all(o.name in bpy.data.collections["Rig Markers"].objects for o in [mset] + list(mset.children)))
info = json.loads(mset["bfa_marker_part"])
check("bfa_marker_part JSON has kind, recipe, markers", info["kind"] == "arm" and info["recipe"] == "arm" and info["markers"] == ["shoulder", "elbow", "wrist"], info)
bpy.context.view_layer.update()
pg = rd.marker_sets_geometry(bpy.context.scene)
check("persistent marker-set geometry: one polyline with 3 points", len(pg) == 1 and len(pg[0]["points"]) == 3)
check("marker world position equals the placed position", all((c.matrix_world.translation - r["markers"][c.name.split(" ")[-1]]["pos"]).length < 1e-6 for c in mset.children))
# 5. socket snap with the sibling's armature
sib = os.path.join(ROOT, "..", "7179_arm_noscript", "blend", "arm_noscript.blend")
if os.path.exists(sib):
    with bpy.data.libraries.load(sib, link=False) as (src, dst):
        dst.objects = [n for n in src.objects]
    arms = [o for o in dst.objects if o is not None and o.type == 'ARMATURE']
    ao = arms[0]
    bpy.context.scene.collection.objects.link(ao)
    bpy.context.view_layer.update()
    R["numbers"]["sibling_armature"] = dict(name=ao.name, bones=len(ao.data.bones), has_bfa_rig_version="bfa_rig_version" in ao.data, spine_3="spine_3" in ao.data.bones)
    check("no sockets before the property is set", rd.find_sockets(bpy.context.scene) == [])
    sb = ao.data.bones["spine_3"]
    sb["bfa_rig_socket"] = "limb_root"
    ao.matrix_world = M.copy()            # the rig is built in the body's local frame; it is NOT moved relative to the body
    bpy.context.view_layer.update()
    head_w = ao.matrix_world @ sb.head_local
    R["numbers"]["spine_3_head_to_left_shoulder_mm"] = (head_w - (M @ Vector(refs["L"]["shoulder"]))).length * 1000
    # the socket is a point: head + offset in the bone's rest space (proposal bfa_rig_socket_offset), set here to reach the shoulder
    sb["bfa_rig_socket_offset"] = list(sb.matrix_local.inverted() @ (ao.matrix_world.inverted() @ (M @ Vector(refs["L"]["shoulder"]))))
    bpy.context.view_layer.update()
    socks = rd.find_sockets(bpy.context.scene)
    check("one socket found (spine_3 + offset, limb_root)", len(socks) == 1 and "spine_3" in socks[0][0], [s_[0] for s_ in socks])
    S = socks[0][1]
    check("socket point sits at the shoulder joint without moving the rig", (S - (M @ Vector(refs["L"]["shoulder"]))).length < 1e-4, (S - (M @ Vector(refs["L"]["shoulder"]))).length * 1000)
    view = MatView("front", focus, False)
    for off, want in ((0.03, True), (0.08, False)):
        xy = view.project(S + Vector((0, 0, off)))
        rr = placement.place_part(dg, view, xy, tpl, sockets=socks)
        snapped = rr["socket"] is not None
        extra = dict(distance_mm=None if not snapped else rr["socket"]["distance"] * 1000)
        if snapped:
            extra["root_to_socket_mm"] = (rr["markers"]["shoulder"]["pos"] - S).length * 1000
        check("drop ray %d cm from the socket: snap %s" % (off * 100, want), snapped == want, extra)
        if snapped:
            g = rd.preview_geometry(dict(kind=rr["state"], result=rr, names=defn["names"]))
            check("preview marks the socket with a ring in the socket colour", any(p["role"] == "socket" and tuple(p["colour"]) == rd.COL_SOCKET for p in g["polylines"]))
    # depth: from the character's right side the left shoulder socket is behind the body; aiming at the right shoulder must not snap to it
    sv = MatView("left_side", focus, False)
    sv.fwd = Vector((1, 0, 0)); sv.eye = focus - sv.fwd * 5.0; sv.right = sv.fwd.cross(Vector((0, 0, 1))).normalized(); sv.up = sv.right.cross(sv.fwd).normalized()
    Rsh = M @ Vector(refs["R"]["shoulder"])
    rr = placement.place_part(dg, sv, sv.project(Rsh), tpl, sockets=socks)
    check("view along the arm: the left-shoulder socket 1 m behind the first surface does not snap (depth test and doubtful ray)", rr["socket"] is None and rr["state"] != "miss", dict(side=rr.get("side")))
    rr0 = placement.place_part(dg, MatView("front", focus, False), MatView("front", focus, False).project(S), tpl, sockets=socks)
    check("socket inside the first body's thickness still snaps", rr0["socket"] is not None)
    # also on a ray in 3D: a socket behind the cursor line
    check("find_socket ignores a socket behind the ray origin", placement.find_socket(S + Vector((0, 9, 0)), Vector((0, 1, 0)), [("s", S)], 0.05) is None)
else:
    check("sibling armature present", False, "not found")
# 5b. orthographic ray origin far behind the eye (like the viewport): must still place
ov = MatView("front", focus, False)
rr_o = placement.place_part(dg, ov, ov.project(M @ Vector(refs["L"]["shoulder"])), tpl)
check("orthographic view with the ray origin 500 m behind the eye places (ok)", (ov.ray_at((0, 0))[0] - ov.eye).length > 400 and rr_o["state"] == "ok", rr_o["state"])
# 6. preview geometry shapes and colours
view = MatView("front", focus, True)
Jl = M @ Vector(refs["L"]["shoulder"])
ok = placement.place_part(dg, view, view.project(Jl), tpl)
g = rd.preview_geometry(dict(kind=ok["state"], result=ok, names=defn["names"]))
roles = [p["role"] for p in g["polylines"]]
check("confident preview: 3 marker circles, 2 links, thickness ray, all green", ok["state"] == "ok" and roles.count("link") == 2 and sum(1 for x in roles if x.startswith("marker:")) == 3 and "thickness_ray" in roles and all(tuple(p["colour"]) in (rd.COL_OK, rd.COL_RAY) for p in g["polylines"]), roles)
dv = MatView("left_side", focus, False)
bad = placement.place_part(dg, dv, dv.project(Jl), tpl)
g2 = rd.preview_geometry(dict(kind=bad["state"], result=bad, names=defn["names"]))
check("doubtful preview (view along the arm): state doubtful, orange links", bad["state"] == "doubtful" and any(tuple(p["colour"]) == rd.COL_DOUBT for p in g2["polylines"]), bad["state"])
miss = placement.place_part(dg, view, (5.0, 5.0), tpl)
check("ray that misses the mesh: state miss, nothing drawn", miss["state"] == "miss" and rd.preview_geometry(dict(kind="miss", result=miss))["polylines"] == [])
check("outside the viewport: nothing drawn", rd.preview_geometry({"kind": "outside"})["polylines"] == [])
# 7. handlers must not leak
s1 = rd.DropSession(); s1.begin(None)
check("drop handler registered on begin", len(rd._session_handles) == 1)
s1.end(); s1.end()
check("drop handler removed on end (and a second end is harmless)", len(rd._session_handles) == 0 and s1.handle is None)
s2 = rd.DropSession(); s2.begin(None); s3 = rd.DropSession(); s3.begin(None)
check("two sessions: two handlers", len(rd._session_handles) == 2)
s2.end()
check("one ended: one left", len(rd._session_handles) == 1)
check("persistent handler registered", rd._persist_handle is not None)
# 8. remove markers
bpy.ops.bfa_rig.remove_markers()
check("remove markers: set and children gone", rd.marker_sets(bpy.context.scene) == [] and not [o for o in bpy.data.objects if o.name.startswith("MK ")])
rd.unregister()
check("unregister removes the leftover session handler and the persistent one", len(rd._session_handles) == 0 and rd._persist_handle is None)
R["summary"] = dict(passed=sum(1 for c in R["checks"].values() if c["ok"]), failed=[k for k, c in R["checks"].items() if not c["ok"]], total=len(R["checks"]))
write_json("t3_operator_headless.json", R)
print("T3: %s" % json.dumps(R["summary"]))
