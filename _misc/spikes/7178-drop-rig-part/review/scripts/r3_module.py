"""R3: the module in background mode (headless-safe parts only; no draw function is ever called, no GPU).
- asset file: loads, asset mark, tag, properties, preview pixel size (read only), recipe equals the sibling's arm.json
- register / unregister / re-register; shelf class attributes; operator id forms
- asset_library_type: the values the C side writes against what the Python enum reads
- resolve_definition for each route with the value Python would really read
- an exception inside modal: does the drop handler stay registered?
- a non-mesh object in the drop ray (extruded text): does placement raise?
- two marker sets on the same side: persistent lines and names
- remove markers with a marker child active; session end after unregister
args: <code dir> <out json>   (code dir: the prototype's code folder, or the patched copy)"""
import os, sys, json, types, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_common import *
code_dir, out_path = argv()[0], argv()[1]
sys.path.insert(0, code_dir)
import placement
import bfa_rig_drop as rd
R = dict(code_dir=os.path.basename(os.path.dirname(code_dir)) + "/" + os.path.basename(code_dir), checks={})

def check(name, value, info=None):
    R["checks"][name] = dict(value=value, info=info)
    print("  %-70s %s %s" % (name, value, "" if info is None else info))

# ---------------------------------------------------------------- asset file
asset = os.path.join(WORK, "assets", "rig_parts.blend")
with bpy.data.libraries.load(asset, link=False, assets_only=True) as (src, dst):
    check("asset objects in file", list(src.objects))
    dst.objects = list(src.objects)
part = bpy.data.objects["Part Arm"]
check("asset_data present", part.asset_data is not None)
check("tags", [t.name for t in part.asset_data.tags])
check("custom properties", {k: (part[k] if not k.endswith("recipe") else "%d chars" % len(part[k])) for k in part.keys()})
check("preview present", part.preview is not None)
if part.preview is not None:
    check("preview pixel size (image_size, read only)", list(part.preview.image_size))
    check("preview is custom", bool(part.preview.is_image_custom))
sib_recipe = os.path.join(os.path.dirname(WORK), "7179_arm_noscript", "code", "recipes", "arm.json")
a = json.loads(part["bfa_part_recipe"]); b = json.load(open(sib_recipe))
check("recipe parses and equals the sibling's arm.json (as JSON)", a == b)
check("recipe string equals the file text byte for byte", part["bfa_part_recipe"] == open(sib_recipe).read())
check("bone heads (marker template)", {bn.name: [round(x, 4) for x in bn.head_local] for bn in part.data.bones})

# ---------------------------------------------------------------- register
rd.register()
shelf = bpy.types.VIEW3D_AST_bfa_rig_parts
check("shelf flags", dict(bl_options=sorted(shelf.bl_options), activate=shelf.bl_activate_operator, drag=shelf.bl_drag_operator,
                           preview_size=shelf.bl_default_preview_size))
check("operator idname() equals the shelf's operator string", bpy.ops.bfa_rig.drop_part.idname() == shelf.bl_drag_operator)
check("handlers after register", dict(persist=rd._persist_handle is not None, sessions=len(rd._session_handles)))

# ---------------------------------------------------------------- enum values
py_items = {e.identifier: e.value for e in bpy.ops.bfa_rig.drop_part.get_rna_type().properties["asset_library_type"].enum_items}
c_items = {e.identifier: e.value for e in bpy.ops.poselib.blend_pose_asset.get_rna_type().properties["asset_library_type"].enum_items}
check("enum values, prototype operator", py_items)
check("enum values, C operator with the same properties (pose library)", c_items)

# what the Python side reads when C stores its own integer (C uses RNA_enum_set, which stores the raw integer)
class RV_PG_enum(bpy.types.PropertyGroup):
    __annotations__ = {"asset_library_type": rd.BFA_RIG_OT_drop_part.__annotations__["asset_library_type"]}
bpy.utils.register_class(RV_PG_enum)
bpy.types.Scene.rv_enum = bpy.props.PointerProperty(type=RV_PG_enum)
sc = bpy.context.scene
reads = {}
for ident, val in c_items.items():
    sc.rv_enum["asset_library_type"] = val
    reads[ident] = sc.rv_enum.asset_library_type
check("C writes -> Python reads", reads)

# resolve with what Python reads
def try_resolve(lt, lid, rel):
    try:
        d, n = rd.resolve_definition(bpy.context, lt, lid, rel)
        return "ok: " + n
    except Exception as ex:
        return "error: %s" % ex
lib = bpy.context.preferences.filepaths.asset_libraries.new(name="Rig Parts", directory=os.path.join(WORK, "assets"))
check("resolve LOCAL with the value read", try_resolve(reads["LOCAL"], "", "Object/Part Arm"))
check("resolve CUSTOM with the value read (context.asset is absent here, as in a drag)", try_resolve(reads["CUSTOM"], "Rig Parts", "rig_parts.blend/Object/Part Arm"))
check("resolve CUSTOM with the identifier passed directly (how the prototype's own test did it)", try_resolve("CUSTOM", "Rig Parts", "rig_parts.blend/Object/Part Arm"))
bpy.context.preferences.filepaths.asset_libraries.remove(lib)

# ---------------------------------------------------------------- exception inside modal
class Boom(Exception):
    pass
fake = types.SimpleNamespace()
fake.session = rd.DropSession(); fake.session.begin(None)
fake.release_mode = True
fake.state = {"kind": "outside"}
def bad_update(context, event):
    raise Boom("placement failed")
fake.update = bad_update
fake.cancel_drop = lambda context: rd.BFA_RIG_OT_drop_part.cancel_drop(fake, context)
fake.confirm = lambda context: rd.BFA_RIG_OT_drop_part.confirm(fake, context)
fake.report = lambda *a: None
if hasattr(rd.BFA_RIG_OT_drop_part, "_modal"):          # the patched copy splits modal into a guard and the body
    fake._modal = lambda context, event: rd.BFA_RIG_OT_drop_part._modal(fake, context, event)
ev = types.SimpleNamespace(type='MOUSEMOVE', value='NOTHING', mouse_x=0, mouse_y=0)
n_before = len(rd._session_handles)
try:
    ret = rd.BFA_RIG_OT_drop_part.modal(fake, bpy.context, ev)
    outcome = "returned %s" % ret
except Boom:
    outcome = "exception escaped modal (Blender ends the operator and does not call cancel())"
check("modal with an exception in update", outcome)
check("drop handlers registered before / after the exception", [n_before, len(rd._session_handles)])
fake.session.end()

# same in invoke: a stand-in context whose window manager accepts the modal handler; the first update raises
inv = types.SimpleNamespace(asset_library_type='LOCAL', asset_library_identifier="", relative_asset_identifier="Object/Part Arm",
                            release_confirm=False, report=lambda *a: None)
inv.update = bad_update
ctx = types.SimpleNamespace(scene=bpy.context.scene, window=None, preferences=bpy.context.preferences,
                            window_manager=types.SimpleNamespace(modal_handler_add=lambda op: None))
ev2 = types.SimpleNamespace(type='LEFTMOUSE', value='PRESS', mouse_x=0, mouse_y=0)
n_before = len(rd._session_handles)
try:
    ret = rd.BFA_RIG_OT_drop_part.invoke(inv, ctx, ev2)
    outcome = "returned %s" % ret
except Boom:
    outcome = "exception escaped invoke after the modal handler was added"
check("invoke with an exception in the first update", outcome)
check("drop handlers registered before / after (invoke)", [n_before, len(rd._session_handles)])
if inv.__dict__.get("session") is not None:
    inv.session.end()

# ---------------------------------------------------------------- a non-mesh object in the ray
body = bpy.data.objects["BIPED Light"]
MW = body.matrix_world
cu = bpy.data.curves.new("rv_text", 'FONT'); cu.body = "AB"; cu.extrude = 0.02; cu.size = 0.3
to = bpy.data.objects.new("rv_text", cu); sc.collection.objects.link(to)
to.location = MW @ Vector((0.1, -0.6, 1.3)); to.rotation_euler = (1.5708, 0, 0)
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
tpl = rd.template_from(rd.definition_from_object(part))
v = PixView(MW @ Vector((0, 0, 1.2)), (0, -1, 0), (0, 0, 1), persp=False)
hit = sc.ray_cast(dg, *v.ray_at(v.project(MW @ Vector((0.2, 0, 1.4)))))
check("first object in the ray", hit[4].name if hit[0] else None)
try:
    r = placement.place_part(dg, v, v.project(MW @ Vector((0.2, 0, 1.4))), tpl)
    check("place_part with a text object in the ray", "state %s, object %s" % (r["state"], r["object"].name if r["object"] else None))
except Exception as ex:
    check("place_part with a text object in the ray", "raises %s: %s" % (type(ex).__name__, ex))
bpy.data.objects.remove(to)
dg = bpy.context.evaluated_depsgraph_get()

# ---------------------------------------------------------------- two marker sets on the same side
defn = rd.definition_from_object(part)
v = PixView(MW @ Vector((0, 0, 1.2)), (0, -1, 0), (0, 0, 1), persp=True)
r = placement.place_part(dg, v, v.project(MW @ Vector((0.195, 0, 1.415))), tpl)
s1 = rd.create_markers(bpy.context, r, defn, body.name, "Part Arm")
s2 = rd.create_markers(bpy.context, r, defn, body.name, "Part Arm")
bpy.context.view_layer.update()
check("names of the second set", [s2.name] + sorted(c.name for c in s2.children))
pls = rd.marker_sets_geometry(sc)
check("persistent polylines for 2 sets (want 2)", len(pls), [len(p["points"]) for p in pls])
# remove markers with a marker of set 1 active: only set 1 goes
bpy.context.view_layer.objects.active = s1.children[0]
n_sets = len(rd.marker_sets(sc))
with bpy.context.temp_override(active_object=s1.children[0]):
    bpy.ops.bfa_rig.remove_markers()
check("remove with a marker active: sets before / after", [n_sets, len(rd.marker_sets(sc))])
bpy.ops.bfa_rig.remove_markers()

# ---------------------------------------------------------------- session alive during unregister, then ended
s = rd.DropSession(); s.begin(None)
rd.unregister()
try:
    s.end()
    check("session.end() after unregister", "no error")
except Exception as ex:
    check("session.end() after unregister", "raises %s: %s" % (type(ex).__name__, ex))
rd.register()
check("re-register works, handlers", dict(persist=rd._persist_handle is not None, sessions=len(rd._session_handles)))
rd.unregister()
check("after final unregister", dict(persist=rd._persist_handle, sessions=len(rd._session_handles), op=hasattr(bpy.types, "BFA_RIG_OT_drop_part")))
dump(out_path, R)
print("R3 done")
