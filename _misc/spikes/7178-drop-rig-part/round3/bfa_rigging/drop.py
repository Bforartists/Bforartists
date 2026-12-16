# SPDX-License-Identifier: GPL-2.0-or-later
"""Drag a rig part from the asset shelf to a glowing target and build it on release (research prototype, #7178 round 3).

  BFA_RIG_OT_drop_part       modal: follows the mouse, finds the target, pre-draws what will be built, builds on release
  BFA_RIG_OT_build_state     builds from a stored preview state (the release calls the same code; headless tests call it)
  BFA_RIG_OT_remove_last     removes the part built last
The shelf (VIEW3D_AST_bfa_rig_parts) and the sidebar panel (VIEW3D_PT_bfa_rig_kit) live in shelf.py.

While dragging: the wheel cycles the part's variants, F flips which end of the limb is the root, Esc or right button cancels.
The geometry decisions are in preview_geometry() (plain data, tested headless); the draw function only turns that into GPU
batches and is never run headless (it can crash the driver there). The limb finder is limb.py (tube.py only for comparison),
the builder is build.py.
"""
import bpy
import os
import sys
import json
import math
import time
import numpy as np
from mathutils import Vector
from bpy.props import EnumProperty, StringProperty, BoolProperty, FloatProperty

from . import placement
from . import tube
from . import limb
from . import build as build_part

COL_OK = (0.25, 1.0, 0.45, 1.0)          # a limb was found
COL_DOUBT = (1.0, 0.55, 0.1, 1.0)        # no limb: the ray misses, is too thick, or runs along the limb
COL_SOCKET = (0.3, 0.8, 1.0, 0.55)       # a socket of the right kind somewhere in the scene
COL_SOCKET_HOT = (0.6, 1.0, 1.0, 1.0)    # the socket the drop will use
COL_ROOT = (1.0, 0.85, 0.2, 1.0)         # the root end
COL_BONE = (0.9, 0.9, 0.95, 0.95)        # ghost bone joints
COL_BONE_EDGE = (1.0, 0.95, 0.55, 1.0)   # ghost bone outlines: bright yellow-white so they read over a grey mesh
COL_RING = (0.25, 1.0, 0.45, 0.55)       # rings along the limb
COL_PATCH = (0.25, 1.0, 0.45, 0.30)      # the area of the target mesh the part will be built into
FINDER = "limb"                          # "limb" (round 3, view independent) or "tube" (round 2 ray walk, kept for comparison only)
DEFAULT_LIMB_LENGTH = 0.70               # shoulder to fingertip of a part built on a socket with no mesh under it (the biped arm proportions)
SOCKET_RADIUS = 0.05                     # a socket counts when the drop ray passes within 5 cm
INVOKES = []                             # one record per invoke (tests read the real start event from here)
_session_handles = []                    # live drop-preview handlers (a leak shows up here)
LAST_BUILT = {}                          # what the last build made, for "Remove last built part"
_state_for_exec = {}                     # the preview state BFA_RIG_OT_build_state builds from
SEARCH_BUDGET_MS = 20.0                  # a search that costs more than this is throttled to the newest mouse position


# --------------------------------------------------------------------------------------------- part definition
def definition_from_object(obj, origin="local"):
    """Part definition from the asset object's custom properties. The recipes travel with the asset (bfa_part_recipes)."""
    recipes = json.loads(obj["bfa_part_recipes"]) if "bfa_part_recipes" in obj else {}
    variants = json.loads(obj["bfa_part_variants"])
    return dict(kind=obj["bfa_part_kind"], variants=variants, default=obj.get("bfa_part_default", variants[0]["id"]), recipes=recipes,
                plug=obj.get("bfa_part_plug", "limb_root"), origin=origin)


_defs = {}


def read_definition_from_file(path, name):
    """Reads the part from a library file: the object is loaded into bpy.data (never linked into a scene), read and removed again."""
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
    """The three shelf properties are the primary route (the drag operator is invoked before the item is marked active, so
    context.asset is very likely missing then); context.asset is the fallback. Returns (definition, name) or raises."""
    name = relative_id.replace("\\", "/").split("/")[-1] if relative_id else ""
    if relative_id and library_type == "LOCAL" and name in bpy.data.objects:
        return definition_from_object(bpy.data.objects[name], "local"), name
    if relative_id and library_type == "CUSTOM":
        for lib in context.preferences.filepaths.asset_libraries:
            if lib.name == library_id:
                rel = relative_id.replace("\\", "/")
                i = rel.lower().find(".blend/")
                if i >= 0:
                    nm = rel[i + 7:].split("/")[-1]
                    return read_definition_from_file(os.path.join(lib.path, rel[:i + 6]), nm), nm
    asset = getattr(context, "asset", None)
    if asset is not None:
        if asset.local_id is not None:
            return definition_from_object(asset.local_id, "local"), asset.name
        return read_definition_from_file(asset.full_library_path, asset.name), asset.name
    raise KeyError("no asset to place")


# --------------------------------------------------------------------------------------------- views and sockets
class RegionView:
    """The view of a 3D View WINDOW region (the same two methods the headless test views have)."""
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
    """(area, region, rv3d) of the 3D View WINDOW region under window coordinates, else None. Points over the shelf, sidebar,
    toolbar and headers do not count (the WINDOW region lies under them with region overlap)."""
    if window is None:
        return None

    def inside(r):
        return r.x <= mx < r.x + r.width and r.y <= my < r.y + r.height
    for area in window.screen.areas:
        if area.type != 'VIEW_3D':
            continue
        if any(r.type != 'WINDOW' and r.width > 1 and r.height > 1 and inside(r) for r in area.regions):
            continue
        for r in area.regions:
            if r.type == 'WINDOW' and inside(r):
                return area, r, r.data
    return None


def find_sockets(scene, kind="limb_root"):
    """Sockets of `kind`: bones with the custom property bfa_rig_socket on an armature whose data has bfa_rig_version. A socket is a
    POINT: the bone head plus bfa_rig_socket_offset (float[3], in the bone's rest space). Proposal, see FINDINGS.
    -> list of dict(label, pos, armature, bone, side, kind)."""
    out = []
    kinds = [k.strip() for k in kind.split(",")]          # a part may plug into more than one kind of socket ("limb_root,digit_root")
    for o in scene.objects:
        if o.type == 'ARMATURE' and "bfa_rig_version" in o.data:
            for b in o.data.bones:
                if "bfa_rig_socket" in b and b["bfa_rig_socket"] in kinds:
                    off = Vector(tuple(b["bfa_rig_socket_offset"])) if "bfa_rig_socket_offset" in b else Vector()
                    pos = o.matrix_world @ (b.matrix_local @ off)
                    side = b.get("bfa_rig_socket_side", "")
                    out.append(dict(label="%s:%s" % (o.name, b.name), pos=pos, armature=o.name, bone=b.name, side=side, kind=b["bfa_rig_socket"]))
    return out


def nearest_socket(origin, direction, sockets, radius=SOCKET_RADIUS, t_range=None):
    """index of the socket nearest to the ray line within `radius` (in front of the origin; t_range limits the depth), else None"""
    hit = placement.find_socket(origin, direction, [(s["label"], s["pos"]) for s in sockets], radius, t_range)
    return None if hit is None else hit[0]


# --------------------------------------------------------------------------------------------- geometry (data only)
def _circle(centre, right, up, radius, n=16):
    return [centre + (right * math.cos(2 * math.pi * i / n) + up * math.sin(2 * math.pi * i / n)) * radius for i in range(n + 1)]


def _tangent_basis(t):
    a = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
    e1 = t.cross(a).normalized()
    return e1, t.cross(e1).normalized()


def preview_geometry(state, view_axes=None):
    """What the drop preview draws, as data. state = dict(kind, tube, sockets, socket_index, reason, ray).
    Returns dict(kind, doubtful, message, polylines=[dict(points, colour, width, role)]).
    Roles: socket (every matching socket), socket_hot (the one the drop uses), centre_line, ring, root, tip, joint:<name>,
    bone:<a>-<b> (a ghost bone: a line along the limb between two joints plus a small diamond), seed (doubtful: where the ray went)."""
    right, up = (Vector(view_axes[0]), Vector(view_axes[1])) if view_axes else (Vector((1, 0, 0)), Vector((0, 0, 1)))
    out = dict(kind=state.get("kind", "outside"), doubtful=False, message=state.get("reason", ""), polylines=[], faces=[])
    pl = out["polylines"]
    hot = state.get("socket_index")
    for i, s in enumerate(state.get("sockets", [])):
        if i == hot:
            pl.append(dict(points=_circle(s["pos"], right, up, 0.045), colour=COL_SOCKET_HOT, width=4.0, role="socket_hot"))
            pl.append(dict(points=_circle(s["pos"], right, up, 0.028), colour=COL_SOCKET_HOT, width=2.0, role="socket_hot"))
        else:
            pl.append(dict(points=_circle(s["pos"], right, up, 0.04), colour=COL_SOCKET, width=2.0, role="socket"))
    t = state.get("tube")
    if out["kind"] == "outside" or not t:
        return out
    if not t.get("ok"):
        out["doubtful"] = True
        c0 = t.get("c0")
        if c0 is not None:
            pl.append(dict(points=_circle(c0, right, up, 0.03), colour=COL_DOUBT, width=3.0, role="seed"))
            pl.append(dict(points=[c0 - right * 0.03 - up * 0.03, c0 + right * 0.03 + up * 0.03], colour=COL_DOUBT, width=3.0, role="seed"))
            pl.append(dict(points=[c0 - right * 0.03 + up * 0.03, c0 + right * 0.03 - up * 0.03], colour=COL_DOUBT, width=3.0, role="seed"))
        return out
    pts, rad = t["points"], t["radii"]
    if t.get("acc") is not None and t.get("obj") is not None and t["obj"].name in _caches:
        if "_tris" not in t:          # the patch as triangles, once per found limb (a drag over one limb draws the same array)
            t["_tris"] = limb.patch_triangles(_caches[t["obj"].name], t["acc"], t.get("points"))
        out["faces"].append(dict(tris=t["_tris"], colour=COL_PATCH, role="patch"))
    pl.append(dict(points=[p.copy() for p in pts], colour=COL_RING, width=1.5, role="centre_line"))
    n = len(pts)
    step = max(1, n // 14)
    for i in range(0, n, step):
        tg = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)])
        if tg.length < 1e-9:
            continue
        e1, e2 = _tangent_basis(tg.normalized())
        pl.append(dict(points=_circle(pts[i], e1, e2, max(rad[i], 0.004)), colour=COL_RING, width=1.5, role="ring"))
    root = pts[0]
    pl.append(dict(points=_circle(root, right, up, 0.035), colour=COL_ROOT, width=4.0, role="root"))
    pl.append(dict(points=[root - right * 0.045, root + right * 0.045], colour=COL_ROOT, width=3.0, role="root"))
    pl.append(dict(points=[root - up * 0.045, root + up * 0.045], colour=COL_ROOT, width=3.0, role="root"))
    pl.append(dict(points=_circle(pts[-1], right, up, 0.012), colour=COL_RING, width=2.0, role="tip"))
    joints = t["joints"]
    for name, p, _s in joints:
        pl.append(dict(points=_circle(p, right, up, 0.014), colour=COL_BONE, width=3.0, role="joint:" + name))
    arc = t["arc"]
    r_limb = sorted(rad)[len(rad) // 2]
    for (na, pa, sa), (nb, pb_, sb) in zip(joints, joints[1:]):
        ln = (pb_ - pa).length
        if ln < 1e-6:
            continue
        # review round 3: each planned bone as an octahedral bone outline (head, tail and a ring of four points 10 % of the length
        # from the head, width 0.1 of the length capped by the limb radius): 8 edges drawn as one strip, plus a fine line along the medial line
        ax = (pb_ - pa) / ln
        e1, e2 = _tangent_basis(ax)
        w = min(0.1 * ln, r_limb)
        mid = pa + ax * (0.1 * ln)
        r1, r2, r3, r4 = mid + e1 * w, mid + e2 * w, mid - e1 * w, mid - e2 * w
        pl.append(dict(points=[pa.copy(), r1, pb_.copy(), r2, pa.copy(), r3, pb_.copy(), r4, pa.copy()], colour=COL_BONE_EDGE, width=2.0, role="bone:%s-%s" % (na, nb)))
        pl.append(dict(points=[r1, r2, r3, r4, r1], colour=COL_BONE_EDGE, width=1.0, role="bone_ring:%s-%s" % (na, nb)))
    return out


# --------------------------------------------------------------------------------------------- drawing (never run headless)
_face_batches = {}      # id(tris array) -> (array, batch); cleared when the drop ends


def _draw_faces(faces):
    """The limb patch: translucent triangles lying 1.5 mm over the surface, depth tested so the far side of the body does not show them."""
    import gpu
    from gpu_extras.batch import batch_for_shader
    shader = gpu.shader.from_builtin('UNIFORM_COLOR')
    gpu.state.blend_set('ALPHA')
    gpu.state.depth_test_set('LESS_EQUAL')
    gpu.state.face_culling_set('NONE')
    for f in faces:
        tris = f["tris"]
        if len(tris) == 0:
            continue
        hit = _face_batches.get(id(tris))
        if hit is None or hit[0] is not tris:
            _face_batches.clear()
            hit = (tris, batch_for_shader(shader, 'TRIS', {"pos": np.ascontiguousarray(tris.reshape(-1, 3), dtype=np.float32)}))
            _face_batches[id(tris)] = hit
        shader.bind()
        shader.uniform_float("color", f["colour"])
        hit[1].draw(shader)
    gpu.state.depth_test_set('NONE')
    gpu.state.blend_set('NONE')


def _draw_polylines(polylines):
    import gpu
    from gpu_extras.batch import batch_for_shader
    shader = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
    gpu.state.blend_set('ALPHA')
    gpu.state.depth_test_set('NONE')                 # the limb lies inside the mesh: keep it visible
    vp = gpu.state.viewport_get()
    for p in polylines:
        batch = batch_for_shader(shader, 'LINE_STRIP', {"pos": [tuple(v) for v in p["points"]]})
        shader.bind()
        shader.uniform_float("viewportSize", (vp[2], vp[3]))
        shader.uniform_float("lineWidth", p["width"])
        shader.uniform_float("color", p["colour"])
        batch.draw(shader)
    gpu.state.blend_set('NONE')


_preview = {"state": {"kind": "outside"}}


def _draw_preview():
    rv3d = bpy.context.region_data
    axes = None
    if rv3d is not None:
        m = rv3d.view_matrix.inverted().to_3x3()
        axes = (m @ Vector((1, 0, 0)), m @ Vector((0, 1, 0)))
    g = preview_geometry(_preview["state"], axes)
    _draw_faces(g["faces"])
    _draw_polylines(g["polylines"])


class DropSession:
    """Handler, cursor, status text and timer of one drop, apart from the operator so it can be tested headless."""
    def __init__(self):
        self.handle, self.window, self.timer, self.wm, self.workspace = None, None, None, None, None

    def begin(self, window, wm=None, workspace=None):
        self.window, self.wm, self.workspace = window, wm, workspace
        if window is not None:
            window.cursor_modal_set('CROSSHAIR')
        _preview["state"] = {"kind": "outside"}
        self.handle = bpy.types.SpaceView3D.draw_handler_add(_draw_preview, (), 'WINDOW', 'POST_VIEW')
        _session_handles.append(self.handle)
        if wm is not None and window is not None:
            self.timer = wm.event_timer_add(0.03, window=window)

    def end(self):
        if self.handle is not None:
            if self.handle in _session_handles:
                bpy.types.SpaceView3D.draw_handler_remove(self.handle, 'WINDOW')
                _session_handles.remove(self.handle)
            self.handle = None
        if self.timer is not None and self.wm is not None:
            self.wm.event_timer_remove(self.timer)
            self.timer = None
        if self.window is not None:
            self.window.cursor_modal_restore()
            self.window = None
        if self.workspace is not None:
            self.workspace.status_text_set(None)
            self.workspace = None
        _preview["state"] = {"kind": "outside"}
        _caches.clear()
        _face_batches.clear()


# --------------------------------------------------------------------------------------------- finding the target
def variant_ids(defn):
    return [v["id"] for v in defn["variants"]]


CACHE_LOG = []         # (object, vertices, ms) of every cache built
_caches = {}            # object name -> limb.LimbCache, filled lazily during a drag and cleared when the drag ends


def get_cache(depsgraph, obj):
    c = _caches.get(obj.name)
    if c is None or c.obj != obj:
        c = limb.LimbCache(depsgraph, obj)
        _caches[obj.name] = c
        CACHE_LOG.append((obj.name, c.nv, c.build_ms))      # no console line per cache (review): tests read this list
    return c


def socket_only_tube(socket, variant, flip=False):
    """A part built on a socket with no mesh under the cursor: default proportions, along the socket's direction (the property
    bfa_rig_socket_dir, in the socket armature's space) else along the socket bone's local +Y."""
    rig = bpy.data.objects.get(socket["armature"])
    bone = rig.data.bones.get(socket["bone"]) if rig is not None else None
    if bone is not None and "bfa_rig_socket_dir" in bone:
        d = rig.matrix_world.to_3x3() @ Vector(tuple(bone["bfa_rig_socket_dir"]))
    elif bone is not None:
        d = rig.matrix_world.to_3x3() @ (bone.matrix_local.to_3x3() @ Vector((0, 1, 0)))
    else:
        d = Vector((0, 0, 1))
    d.normalize()
    L = DEFAULT_LIMB_LENGTH
    pts = [Vector(socket["pos"]) + d * (L * i / 10.0) for i in range(11)]
    rad = [0.035] * 11
    arc = tube._arc(pts)
    spec = tube.SPECS[variant]
    plan, bends = tube.plan_joints(pts, arc, rad, spec)
    joints = [(n, tube.point_at(pts, arc, sv), sv) for n, sv in plan]
    joints, hinted = limb.apply_bend_hint(joints, spec["elbows"], hint=limb.object_hint(rig.matrix_world) if rig is not None else limb.BEND_HINT)   # review patch
    return dict(ok=True, reason="", part=variant, points=pts, radii=rad, arc=arc, length=arc[-1], bends=bends, joints=joints, hinted=hinted,
                obj=None, c0=Vector(socket["pos"]), r0=0.035, root_end="socket", tip_end="-", finder="socket", casts=0, ms=0.0, socket=Vector(socket["pos"]))


def make_state(depsgraph, scene, defn, variant, origin, direction, flip=False, max_radius=0.12, target=None, sockets=None, finder=None):
    """The preview state for a cursor ray: the limb under it (or near a socket), the sockets, the doubtful flag.
    Round 3: the cursor ray only picks the seed face (first hit on the body); the limb patch is measured on the mesh (limb.py)."""
    finder = finder or FINDER
    if sockets is None:
        sockets = find_sockets(scene, defn["plug"])
    o, d = Vector(origin), Vector(direction).normalized()
    if finder == "tube":
        t = tube.find_tube(depsgraph, origin, direction, target=target, part=variant, flip=flip, common=dict(max_radius=max_radius))
        t_range = (t["seed_t"][0] - placement.SOCKET_DEPTH_SLACK, t["seed_t"][1] + placement.SOCKET_DEPTH_SLACK) if t.get("seed_t") else None
    else:
        hits = placement.all_hits(depsgraph, o, d, 1.0e4)
        body = placement.pick_body(depsgraph, hits, target)
        if body is None:
            t = dict(ok=False, reason="the ray hits no mesh", c0=None, points=[], radii=[], joints=[], obj=None, casts=0, ms=0.0, finder="limb")
            t_range = None
        else:
            mine = [h for h in hits if h["obj"] == body]
            cache = get_cache(depsgraph, body)
            t = limb.find_limb(cache, mine[0]["face"], mine[0]["location"], part=variant, flip=flip, max_radius=max_radius)
            t["seed_t"] = (mine[0]["t"], mine[1]["t"] if len(mine) > 1 else mine[0]["t"] + 0.3)
            t_range = (t["seed_t"][0] - placement.SOCKET_DEPTH_SLACK, t["seed_t"][1] + placement.SOCKET_DEPTH_SLACK)
    st = dict(kind="ok" if t["ok"] else "doubtful", tube=t, sockets=sockets, socket_index=None, reason=t["reason"], variant=variant, ray=(o, d))
    i = nearest_socket(origin, direction, sockets, SOCKET_RADIUS, t_range)
    if i is None and not t["ok"] and finder == "limb":
        i = nearest_socket(origin, direction, sockets, SOCKET_RADIUS, None)        # a socket under the cursor with no mesh to build into
    if i is not None and not t["ok"]:
        # no limb to follow (no mesh under the cursor, or the mesh there is no limb): the part is built on the socket with the part's
        # default proportions and the socket's direction
        st.update(kind="ok", tube=socket_only_tube(sockets[i], variant), socket_index=i, reason="")
        return st
    if i is not None and t["ok"]:
        st["socket_index"] = i
        st["tube"] = tube.with_root(t, sockets[i]["pos"], variant)       # the root joint goes to the socket
    elif t["ok"] and t.get("obj") is not None and _bound_to(t["obj"]):
        # review patch: without a socket the release makes a new armature and binds the whole mesh to it; a mesh that an armature
        # already deforms would get a second Armature modifier and weights on every vertex (the body follows the new part)
        st["kind"] = "doubtful"
        st["reason"] = "the mesh is already bound to %s: drop on a socket" % _bound_to(t["obj"])
    return st


def _bound_to(obj):
    """review patch: name of an armature that already deforms obj, else None"""
    for m in getattr(obj, "modifiers", ()):
        if m.type == 'ARMATURE' and m.object is not None:
            return m.object.name
    return None


def landmarks_of(state):
    return {n: p for n, p, _s in state["tube"]["joints"]}


def side_of(state, obj):
    """L or R: the socket's own side, else which side of the mesh object's own X axis the root is on"""
    i = state.get("socket_index")
    if i is not None and state["sockets"][i].get("side"):
        return state["sockets"][i]["side"]
    root = state["tube"]["joints"][0][1]
    if obj is None:          # a part built on a socket with no mesh under it and no side on the socket (the wrist socket): the socket armature's own frame
        i = state.get("socket_index")
        obj = bpy.data.objects.get(state["sockets"][i]["armature"]) if i is not None else None
    if obj is None:
        return "L"
    return "R" if (obj.matrix_world.inverted() @ root).x < 0 else "L"


def build_from_state(context, state, defn):
    """Builds the part the preview showed. Returns the build report. The part asset's armature is never linked into the scene:
    the recipe comes from the definition's data. Raises when there is nothing to build."""
    t = state.get("tube")
    if state.get("kind") != "ok" or not t or not t.get("ok"):
        raise RuntimeError("nothing to build: " + (state.get("reason") or "no limb under the cursor"))
    variant = state["variant"]
    body = t["obj"]
    rec = defn["recipes"].get(variant)
    i = state.get("socket_index")
    rig, bone = None, None
    if i is not None:
        s = state["sockets"][i]
        rig, bone = bpy.data.objects.get(s["armature"]), s["bone"]
    r_med = sorted(t["radii"])[len(t["radii"]) // 2]
    mode_before = context.mode          # review patch: a drop made in Pose Mode ended in Object Mode
    if rig is None and body is not None and _bound_to(body):       # review patch: never bind a bound mesh a second time
        raise RuntimeError("nothing to build: the mesh is already bound to %s: drop on a socket" % _bound_to(body))
    before = set(o.name for o in bpy.data.objects)
    before_arm = set(bpy.data.armatures.keys())
    bones_before = set(rig.data.bones.keys()) if rig is not None else set()
    colls_before = set(rig.data.collections_all.keys()) if rig is not None else set()
    groups_before = set(body.vertex_groups.keys()) if body is not None else set()
    parent_before = (body.parent.name if body is not None and body.parent else None, body.parent_type if body is not None else None,
                     [list(r) for r in body.matrix_parent_inverse] if body is not None else None)
    weights_before = None
    if rig is not None and body is not None:
        weights_before = {v.index: {body.vertex_groups[g.group].name: g.weight for g in v.groups} for v in body.data.vertices} if len(body.data.vertices) <= 60000 else None
    try:
        rep = build_part.build_part(rec if rec is not None else variant, landmarks_of(state), armature=rig, socket_bone=bone, side=side_of(state, body), mesh=body,
                                    variant=variant, mask_radius=(1.5 * r_med if rig is not None else 1.2 * max(t["radii"])), name=(body.name + " Rig") if body is not None else None,
                                    region=(t.get("acc") if (body is not None and rig is None and t.get("acc") is not None and len(t["acc"]) == len(body.data.vertices)) else None))
    except Exception:
        # review patch: a failed build leaves nothing behind (the operator returns CANCELLED, so no undo step would hold the remains)
        _clean_failed_build(context, before, before_arm, rig, bones_before, colls_before, body, groups_before, weights_before)
        raise
    LAST_BUILT.clear()
    LAST_BUILT.update(dict(armature=rep["armature"], new_armature=rep["new_armature"], bones=rep["bones"], collection=rep["part_collection"],
                           mesh=body.name if body is not None else None, deform_bones=rep["deform_bones"], weights_before=weights_before,
                           new_objects=sorted(set(o.name for o in bpy.data.objects) - before), parent_before=parent_before))
    out = bpy.data.objects[rep["armature"]]
    for o in context.view_layer.objects:
        o.select_set(False)
    out.select_set(True)
    context.view_layer.objects.active = out
    out.show_in_front = True        # review round 3: the new bones lie inside the mesh and were invisible after the release
    if mode_before == 'POSE' and out.type == 'ARMATURE' and out.mode != 'POSE':
        bpy.ops.object.mode_set(mode='POSE')        # review patch: back to the mode the artist dropped in
    return rep


def _clean_failed_build(context, before, before_arm, rig, bones_before, colls_before, body, groups_before, weights_before):
    """review patch: undo what a build that raised has made so far: new objects and armatures, new bones, collections and groups"""
    try:
        if context.object is not None and context.object.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
    except Exception:
        pass
    for n in set(o.name for o in bpy.data.objects) - before:
        bpy.data.objects.remove(bpy.data.objects[n])
    for n in set(bpy.data.armatures.keys()) - before_arm:
        if bpy.data.armatures[n].users == 0:
            bpy.data.armatures.remove(bpy.data.armatures[n])
    if rig is not None:
        new_bones = set(rig.data.bones.keys()) - bones_before
        if new_bones:
            context.view_layer.objects.active = rig
            bpy.ops.object.mode_set(mode='EDIT')
            for n in new_bones:
                if n in rig.data.edit_bones:
                    rig.data.edit_bones.remove(rig.data.edit_bones[n])
            bpy.ops.object.mode_set(mode='OBJECT')
        for n in set(rig.data.collections_all.keys()) - colls_before:
            c = rig.data.collections_all.get(n)
            if c is not None:
                rig.data.collections.remove(c)
        if rig.animation_data and new_bones:
            for fc in [f for f in rig.animation_data.drivers if any(('"%s"' % n) in f.data_path for n in new_bones)]:
                rig.animation_data.drivers.remove(fc)
    if body is not None:
        for n in set(body.vertex_groups.keys()) - groups_before:
            body.vertex_groups.remove(body.vertex_groups[n])
        for vi, ws in (weights_before or {}).items():
            for g, w in ws.items():
                if g in body.vertex_groups:
                    body.vertex_groups[g].add([vi], w, 'REPLACE')


def remove_last_built():
    """Takes the last built part out again. A new armature is deleted with the mesh's modifier and groups; a part added to an
    armature loses its bones, collection and groups, and the weights it blended in are restored (kept at build time)."""
    L = LAST_BUILT
    if not L:
        return "nothing to remove"
    rig = bpy.data.objects.get(L["armature"])
    mesh = bpy.data.objects.get(L["mesh"]) if L.get("mesh") else None
    if mesh is not None:
        for m in [m for m in mesh.modifiers if m.type == 'ARMATURE' and m.object == rig and L["new_armature"]]:
            mesh.modifiers.remove(m)
        if L["new_armature"] and mesh.parent == rig:
            mw = mesh.matrix_world.copy()
            pb_ = L.get("parent_before") or (None, None, None)      # review patch: give the mesh its old parent back (it was lost)
            old = bpy.data.objects.get(pb_[0]) if pb_[0] else None
            mesh.parent = old
            if old is not None:
                from mathutils import Matrix
                mesh.parent_type = pb_[1]
                mesh.matrix_parent_inverse = Matrix(pb_[2])
            mesh.matrix_world = mw
        for n in L["deform_bones"]:
            if n in mesh.vertex_groups:
                mesh.vertex_groups.remove(mesh.vertex_groups[n])
        wb = L.get("weights_before")
        if wb and not L["new_armature"]:
            for vi, ws in wb.items():
                for g, w in ws.items():
                    if g in mesh.vertex_groups:
                        mesh.vertex_groups[g].add([vi], w, 'REPLACE')
    if rig is None:
        L.clear()
        return "armature already gone"
    if L["new_armature"]:
        data = rig.data
        bpy.data.objects.remove(rig)
        bpy.data.armatures.remove(data)
    else:
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode='EDIT')
        for n in L["bones"]:
            if n in rig.data.edit_bones:
                rig.data.edit_bones.remove(rig.data.edit_bones[n])
        bpy.ops.object.mode_set(mode='OBJECT')
        col = rig.data.collections_all.get(L["collection"]) if L.get("collection") else None
        if col is not None:
            rig.data.collections.remove(col)
        if rig.animation_data:
            for fc in [f for f in rig.animation_data.drivers if any(('"%s"' % n) in f.data_path for n in L["bones"])]:
                rig.animation_data.drivers.remove(fc)
    L.clear()
    return "removed"


# --------------------------------------------------------------------------------------------- operators
def _redraw_3d(context):
    for w in context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == 'VIEW_3D':
                a.tag_redraw()


def _wm_variant(wm, defn):
    ids = variant_ids(defn)
    return wm.bfa_rig_variant if wm.bfa_rig_variant in ids else defn["default"]


class BFA_RIG_OT_drop_part(bpy.types.Operator):
    """Drag a rig part onto a socket or a limb: the target lights up, release builds the part there"""
    bl_idname = "bfa_rig.drop_part"
    bl_label = "Place Part"
    bl_options = {'REGISTER', 'UNDO'}

    # the shelf writes the C integer (eAssetLibraryType: LOCAL 1, ALL 2, ESSENTIALS 3, ONLINE_ESSENTIALS 4, CUSTOM 100) with RNA_enum_set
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
        wm = context.window_manager
        wm.bfa_rig_variant = _wm_variant(wm, self.defn)
        self.flip_at_start = wm.bfa_rig_flip_root      # review patch: F during one drag must not flip the next drop too
        self.sockets = find_sockets(context.scene, self.defn["plug"])
        # drag from the shelf: the start button is still down, release builds. Click on the shelf: a later click builds.
        self.release_mode = self.release_confirm or event.value in {'CLICK_DRAG', 'PRESS'}
        has_asset = getattr(context, "asset", None) is not None
        INVOKES.append(dict(type=event.type, value=event.value, context_asset=has_asset, library_type=self.asset_library_type,
                            library_id=self.asset_library_identifier, relative_id=self.relative_asset_identifier, mouse=(event.mouse_x, event.mouse_y)))
        print("BFA_RIG drop invoked: event type=%s value=%s context.asset=%s library=%s/%s id=%s -> %s" % (
            event.type, event.value, has_asset, self.asset_library_type, self.asset_library_identifier, self.relative_asset_identifier,
            "build on release" if self.release_mode else "build on click"))
        self.state = {"kind": "outside", "sockets": self.sockets}
        self.last_xy, self.dirty, self.last_cost, self.last_end = None, False, 0.0, 0.0
        self.session = DropSession()
        self.session.begin(context.window, wm, getattr(context, "workspace", None))
        try:
            self.update(context, event, force=True)
        except Exception as ex:
            self.session.end()
            self.report({'ERROR'}, "Rig part: %s" % ex)
            return {'CANCELLED'}
        wm.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def search(self, context, event):
        """one search at the event's mouse position; the cost decides whether later moves are throttled"""
        t0 = time.perf_counter()
        wm = context.window_manager
        hit = view3d_under_mouse(context.window, event.mouse_x, event.mouse_y)
        if hit is None:
            self.state = {"kind": "outside", "sockets": self.sockets}
        else:
            area, region, rv3d = hit
            o, d = RegionView(region, rv3d).ray_at((event.mouse_x - region.x, event.mouse_y - region.y))
            self.state = make_state(context.evaluated_depsgraph_get(), context.scene, self.defn, _wm_variant(wm, self.defn), o, d,
                                    flip=wm.bfa_rig_flip_root, max_radius=wm.bfa_rig_max_radius, sockets=self.sockets)
        _preview["state"] = self.state
        self.set_status(context)
        _redraw_3d(context)
        self.last_cost = (time.perf_counter() - t0) * 1000.0
        self.last_end = time.perf_counter()

    def set_status(self, context):
        ws = getattr(context, "workspace", None)
        if ws is None:
            return
        st = self.state
        v = [x for x in self.defn["variants"] if x["id"] == _wm_variant(context.window_manager, self.defn)]
        label = v[0]["label"] if v else ""
        if st["kind"] == "ok":
            t = st["tube"]
            where = "socket %s" % st["sockets"][st["socket_index"]]["label"] if st.get("socket_index") is not None else "limb (%.0f cm, root: %s)" % (t["length"] * 100, t["root_end"])
            ws.status_text_set("%s on %s    Wheel: variant    F: flip root    Esc: cancel" % (label, where))
        elif st["kind"] == "doubtful":
            ws.status_text_set("%s: no limb here (%s)    Wheel: variant    Esc: cancel" % (label, st.get("reason", "")))
        else:
            ws.status_text_set("%s: move over a mesh or a socket    Wheel: variant    Esc: cancel" % label)

    def update(self, context, event, force=False):
        self.last_xy = (event.mouse_x, event.mouse_y)
        busy = (time.perf_counter() - self.last_end) * 1000.0 < self.last_cost      # the last search is still "fresh": wait for the timer
        if force or not (self.last_cost > SEARCH_BUDGET_MS and busy):
            self.dirty = False
            self.search(context, event)
        else:
            self.dirty = True

    def modal(self, context, event):
        try:
            return self._modal(context, event)
        except Exception as ex:
            self.session.end()
            _redraw_3d(context)
            self.report({'ERROR'}, "Rig part: %s" % ex)
            return {'CANCELLED'}

    def _modal(self, context, event):
        wm = context.window_manager
        if event.type in {'MIDDLEMOUSE', 'TRACKPADPAN', 'TRACKPADZOOM'}:
            return {'PASS_THROUGH'}
        if event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'}:
            ids = variant_ids(self.defn)
            i = ids.index(_wm_variant(wm, self.defn))
            wm.bfa_rig_variant = ids[(i + (1 if event.type == 'WHEELUPMOUSE' else -1)) % len(ids)]
            self.search(context, event)
            return {'RUNNING_MODAL'}
        if event.type == 'F' and event.value == 'PRESS':
            wm.bfa_rig_flip_root = not wm.bfa_rig_flip_root
            self.search(context, event)
            return {'RUNNING_MODAL'}
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            return self.cancel_drop(context)
        if event.type == 'MOUSEMOVE':
            self.update(context, event)
        elif event.type == 'TIMER' and self.dirty:
            self.dirty = False
            self.search(context, event)
        elif event.type == 'LEFTMOUSE' and event.value == ('RELEASE' if self.release_mode else 'PRESS'):
            self.search(context, event)
            return self.confirm(context)
        return {'RUNNING_MODAL'}

    def confirm(self, context):
        st = self.state
        if st.get("kind") != "ok":
            self.report({'WARNING'}, "No limb or socket under the cursor: nothing built")
            return self.cancel_drop(context)
        self.session.end()
        context.window_manager.bfa_rig_flip_root = self.flip_at_start      # review patch: the state already holds the flipped limb
        try:
            rep = build_from_state(context, st, self.defn)
        except Exception as ex:
            print("BFA_RIG drop failed: %s" % ex)
            self.report({'ERROR'}, "Rig part: %s" % ex)
            _redraw_3d(context)
            return {'CANCELLED'}
        print("BFA_RIG drop finished: built %s" % rep["part_collection"])
        self.report({'INFO'}, "Built %s: %d bones, %d deform, on %s%s" % (rep["part_collection"], len(rep["bones"]), len(rep["deform_bones"]), rep["armature"],
                                                                      "" if rep.get("bind") is None else ", mesh bound (%s)" % rep["bind"].get("mode", "")))
        _redraw_3d(context)
        return {'FINISHED'}

    def cancel_drop(self, context):
        print("BFA_RIG drop cancelled")
        self.session.end()
        context.window_manager.bfa_rig_flip_root = self.flip_at_start      # review patch
        _redraw_3d(context)
        return {'CANCELLED'}

    def cancel(self, context):
        self.session.end()
        context.window_manager.bfa_rig_flip_root = self.flip_at_start      # review patch


class BFA_RIG_OT_build_state(bpy.types.Operator):
    """Build the part from the stored preview state (what a release does; used by the tests)"""
    bl_idname = "bfa_rig.build_state"
    bl_label = "Build Part"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        try:
            rep = build_from_state(context, _state_for_exec["state"], _state_for_exec["defn"])
        except Exception as ex:
            self.report({'ERROR'}, "Rig part: %s" % ex)
            return {'CANCELLED'}
        self.report({'INFO'}, "Built %s" % rep["part_collection"])
        return {'FINISHED'}


class BFA_RIG_OT_remove_last(bpy.types.Operator):
    """Remove the part that was built last"""
    bl_idname = "bfa_rig.remove_last"
    bl_label = "Remove Last Built Part"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return bool(LAST_BUILT)

    def execute(self, context):
        self.report({'INFO'}, remove_last_built())
        return {'FINISHED'}


classes = (BFA_RIG_OT_drop_part, BFA_RIG_OT_build_state, BFA_RIG_OT_remove_last)


_VARIANT_ITEMS = [("arm", "Arm (two-bone IK)", "Shoulder, one elbow, wrist; the IK arm"),
                  ("chain2", "Chain, two elbows", "FK chain with two elbows"),
                  ("chain3", "Chain, three elbows", "FK chain with three elbows")]


def register():
    wm = bpy.types.WindowManager
    wm.bfa_rig_variant = EnumProperty(name="Variant", items=_VARIANT_ITEMS, default="arm", description="Which variant of the part the drop builds (the mouse wheel changes it while dragging)")
    wm.bfa_rig_flip_root = BoolProperty(name="Flip root end", default=False, description="Make the other end of the limb the root (F while dragging)")
    wm.bfa_rig_max_radius = FloatProperty(name="Limb radius limit", default=0.12, min=0.02, max=2.0, unit='LENGTH',
                                          description="A mesh thicker than this under the cursor is not taken for a limb")
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for h in list(_session_handles):
        bpy.types.SpaceView3D.draw_handler_remove(h, 'WINDOW')
        _session_handles.remove(h)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    wm = bpy.types.WindowManager
    del wm.bfa_rig_variant, wm.bfa_rig_flip_root, wm.bfa_rig_max_radius
