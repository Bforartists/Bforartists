"""Drop a rig part from the asset shelf onto a mesh and fit it inside by "centre of thickness" (research prototype, #7178).

What is here
  VIEW3D_AST_bfa_rig_parts  asset shelf for objects tagged bfa_rig_part (click or drag starts the operator)
  BFA_RIG_OT_drop_part      modal: follows the mouse, previews, places marker empties on release
  BFA_RIG_OT_remove_markers / VIEW3D_PT_bfa_rig_parts (sidebar tab "Rig")
The geometry decisions are in preview_geometry() / marker_sets_geometry() (plain data, tested headless);
the draw function only turns that into GPU batches and is never run headless (it can crash the driver there).
The placement maths is in placement.py (same folder).
"""
import bpy
import os
import sys
import json
import math
from mathutils import Vector, Matrix
from bpy.props import EnumProperty, StringProperty, BoolProperty

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import placement

COL_OK = (0.25, 1.0, 0.45, 1.0)          # confident placement
COL_DOUBT = (1.0, 0.55, 0.1, 1.0)        # doubtful: no exit point, too thick (ray along the limb), or ray missed
COL_SOCKET = (0.3, 0.8, 1.0, 1.0)        # socket under the drop ray
COL_RAY = (1.0, 1.0, 1.0, 0.6)           # the thickness ray (entry to exit)
COL_SET = (0.9, 0.9, 0.3, 1.0)           # lines of a placed marker set
MARKER_SIZE = 0.025                      # empty display size, metres
COLLECTION = "Rig Markers"
_defs = {}                               # part definition cache: (path, name) -> dict
_persist_handle = None
_session_handles = []                    # live drop-preview handlers (a leak shows up here)


# --------------------------------------------------------------------------------------------- part definition
def definition_from_object(obj, origin="local"):
    """Part definition from the asset object's custom properties and marker bones."""
    names = json.loads(obj["bfa_part_markers"])
    root = obj.get("bfa_part_root", names[0])
    heads = {n: Vector(obj.data.bones[n].head_local) for n in names}
    recipe = obj.get("bfa_part_recipe", "{}")
    try:
        recipe_id = json.loads(recipe).get("part", "")
    except ValueError:
        recipe_id = ""
    return dict(kind=obj["bfa_part_kind"], names=names, root=root, offsets={n: heads[n] - heads[root] for n in names},
                recipe=recipe, recipe_id=recipe_id, max_thickness=float(obj.get("bfa_part_max_thickness", 0.35)), origin=origin)


def template_from(defn):
    return dict(root=defn["root"], markers={n: Vector(v) for n, v in defn["offsets"].items()}, max_thickness=defn["max_thickness"])


def read_definition_from_file(path, name):
    """Appends the object from the library file, reads it, removes it again (cached per file and name)."""
    key = (os.path.normcase(path), name)
    if key in _defs:
        return _defs[key]
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        if name not in src.objects:
            raise KeyError("no object %r in %s" % (name, os.path.basename(path)))
        dst.objects = [name]
    obj = dst.objects[0]
    arm = obj.data
    defn = definition_from_object(obj, origin=os.path.basename(path))
    bpy.data.objects.remove(obj)
    if arm is not None and arm.users == 0:
        bpy.data.armatures.remove(arm)
    _defs[key] = defn
    return defn


def resolve_definition(context, library_type="", library_id="", relative_id=""):
    """The three shelf properties are the primary route (the drag operator is invoked before the item is marked active, so context.asset is very likely missing then); context.asset is the fallback. Returns (definition, name) or raises."""
    name = relative_id.replace("\\", "/").split("/")[-1] if relative_id else ""
    if relative_id and library_type == "LOCAL" and name in bpy.data.objects:
        return definition_from_object(bpy.data.objects[name], "local"), name
    if relative_id and library_type == "CUSTOM":
        for lib in context.preferences.filepaths.asset_libraries:
            if lib.name == library_id:
                rel = relative_id.replace("\\", "/")
                i = rel.lower().find(".blend/")
                if i >= 0:
                    return read_definition_from_file(os.path.join(lib.path, rel[:i + 6]), rel[i + 7:].split("/")[-1]), rel[i + 7:].split("/")[-1]
    asset = getattr(context, "asset", None)
    if asset is not None:
        if asset.local_id is not None:
            return definition_from_object(asset.local_id, "local"), asset.name
        return read_definition_from_file(asset.full_library_path, asset.name), asset.name
    raise KeyError("no asset to place")


# --------------------------------------------------------------------------------------------- views and sockets
class RegionView:
    """The placement 'view' for a 3D View WINDOW region."""
    def __init__(self, region, rv3d):
        self.region, self.rv3d = region, rv3d

    def ray_at(self, xy):
        from bpy_extras import view3d_utils
        return (view3d_utils.region_2d_to_origin_3d(self.region, self.rv3d, xy),
                view3d_utils.region_2d_to_vector_3d(self.region, self.rv3d, xy).normalized())

    def project(self, pt):
        from bpy_extras import view3d_utils
        p = view3d_utils.location_3d_to_region_2d(self.region, self.rv3d, pt)
        return None if p is None else (p.x, p.y)


def view3d_under_mouse(window, mx, my):
    """(area, region, rv3d) of the 3D View WINDOW region under window coordinates, else None."""
    if window is None:
        return None
    def inside(r):
        return r.x <= mx < r.x + r.width and r.y <= my < r.y + r.height
    for area in window.screen.areas:
        if area.type != 'VIEW_3D':
            continue
        # REVIEW PATCH: with region overlap (the default) the WINDOW region also lies under the asset shelf, the toolbar,
        # the sidebar and the headers; a release over one of those must not place.
        if any(r.type != 'WINDOW' and r.width > 1 and r.height > 1 and inside(r) for r in area.regions):
            continue
        for r in area.regions:
            if r.type == 'WINDOW' and inside(r):
                return area, r, r.data
    return None


def find_sockets(scene):
    """Sockets: bones with the custom property bfa_rig_socket (a kind string such as "limb_root") on an armature whose data
    has bfa_rig_version. The socket is a POINT: the bone head plus the optional bfa_rig_socket_offset (float[3], in the bone's
    rest space, like bfa_rig_pivot in the rig description note). Both fields are proposals, see FINDINGS.
    -> list of (label, world position)."""
    out = []
    for o in scene.objects:
        if o.type == 'ARMATURE' and "bfa_rig_version" in o.data:
            for b in o.data.bones:
                if "bfa_rig_socket" in b:
                    off = Vector(tuple(b["bfa_rig_socket_offset"])) if "bfa_rig_socket_offset" in b else Vector()
                    pos = o.matrix_world @ (b.matrix_local @ off)       # matrix_local: rest matrix of the bone, origin = head
                    out.append(("%s:%s (%s)" % (o.name, b.name, b["bfa_rig_socket"]), pos))
    return out


# --------------------------------------------------------------------------------------------- geometry (data only)
def _circle(centre, right, up, radius, n=16):
    return [centre + (right * math.cos(2 * math.pi * i / n) + up * math.sin(2 * math.pi * i / n)) * radius for i in range(n + 1)]


def preview_geometry(state, view_axes=None):
    """What the drop preview draws, as data. state = dict(kind, result, names).
    Returns dict(kind, polylines=[dict(points, colour, width, role)]). kind 'outside'/'miss' draws nothing."""
    right, up = (Vector(view_axes[0]), Vector(view_axes[1])) if view_axes else (Vector((1, 0, 0)), Vector((0, 0, 1)))
    out = dict(kind=state.get("kind", "outside"), polylines=[])
    res = state.get("result")
    if out["kind"] not in ("ok", "doubtful") or not res:
        return out
    pl = out["polylines"]
    base = COL_OK if out["kind"] == "ok" else COL_DOUBT
    order = [n for n in state.get("names", list(res["markers"])) if n in res["markers"]]
    for n in order:
        m = res["markers"][n]
        pl.append(dict(points=_circle(m["pos"], right, up, MARKER_SIZE), colour=COL_OK if m["confident"] else COL_DOUBT, width=2.0, role="marker:" + n))
    for a, b in zip(order, order[1:]):
        pl.append(dict(points=[res["markers"][a]["pos"], res["markers"][b]["pos"]], colour=base, width=3.0, role="link"))
    root = res["markers"].get(res["root"])
    if root and root.get("entry") is not None and root.get("exit") is not None:
        pl.append(dict(points=[root["entry"], root["exit"]], colour=COL_RAY, width=1.0, role="thickness_ray"))
    if res.get("socket"):
        pl.append(dict(points=_circle(res["socket"]["position"], right, up, 0.05), colour=COL_SOCKET, width=3.0, role="socket"))
    return out


def marker_sets_geometry(scene):
    """Lines between the markers of every marker set in the scene (placed sets)."""
    pls = []
    for o in scene.objects:
        if o.type == 'EMPTY' and "bfa_marker_part" in o:
            try:
                info = json.loads(o["bfa_marker_part"])
            except ValueError:
                continue
            kids = {c.get("bfa_marker_name", c.name.split(" ")[-1]): c for c in o.children}   # REVIEW PATCH
            pts = [kids[n].matrix_world.translation.copy() for n in info.get("markers", []) if n in kids]
            if len(pts) > 1:
                pls.append(dict(points=pts, colour=COL_SET, width=2.0, role="set"))
    return pls


# --------------------------------------------------------------------------------------------- drawing (never run headless)
def _draw_polylines(polylines):
    import gpu
    from gpu_extras.batch import batch_for_shader
    shader = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')     # same look on OpenGL and Vulkan for lines wider than 1 px
    gpu.state.blend_set('ALPHA')
    gpu.state.depth_test_set('NONE')                                 # markers inside the mesh stay visible
    vp = gpu.state.viewport_get()
    for p in polylines:
        batch = batch_for_shader(shader, 'LINE_STRIP', {"pos": [tuple(v) for v in p["points"]]})
        shader.bind()
        shader.uniform_float("viewportSize", (vp[2], vp[3]))
        shader.uniform_float("lineWidth", p["width"])
        shader.uniform_float("color", p["colour"])
        batch.draw(shader)
    gpu.state.depth_test_set('NONE')
    gpu.state.blend_set('NONE')


def _draw_persistent():
    _draw_polylines(marker_sets_geometry(bpy.context.scene))


_preview = {"state": {"kind": "outside"}}


def _draw_preview():
    rv3d = bpy.context.region_data
    axes = None
    if rv3d is not None:
        m = rv3d.view_matrix.inverted().to_3x3()
        axes = (m @ Vector((1, 0, 0)), m @ Vector((0, 1, 0)))
    _draw_polylines(preview_geometry(_preview["state"], axes)["polylines"])


class DropSession:
    """Handler and cursor bookkeeping of one drop, kept apart from the operator so it can be tested headless."""
    def __init__(self):
        self.handle, self.window = None, None

    def begin(self, window):
        self.window = window
        if window is not None:
            window.cursor_modal_set('CROSSHAIR')
        _preview["state"] = {"kind": "outside"}
        self.handle = bpy.types.SpaceView3D.draw_handler_add(_draw_preview, (), 'WINDOW', 'POST_VIEW')
        _session_handles.append(self.handle)

    def end(self):
        if self.handle is not None:
            if self.handle in _session_handles:     # REVIEW PATCH: unregister() may have removed it already
                bpy.types.SpaceView3D.draw_handler_remove(self.handle, 'WINDOW')
                _session_handles.remove(self.handle)
            self.handle = None
        if self.window is not None:
            self.window.cursor_modal_restore()
            self.window = None
        _preview["state"] = {"kind": "outside"}


# --------------------------------------------------------------------------------------------- markers in the scene
def create_markers(context, result, defn, obj_name="", asset_name=""):
    """One sphere Empty per marker (children of one set Empty) in collection 'Rig Markers'. Returns the set Empty."""
    scene = context.scene
    coll = bpy.data.collections.get(COLLECTION)
    if coll is None:
        coll = bpy.data.collections.new(COLLECTION)
    if coll.name not in scene.collection.children:
        scene.collection.children.link(coll)
    side = result.get("side", "L")
    part = defn["kind"]
    parent = bpy.data.objects.new("Markers %s.%s" % (part, side), None)
    parent.empty_display_type, parent.empty_display_size = 'PLAIN_AXES', 0.05
    parent["bfa_marker_part"] = json.dumps(dict(kind=part, recipe=defn["recipe_id"], asset=asset_name, root=defn["root"],
                                                markers=defn["names"], side=side, target=obj_name))
    coll.objects.link(parent)
    for n in defn["names"]:
        e = bpy.data.objects.new("MK %s.%s %s" % (part, side, n), None)
        e.empty_display_type, e.empty_display_size = 'SPHERE', MARKER_SIZE
        e.location = result["markers"][n]["pos"]
        e["bfa_marker_confident"] = bool(result["markers"][n]["confident"])
        e["bfa_marker_name"] = n               # REVIEW PATCH: a second set gets ".001" names; read the marker from here
        coll.objects.link(e)
        e.parent = parent                      # the set Empty sits at the origin without rotation: no inverse matrix needed
    return parent


def marker_sets(scene):
    return [o for o in scene.objects if o.type == 'EMPTY' and "bfa_marker_part" in o]


def remove_marker_set(set_obj):
    n = 0
    for c in list(set_obj.children):
        bpy.data.objects.remove(c)
        n += 1
    bpy.data.objects.remove(set_obj)
    return n + 1


# --------------------------------------------------------------------------------------------- operators
def _redraw_3d(context):
    wm = context.window_manager
    for w in wm.windows:
        for a in w.screen.areas:
            if a.type == 'VIEW_3D':
                a.tag_redraw()


class BFA_RIG_OT_drop_part(bpy.types.Operator):
    """Place a rig part on a character: the root marker goes to the centre of the mesh thickness under the cursor"""
    bl_idname = "bfa_rig.drop_part"
    bl_label = "Place Part"
    bl_options = {'REGISTER', 'UNDO'}

    # REVIEW PATCH: the shelf writes the C integer (eAssetLibraryType: LOCAL 1, ALL 2, ESSENTIALS 3, ONLINE_ESSENTIALS 4,
    # CUSTOM 100) with RNA_enum_set; without explicit numbers Python numbers the items 0..4 and reads CUSTOM as ''.
    asset_library_type: EnumProperty(items=[('ALL', "All", "", 2), ('LOCAL', "Local", "", 1), ('ESSENTIALS', "Essentials", "", 3),
                                            ('ONLINE_ESSENTIALS', "Online Essentials", "", 4), ('CUSTOM', "Custom", "", 100)],
                                     default='LOCAL', options={'HIDDEN', 'SKIP_SAVE'})
    asset_library_identifier: StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    relative_asset_identifier: StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    release_confirm: BoolProperty(default=False, options={'HIDDEN', 'SKIP_SAVE'}, description="Confirm when the start button is released")

    @classmethod
    def poll(cls, context):
        return context.mode in {'OBJECT', 'POSE'}

    def invoke(self, context, event):
        try:
            self.defn, self.asset_name = resolve_definition(context, self.asset_library_type, self.asset_library_identifier, self.relative_asset_identifier)
        except Exception as ex:
            self.report({'ERROR'}, "Rig part: %s" % ex)
            return {'CANCELLED'}
        self.template = template_from(self.defn)
        self.sockets = find_sockets(context.scene)
        # drag from the shelf: the start button is still down, release places. Click on the shelf: a later click places.
        self.release_mode = self.release_confirm or event.value in {'CLICK_DRAG', 'PRESS'}
        self.init_type = event.type if event.type in {'LEFTMOUSE', 'RIGHTMOUSE', 'MIDDLEMOUSE'} else 'LEFTMOUSE'
        print("BFA_RIG drop invoked: event type=%s value=%s -> %s" % (event.type, event.value, "confirm on release" if self.release_mode else "confirm on click"))
        self.state = {"kind": "outside", "names": self.defn["names"]}
        self.session = DropSession()
        self.session.begin(context.window)
        try:
            self.update(context, event)
        except Exception as ex:          # REVIEW PATCH: never leave the preview handler and the cursor behind
            self.session.end()
            self.report({'ERROR'}, "Rig part: %s" % ex)
            return {'CANCELLED'}
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def update(self, context, event):
        hit = view3d_under_mouse(context.window, event.mouse_x, event.mouse_y)
        if hit is None:
            self.state = {"kind": "outside", "names": self.defn["names"]}
        else:
            area, region, rv3d = hit
            self.region = region
            res = self.place(context, RegionView(region, rv3d), (event.mouse_x - region.x, event.mouse_y - region.y))
            self.state = {"kind": res["state"], "result": res, "names": self.defn["names"]}
        _preview["state"] = self.state
        _redraw_3d(context)

    def place(self, context, view, xy):
        follow = bool(getattr(context.window_manager, "bfa_rig_follow_limb", False))
        # REVIEW PATCH: in an orthographic view region_2d_to_origin_3d puts the origin clip_end / 2 behind the eye
        # (500 m with the default clip_end of 1000 m), so the default max_dist of 20 m never reached the mesh.
        return placement.place_part(context.evaluated_depsgraph_get(), view, xy, self.template, frame=None,
                                    orient="longest_axis" if follow else None, sockets=self.sockets or None, max_dist=1.0e7)

    def modal(self, context, event):
        # REVIEW PATCH: a Python error in modal ends the operator without cancel() (the RNA result falls back to its
        # default), so the drop handler and the modal cursor would stay. Clean up here instead.
        try:
            return self._modal(context, event)
        except Exception as ex:
            self.session.end()
            _redraw_3d(context)
            self.report({'ERROR'}, "Rig part: %s" % ex)
            return {'CANCELLED'}

    def _modal(self, context, event):
        if event.type in {'MIDDLEMOUSE', 'WHEELUPMOUSE', 'WHEELDOWNMOUSE', 'TRACKPADPAN', 'TRACKPADZOOM'}:
            return {'PASS_THROUGH'}
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            return self.cancel_drop(context)
        if event.type == 'MOUSEMOVE':
            self.update(context, event)
        elif event.type == 'LEFTMOUSE' and event.value == ('RELEASE' if self.release_mode else 'PRESS'):
            self.update(context, event)
            return self.confirm(context)
        return {'RUNNING_MODAL'}

    def confirm(self, context):
        res = self.state.get("result")
        if self.state["kind"] not in ("ok", "doubtful") or not res:
            self.report({'WARNING'}, "Drop the part on a mesh: nothing placed")
            return self.cancel_drop(context)
        self.session.end()
        create_markers(context, res, self.defn, res["object"].name if res.get("object") else "", self.asset_name)
        if self.state["kind"] == "doubtful":
            self.report({'WARNING'}, "Placed, but some markers are doubtful (orange): check them")
        _redraw_3d(context)
        return {'FINISHED'}

    def cancel_drop(self, context):
        self.session.end()
        _redraw_3d(context)
        return {'CANCELLED'}

    def cancel(self, context):          # called by the window manager when the operator is cancelled from outside
        self.session.end()


class BFA_RIG_OT_remove_markers(bpy.types.Operator):
    """Remove the marker set of the active object, or all marker sets when none is active"""
    bl_idname = "bfa_rig.remove_markers"
    bl_label = "Remove Markers"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        sets = marker_sets(context.scene)
        act = context.active_object
        mine = [s for s in sets if act is not None and (act == s or act.parent == s)]
        n = sum(remove_marker_set(s) for s in (mine or sets))
        self.report({'INFO'}, "Removed %d objects" % n)
        return {'FINISHED'}


class VIEW3D_PT_bfa_rig_parts(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Rig"
    bl_label = "Rig Parts"

    def draw(self, context):
        layout = self.layout
        layout.prop(context.window_manager, "bfa_rig_follow_limb", text="Follow limb axis")
        sets = marker_sets(context.scene)
        if not sets:
            layout.label(text="No marker sets yet. Drag a part from the shelf.")
        for s in sets:
            layout.label(text=s.name)
        if hasattr(bpy.types, "BFA_RIG_OT_build_part"):
            layout.operator("bfa_rig.build_part", text="Build", icon='BONE_DATA')
        layout.operator("bfa_rig.remove_markers", icon='TRASH')


class VIEW3D_AST_bfa_rig_parts(bpy.types.AssetShelf):
    bl_space_type = 'VIEW_3D'
    bl_options = {'DEFAULT_VISIBLE'}
    bl_activate_operator = "BFA_RIG_OT_drop_part"
    bl_drag_operator = "BFA_RIG_OT_drop_part"
    bl_default_preview_size = 64

    @classmethod
    def poll(cls, context):
        return context.mode in {'OBJECT', 'POSE'}

    @classmethod
    def asset_poll(cls, asset):
        return asset.id_type == 'OBJECT' and "bfa_rig_part" in [t.name for t in asset.metadata.tags]

    @classmethod
    def draw_context_menu(cls, context, asset, layout):
        layout.operator("bfa_rig.drop_part", text="Place Part", icon='EMPTY_DATA')


classes = (BFA_RIG_OT_drop_part, BFA_RIG_OT_remove_markers, VIEW3D_PT_bfa_rig_parts, VIEW3D_AST_bfa_rig_parts)


def register():
    global _persist_handle
    bpy.types.WindowManager.bfa_rig_follow_limb = BoolProperty(
        name="Follow limb axis", default=False,
        description="Turn the part along the longest axis of the mesh under the cursor (for meshes that are not a T-pose biped)")
    for c in classes:
        bpy.utils.register_class(c)
    if _persist_handle is None:
        _persist_handle = bpy.types.SpaceView3D.draw_handler_add(_draw_persistent, (), 'WINDOW', 'POST_VIEW')


def unregister():
    global _persist_handle
    if _persist_handle is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_persist_handle, 'WINDOW')
        _persist_handle = None
    for h in list(_session_handles):
        bpy.types.SpaceView3D.draw_handler_remove(h, 'WINDOW')
        _session_handles.remove(h)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    del bpy.types.WindowManager.bfa_rig_follow_limb
