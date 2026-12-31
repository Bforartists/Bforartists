# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
From a target to a built rig: the drop state (which limb lies under a ray, which socket takes it, which guess it is),
the build of that state, all or nothing (restore.py), and the drag from the asset shelf that asks for the state at every
mouse move and leaves the asset waiting for Build on release.

While dragging: the wheel changes the asset's variant, F flips which end of the limb is the root, Esc or the right
button cancels. A dense or messy mesh is searched on a proxy (proxy.py). Mesh objects selected when the drag starts are
the only targets.

The geometry is plain data (preview_geometry), so it runs headless; the draw functions only turn it into GPU batches and
never run headless. The limb finder is limb.py, the guesses are guess.py, the builders are build.py and refit.py.
"""
import bpy
import math
import os
import time
import numpy as np
from bpy.app.translations import pgettext_n as n_, pgettext_rpt as rpt_
from bpy.app.translations import pgettext_iface as iface_
from mathutils import Vector, Matrix
from bpy.props import EnumProperty, BoolProperty, FloatProperty, StringProperty

from . import placement
from . import tube
from . import limb
from . import bias
from . import guess as guesses
from . import attach
from . import build as build_part
from . import restore
from . import prefs_aa

# shoulder to fingertip of a part built on a socket with no mesh under it (the biped arm proportions)
DEFAULT_LIMB_LENGTH = 0.70
SOCKET_RADIUS = 0.05                     # a socket counts when the drop ray passes within 5 cm
# what the status bar says of the finder's own words (the stored values stay as they are)
GUESS_WORDS = dict(tree=n_("tree"), group=n_("group"), shape=n_("shape"), default=n_("default"))
ROOT_END_WORDS = {"body": n_("body"), "thicker end": n_("thicker end"), "drop point": n_("drop point"),
                  "flipped": n_("flipped"), "socket": n_("socket"), "trunk": n_("trunk")}
_session_handles = []                    # live drop-preview handlers (a leak shows up here)
_sessions = []                           # the drops under way: turning the add-on off ends them (unregister)
LAST_BUILT = {}                          # what the last build made
# a socket of the existing rig within this distance (m) of the found root is used without the cursor being on it
REACH = 0.18
COL_DOUBT = (1.0, 0.55, 0.1, 1.0)        # no limb: the ray misses, is too thick, or runs along the limb
COL_SOCKET = (0.3, 0.8, 1.0, 0.55)       # a socket of the right kind somewhere in the scene
COL_SOCKET_HOT = (0.6, 1.0, 1.0, 1.0)    # the socket the drop will use
COL_ROOT = (1.0, 0.85, 0.2, 1.0)         # the root end
COL_BONE = (0.9, 0.9, 0.95, 0.95)        # ghost bone joints
COL_BONE_EDGE = (1.0, 0.95, 0.55, 1.0)   # ghost bone outlines: bright yellow-white so they read over a grey mesh
COL_RING = (0.25, 1.0, 0.45, 0.55)       # the limb's centre line and its far end
COL_PATCH = (0.25, 1.0, 0.45, 0.30)      # the area of the target mesh the part will be built into
# the target under the cursor: one silhouette line around it ...
COL_TARGET_LINE = (1.0, 1.0, 1.0, 0.85)
COL_TARGET_FILL = (1.0, 1.0, 1.0, 0.14)   # ... and a soft white area fill
# the sockets the dragged part (the spine) will have: small rings where they will be
COL_PLANNED_SOCKET = (0.55, 0.85, 1.0, 0.9)
# the line from a new part's root to the bone of the existing rig it will be parented to
COL_ATTACH = (1.0, 0.75, 0.3, 1.0)
SNAP_PX = 30          # a socket's hot zone on the screen during a drag, in interface pixels
INVOKES = []                             # the last drops as they were started (tests read the start event here)
STOPPED = [0]                            # counted up to end a drop that still waits for its click
SEARCH_BUDGET_MS = 20.0                  # a search that costs more than this is throttled to the newest mouse position
# a mesh with more vertices than this is measured (proxy built) at its first hover, with "measuring..." shown first
MEASURE_VERTS = 20000
MEASURE_DELAY_S = 0.0                    # tests: keep "measuring..." on screen at least this long; 0 in normal use


# --------------------------------------------------------------------------------------------- part definition
def definition_from_object(obj, origin="local"):
    """Part definition from the asset object. It reads the asset data (contract.py) and nothing else; the finder data of
    the asset's variants is activated for limb.py and tube.py there."""
    from . import contract
    d = contract.definition(obj, origin)
    d["asset"] = obj.name
    return d


_defs = {}


def read_definition_from_file(path, name):
    """Reads the part from a library file: the object is loaded into bpy.data (never linked into a scene), read and
    removed again."""
    key = (os.path.normcase(path), name)
    if key in _defs:
        return _defs[key]
    before = set(bpy.data.user_map())
    try:
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            if name not in src.objects:
                raise KeyError(rpt_("no object %r in %s") % (name, os.path.basename(path)))
            dst.objects = [name]
        defn = definition_from_object(dst.objects[0], origin=os.path.basename(path))
    finally:
        # an asset of the artist's own brings its custom shapes, constraint targets, materials and actions along
        bpy.data.batch_remove(set(bpy.data.user_map()) - before)
    # its name in the file: read beside an object of that name (the armature it was saved from) it came in numbered
    defn["asset"] = name
    defn["path"] = path          # the armature builder opens the part's own armature again at build time
    _defs[key] = defn
    return defn


def resolve_definition(context, library_type="", library_id="", relative_id=""):
    """The three shelf properties are the primary route (the drag operator is invoked before the item is marked active,
    so context.asset is very likely missing then); context.asset is the fallback. Returns (definition, name) or raises.
    """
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
    raise KeyError(rpt_("no asset to place"))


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
    """(area, region, rv3d) of the 3D View WINDOW region under window coordinates, else None. Points over the shelf,
    sidebar, toolbar and headers do not count (the WINDOW region lies under them with region overlap)."""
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
    """Sockets of `kind`: bones with the custom property bfa_rig_socket on an armature whose data has bfa_rig_version.
    socket is a POINT: the bone head plus bfa_rig_socket_offset (float[3], in the bone's rest space). -> list of
    dict(label, pos, armature, bone, side, kind)."""
    out = []
    # a part may plug into more than one kind of socket ("limb_root,digit_root")
    kinds = [k.strip() for k in kind.split(",")]
    for o in scene.objects:
        if o.type == 'ARMATURE' and "bfa_rig_version" in o.data:
            for b in o.data.bones:
                if "bfa_rig_socket" in b and b["bfa_rig_socket"] in kinds:
                    off = Vector(tuple(b["bfa_rig_socket_offset"])) if "bfa_rig_socket_offset" in b else Vector()
                    pos = o.matrix_world @ (b.matrix_local @ off)
                    side = b.get("bfa_rig_socket_side", "")
                    out.append(dict(label="%s:%s" % (o.name, b.name), pos=pos, armature=o.name, bone=b.name, side=side,
                                    kind=b["bfa_rig_socket"]))
    return out


def same_side(sockets, k, point):
    """False when socket k is a left or right one and `point` (world: the cursor's hit, the limb's knee) lies clearly on
    the other side of the armature's middle. Without this a leg dropped on +X could take the other hip when that one was
    nearer to the ray, and the two legs crossed."""
    so = sockets[k]
    rig = bpy.data.objects.get(so["armature"])
    if so.get("side") not in ("L", "R") or rig is None or point is None:
        return True
    inv = rig.matrix_world.inverted()
    xs = [(inv @ Vector(s["pos"])).x for s in sockets
          if s["armature"] == so["armature"] and s.get("side") in ("L", "R")]
    centre = (min(xs) + max(xs)) / 2 if max(xs) - min(xs) > 1e-4 else 0.0
    mine, theirs = (inv @ Vector(so["pos"])).x - centre, (inv @ Vector(point)).x - centre
    return mine * theirs >= 0.0 or abs(theirs) < 0.25 * abs(mine)


def nearest_socket(origin, direction, sockets, radius=SOCKET_RADIUS, t_range=None, point=None):
    """index of the socket nearest to the ray line within `radius` (in front of the origin; t_range limits the depth;
    `point`: only sockets on its side), else None"""
    ok = [k for k in range(len(sockets)) if same_side(sockets, k, point)]
    points = [(sockets[k]["label"], sockets[k]["pos"]) for k in ok]
    hit = placement.find_socket(origin, direction, points, radius, t_range)
    return None if hit is None else ok[hit[0]]


# --------------------------------------------------------------------------------------------- geometry (data only)
def _circle(centre, right, up, radius, n=16):
    turns = [2 * math.pi * i / n for i in range(n + 1)]
    return [centre + (right * math.cos(a) + up * math.sin(a)) * radius for a in turns]


def preview_geometry(state, view_axes=None):
    """What the drop preview draws, as data. state = dict(kind, tube, sockets, socket_index, reason, ray, target,
    attach). Returns dict(kind, doubtful, message, target, polylines=[dict(points, colour, width, role)],
    faces=[dict(tris, colour, role)]). Roles: socket (every matching socket), socket_hot (the one the drop uses),
    centre_line, root, tip, joint:<name>, bone:<a>-<b> (a ghost bone: a line along the limb between two joints plus a
    small diamond), seed (doubtful: where the ray went), planned_socket:<name> (where a part's own sockets will be),
    attach (the line to the bone of the existing rig)."""
    right, up = (Vector(view_axes[0]), Vector(view_axes[1])) if view_axes else (Vector((1, 0, 0)), Vector((0, 0, 1)))
    out = dict(kind=state.get("kind", "outside"), doubtful=False, message=state.get("reason", ""),
               polylines=[], faces=[], target=state.get("target"), targets=state.get("targets"))
    pl = out["polylines"]
    hot = state.get("socket_index")
    for i, so in enumerate(state.get("sockets", [])):
        if i == hot:
            for radius, width in ((0.045, 4.0), (0.028, 2.0)):
                ring = _circle(so["pos"], right, up, radius)
                pl.append(dict(points=ring, colour=COL_SOCKET_HOT, width=width, role="socket_hot"))
        else:
            pl.append(dict(points=_circle(so["pos"], right, up, 0.04), colour=COL_SOCKET, width=2.0, role="socket"))
    t = state.get("tube")
    if out["kind"] in ("outside", "measuring") or not t:
        return out
    if not t.get("ok"):
        out["doubtful"] = True
        c0 = t.get("c0")
        if c0 is not None:
            pl.append(dict(points=_circle(c0, right, up, 0.03), colour=COL_DOUBT, width=3.0, role="seed"))
            for flip in (1.0, -1.0):          # a cross
                arm = right * 0.03 * flip + up * 0.03
                pl.append(dict(points=[c0 - arm, c0 + arm], colour=COL_DOUBT, width=3.0, role="seed"))
        return out
    pts = t["points"]
    if str(t.get("finder", "")).startswith("guess:") or t.get("finder") == "adjust":
        # a guess: one line per bone of the chain and a small ring at each joint
        for (na, pa, _sa), (nb, pb_, _sb) in zip(t["joints"], t["joints"][1:]):
            line = [pa.copy(), pb_.copy()]
            pl.append(dict(points=line, colour=COL_BONE_EDGE, width=3.0, role="bone:%s-%s" % (na, nb)))
        for name, p, _s in t["joints"]:
            pl.append(dict(points=_circle(p, right, up, 0.014), colour=COL_BONE, width=3.0, role="joint:" + name))
        for name, p, _kind, _side, est in t.get("socket_points", []):
            pl.append(dict(points=_circle(p, right, up, 0.03), colour=COL_PLANNED_SOCKET,
                           width=3.0 if not est else 1.5, role="planned_socket:" + name))
        return out
    cache = _caches.get(t["obj"].name) if t.get("obj") is not None else None
    if t.get("acc") is not None and cache is not None:
        # the patch as triangles, once per found limb (a drag over one limb draws the same array)
        if "_tris" not in t:
            t["_tris"] = limb.patch_triangles(cache, t["acc"], None if t.get("finder") == "trunk" else t.get("points"))
        out["faces"].append(dict(tris=t["_tris"], colour=COL_PATCH, role="patch"))
    pl.append(dict(points=[p.copy() for p in pts], colour=COL_RING, width=1.5, role="centre_line"))
    root = pts[0]
    pl.append(dict(points=_circle(root, right, up, 0.035), colour=COL_ROOT, width=4.0, role="root"))
    pl.append(dict(points=[root - right * 0.045, root + right * 0.045], colour=COL_ROOT, width=3.0, role="root"))
    pl.append(dict(points=[root - up * 0.045, root + up * 0.045], colour=COL_ROOT, width=3.0, role="root"))
    pl.append(dict(points=_circle(pts[-1], right, up, 0.012), colour=COL_RING, width=2.0, role="tip"))
    joints = t["joints"]
    for name, p, _s in joints:
        pl.append(dict(points=_circle(p, right, up, 0.014), colour=COL_BONE, width=3.0, role="joint:" + name))
    for (na, pa, _sa), (nb, pb_, _sb) in zip(joints, joints[1:]):
        if (pb_ - pa).length < 1e-6:
            continue
        # one centre line per planned bone: nothing is drawn as a wireframe
        pl.append(dict(points=[pa.copy(), pb_.copy()], colour=COL_BONE_EDGE, width=3.0, role="bone:%s-%s" % (na, nb)))
    # the part's own sockets, small rings where they will be
    for name, p, _kind, _side, est in t.get("socket_points", []):
        for radius, width, thin in ((0.03, 3.0, 1.5), (0.016, 2.0, 1.0)):
            pl.append(dict(points=_circle(p, right, up, radius), colour=COL_PLANNED_SOCKET,
                           width=width if not est else thin, role="planned_socket:" + name))
    at = state.get("attach")
    # parented to a bone of the existing rig: show which
    if at and at.get("kind") == "bone" and at.get("point") is not None:
        pl.append(dict(points=[root.copy(), Vector(at["point"])], colour=COL_ATTACH, width=2.5, role="attach"))
        ring = _circle(Vector(at["point"]), right, up, 0.02)
        pl.append(dict(points=ring, colour=COL_ATTACH, width=2.5, role="attach"))
    return out


# --------------------------------------------------------------------------------------------- drawing (needs a window)
_face_batches = {}      # id(tris array) -> (array, batch); cleared when the drop ends
# object name -> (silhouette data, fill batch, signature): the GPU side of a highlight; cleared when the drop ends
_hl_batches = {}
# object name -> dict(lines (Nx3 float32, world, pairs), tris (Mx3 float32), sig); numpy data of the target highlight
_highlights = {}
# a new number per highlight built (the signature was id(cache), which a later cache can reuse: a moved mesh was drawn
# white where it stood)
_hl_serial = [0]


def _draw_faces(faces):
    """The limb patch: translucent triangles lying 1.5 mm over the surface, depth tested so the far side of the body
    does not show them."""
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
            hit = (tris, batch_for_shader(shader, 'TRIS', {
                   "pos": np.ascontiguousarray(tris.reshape(-1, 3), dtype=np.float32)}))
            _face_batches[id(tris)] = hit
        shader.bind()
        shader.uniform_float("color", f["colour"])
        hit[1].draw(shader)
    gpu.state.depth_test_set('NONE')
    gpu.state.blend_set('NONE')


def silhouette_prepare(w, tri):
    """what the silhouette line needs, computed once per highlight. w = vertex positions (n, 3) in world space, tri =
    triangles (T, 3) as vertex indices. Every undirected edge of the triangles is listed once with the one or two
    triangles that share it (-1 = a border edge), plus each triangle's normal and centre. A silhouette edge is a border
    edge or an edge whose two triangles face the eye differently; that test is a few numpy operations per redraw
    (silhouette_edges), so no edge wire is needed."""
    T = len(tri)
    a, b, c = tri[:, 0].astype(np.int64), tri[:, 1].astype(np.int64), tri[:, 2].astype(np.int64)
    e = np.concatenate([np.stack([a, b], 1), np.stack([b, c], 1), np.stack([c, a], 1)])
    f = np.concatenate([np.arange(T), np.arange(T), np.arange(T)])
    key = np.minimum(e[:, 0], e[:, 1]) * np.int64(len(w)) + np.maximum(e[:, 0], e[:, 1])
    order = np.argsort(key, kind="stable")
    ks = key[order]
    first = np.flatnonzero(np.concatenate([[True], ks[1:] != ks[:-1]]))
    counts = np.diff(np.concatenate([first, [len(ks)]]))
    fo = f[order]
    f0 = fo[first]
    f1 = np.where(counts >= 2, fo[np.minimum(first + 1, len(ks) - 1)], -1)
    ev = e[order][first]
    p0, p1, p2 = w[a].astype(np.float64), w[b].astype(np.float64), w[c].astype(np.float64)
    n = np.cross(p1 - p0, p2 - p0)
    ln = np.linalg.norm(n, axis=1)
    n = n / np.maximum(ln, 1e-20)[:, None]
    return dict(ea=w[ev[:, 0]].astype(np.float32), eb=w[ev[:, 1]].astype(np.float32), f0=f0, f1=f1, fn=n,
                fc=(p0 + p1 + p2) / 3.0, T=T)


def silhouette_edges(sil, eye=None, view_dir=None):
    """the silhouette as line-segment vertices (2k, 3) float32 for an eye position (perspective) or a view direction
    (orthographic)"""
    if eye is not None:
        facing = ((np.asarray(eye, np.float64) - sil["fc"]) * sil["fn"]).sum(1) > 0.0
    else:
        facing = (-(sil["fn"] @ np.asarray(view_dir, np.float64))) > 0.0
    f0, f1 = sil["f0"], sil["f1"]
    m = (f1 < 0) | (facing[f0] != facing[np.maximum(f1, 0)])
    out = np.empty((int(m.sum()) * 2, 3), np.float32)
    out[0::2] = sil["ea"][m]
    out[1::2] = sil["eb"][m]
    return out


def _is_flat_name(name):
    """is this object a flat cutout (its own highlight comes from flat_ui.py)"""
    from . import flat
    return flat.is_flat(bpy.data.objects.get(name))


# a target with more triangles than this gets the fill only (the silhouette would cost more than a redraw can spend)
SIL_MAX_TRIS = 400000


def _draw_target(name):
    """The target under the cursor: a soft white area fill (depth tested, drawn under the patch) and one silhouette
    line around it, never a wireframe. The Overlays switch can turn the highlight off and set its strength."""
    from . import entry
    if not entry.disp("highlight"):
        return
    hl = _highlights.get(name)
    # a flat cutout's white fill and outline would be the picture's whole rectangle
    if hl is None or _is_flat_name(name):
        return
    import gpu
    from gpu_extras.batch import batch_for_shader
    k = entry.disp("opacity")
    b = _hl_batches.get(name)
    if b is None or b[2] != hl["sig"]:
        sh_f = gpu.shader.from_builtin('UNIFORM_COLOR')
        sil = None
        if hl.get("w") is not None and hl["tri_idx"].shape[0] <= SIL_MAX_TRIS:
            sil = silhouette_prepare(hl["w"], hl["tri_idx"])
        b = (sil, batch_for_shader(sh_f, 'TRIS', {"pos": hl["tris"]}), hl["sig"])
        _hl_batches[name] = b
    sh_l = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
    sh_f = gpu.shader.from_builtin('UNIFORM_COLOR')
    gpu.state.blend_set('ALPHA')
    gpu.state.depth_test_set('LESS_EQUAL')
    gpu.state.face_culling_set('NONE')
    sh_f.bind()
    sh_f.uniform_float("color", (COL_TARGET_FILL[0], COL_TARGET_FILL[1], COL_TARGET_FILL[2], COL_TARGET_FILL[3] * k))
    b[1].draw(sh_f)
    rv3d = bpy.context.region_data
    if b[0] is not None and rv3d is not None:
        vi = rv3d.view_matrix.inverted()
        t0 = time.perf_counter()
        if rv3d.is_perspective:
            seg = silhouette_edges(b[0], eye=vi.translation)
        else:
            seg = silhouette_edges(b[0], view_dir=-(vi.to_3x3() @ Vector((0, 0, 1))))
        SIL_LOG[:] = [(name, len(seg) // 2, (time.perf_counter() - t0) * 1000.0)]
        if len(seg):
            vp = gpu.state.viewport_get()
            bat = batch_for_shader(sh_l, 'LINES', {"pos": seg})
            sh_l.bind()
            sh_l.uniform_bool("lineSmooth", (prefs_aa.smooth(),))
            sh_l.uniform_float("viewportSize", (vp[2], vp[3]))
            sh_l.uniform_float("lineWidth", 2.0)
            sh_l.uniform_float("color", (COL_TARGET_LINE[0], COL_TARGET_LINE[1],
                               COL_TARGET_LINE[2], min(1.0, COL_TARGET_LINE[3] * (0.4 + 0.6 * k))))
            bat.draw(sh_l)
    gpu.state.depth_test_set('NONE')
    gpu.state.blend_set('NONE')


SIL_LOG = []           # (target name, silhouette segments, ms) of the last draw: the live tests read it


# the "Lines" display option hides these; joints, roots and sockets stay
LINE_ROLES = ("bone:", "centre_line", "attach", "tip")


def _draw_polylines(polylines):
    from . import entry
    if not entry.disp("lines"):
        polylines = [p for p in polylines if not str(p.get("role", "")).startswith(LINE_ROLES)]
    import gpu
    from gpu_extras.batch import batch_for_shader
    shader = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
    gpu.state.blend_set('ALPHA')
    gpu.state.depth_test_set('NONE')                 # the limb lies inside the mesh: keep it visible
    vp = gpu.state.viewport_get()
    for p in polylines:
        batch = batch_for_shader(shader, 'LINE_STRIP', {"pos": [tuple(v) for v in p["points"]]})
        shader.bind()
        shader.uniform_bool("lineSmooth", (prefs_aa.smooth(),))
        shader.uniform_float("viewportSize", (vp[2], vp[3]))
        shader.uniform_float("lineWidth", p["width"])
        shader.uniform_float("color", p["colour"])
        batch.draw(shader)
    gpu.state.blend_set('NONE')


_preview = {"state": {"kind": "outside"}}
# (target name or None, faces, polylines) of the last draws: tests of the live window read what was drawn
DRAW_LOG = []


def _draw_preview():
    rv3d = bpy.context.region_data
    axes = None
    if rv3d is not None:
        m = rv3d.view_matrix.inverted().to_3x3()
        axes = (m @ Vector((1, 0, 0)), m @ Vector((0, 1, 0)))
    g = preview_geometry(_preview["state"], axes)
    # area fills of the visible pieces
    if _preview["state"].get("flat") is not None or _preview["state"].get("flat_fills"):
        from . import flat_ui
        flat_ui.draw_state(_preview["state"])
    DRAW_LOG[:] = [(g["target"], len(g["faces"]), len(g["polylines"]))]
    # a guess can have many target objects (the pieces of a robot arm)
    for name in (g["targets"] or ([g["target"]] if g["target"] else [])):
        _draw_target(name)
    _draw_faces(g["faces"])
    _draw_polylines(g["polylines"])


class DropSession:
    """Handler, cursor, status text and timer of one drop, apart from the operator so it can be tested headless."""

    def __init__(self):
        self.handle, self.window, self.timer, self.wm, self.workspace = None, None, None, None, None
        self.pixel = None          # the capsules of the bones to come

    def begin(self, window, wm=None, workspace=None):
        self.window, self.wm, self.workspace = window, wm, workspace
        _sessions.append(self)
        self.stop_count = STOPPED[0]
        if window is not None:
            window.cursor_modal_set('CROSSHAIR')
        _preview["state"] = {"kind": "outside"}
        _verified.clear()
        self.handle = bpy.types.SpaceView3D.draw_handler_add(_draw_preview, (), 'WINDOW', 'POST_VIEW')
        _session_handles.append(self.handle)
        # capsules, the same shape the handle editor shows after the drop
        if wm is not None and window is not None:
            from . import overlay
            self.pixel = bpy.types.SpaceView3D.draw_handler_add(overlay.draw_drop, (), 'WINDOW', 'POST_PIXEL')
        if wm is not None and window is not None:
            self.timer = wm.event_timer_add(0.03, window=window)

    def end(self):
        if self in _sessions:
            _sessions.remove(self)
        if self.handle is not None:
            if self.handle in _session_handles:
                bpy.types.SpaceView3D.draw_handler_remove(self.handle, 'WINDOW')
                _session_handles.remove(self.handle)
            self.handle = None
        if self.pixel is not None:
            bpy.types.SpaceView3D.draw_handler_remove(self.pixel, 'WINDOW')
            self.pixel = None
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
        _preview.pop("mirror", None)
        # the cache of one clean body is cheap and rebuilt each drag; a proxy and the cache of several bodies are kept
        # and checked by signature
        for k in [k for k, c in _caches.items() if not c.kept]:
            del _caches[k]
        _face_batches.clear()
        _hl_batches.clear()          # GPU batches of the white highlight live for one drag
        _guess_memo.clear()          # the tree / shape guesses live for one drag
        from . import flat_ui          # the flat reading lives for one drag too (a repainted picture is read again)
        flat_ui._batches.clear()


def variant_ids(defn):
    return [v["id"] for v in defn["variants"]]


CACHE_LOG = []         # (object, vertices, ms, proxy info) of the last caches built
# object name -> limb.LimbCache. A real-mesh cache lives for one drag; a proxy, or the cache of several bodies, is kept
# for the session and checked by signature
_caches = {}
_verified = set()       # object names whose kept cache was checked against the mesh in this drag
# (socket label, mesh name, variant) -> (direction index, distance factor) of the seed that found a limb at that socket
_seed_memo = {}


def mesh_signature(depsgraph, obj, exact=False):
    """A cheap fingerprint of the evaluated mesh (vertex count, the object's matrix, a strided sample of the
    coordinates): a cached proxy is reused while it is equal and rebuilt when the mesh, the object or the pose changed.
    exact: every vertex and edge counts, for a cache that holds the mesh itself.
    """
    ev = obj.evaluated_get(depsgraph)
    me = ev.to_mesh()
    try:
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", co)
        edges = np.empty(len(me.edges) * 2 if exact else 0, np.int32)
        if exact:
            me.edges.foreach_get("vertices", edges)
    finally:
        ev.to_mesh_clear()
    sig = signature_of_points(obj, co)
    return sig + (hash(co.tobytes()), hash(edges.tobytes())) if exact else sig


def signature_of_points(obj, co):
    """mesh_signature from the evaluated coordinates `co` (flat float32), for who has read them already"""
    n = len(co) // 3
    smp = co.reshape(n, 3)[::max(1, n // 512)]
    matrix = tuple(round(float(x), 5) for row in obj.matrix_world for x in row)
    return (n, matrix, round(float(smp.sum()), 4), round(float(np.abs(smp).sum()), 4))


def get_cache(depsgraph, obj):
    """The limb cache of a target mesh (a proxy for a dense or messy mesh). A proxy built earlier is used again when the
    mesh is unchanged."""
    c = _caches.get(obj.name)
    if c is not None and c.obj == obj:
        if not c.kept or obj.name in _verified:
            return c
        if c.signature == mesh_signature(depsgraph, obj, exact=not c.is_proxy):
            _verified.add(obj.name)
            return c
    c = limb.LimbCache(depsgraph, obj)
    if c.kept:
        c.signature = mesh_signature(depsgraph, obj, exact=not c.is_proxy)
        _verified.add(obj.name)
    _caches[obj.name] = c
    _highlights[obj.name] = build_highlight(c)
    # no console line per cache: tests read this list
    CACHE_LOG.append((obj.name, c.real_nv, c.build_ms, c.proxy_info))
    del CACHE_LOG[:-50]
    return c


def build_highlight(cache):
    """numpy data of the white target highlight in world space: the vertices and triangles of the cache's surface (a
    proxy's for a dense mesh), pushed 0.6 mm along the normals so they lie over the real surface."""
    t0 = time.perf_counter()
    M = np.array(cache.M)
    off = cache.co + cache.nrm * (0.0006 / cache.scale)
    w = (off @ M[:3, :3].T + M[:3, 3]).astype(np.float32)
    ed = cache.edges
    tris = np.ascontiguousarray(w[cache.tri].reshape(-1, 3))
    _hl_serial[0] += 1
    # the highlight is an area fill and a silhouette line (drawn from `w` and `tri_idx`, see silhouette_prepare), never
    # an edge wire
    return dict(w=np.ascontiguousarray(w, dtype=np.float32), tri_idx=np.ascontiguousarray(cache.tri), tris=tris,
                sig=(_hl_serial[0], len(tris)), edges=len(ed), ms=(time.perf_counter() - t0) * 1000.0)


def light_highlight(depsgraph, obj):
    """the white highlight of a target object that has no LimbCache (the many pieces of a tree, a group): edges and
    triangles of the evaluated mesh in world space, pushed 0.6 mm along the normals; the same dict build_highlight
    makes."""
    t0 = time.perf_counter()
    ev = obj.evaluated_get(depsgraph)
    me = ev.to_mesh()
    try:
        n = len(me.vertices)
        co = np.empty(n * 3, np.float32)
        me.vertices.foreach_get("co", co)
        nr = np.empty(n * 3, np.float32)
        me.vertex_normals.foreach_get("vector", nr)
        ne = len(me.edges)
        ed = np.empty(ne * 2, np.int32)
        me.edges.foreach_get("vertices", ed)
        me.calc_loop_triangles()
        nt = len(me.loop_triangles)
        tv = np.empty(nt * 3, np.int32)
        me.loop_triangles.foreach_get("vertices", tv)
    finally:
        ev.to_mesh_clear()
    M = np.array(obj.matrix_world)
    sc = float(np.cbrt(abs(np.linalg.det(M[:3, :3])))) or 1.0
    c = co.reshape(n, 3).astype(np.float64)
    off = c + nr.reshape(n, 3).astype(np.float64) * (0.0006 / sc)
    w = (off @ M[:3, :3].T + M[:3, 3]).astype(np.float32)
    ed = ed.reshape(ne, 2)
    ti = np.ascontiguousarray(tv.reshape(nt, 3))
    tris = np.ascontiguousarray(w[ti].reshape(-1, 3))
    _hl_serial[0] += 1
    return dict(w=np.ascontiguousarray(w, dtype=np.float32), tri_idx=ti, tris=tris, sig=(_hl_serial[0], len(tris)),
                edges=len(ed), ms=(time.perf_counter() - t0) * 1000.0)


def ensure_highlights(depsgraph, names):
    for n in names or ():
        ob = bpy.data.objects.get(n)
        if ob is not None and n not in _highlights:
            _highlights[n] = light_highlight(depsgraph, ob)


def socket_only_tube(socket, variant, flip=False, fs=None):
    """A part built on a socket with no mesh under the cursor: default proportions, along the socket's direction (the
    property bfa_rig_socket_dir, in the socket armature's space) else along the socket bone's local +Y."""
    fs = fs or limb.finder_spec(variant)
    rig = bpy.data.objects.get(socket["armature"])
    d = _socket_dir(socket)
    L = fs["length_expected"] if fs.get("kind") != "trunk" else DEFAULT_LIMB_LENGTH
    pts = [Vector(socket["pos"]) + d * (L * i / 10.0) for i in range(11)]
    rad = [0.035] * 11
    arc = tube._arc(pts)
    spec = tube.SPECS[variant]
    plan, bends = tube.plan_joints(pts, arc, rad, spec, fs["hand_frac"], fs["elbow_frac"])
    joints = [(n, tube.point_at(pts, arc, sv), sv) for n, sv in plan]
    hint = limb.object_hint(rig.matrix_world, fs["bend_hint"]) if rig is not None else limb.BEND_HINT
    joints, hinted = limb.apply_bend_hint(joints, spec["elbows"], hint=hint)
    return dict(ok=True, reason="", part=variant, points=pts, radii=rad, arc=arc, length=arc[-1], bends=bends,
                joints=joints, hinted=hinted, obj=None, c0=Vector(socket["pos"]), r0=0.035, root_end="socket",
                tip_end="-", finder="socket", casts=0, ms=0.0, socket=Vector(socket["pos"]))


def _spine_at(cache, rig, world_point):
    """True when what the rig's spine measured (its centre line, the crotch) holds at this point: the rig has a spine,
    and where the mesh holds several bodies it stands in the one nearest the point. With the values of another body both
    legs of this one were read as one leg, or none was found"""
    if rig is None or "bfa_rig_trunk_xc" not in rig.data:
        return False
    if not cache.bodies:
        return True
    spine = [b.head_local for b in rig.data.bones if any(c.get("bfa_rig_kind") == "spine" for c in b.collections)]
    if not spine:
        return False
    middle = rig.matrix_world @ (sum(spine, Vector()) / len(spine))
    return cache.body_index(middle) == cache.body_index(world_point)


def leg_side_limit(cache, rig, world_point, side=None):
    """(x of the body's midline, +1 or -1): a leg stays on its side of it. The midline is the spine's centre line when
    the rig has one in this body, else the median x of the body at `world_point` (the cursor's hit or the socket). The
    side is the socket's (L is +X, the character's left) or, with none, the side of that point."""
    xc = (float(rig.data["bfa_rig_trunk_xc"]) if _spine_at(cache, rig, world_point)
          else cache.body_at(world_point)[1])
    if side in ("L", "R"):
        return (xc, 1.0 if side == "L" else -1.0)
    return (xc, 1.0 if (cache.M.inverted() @ Vector(world_point)).x >= xc else -1.0)


def _socket_dir(so):
    """world direction a part dropped on this socket points (the socket's bfa_rig_socket_dir, else the socket bone's
    local +Y)"""
    if so.get("dir") is not None:          # a socket of an asset that waits for Build has no bone yet
        return Vector(so["dir"]).normalized()
    rig = bpy.data.objects.get(so["armature"])
    bone = rig.data.bones.get(so["bone"]) if rig is not None else None
    if bone is not None and "bfa_rig_socket_dir" in bone:
        d = rig.matrix_world.to_3x3() @ Vector(tuple(bone["bfa_rig_socket_dir"]))
    elif bone is not None:
        d = rig.matrix_world.to_3x3() @ (bone.matrix_local.to_3x3() @ Vector((0, 1, 0)))
    else:
        d = Vector((0, 0, 1))
    return d.normalized()


def pick_target(depsgraph, origin, direction, allowed=None):
    """The target mesh under a cursor ray: (all hits, the chosen object or None, reason when there is none).
    With `allowed` (names of the mesh objects selected when the drag began) only those can be targets; the choice is
    made at every call, nothing is remembered between calls."""
    o, d = Vector(origin), Vector(direction).normalized()
    hits = placement.all_hits(depsgraph, o, d, 1.0e4)
    use = [h for h in hits if h["obj"] is not None and h["obj"].name in allowed] if allowed else hits
    body = placement.pick_body(depsgraph, use, None)
    if body is None:
        if allowed and any(h["obj"] is not None and h["obj"].type == 'MESH' for h in hits):
            return hits, None, _selected_only()
        return hits, None, rpt_("the ray hits no mesh")
    return use, body, ""


def _kit_rig_of(obj):
    """the armature of the kit (data has bfa_rig_version) that deforms obj, else None"""
    for m in getattr(obj, "modifiers", ()):
        if m.type == 'ARMATURE' and m.object is not None and "bfa_rig_version" in m.object.data:
            return m.object
    return None


def _nearest_bone(rig, pos):
    """(bone name, closest point on it in world space, distance, why) for a part dropped on a mesh the rig already
    deforms, with no socket in reach. The bone is the one nearest to the part's root among the bones of the rig's SPINE
    (the trunk the limbs hang from); a rig with no spine gives its shared root bone; only then the nearest bone of any
    part (parenting the right arm to the left arm would make the two move together)."""
    Mw = rig.matrix_world

    def closest(b):
        a, c = Mw @ b.head_local, Mw @ b.tail_local
        ab = c - a
        t = max(0.0, min(1.0, (pos - a).dot(ab) / max(ab.length_squared, 1e-12)))
        q = a + ab * t
        return b.name, q, (pos - q).length
    bones = [b for b in rig.data.bones if not b.name.startswith("SOCK-")]
    spine = [b for b in bones if any(c.get("bfa_rig_kind") == "spine" for c in b.collections)]
    if spine:
        return min((closest(b) for b in spine), key=lambda x: x[2]) + (rpt_("nearest bone of the spine"),)
    if "root" in rig.data.bones:
        return closest(rig.data.bones["root"]) + (rpt_("the rig's root bone (it has no spine)"),)
    # per-limb FK and IK collections
    cand = [b for b in bones if b.use_deform or any(
        c.name in ("FK", "IK", "Controls") or c.name.endswith((" FK", " IK")) for c in b.collections)]
    if not cand:
        return None
    return min((closest(b) for b in cand), key=lambda x: x[2]) + (rpt_("nearest bone"),)


def _has_part(rig, kind):
    return any(c.get("bfa_rig_kind") == kind for c in rig.data.collections_all)


def _rooted_on(t, socket, variant, fs, max_radius):
    """the measured limb with its root on the socket -> (tube, "" or why it is too short). With the root end flipped (F)
    the limb runs INTO the socket, and what was left of it was a few centimetres that still counted as fine to build:
    the finder's own minimum length holds here too."""
    r = tube.with_root(t, socket, variant, common=dict(hand_frac=fs["hand_frac"], elbow_frac=fs["elbow_frac"]))
    if r["length"] < limb.min_length(max_radius, fs) and r["length"] < 0.5 * t["length"]:
        why = rpt_("too short from this socket (%.0f cm): the limb runs into the socket, not away from it. "
                   "F turns it round")
        return r, why % (100 * r["length"])
    return r, ""


def _make_state_core(depsgraph, scene, defn, variant, origin, direction, flip=False, max_radius=0.12, sockets=None,
                     allowed=None, picked=None):
    """The preview state for a cursor ray: the limb under it (or near a socket), the sockets, the doubtful flag. The
    cursor ray only picks the seed face (first hit on the body); the limb patch is measured on the mesh (limb.py). The
    target is chosen here at every call (`picked` = pick_target's answer when the caller already has it); the asset's
    own finder data (defn["finders"]) selects the limits; a mesh a kit armature already deforms gets the limb in that
    armature."""
    if sockets is None:
        sockets = find_sockets(scene, defn["plug"])
    o, d = Vector(origin), Vector(direction).normalized()
    fs = limb.finder_spec(variant, (defn.get("finders") or {}).get(variant))
    body, rig, zmax, xlim = None, None, None, None
    hits, body, why = picked if picked is not None else pick_target(depsgraph, o, d, allowed)
    if body is not None and any(m.type == 'MIRROR' for m in body.modifiers):
        # with a Mirror modifier the weights live on the base half only and the mirrored half follows the wrong hand
        # (measured): refuse, say why
        why = rpt_("this mesh has a Mirror modifier: the rig would deform only the base half. "
                   "Apply the modifier (or build on the applied copy) first")
        body = None
    if body is None:
        t = dict(ok=False, reason=why, c0=None, points=[], radii=[], joints=[], obj=None,
                 casts=0, ms=0.0, finder="limb")
        t_range = None
    else:
        mine = [h for h in hits if h["obj"] == body]
        cache = get_cache(depsgraph, body)
        rig = _kit_rig_of(body)
        if (rig is not None and limb.is_leg(variant) and "bfa_rig_trunk_zc" in rig.data
                and _spine_at(cache, rig, mine[0]["location"])):
            # the spine knows where the crotch is: a leg starts below it
            size = cache.body_at(mine[0]["location"])[0]          # of the body under the cursor, not of the mesh
            zmax = float(rig.data["bfa_rig_trunk_zc"]) + 0.03 * size / cache.scale
        if limb.is_leg(variant):
            xlim = leg_side_limit(cache, rig, mine[0]["location"])
        if fs["kind"] == "trunk":
            t = limb.find_trunk(cache, mine[0]["face"], mine[0]["location"], flip=flip, max_radius=max_radius, fspec=fs)
        else:
            t = limb.find_limb(cache, mine[0]["face"], mine[0]["location"], part=variant, flip=flip,
                               max_radius=max_radius, fspec=fs, zmax=zmax, xlim=xlim)
        t["seed_t"] = (mine[0]["t"], mine[1]["t"] if len(mine) > 1 else mine[0]["t"] + 0.3)
        t_range = (t["seed_t"][0] - placement.SOCKET_DEPTH_SLACK, t["seed_t"][1] + placement.SOCKET_DEPTH_SLACK)
    st = dict(kind="ok" if t["ok"] else "doubtful", tube=t, sockets=sockets, socket_index=None, reason=t["reason"],
              variant=variant, ray=(o, d), target=body.name if body is not None else None, attach=None)
    # a socket across the middle from the cursor is not meant
    under = mine[0]["location"] if body is not None else None
    i = nearest_socket(origin, direction, sockets, SOCKET_RADIUS, t_range, under) if fs["kind"] != "trunk" else None
    if i is None and not t["ok"] and fs["kind"] != "trunk":
        # a socket under the cursor with no mesh to build into
        i = nearest_socket(origin, direction, sockets, SOCKET_RADIUS, None, under)
    if i is not None and body is not None and fs["kind"] != "trunk":
        # a socket is under the cursor: the limb is the one that STARTS at it. The cursor ray hits the trunk in front of
        # the socket, so the seed is the surface nearest to a point a little way out along the socket's direction (the
        # limb's own side of the junction). Candidates: three distances along the direction and, for a lateral socket (a
        # shoulder), three tilts toward "down" (an arm that hangs, an A-pose); the first candidate that gives a limb
        # whose root lies within REACH of the socket wins, and is remembered for the next move.
        so = sockets[i]
        d_s = _socket_dir(so)
        cache_b = get_cache(depsgraph, body)
        size_b = cache_b.body_at(so["pos"])[0]          # of the body the socket is at
        down = Vector((0, 0, -1))
        dirs = [d_s]
        if abs(d_s.dot(down)) <= 0.9:
            dirs += [(d_s * 0.6 + down * 0.4).normalized(), (d_s * 0.3 + down * 0.7).normalized()]
        key = (so["label"], body.name, variant)
        cands = [_seed_memo[key]] if key in _seed_memo else []
        cands += [(a, b_) for b_ in (0.12, 0.20, 0.30) for a in range(len(dirs))]
        t2, reasons = None, []
        for a, b_ in cands:
            out = dirs[min(a, len(dirs) - 1)] * b_ * max_radius * size_b / limb.ARM_RADIUS
            sf, sl = cache_b.seed_near(Vector(so["pos"]) + out)
            if sf is None:
                continue
            xl_ = leg_side_limit(cache_b, rig, so["pos"], side=so.get("side")) if limb.is_leg(variant) else None
            tt = limb.find_limb(cache_b, sf, sl, part=variant, flip=flip, max_radius=max_radius, fspec=fs, zmax=zmax,
                                xlim=xl_)
            reach = 1.6 * REACH * max_radius * size_b / limb.ARM_RADIUS
            if tt["ok"] and (tt["joints"][0][1] - Vector(so["pos"])).length <= reach:
                t2 = tt
                _seed_memo[key] = (a, b_)
                break
            reasons.append(tt["reason"])
        if t2 is not None:
            t2["seed_t"] = t.get("seed_t")
            t = t2
            st.update(kind="ok", tube=t, reason="")
        else:
            # why the limb that starts at the socket was not found
            st["socket_seed_reason"] = reasons[0] if reasons else rpt_("no surface near the socket")
    if i is not None and not t["ok"] and body is not None and sockets[i]["kind"] in ("limb_root", "leg_root"):
        # a mesh is under the cursor and no limb was found from the socket: say so (doubtful), do not build a default
        # limb that has nothing to do with the mesh
        reason = st.get("socket_seed_reason") or t["reason"] or rpt_("no limb found from this socket")
        st.update(kind="doubtful", socket_index=None, reason=reason)
        return st
    if i is not None and not t["ok"]:
        # no limb to follow (no mesh under the cursor, or the mesh there is no limb): the part is built on the socket
        # with the asset's default proportions and the socket's direction
        st.update(kind="ok", tube=socket_only_tube(sockets[i], variant, fs=fs), socket_index=i, reason="")
        return st
    if i is not None and t["ok"]:
        st["socket_index"] = i
        # the root joint goes to the socket (with the part's own proportions)
        st["tube"], short = _rooted_on(t, sockets[i]["pos"], variant, fs, max_radius)
        if short:
            st.update(kind="doubtful", reason=short)
    elif t["ok"] and rig is not None and fs["kind"] == "trunk":
        # a spine into a rig that has no spine yet: parented to the rig's root bone
        if _has_part(rig, "spine"):
            st.update(kind="doubtful", reason=rpt_("this rig already has a spine"))
        else:
            bone = "root" if "root" in rig.data.bones else rig.data.bones[0].name
            st["attach"] = dict(kind="bone", rig=rig.name, bone=bone, point=None, dist=None,
                                why=rpt_("the rig's shared root bone; assets built before it are moved to its sockets"))
    elif t["ok"] and rig is not None:
        # a second limb on a mesh the kit's armature already deforms is built INTO that armature. Attach rule: the
        # nearest socket of that rig that fits the asset and lies within REACH of the found root; else the rig's nearest
        # bone to the root joint. Said in the status bar and in the report line.
        root = t["joints"][0][1]
        near = [(k, (Vector(s["pos"]) - root).length) for k, s in enumerate(sockets) if s["armature"] == rig.name]
        knee = t["joints"][1][1] if len(t["joints"]) > 1 else root
        size = get_cache(depsgraph, body).body_at(root)[0] if body is not None else 1.0
        reach = REACH * max_radius * size / limb.ARM_RADIUS
        near = [x for x in near if x[1] <= reach and same_side(sockets, x[0], knee)]
        if near:
            k = min(near, key=lambda x: x[1])[0]
            st["socket_index"] = k
            st["tube"], short = _rooted_on(t, sockets[k]["pos"], variant, fs, max_radius)
            if short:
                st.update(kind="doubtful", reason=short)
            st["attach"] = dict(kind="socket", rig=rig.name, bone=sockets[k]["bone"], point=None,
                                dist=min(near, key=lambda x: x[1])[1])
        else:
            nb = _nearest_bone(rig, root)
            if nb is not None:
                st["attach"] = dict(kind="bone", rig=rig.name, bone=nb[0], point=nb[1], dist=nb[2], why=nb[3])
    # A mesh that is bound already is not refused here: bones can be built on it, and the build binds it only when the
    # artist opted in (opts["skin_foreign_ok"]).
    return st


# (kind, object names, variant, flip) -> Guess: the tree and shape of a target do not change during one drag; cleared
# when the drop ends
_guess_memo = {}
# a limb whose root is farther than this share of its length from where the cursor hit is a wrong-limb risk: it is to be
# checked before it is built
CONFIDENT_ROOT_FAR = 0.75
_skin_memo = {}           # object name -> (signature, skin_info)


def skin_info_of(depsgraph, obj, finder_ok=True):
    sig = (len(obj.data.vertices), len(obj.vertex_groups), tuple(m.type for m in obj.modifiers), finder_ok)
    c = _skin_memo.get(obj.name)
    if c is not None and c[0] == sig:
        return c[1]
    info = attach.skin_info(obj, depsgraph, finder_ok)
    _skin_memo[obj.name] = (sig, info)
    return info


def tube_from_guess(g, variant, targets):
    """the `tube` dict (what limb.find_limb returns) for a Guess, so the preview, the handles and the build treat
    every guess alike"""
    pts, rad = [Vector(p) for p in g["points"]], list(g["radii"])
    arc = tube._arc(pts)
    r0 = sorted(rad)[len(rad) // 2] if rad else 0.03
    joints = [(n, Vector(p), s_) for n, p, s_ in g["joints"]]
    return dict(ok=True, reason="", part=variant, points=pts, radii=rad, arc=arc, length=arc[-1], bends=[],
                joints=joints, hinted=g.get("hinted", False), obj=None, objs=list(targets), c0=pts[0], r0=r0,
                root_end=g.get("root_end", ""), tip_end="-", finder="guess:" + g["kind"], casts=0, ms=0.0, socket=None)


def _state_from_guess(g, variant, sockets, origin, direction, body):
    targets = list(g["targets"])
    t = tube_from_guess(g, variant, targets)
    guess = dict(kind=g["kind"], text=g["text"], confidence=g["confidence"], notes=g["notes"], confident=False)
    return dict(kind="ok", tube=t, sockets=sockets, socket_index=None, reason="", variant=variant,
                ray=(Vector(origin), Vector(direction)), target=body.name if body is not None else None,
                targets=[o.name for o in targets], attach=None, guess=guess, needs_adjust=True)


def make_state(depsgraph, scene, defn, variant, origin, direction, flip=False, max_radius=0.12, sockets=None,
               allowed=None, picked=None):
    """the preview state with the world bias for the root end (bias.py) on every guess. The guess is made as it comes;
    when the bias says the other end is the root, the same guess is made again turned over, so that the joint
    proportions are measured from the new root. `flip` is the artist's own switch (F, Flip Root End): it turns whatever
    the bias decided. state["bias"] records the rule that decided, for the header, the tests and whoever wonders why an
    arm came in this way round."""
    if sockets is None:
        sockets = find_sockets(scene, defn["plug"])
    if picked is None:
        picked = pick_target(depsgraph, Vector(origin), Vector(direction).normalized(), allowed)
    # a flat cutout under the cursor is read as what is visible (flat_ui.py): a flat state or a refusal, never the 3D
    # guesses; None for 3D targets
    from . import flat_ui
    st = flat_ui.state(depsgraph, scene, defn, variant, origin, direction, picked[0], sockets, allowed=allowed,
                       flip=flip)
    if st is not None:
        return st
    kw = dict(max_radius=max_radius, sockets=sockets, allowed=allowed, picked=picked)
    st = _make_state_unbiased(depsgraph, scene, defn, variant, origin, direction, flip=False, **kw)
    t = st.get("tube") or {}
    # a part taken from a socket has its root on the socket already
    if st["kind"] != "ok" or st.get("socket_index") is not None or len(t.get("joints") or ()) < 2:
        if not flip:
            return st
        return _make_state_unbiased(depsgraph, scene, defn, variant, origin, direction, flip=True, **kw)
    fs = limb.finder_spec(variant, (defn.get("finders") or {}).get(variant))
    kind = "spine" if fs["kind"] == "trunk" else ("leg" if limb.is_leg(variant) else "arm")
    edit = bpy.context.edit_object
    rig = edit if edit is not None and edit.type == 'ARMATURE' else None
    evidence = _evidence_of(st)
    points = None          # of the body the limb is on, where its mesh holds several
    if t.get("obj") is not None and t.get("finder") == "limb":
        points = get_cache(depsgraph, t["obj"]).points_at(t["joints"][len(t["joints"]) // 2][1])
    turn, rule, why = bias.decide(depsgraph, t["joints"][0][1], t["joints"][-1][1], kind, sockets, st.get("targets"),
                                  rig=rig, memo=_guess_memo, mesh_says=evidence is not None, points=points)
    if turn != bool(flip):
        other = _make_state_unbiased(depsgraph, scene, defn, variant, origin, direction, flip=True, **kw)
        if other["kind"] != "ok" or not (other.get("tube") or {}).get("joints"):
            turn, rule, why = False, "none", ""
        else:
            st = other
    st["bias"] = dict(rule=rule, why=why, turned=bool(turn))
    odd = None if st.get("needs_adjust") or flip else _odd_root(depsgraph, st, kind)
    if odd:
        st["needs_adjust"] = True
        st["guess"] = dict(st.get("guess") or {}, text=rpt_("measured on the mesh: please check (%s)") % odd,
                           confident=False)
    if turn and evidence and not flip:
        # the mesh (or the names) said one thing and the bias another: not a confident answer, the artist looks before
        # anything is built
        st["needs_adjust"] = True
        g = dict(st.get("guess") or {})
        g.update(text=rpt_("turned over: %s, %s. Please check") % (why, evidence), confident=False)
        st["guess"] = g
    return st


def _odd_root(depsgraph, st, kind):
    """why a limb the finder is sure of should still be looked at before it is built, or None: an arm rooted at its
    lower end, or a shoulder or hip on the middle line of a body much bigger than the limb (it ran on through the
    shoulder to the neck, or through the hip to the crotch, and the elbow or knee sits too high)."""
    t = st.get("tube") or {}
    body = t.get("obj")
    if kind == "spine" or body is None or t.get("finder") != "limb":
        return None
    root, tip, L = t["joints"][0][1], t["joints"][-1][1], max(t.get("length", 0.0), 1e-6)
    if kind == "arm" and root.z < tip.z - 0.5 * L:
        return rpt_("the shoulder is the lower end")
    cache = get_cache(depsgraph, body)
    size = max(body.matrix_world.to_scale()) * max((cache.co.max(axis=0) - cache.co.min(axis=0)).tolist())
    xmid = cache.body_at(root)[1]          # of the body the root is at: the mesh may hold several
    if size > 1.25 * L and abs((cache.M.inverted() @ root).x - xmid) * cache.scale < ROOT_ON_MIDLINE * L:
        return rpt_("the root is on the middle line of the body")
    return None


def _evidence_of(st):
    """what in the mesh or the names said which end is the root, as words for the note. None when nothing did (the end
    nearest to the drop point is not evidence)."""
    g, t = st.get("guess") or {}, st.get("tube") or {}
    if g.get("kind") == "tree":
        return rpt_("though the names say otherwise")
    if t.get("root_end") == "body":
        return rpt_("though the mesh joins the body at the other end")
    if t.get("root_end") == "thicker end":
        return rpt_("though the other end is thicker")
    return None


def _make_state_unbiased(depsgraph, scene, defn, variant, origin, direction, flip=False, max_radius=0.12, sockets=None,
                         allowed=None,
                         picked=None):
    """The preview state for a cursor ray: the finder (_make_state_core) with the guesses around it, in this order: a
    socket under the cursor, the object tree, the limb measured on the mesh (the group of meshes it belongs to), the
    overall shape. The state says which guess it is (state["guess"]) and whether it must be checked before anything is
    built (state["needs_adjust"]): a confident answer builds at once."""
    if sockets is None:
        sockets = find_sockets(scene, defn["plug"])
    o, d = Vector(origin), Vector(direction).normalized()
    fs = limb.finder_spec(variant, (defn.get("finders") or {}).get(variant))
    picked = picked if picked is not None else pick_target(depsgraph, o, d, allowed)
    hits, body, _why = picked
    socket_under = fs["kind"] != "trunk" and nearest_socket(origin, direction, sockets, SOCKET_RADIUS, None) is not None
    # 2. the object tree
    if (body is not None and not socket_under and fs["kind"] != "trunk" and variant in guesses.NAME_WORDS
            and guesses.tree_applicable(body)):
        key = ("tree", body.name, variant, bool(flip))
        g = _guess_memo.get(key)
        if g is None:
            g = guesses.tree_guess(body, variant, depsgraph=depsgraph)
            if g is not None and flip:
                g = flip_guess(g)
            _guess_memo[key] = g if g is not None else False
        if g:
            if allowed:
                # with a selection the drop only takes selected meshes; the tree still places the joints, but only the
                # selected pieces are the target
                g = dict(g, targets=[o for o in g["targets"] if o.name in allowed])
            return _state_from_guess(g, variant, sockets, origin, direction, body)
    if body is not None and not socket_under and defn.get("builder") == "armature" and fs.get("use") == "none":
        # finder use "none": no search at all, the part's own shape at the cursor
        g = _made_default_guess(defn, variant, hits, body, o, d)
        if g is not None and flip:
            g = flip_guess(g)          # F and the world bias turn a made shape over too
        if g is not None:
            return _state_from_guess(g, variant, sockets, origin, direction, body)
    st = _make_state_core(depsgraph, scene, defn, variant, origin, direction, flip=flip, max_radius=max_radius,
                          sockets=sockets, allowed=allowed, picked=picked)
    if st["kind"] == "doubtful" and body is not None and any(m.type == 'MIRROR' for m in body.modifiers):
        # the finder says why (apply the modifier); a guessed shape in its place hid that sentence
        st["refused"] = st.get("reason")
        return st
    t = st.get("tube") or {}
    sock = st.get("socket_index") is not None
    st["needs_adjust"] = False
    if st["kind"] == "ok" and t.get("finder") not in ("socket",) and body is not None and not sock:
        # 3. measured on the mesh: confident only on a simple skin and a root near where the cursor hit. The mesh finder
        # answers first: a body whose eyes or clothes are child objects is still found as one mesh and builds at once.
        # The group of meshes is measured only when the mesh alone gives no limb (step 4 below).
        info = skin_info_of(depsgraph, body, True)
        hit_p = hits[0]["location"] if hits else None
        far = False
        if hit_p is not None and t.get("joints"):
            far = (t["joints"][0][1] - hit_p).length > CONFIDENT_ROOT_FAR * max(t.get("length", 1.0), 1e-6)
        reasons = []
        # what is worth a look is said, though the mesh is bound by default all the same
        reasons.extend(info["reasons"])
        if t.get("prop"):
            # where the hand ends was told from the bar, not from the mesh's own end: to be looked at
            reasons.append(rpt_("a thin straight piece was not measured"))
        if far:
            reasons.append(rpt_("the root is far from where you dropped"))
        st["targets"] = [body.name]
        text = rpt_("measured on the mesh")
        if reasons:
            text = rpt_("measured on the mesh: please check (%s)") % "; ".join(reasons)
        st["guess"] = dict(kind="mesh", text=text, confidence=0.9 if not reasons else 0.6,
                           notes=dict(reasons=reasons, skin=info), confident=not reasons)
        st["needs_adjust"] = bool(reasons)
    elif st["kind"] == "ok" and sock:
        text = rpt_("from the socket %s") % st["sockets"][st["socket_index"]]["label"]
        held = bool(t.get("prop"))
        if held:
            # the root is the socket's, but where the hand ends was told from the bar here too: to be looked at
            text = rpt_("measured on the mesh: please check (%s)") % rpt_(
                "a thin straight piece was not measured")
        st["guess"] = dict(kind="socket", text=text, confidence=0.6 if held else 0.95, notes={}, confident=not held)
        st["needs_adjust"] = held
        if body is not None:
            st["targets"] = [body.name]
    elif st["kind"] == "doubtful" and body is not None and not sock and fs["kind"] == "limb" and variant in tube.SPECS:
        # 4. the mesh finder found no limb: the group measured on a fused copy, else the overall shape
        group = guesses.group_of(body, depsgraph=depsgraph)
        hit_p = hits[0]["location"] if hits else None
        g = None
        if defn.get("builder") == "armature":
            # the overall shape of the target is taken for a made asset only when it is about the asset's own length (a
            # tail on a tube); a body ten times longer than the asset (the dog) is not: the asset's own shape is placed
            # at the cursor, scaled to the thickness under it
            g = _group_or_shape(depsgraph, group, variant, hit_p, max_radius, flip, body)
            if g is not None and not (0.5 <= g.get("length", 0.0) / max(fs["length_expected"], 1e-6) <= 2.0):
                g = _made_default_guess(defn, variant, hits, body, o, d) or g
        if g is None:
            g = _group_or_shape(depsgraph, group, variant, hit_p, max_radius, flip, body)
        if g is None or g.get("kind") == "shape":
            # the finder's limits are metres of an average adult; a shorter or thicker limb was refused and the overall
            # shape of the whole character was taken for the limb. Measure again with the limits relaxed before falling
            # back on a shape; what it finds is always to be checked.
            again = _relaxed_find(depsgraph, scene, defn, variant, origin, direction, flip, max_radius, sockets,
                                  allowed,
                                  picked, fs, body)
            if again is not None:
                return again
        # a short bar of square section is no thinner than this either, but it has been seen to be a limb
        if (g is not None and g.get("kind") == "shape" and g["notes"].get("spread", 0.0) > SHAPE_SPREAD
                and not g["notes"].get("boxes")):
            # not a long thin target, so its long axis is no limb (on a whole character it runs from the head to the
            # feet)
            g = _default_at_cursor(depsgraph, defn, variant, hits, body, group, o, d, flip) or g
        if g is not None:
            g["notes"]["mesh_finder_said"] = st.get("reason")
            st = _state_from_guess(g, variant, sockets, origin, direction, body)
    return st


RELAXED_MIN_FRAC = 0.35          # a hand or a foot is still shorter than this share of an arm or a leg
# a shoulder or hip nearer to the body's middle line than this share of the limb is no shoulder or hip
ROOT_ON_MIDLINE = 0.04
SHAPE_SPREAD = 0.22              # width to length (standard deviations) above which a target is not one limb


def _relaxed_find(depsgraph, scene, defn, variant, origin, direction, flip, max_radius, sockets,
                  allowed, picked, fs, body):
    """the mesh finder once more with a lower minimum length, then with a wider radius as well. A state to be checked
    before it is built, or None."""
    for wider in (1.0, 1.5):
        finders = defn.get("finders") or {}
        lower = dict(finders.get(variant) or {}, min_frac=RELAXED_MIN_FRAC / wider)
        relaxed = dict(defn, finders=dict(finders, **{variant: lower}))
        st = _make_state_core(depsgraph, scene, relaxed, variant, origin, direction, flip=flip,
                              max_radius=max_radius * wider, sockets=sockets, allowed=allowed, picked=picked)
        t = st.get("tube") or {}
        # the wider radius must not let the limb run on into the body
        under = next(h["location"] for h in picked[0] if h["obj"] == body)
        longest = limb.max_length(max_radius * get_cache(depsgraph, body).body_at(under)[0], fs)
        if (st["kind"] == "ok" and t.get("finder") != "socket" and st.get("socket_index") is None
                and t.get("length", 0.0) <= longest):
            st["targets"] = [body.name]
            text = rpt_("measured on the mesh: please check (shorter or thicker than this asset expects)")
            st["guess"] = dict(kind="mesh", text=text, confidence=0.5, notes=dict(relaxed=wider), confident=False)
            st["needs_adjust"] = True
            return st
    return None


def _default_at_cursor(depsgraph, defn, variant, hits, body, group, o, d, flip):
    """the part's default shape where the cursor is, sized by the target's height, for the artist to place. An arm
    points away from the middle of the target."""
    if not hits:
        return None
    g = _made_default_guess(defn, variant, hits, body, o, d)
    if g is None:
        lo, hi = guesses._union_bbox(group)
        first = hits[0]
        second = next((h for h in hits[1:] if h["obj"] == first["obj"]), None)
        point = (first["location"] + second["location"]) / 2 if second is not None else first["location"]
        right = Vector((1, 0, 0)) - d * Vector((1, 0, 0)).dot(d)
        right = right.normalized() if right.length > 1e-6 else Vector((0, 1, 0))
        up = Vector((0, 0, 1)) - d * Vector((0, 0, 1)).dot(d)
        up = up.normalized() if up.length > 1e-6 else d.cross(right).normalized()
        middle = (lo + hi) / 2
        if len(group) == 1:
            # something long welded to one side moves the middle of the box past the arm, and the arm then ran inward
            # across the chest: the median of the body's surface stays where the body is. By area, not by vertices: a
            # finely modelled hand has more of them than the rest of the body
            cache = get_cache(depsgraph, first["obj"])
            x = cache.middle_x(first["location"])
            box = cache.M.inverted() @ middle
            # where the two agree the box's stands: a drop on the middle line would turn on the last digit of either
            if abs(x - box.x) * cache.scale > 0.02 * (hi.z - lo.z):
                middle = cache.M @ Vector((x, *box[1:]))
        if (point - middle).dot(right) < 0:
            right = -right
        height = max(hi.z - lo.z, 1e-3)
        g = guesses.default_guess(variant, point, right, up, 0.70 * height / 1.75, [body])
    return flip_guess(g) if g is not None and flip else g


def _made_default_guess(defn, variant, hits, body, o, d):
    """the default shape of an asset made by the artist at the drop point, scaled to the thickness of the mesh under
    the cursor (the part's radius against half the thickness, kept between a quarter and 1.5 times the part's own size),
    facing the view: the part's own joints in the part's own proportions. None when the part has no stored shape."""
    if not hits:
        return None
    fs = limb.finder_spec(variant, (defn.get("finders") or {}).get(variant))
    first = hits[0]
    second = next((h for h in hits[1:] if h["obj"] == first["obj"]), None)
    point = (first["location"] + second["location"]) / 2 if second is not None else first["location"]
    thick = (second["location"] - first["location"]).length if second is not None else None
    r_part = 0.5 * fs["radius_max"]
    k = 1.0 if not thick else max(0.25, min(1.5, (thick / 2.0) / max(r_part, 1e-6)))
    right = Vector((1, 0, 0)) - d * Vector((1, 0, 0)).dot(d)
    right = right.normalized() if right.length > 1e-6 else Vector((0, 1, 0))
    up = Vector((0, 0, 1)) - d * Vector((0, 0, 1)).dot(d)
    up = up.normalized() if up.length > 1e-6 else d.cross(right).normalized()
    g = guesses.made_default(variant, point, right, up, 0.70 * k, [body])
    if g is not None:
        g["notes"]["thickness"] = thick
        g["notes"]["scale"] = k
    return g


def _group_or_shape(depsgraph, group, variant, hit_p, max_radius, flip, body):
    # the answer depends on the point under the cursor. Without it in the key a character of several meshes kept the
    # limb of the FIRST place the drag crossed (the shoes, on
    # the way up from the shelf) until the release. Rounded to 1 % of the group's size: a still hand is not measured
    # again.
    lo, hi = guesses._union_bbox(group)
    step = max(0.01 * (hi - lo).length, 1e-6)
    at = tuple(round(c / step) for c in hit_p) if hit_p is not None else None
    key = ("gs", tuple(sorted(o.name for o in group)), variant, bool(flip), max_radius, at)
    g = _guess_memo.get(key)
    if g is not None:
        return g or None
    g = None
    if len(group) > 1 and hit_p is not None:
        g = guesses.group_guess(depsgraph, group, variant, hit_p, max_radius=max_radius, fused=_guess_memo)
    if g is None:
        g = guesses.shape_guess(depsgraph, group, variant, hit_p, flip=flip)
    elif flip:
        g = flip_guess(g)
    _guess_memo[key] = g if g is not None else False
    return g


def flip_guess(g):
    """the same guess with the other end of the limb as the root: the joint positions are taken in reverse order"""
    g = dict(g)
    pts = [j[1] for j in g["joints"]][::-1]
    arc = tube._arc(pts)
    g["joints"] = [(j[0], pts[i], arc[i]) for i, j in enumerate(g["joints"])]
    g["points"] = list(g["points"])[::-1]
    g["radii"] = list(g["radii"])[::-1]
    return g


def default_state(variant, defn, point, right, up, size, sockets, targets=()):
    """nothing was found under the cursor: the part's default shape at the drop point, for the artist to place with the
    handles"""
    g = guesses.default_guess(variant, point, right, up, size, targets)
    if g is None:
        return None
    t = tube_from_guess(g, variant, list(targets))
    guess = dict(kind="default", text=g["text"], confidence=g["confidence"], notes=g["notes"], confident=False)
    return dict(kind="ok", tube=t, sockets=sockets, socket_index=None, reason="", variant=variant,
                ray=(Vector(point), Vector(right)), target=None, targets=[o.name for o in targets], attach=None,
                guess=guess, needs_adjust=True)


def _bound_to(obj):
    """name of an armature that already deforms obj, else None"""
    for m in getattr(obj, "modifiers", ()):
        if m.type == 'ARMATURE' and m.object is not None:
            return m.object.name
    return None


def landmarks_of(state):
    """the landmarks a recipe asks for: the joints of the planned chain, and (a spine) the points of its own sockets as
    sock_<name>"""
    t = state["tube"]
    lm = {n: p for n, p, _s in t["joints"]}
    for name, p, _kind, _side, _est in t.get("socket_points", []):
        lm["sock_" + name] = p
    return lm


def side_of(state, obj, fs=None):
    """L or R: the socket's own side, else which side of the mesh object's own X axis the root is on; C for a part on
    the midline (the spine)"""
    if fs is not None and fs.get("side") == "C":
        return "C"
    if state.get("force_side") in ("L", "R"):          # a mirrored pair keeps the names it was shown with
        return state["force_side"]
    i = state.get("socket_index")
    lying = None
    # front and hind legs keep their names on a socket too (near and far come from depth, not from the socket)
    if state.get("flat") is not None:
        from . import flat_chain
        lying = flat_chain.side_of(state["flat"])
        if not (lying or "").startswith(("Front.", "Hind.")):
            lying = None
    if lying is None and i is not None and state["sockets"][i].get("side") in ("L", "R"):
        return state["sockets"][i]["side"]
    root = state["tube"]["joints"][0][1]
    # which side of its own body: a character away from the world origin had two left arms (Arm.L and Arm.L.001)
    if state.get("flat") is not None:
        from . import flat_chain
        side = flat_chain.side_of(state["flat"])
        if side:
            rig = bpy.data.objects.get(state["flat"].get("rig") or "")
            if side.startswith(("Front.", "Hind.")) and rig is not None and "Leg." + side in rig.data.collections_all:
                # both drawn on one side of the torso: the free name of the pair
                side = side[:-1] + ("R" if side[-1] == "L" else "L")
            return side
    if (state.get("guess") or {}).get("kind") in ("tree", "group", "shape", "default", "flat"):          # flat
        # a guess that is not on one body's frame: the character convention in world space (L is +X)
        return "R" if root.x < 0 else "L"
    # a part built on a socket with no mesh under it and no side on the socket (the wrist socket): the socket armature's
    # own frame
    if obj is None:
        i = state.get("socket_index")
        obj = bpy.data.objects.get(state["sockets"][i]["armature"]) if i is not None else None
    if obj is None:
        return "L"
    inv = obj.matrix_world.inverted()
    return "R" if (inv @ root).x < _middle_x(obj, inv, state["tube"]["joints"]) else "L"


def _middle_x(obj, inv, joints):
    """the X between left and right in the object's own space: its origin, or the middle of the mesh when the origin is
    clearly beside that (a character imported with its origin elsewhere: a right arm was named Arm.L). A mesh that is
    one limb and no more says nothing about sides: its origin counts"""
    if obj.type != 'MESH':
        return 0.0
    box = [Vector(c) for c in obj.bound_box]
    size = [max(c[k] for c in box) - min(c[k] for c in box) for k in range(3)]
    middle = (max(c[0] for c in box) + min(c[0] for c in box)) / 2
    pts = [inv @ Vector(j[1]) for j in joints]
    # a prop or a second body in the mesh: the middle of the body the limb is on, not of the box
    from . import mirror, session
    body = mirror.body_middle(session.rig_of(), obj.matrix_world, [obj], [Vector(j[1]) for j in joints])
    if body is not None:
        return body[0] if abs(body[0]) > 0.1 * body[1] else 0.0
    if abs(middle) <= 0.1 * size[0] or max((a - b).length for a in pts for b in pts) > 0.7 * max(size):
        return 0.0
    return middle


# tests: "proxy" binds from a proxy whatever the size, "auto" never does; None = by size (build.BIND_PROXY_MIN_VERTS)
FORCE_BIND = None


def prepare_build(context, state, body=None):
    """What the build needs from the caches, taken while they exist (a drop session clears the real-mesh caches when it
    ends): the patch as a mask over the REAL vertices, and, for a dense mesh, the proxy and the real-to-proxy map the
    bind reads weights through. Stored in state["_prep"]; a second call does nothing."""
    if "_prep" in state:
        return state["_prep"]
    t = state.get("tube") or {}
    body = body if body is not None else t.get("obj")
    prep = dict(region=None, proxy=None, bind_mode="auto")
    if body is not None:
        dg = context.evaluated_depsgraph_get()
        cache = _caches.get(body.name)
        if cache is not None and t.get("acc") is not None:
            prep["region"] = cache.real_region(dg, t["acc"])
        nreal = len(body.data.vertices)
        want = FORCE_BIND == "proxy" or (FORCE_BIND is None and nreal > build_part.BIND_PROXY_MIN_VERTS)
        if want:
            pc = cache if (cache is not None and cache.is_proxy) else getattr(cache, "bind_proxy", None)
            if pc is None:
                pc = limb.LimbCache(dg, body, proxy="always")
                if cache is not None:
                    cache.bind_proxy = pc          # as good as the cache: not made again for the next limb
            prep["proxy"] = dict(co=pc.co, tris=pc.tri, nn=pc.real_to_proxy(dg))
            prep["bind_mode"] = "proxy"
    state["_prep"] = prep
    return prep


def _still_near(region, body, were, now, r):
    """the limb the finder read, for a waiting asset whose handles were moved: without the vertices the joints moved
    away from by more than the reach `r`. Giving it up altogether after any moved handle would leave the sole of the
    foot of a leg with a corrected knee on the floor"""
    if region is None or not were or len(were) != len(now):
        return None
    c = np.empty(len(body.data.vertices) * 3, np.float32)
    body.data.vertices.foreach_get("co", c)
    M = np.array(body.matrix_world)
    p = c.reshape(-1, 3).astype(np.float64) @ M[:3, :3].T + M[:3, 3]

    def dist(chain):
        d = np.full(len(p), np.inf)
        for a, b in zip(chain, chain[1:]):
            a, ab = np.array(a), np.array(b) - np.array(a)
            t = np.clip(((p - a) @ ab) / max(float(ab @ ab), 1e-12), 0.0, 1.0)
            d = np.minimum(d, np.linalg.norm(p - (a + t[:, None] * ab), axis=1))
        return d
    return np.asarray(region, bool) & (dist(now) <= dist(were) + r)


# an object of which this share of the surface lies within reach of a limb's bones is that limb's (or a segment of it)
LIMB_OBJECT_SHARE = 0.8


def _is_limb_object(o, rig, names, reach):
    """True for an object that is the limb itself, or a segment of it: nearly all of its surface lies within `reach`
    metres of the bones `names`. By area: a finely modelled hand must not outvote a chest of a few faces"""
    o.data.calc_loop_triangles()
    tris = np.empty(len(o.data.loop_triangles) * 3, np.int32)
    o.data.loop_triangles.foreach_get("vertices", tris)
    if not len(tris):
        return False
    corners = build_part._points_of(o, rig)[tris].reshape(-1, 3, 3)
    area = np.linalg.norm(np.cross(corners[:, 1] - corners[:, 0], corners[:, 2] - corners[:, 0]), axis=1)
    near = build_part._bone_dist(corners.mean(axis=1), rig, names) <= reach
    return bool(area[near].sum() >= LIMB_OBJECT_SHARE * area.sum())


def build_from_state(context, state, defn, opts=None):
    """the build, all or nothing: whatever goes wrong, the scene is put back as it was (restore.py) before the error
    goes on to the operator."""
    snap = restore.Snapshot(context, state, opts or {})
    try:
        rep = _build_from_state(context, state, defn, opts)
    except Exception:
        snap.restore(context)
        raise
    snap.discard()
    return rep


def _build_from_state(context, state, defn, opts=None):
    """Builds what the state shows. Returns the build report. The asset's armature is never linked into the scene: the
    recipe comes from the definition's data. Raises when there is nothing to build. opts (all optional): skin (bind the
    single target mesh; False = bones only), skin_foreign_ok (the artist opted in to skin a mesh that already has an
    armature or weights: only the new bones' groups are added), parent_objects (mesh objects to parent to the nearest
    deform bone), moved (names of the anchors the artist moved), envelopes (default True). A mesh with linked or shared
    data is never bound (attach.bind_refusal). The loose pieces of a pile are weighted by the session
    (attach.follow_pieces) whatever `skin` says."""
    opts = opts or {}
    t = state.get("tube")
    if state.get("kind") != "ok" or not t or not t.get("ok"):
        raise RuntimeError(rpt_("nothing to build: %s") % (state.get("reason") or rpt_("no limb under the cursor")))
    variant = state["variant"]
    targets = list(t.get("objs") or ([t["obj"]] if t.get("obj") is not None else []))
    skin = bool(opts.get("skin", True))
    body = t.get("obj")
    if body is None and len(targets) == 1 and skin:
        body = targets[0]
    if body is not None and attach.bind_refusal(body):
        body = None          # linked or shared mesh data: bones only, the mesh is not written
    # a group of meshes (the alien arm): the bones are built first, every mesh is skinned to them after
    multi_skin = bool(skin and len(targets) >= 2)
    if not skin or multi_skin:
        # bones only: nothing of the target is touched (multi_skin: the meshes are bound below)
        body = None
    rec = defn["recipes"].get(variant)
    # a body on all fours: the front sockets take legs
    if (state.get("flat") or {}).get("front") and state["flat"].get("spine"):
        from . import flat_ui
        rec = flat_ui.lying_recipe(rec if rec is not None else build_part.load_recipe(variant))
    fs = limb.finder_spec(variant, (defn.get("finders") or {}).get(variant))
    i = state.get("socket_index")
    at = state.get("attach")
    rig, bone = None, None
    attach_text = rpt_("new armature")
    if i is not None:
        s = state["sockets"][i]
        rig, bone = bpy.data.objects.get(s["armature"]), s["bone"]
        attach_text = rpt_("socket %s") % s["label"]
    elif at is not None:
        rig, bone = bpy.data.objects.get(at["rig"]), at["bone"]
        far = "" if at.get("dist") is None else rpt_(", %.0f mm from the asset's root") % (1000 * at["dist"])
        why = at.get("why", rpt_("nearest bone"))
        attach_text = rpt_("parented to bone %s of %s (%s%s)") % (bone, at["rig"], why, far)
    r_med = sorted(t["radii"])[len(t["radii"]) // 2]
    mode_before = context.mode          # a drop made in Pose Mode ended in Object Mode
    edit_rig = context.edit_object if mode_before == 'EDIT_ARMATURE' else None
    if edit_rig is not None:
        # a drop made in Armature Edit Mode builds INTO the armature being edited. How the edit data and the built bones
        # stay in step: the builders (build.py, refit.py) work on an armature in Object Mode and switch to Edit Mode
        # themselves, so the edit bones are flushed to the armature (update_from_editmode, then Object Mode) first, the
        # build runs as it always did, and back_to_edit() at the end enters Edit Mode again and selects the new bones.
        # Nothing is held in Edit Mode across the build, so no edit data can be overwritten by a stale copy.
        edit_rig.update_from_editmode()
        # multi-object Edit Mode is entered again with all of them
        edit_others = [o.name for o in context.objects_in_mode if o != edit_rig]
        bpy.ops.object.mode_set(mode='OBJECT')
        # another character than the edited armature's
        if rig is not edit_rig and not (state.get("flat") or {}).get("own_rig"):
            rig, bone = edit_rig, None
            attach_text = rpt_("armature %s (Edit Mode)") % edit_rig.name
    # an armature that has bones already must not write over groups of their names that are not its own: bones only
    if body is not None and attach.group_in_the_way(body, rig):
        body = None
    # never bind a bound mesh a second time (unless the artist opted in)
    if rig is None and body is not None and _bound_to(body) and not opts.get("skin_foreign_ok"):
        raise RuntimeError(rpt_("nothing to build: the mesh is already bound to %s: drop on a socket")
                           % _bound_to(body))
    if fs["kind"] == "trunk" and rig is not None and _has_part(rig, "spine"):
        raise RuntimeError(rpt_("nothing to build: this rig already has a spine"))
    prep = prepare_build(context, state, body)
    before = set(o.name for o in bpy.data.objects)
    parent_before = (body.parent.name if body is not None and body.parent else None,
                     body.parent_type if body is not None else None,
                     [list(r) for r in body.matrix_parent_inverse] if body is not None else None)
    # the finder's patch gets full weight for every part; not once an anchor was moved (the patch no longer matches the
    # bones)
    region = prep["region"] if body is not None else None
    if body is not None and opts.get("moved"):
        region = _still_near(prep["region"], body, opts.get("joints_were"), t["points"], 1.2 * max(t["radii"]))
    lm_ = landmarks_of(state)
    frame_obj = body if body is not None else (targets[0] if (len(targets) == 1 or multi_skin) else None)
    meta = dict(anchors_world={k: list(v) for k, v in lm_.items()}, moved=sorted(opts.get("moved", [])),
                skin=bool(body is not None or multi_skin), parent=bool(opts.get("parent_objects")),
                mesh=(body.name if body is not None else ""),
                guess=(state.get("guess") or {}).get("kind", ""), guess_text=(state.get("guess") or {}).get("text", ""),
                envelope_radius=float(r_med))
    # a mesh not yet skinned to the edited armature gets the weight limit of a new armature (the radius below and
    # fresh_skin), else the whole body follows the part
    fresh_skin = bool(edit_rig is not None and body is not None and not build_part._is_bound(body, edit_rig))
    tree_root = (state.get("guess") or {}).get("notes", {}).get("tree_root")
    named = body if body is not None else frame_obj
    from .session import GROUP_SKIN_MAX
    # names the new bones must not have: the groups of the mesh they are skinned to and, on every target, skinned or
    # not, the groups of another armature that deforms it. Bones left without skin would take those over as soon as a
    # later asset of the same armature is skinned to the mesh
    avoid = {g.name for g in body.vertex_groups} if body is not None else set()
    for o in targets:
        theirs = {b.name for m in o.modifiers if m.type == 'ARMATURE' and m.object not in (None, rig)
                  for b in m.object.data.bones if b.use_deform}
        avoid |= {g.name for g in o.vertex_groups if g.name in theirs}
        # skinned as one of a group, it is a mesh the new bones are skinned to like the single one above. So is an object
        # of a pile: its loose pieces are weighted after the Build (attach.follow_pieces)
        if (multi_skin or len(targets) > GROUP_SKIN_MAX) and not attach.bind_refusal(o):
            avoid |= {g.name for g in o.vertex_groups}
    if opts.get("flat") is not None:          # drawings are no targets here, and some get weights (flat_attach.py)
        from . import flat_attach
        for piece, segs in flat_attach.pieces_of(opts["flat"]["model"]):
            o = bpy.data.objects.get(piece.obj)
            if o is not None and flat_attach.weighted(piece, segs):
                avoid |= {g.name for g in o.vertex_groups}
    bargs = dict(armature=rig, socket_bone=bone, side=side_of(state, frame_obj if frame_obj is not None else body, fs),
                 mesh=body, fresh_skin=fresh_skin,
                 mask_radius=(1.5 * r_med if (rig is not None and not fresh_skin) else 1.2 * max(t["radii"])),
                 name=(named.name if named is not None else (tree_root or defn["kind"].title())) + " Rig",
                 region=region, bind_mode=prep["bind_mode"], proxy=prep["proxy"],
                 frame=(frame_obj.matrix_world.copy() if frame_obj is not None else None), meta=meta,
                 avoid_names=avoid)
    if defn.get("builder") == "armature":
        # the asset's own armature, copied and refitted to the placed joints (refit.py); the recipe builder below serves
        # assets that have none
        from . import refit, contract
        with contract.open_source(defn) as src:
            rep = refit.build_armature_part(defn["contract"], variant, src, lm_, flip_bend=bool(opts.get("flip_bend")),
                                            **bargs)
    elif defn.get("builder") == "graph":
        raise RuntimeError(rpt_("nothing to build: this asset's builder is a node graph, "
                                "which is only a hook in this version"))
    else:
        rep = build_part.build_part(rec if rec is not None else variant, lm_, variant=variant, **bargs)
    if rep.get("reparented"):
        attach_text += rpt_("; %d bones of earlier assets now hang from the new sockets") % len(rep["reparented"])
    rep["attach"] = attach_text
    if fs["kind"] == "trunk" and t.get("zc") is not None:
        # the legs of this character start below the crotch the spine found: kept on the rig's data, read by the leg
        # finder (local frame of the mesh)
        bpy.data.objects[rep["armature"]].data["bfa_rig_trunk_zc"] = float(t["zc"])
        bpy.data.objects[rep["armature"]].data["bfa_rig_trunk_xc"] = float(t["xc"])
    out = bpy.data.objects[rep["armature"]]
    if body is not None and opts.get("skin_foreign_ok") and parent_before[0] and rep["new_armature"]:
        # a mesh skinned elsewhere keeps its own parent (the bind made the new armature its parent): only the Armature
        # modifier and the new bones' groups are added
        old = bpy.data.objects.get(parent_before[0])
        if old is not None:
            mw_ = body.matrix_world.copy()
            body.parent = old
            body.parent_type = parent_before[1]
            body.matrix_parent_inverse = Matrix(parent_before[2])
            body.matrix_world = mw_
    extras = []
    if multi_skin and rep["deform_bones"]:
        mr = 1.2 * max(t["radii"])
        # one hold bone holds all of them: its name must be free on every one, before the first gets it
        taken = {g.name for o in targets for g in o.vertex_groups}
        sided = all(build_part._bone_side(n) is not None for n in rep["deform_bones"])
        for o in targets:
            if attach.bind_refusal(o) or attach.group_in_the_way(o, out):
                continue
            ex = dict(name=o.name, groups=sorted(o.vertex_groups.keys()),
                      parent=(o.parent.name if o.parent else None, o.parent_type,
                              [list(r) for r in o.matrix_parent_inverse],
                              o.parent_bone),
                      modifiers=[m.name for m in o.modifiers])
            # bound already: only around the new bones, else the weights of the whole mesh were made anew
            fresh = not build_part._is_bound(o, out)
            # an object that is the arm or leg itself, or a segment of it, is bound whole, as the finder's patch is on a
            # single mesh: a heel lies farther from the bones than the radius and would stay with the hold bone. A torso
            # or the other leg has little of itself that near
            whole = None
            if sided and _is_limb_object(o, out, rep["deform_bones"], 1.6 * mr):
                whole = np.ones(len(o.data.vertices), bool)
            ex["bind"] = build_part.bind_mesh(o, out, rep["deform_bones"], fresh, mr, whole).get("mode")
            ex["weights"] = build_part.finalize_weights(o, out, rep["deform_bones"], fresh, False, None, reach=1.6 * mr,
                                                        taken=taken)
            extras.append(ex)
        rep["bind_extra"] = [(e["name"], e["bind"]) for e in extras]
    if opts.get("envelopes", True) and rep["deform_bones"]:
        # the envelope of each deform bone from the measured limb radius, so the bone's envelope is a picture of what it
        # will take
        radius_of = attach.radius_function(t["points"], t["radii"])
        rep["envelopes"] = attach.set_envelopes(out, rep["deform_bones"], None, radius_of)
        context.view_layer.objects.active = out
    parented, plan = [], None
    if opts.get("parent_objects"):
        parented, plan = attach.parent_objects(out, rep["deform_bones"], list(opts["parent_objects"]))
        rep["parented"] = plan
    if opts.get("flat") is not None:          # flat pieces follow the bones of their segment (flat_attach.py)
        from . import flat_attach
        rep["flat_attach"] = flat_attach.attach(context, out, rep["deform_bones"], [p for _n, p, _s in t["joints"]],
                                                opts["flat"]["model"], replace=opts["flat"]["replace"])
    LAST_BUILT.clear()
    LAST_BUILT.update(dict(armature=rep["armature"], new_armature=rep["new_armature"], bones=rep["bones"],
                           collection=rep["part_collection"], mesh=body.name if body is not None else None,
                           deform_bones=rep["deform_bones"],
                           new_objects=sorted(set(o.name for o in bpy.data.objects) - before),
                           parent_before=parent_before,
                           reparented=rep.get("reparented", []), parented=parented,
                           guess=(state.get("guess") or {}).get("kind"), extra_meshes=extras))
    for o in context.view_layer.objects:
        o.select_set(False)
    out.select_set(True)
    context.view_layer.objects.active = out
    out.show_in_front = True        # the new bones lie inside the mesh and are invisible otherwise
    if mode_before == 'POSE' and out.type == 'ARMATURE' and out.mode != 'POSE':
        bpy.ops.object.mode_set(mode='POSE')        # back to the mode the artist dropped in
    if edit_rig is not None:
        from . import entry
        # built into another character's armature: nothing to select here, the starter bone stays
        here = rep["armature"] == edit_rig.name
        # Edit Mode again, new bones selected, an untouched starter bone gone
        rep["starter_removed"] = entry.back_to_edit(context, edit_rig, rep["bones"] if here else [], first_build=here,
                                                    others=edit_others)
    return rep


# --------------------------------------------------------------------------------------------- operators
def _redraw_3d(context):
    for w in context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == 'VIEW_3D':
                a.tag_redraw()


def _selected_only():
    """why a mesh under the cursor is no target while others are selected (pick_target); the drag tells that reason
    apart from the others"""
    return rpt_("target: selected meshes only (the mesh under the cursor is not selected)")


def _wm_variant(wm, defn):
    ids = variant_ids(defn)
    return wm.bfa_rig_variant if wm.bfa_rig_variant in ids else defn["default"]


class BFA_RIG_OT_asset_drop(bpy.types.Operator):
    """Drag an armature asset onto a socket or a limb: the target lights up, release puts the asset there, ready for
    Build"""
    bl_idname = "bfa_rig.asset_drop"
    bl_label = "Place Armature Asset"
    bl_options = {'REGISTER', 'UNDO'}

    # the shelf writes the C integer (eAssetLibraryType: LOCAL 1, ALL 2, ESSENTIALS 3, ONLINE_ESSENTIALS 4, CUSTOM 100)
    # with RNA_enum_set
    asset_library_type: EnumProperty(
        items=[('ALL', "All", "", 2), ('LOCAL', "Local", "", 1), ('ESSENTIALS', "Essentials", "", 3),
               ('ONLINE_ESSENTIALS', "Online Essentials", "", 4), ('CUSTOM', "Custom", "", 100)],
        default='LOCAL', options={'HIDDEN', 'SKIP_SAVE'})
    asset_library_identifier: StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    relative_asset_identifier: StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    release_confirm: BoolProperty(
        default=False, options={'HIDDEN', 'SKIP_SAVE'}, description="Confirm when the start button is released")
    click_start: BoolProperty(
        default=False, options={'HIDDEN', 'SKIP_SAVE'},
        description="Started from a button, not by a drag: a later click places the asset")

    @classmethod
    def poll(cls, context):
        # the shelf is in Armature Edit Mode only, and the drop goes into the armature being edited
        return context.mode == 'EDIT_ARMATURE'

    def invoke(self, context, event):
        try:
            self.defn, self.asset_name = resolve_definition(
                context, self.asset_library_type, self.asset_library_identifier, self.relative_asset_identifier)
        except Exception as ex:
            # a sentence, never a traceback text
            self.report({'ERROR'}, rpt_("Armature Asset: %s") % restore.plain_error(ex))
            return {'CANCELLED'}
        wm = context.window_manager
        wm.bfa_rig_variant = _wm_variant(wm, self.defn)
        self.flip_at_start = wm.bfa_rig_flip_root      # F during one drag must not flip the next drop too
        self.edit_rig = context.edit_object
        if not bpy.app.background:
            # the shelf stands in Edit Mode under any tool. A drag or a click from it is the way into Build Rig from
            # Assets: switched now, not on release, so that the handles and the keys are there while the asset is
            # carried. Unfinished steps of Make Armature Asset are kept and go on when that tool is picked again
            from . import tool, guided_steps, asset_details
            if not tool.build_on(context):
                for editor_, data in ((guided_steps, guided_steps.WZ), (asset_details, asset_details.PE)):
                    if editor_.active():
                        data["kept"] = True
                tool.activate(context)
        # the bones the artist has just edited are only in the edit data; flush them to the armature's bones (still in
        # Edit Mode) so the sockets and the build see them. Only the armature being edited is a place to plug into
        self.edit_rig.update_from_editmode()
        from . import session as A_
        self.sockets = [s for s in find_sockets(context.scene, self.defn["plug"])
                        if s["armature"] == self.edit_rig.name]
        # a spine that waits offers its sockets already
        self.sockets += A_.waiting_sockets(self.edit_rig, self.defn["plug"])
        # mesh objects selected when the drag starts are the only targets; with none selected any mesh can be
        self.allowed = set(o.name for o in context.selected_objects if o.type == 'MESH')
        self.skinned_only = False
        # what waits for Build on another armature is never thrown away
        if A_.pending() and A_.ADJ.get("rig") != self.edit_rig.name:
            self.report({'WARNING'}, rpt_("Build or Cancel the assets that wait on %s first") % A_.ADJ.get("rig"))
            return {'CANCELLED'}
        if not self.allowed and not A_.has_assets(self.edit_rig) and not A_.pending():
            # the first asset of a hand-made armature: the mesh skinned to it guides the drop; with none, the mesh under
            # the cursor as always
            self.allowed = set(o.name for o in context.view_layer.objects if o.type == 'MESH' and o.visible_get()
                               and any(m.type == 'ARMATURE' and m.object == self.edit_rig for m in o.modifiers))
            self.skinned_only = bool(self.allowed)
        # drag from the shelf: the start button is still down, release places the asset. Click on the shelf: a later
        # click places it.
        self.release_mode = (self.release_confirm or event.value in {'CLICK_DRAG', 'PRESS'}) and not self.click_start
        INVOKES.append(dict(type=event.type, value=event.value,
                            context_asset=getattr(context, "asset", None) is not None,
                            library_type=self.asset_library_type, library_id=self.asset_library_identifier,
                            relative_id=self.relative_asset_identifier, mouse=(event.mouse_x, event.mouse_y),
                            allowed=sorted(self.allowed)))
        del INVOKES[:-50]
        from . import flat          # a new drag reads the pictures again
        flat.clear()
        self.state = {"kind": "outside", "sockets": self.sockets, "target": None}
        self.last_xy, self.dirty, self.last_cost, self.last_end = None, False, 0.0, 0.0
        # name of a mesh whose proxy is about to be built (shown as "measuring <name>..." for one timer tick)
        self.measuring = None
        self.session = DropSession()
        self.session.begin(context.window, wm, getattr(context, "workspace", None))
        try:
            self.update(context, event, force=True)
        except Exception as ex:
            self.session.end()
            self.report({'ERROR'}, rpt_("Armature Asset: %s") % restore.plain_error(ex))
            return {'CANCELLED'}
        wm.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def search(self, context, event):
        """one search at the event's mouse position; the cost decides whether later moves are throttled. The target mesh
        under the cursor is chosen FIRST and written into the state at once, so the white highlight and the status
        bar follow the cursor even when the limb search that follows is slow, throttled or deferred."""
        t0 = time.perf_counter()
        wm = context.window_manager
        hit = view3d_under_mouse(context.window, event.mouse_x, event.mouse_y)
        self.view_hit = hit          # a release over the viewport with nothing under it uses the default shape
        if hit is None:
            self.state = {"kind": "outside", "sockets": self.sockets, "target": None}
        else:
            _area, region, rv3d = hit
            o, d = RegionView(region, rv3d).ray_at((event.mouse_x - region.x, event.mouse_y - region.y))
            self.last_ray = (o, d)
            dg = context.evaluated_depsgraph_get()
            picked = pick_target(dg, o, d, self.allowed)
            body = picked[1]
            name = body.name if body is not None else None
            if name != self.state.get("target") and name not in (self.state.get("targets") or ()):
                # a different mesh (or none): the old limb is dropped now, not when the new search is done
                self.state = {"kind": "outside", "sockets": self.sockets, "target": name, "reason": picked[2]}
                _preview["state"] = self.state
            if body is not None and self.needs_measuring(body):
                if self.measuring != name:
                    # a dense mesh: its proxy is built at this first hover; say so first and build on the next timer
                    # tick so the words are drawn
                    self.measuring = name
                    self.state = {"kind": "measuring", "sockets": self.sockets, "target": name,
                                  "reason": rpt_("measuring %s...") % name}
                    _preview["state"] = self.state
                    self.set_status(context)
                    _redraw_3d(context)
                    self.dirty = True
                    self.measure_not_before = time.perf_counter() + MEASURE_DELAY_S
                    return
                if time.perf_counter() < getattr(self, "measure_not_before", 0.0):
                    self.dirty = True
                    return
                self.measuring = None
            self.state = make_state(dg, context.scene, self.defn, _wm_variant(wm, self.defn), o, d,
                                    flip=wm.bfa_rig_flip_root, max_radius=wm.bfa_rig_max_radius,
                                    sockets=self.sockets, allowed=self.allowed, picked=picked)
            self.snap_to_socket(context, dg, RegionView(region, rv3d),
                                (event.mouse_x - region.x, event.mouse_y - region.y))
            # the asset goes into the armature being edited, not into the rig that deforms the mesh
            self.state["attach"] = None
        ensure_highlights(context.evaluated_depsgraph_get(), self.state.get("targets"))
        from . import mirror          # mirror imports this module
        # here and not while drawing: the other side is read from the mesh
        _preview["mirror"] = mirror.preview_prepare(context, context.edit_object, self.state)
        _preview["state"] = self.state
        self.set_status(context)
        _redraw_3d(context)
        self.last_cost = (time.perf_counter() - t0) * 1000.0
        self.last_end = time.perf_counter()

    def snap_to_socket(self, context, dg, view, xy):
        """a socket is a hot zone on the screen: with the cursor on it the limb is the one that STARTS there and is read
        along the mesh from there, wherever in the zone the release happens. Away from every zone the drop stays as
        read at the cursor"""
        wm = context.window_manager
        variant = _wm_variant(wm, self.defn)
        fs = limb.finder_spec(variant, (self.defn.get("finders") or {}).get(variant))
        if fs["kind"] == "trunk":
            return
        best, dist = None, SNAP_PX * context.preferences.system.ui_scale
        for k, s in enumerate(self.sockets):
            q = view.project(s["pos"])
            if q is not None and math.hypot(q[0] - xy[0], q[1] - xy[1]) <= dist:
                best, dist = k, math.hypot(q[0] - xy[0], q[1] - xy[1])
        if best is None:
            return
        so = self.sockets[best]
        o, d = view.ray_at(view.project(so["pos"]))
        st = make_state(dg, context.scene, self.defn, variant, o, d, flip=wm.bfa_rig_flip_root,
                        max_radius=wm.bfa_rig_max_radius, sockets=[so], allowed=self.allowed,
                        picked=pick_target(dg, o, d, self.allowed))
        # no limb read from the socket itself: the one under the cursor, its root put on the socket
        if st.get("kind") != "ok" or st.get("socket_index") is None:
            st = self.state
            if st.get("kind") == "ok" and st.get("flat") is None:
                st["tube"], _short = _rooted_on(st["tube"], so["pos"], variant, fs, wm.bfa_rig_max_radius)
        st["sockets"], st["socket_index"], st["attach"], st["snapped"] = self.sockets, best, None, True
        self.state = st

    @staticmethod
    def needs_measuring(body):
        c = _caches.get(body.name)
        if not (c is None or (c.kept and body.name not in _verified)):
            return False
        # also the evaluated mesh, else a Multires body freezes the window without a word
        ev = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
        return max(len(body.data.vertices), len(ev.data.vertices)) > MEASURE_VERTS

    def set_status(self, context):
        ws = getattr(context, "workspace", None)
        if ws is None:
            return
        st = self.state
        v = [x for x in self.defn["variants"] if x["id"] == _wm_variant(context.window_manager, self.defn)]
        from .session import kit_          # session imports this module
        label = kit_(v[0]["label"]) if v else ""          # an own asset's label is its kind: "Arm" is not an armature
        tgt = st.get("target")
        keys = rpt_("F: flip root    Esc: cancel")
        if len(self.defn["variants"]) > 1:
            keys = rpt_("Wheel: variant") + "    " + keys
        tail = "    " + keys
        flt = "  " + rpt_("(target: selected meshes only)") if self.allowed else ""
        if st.get("reason", "").startswith(_selected_only()):
            flt = ""                 # the reason already says it
        if self.skinned_only:
            flt = "  " + rpt_("(on the mesh skinned to %s)") % self.edit_rig.name
        if st["kind"] == "measuring":
            ws.status_text_set(rpt_("measuring %s...") % tgt + flt)
        elif st["kind"] == "ok":
            t = st["tube"]
            if st.get("socket_index") is not None:
                where = rpt_("socket %s") % st["sockets"][st["socket_index"]]["label"]
            elif st.get("flat") is not None:
                from . import flat_ui
                where = flat_ui.status_text(st, rpt_("flat"))
            elif (st.get("guess") or {}).get("kind") in ("tree", "group", "shape", "default"):
                where = rpt_("%s, %.0f cm: %s. Release to adjust") % (rpt_(GUESS_WORDS.get(
                    st["guess"]["kind"], st["guess"]["kind"])), t["length"] * 100, st["guess"]["text"])
            elif st.get("attach"):
                where = rpt_("limb (%.0f cm) (parented to bone %s)") % (t["length"] * 100, st["attach"]["bone"])
            else:
                where = rpt_("%s (%.0f cm, root: %s)") % (
                    rpt_("trunk") if t.get("finder") == "trunk" else rpt_("limb"), t["length"] * 100,
                    rpt_(ROOT_END_WORDS.get(t["root_end"], t["root_end"])))
            on = (rpt_("%s on %s - %s") % (label, tgt, where)) if tgt else "%s %s" % (label, where)
            ws.status_text_set(on + flt + tail)
        elif st["kind"] == "doubtful":
            words = st.get("reason", "")
            if tgt:
                words = rpt_("target: %s - %s") % (tgt, words)
            if not st.get("refused") and not st.get("flat_refused"):
                # what the release does here (confirm)
                then = rpt_("release places the default shape")
                if self.default_for_empty(context, st) is None:
                    then = rpt_("release places nothing")
                words += " - " + then
            ws.status_text_set("%s: %s%s%s" % (label, words, flt, tail))
        else:
            ws.status_text_set(rpt_("%s: move over a mesh or a socket") % label + flt + tail)

    def update(self, context, event, force=False):
        self.last_xy = (event.mouse_x, event.mouse_y)
        # the last search is still "fresh": wait for the timer
        busy = (time.perf_counter() - self.last_end) * 1000.0 < self.last_cost
        if force or not (self.last_cost > SEARCH_BUDGET_MS and busy):
            self.dirty = False
            self.search(context, event)
        else:
            self.dirty = True
            # even a throttled move updates WHICH mesh is the target (a few ray casts): the highlight never lags behind
            # the cursor
            self.refresh_target_only(context, event)

    def refresh_target_only(self, context, event):
        hit = view3d_under_mouse(context.window, event.mouse_x, event.mouse_y)
        name = None
        if hit is not None:
            _area, region, rv3d = hit
            o, d = RegionView(region, rv3d).ray_at((event.mouse_x - region.x, event.mouse_y - region.y))
            picked = pick_target(context.evaluated_depsgraph_get(), o, d, self.allowed)
            name = picked[1].name if picked[1] is not None else None
        if name != self.state.get("target") and name not in (self.state.get("targets") or ()):
            self.state = {"kind": "outside", "sockets": self.sockets, "target": name}
            _preview["state"] = self.state
            self.set_status(context)
            _redraw_3d(context)

    def modal(self, context, event):
        try:
            return self._modal(context, event)
        except Exception as ex:
            self.session.end()
            # F of a failed drag must not turn the next drop over
            context.window_manager.bfa_rig_flip_root = self.flip_at_start
            _redraw_3d(context)
            self.report({'ERROR'}, rpt_("Armature Asset: %s") % restore.plain_error(ex))
            return {'CANCELLED'}

    def _modal(self, context, event):
        wm = context.window_manager
        if self.session.stop_count != STOPPED[0]:
            return self.cancel_drop(context)
        if event.type in {'MIDDLEMOUSE', 'TRACKPADPAN', 'TRACKPADZOOM'}:
            return {'PASS_THROUGH'}
        if event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'}:
            ids = variant_ids(self.defn)
            if len(ids) > 1:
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
            if (not self.release_mode
                    and view3d_under_mouse(context.window, event.mouse_x, event.mouse_y) is None):
                # carried by a click: the shelf must see which tile is under the mouse, else a drag that begins on
                # another tile brings the clicked asset again
                return {'PASS_THROUGH'}
        elif event.type == 'TIMER' and self.dirty:
            self.dirty = False
            self.search(context, event)
        elif event.type == 'LEFTMOUSE' and event.value == ('RELEASE' if self.release_mode else 'PRESS'):
            if not self.release_mode and view3d_under_mouse(context.window, event.mouse_x, event.mouse_y) is None:
                # a click on a tile carries the asset until the next click; a press outside a viewport (the next tile)
                # ends that and is the shelf's again: it was swallowed, and the drag that began with it did nothing
                self.cancel_drop(context)
                return {'CANCELLED', 'PASS_THROUGH'}
            if self.on_guide(context, event):          # the guide at the bottom is not a place to drop on
                return self.cancel_drop(context)
            self.measuring = None
            self.search(context, event)
            return self.confirm(context)
        return {'RUNNING_MODAL'}

    def on_guide(self, context, event):
        from . import overlay
        hit = view3d_under_mouse(context.window, event.mouse_x, event.mouse_y)
        return hit is not None and overlay.covers(hit[1], (event.mouse_x - hit[1].x, event.mouse_y - hit[1].y))

    def confirm(self, context):
        st = self.state
        if st.get("flat_refused"):          # refuse, do not guess: no default shape on a flat character
            self.report({'WARNING'}, rpt_("Nothing built: %s") % st["flat_refused"])
            return self.cancel_drop(context)
        if st.get("refused"):
            self.report({'WARNING'}, rpt_("Nothing built: %s") % st["refused"])
            return self.cancel_drop(context)
        if st.get("kind") != "ok":
            st = self.default_for_empty(context, st)
            if st is None:
                self.report({'WARNING'}, rpt_("No limb or socket under the cursor: nothing built"))
                return self.cancel_drop(context)
        try:
            # the caches are still alive here; the session clears the real-mesh ones when it ends
            prepare_build(context, st)
        except Exception as ex:
            self.session.end()
            context.window_manager.bfa_rig_flip_root = self.flip_at_start
            self.report({'ERROR'}, rpt_("Armature Asset: %s") % restore.plain_error(ex))
            return {'CANCELLED'}
        self.session.end()
        context.window_manager.bfa_rig_flip_root = self.flip_at_start      # the state already holds the flipped limb
        return self.add_to_tool(context, st)

    def add_to_tool(self, context, st):
        """nothing is built by the release: the asset gets its handles in Build Rig from Assets and waits for Build"""
        from . import session, tool, hint
        try:
            part, note = session.add_new(context, st, self.defn)
            if not tool.build_on(context):
                tool.activate(context)
        except Exception as ex:
            import traceback
            traceback.print_exc()
            self.report({'ERROR'}, rpt_("Armature Asset: %s") % restore.plain_error(ex))
            return {'CANCELLED'}
        from . import overlay
        words = rpt_("%s: check the handles, then %s") % (part["label"], hint.build_text())
        if (st.get("guess") or {}).get("kind") == "default":          # the artist may have meant to hit the mesh
            words = rpt_("%s: no limb here, default shape. Place its handles, then %s") % (
                part["label"], hint.build_text())
        # where the guide has room to say what comes next, the report only adds what the guide does not (a note)
        if note or not overlay.says_next(context):
            self.report({'INFO'}, words + (" (%s)" % note if note else ""))
        _redraw_3d(context)
        return {'CANCELLED'}          # nothing in the file changed: no undo step (the tool keeps its own history)

    def default_for_empty(self, context, st):
        """the release over the viewport with no mesh or socket under the cursor: the asset's default shape at the point
        on the view's focus plane, facing the view. Not when the reason is the selection filter (a mesh is there but not
        selected: the artist did not mean to drop on the empty air)."""
        view = getattr(self, "view_hit", None)
        if view is None or st.get("reason", "").startswith(_selected_only()):
            return None
        _area, _region, rv3d = view
        o, d = self.last_ray
        focus = rv3d.view_location
        dist = (focus - o).dot(d)
        point = o + d * (dist if dist > 0 else 1.0)
        m = rv3d.view_matrix.inverted().to_3x3()
        size = max(0.2, min(5.0, rv3d.view_distance * 0.45))
        variant = self.state_variant(context)
        right = m @ Vector((1, 0, 0))
        # an arm points away from the model: released on the left of the view it ran through the body to the other side
        # the meshes the drop may hit: a ground or a backdrop beside the model does not move its middle
        meshes = [ob for ob in context.visible_objects
                  if ob.type == 'MESH' and (not self.allowed or ob.name in self.allowed)]
        if meshes and not limb.is_leg(variant):
            lo, hi = guesses._union_bbox(meshes)
            if (point - (lo + hi) / 2).dot(right) < -1e-4:
                right = -right
        return default_state(variant, self.defn, point, right, m @ Vector((0, 1, 0)), size, self.sockets)

    def state_variant(self, context):
        return _wm_variant(context.window_manager, self.defn)

    def cancel_drop(self, context):
        self.session.end()
        context.window_manager.bfa_rig_flip_root = self.flip_at_start
        _redraw_3d(context)
        return {'CANCELLED'}

    def cancel(self, context):
        self.session.end()
        context.window_manager.bfa_rig_flip_root = self.flip_at_start


classes = (BFA_RIG_OT_asset_drop,)


_VARIANT_ITEMS = [("arm", n_("Arm (two-bone IK)"), n_("Shoulder, one elbow, wrist; the IK arm")),
                  ("chain2", n_("Chain, two elbows"), n_("FK chain with two elbows")),
                  ("chain3", n_("Chain, three elbows"), n_("FK chain with three elbows")),
                  ("spine", n_("Spine"), n_("Hips, two spine bones and a chest, with shoulder, hip and neck sockets")),
                  ("leg", n_("Leg (two-bone IK, foot roll)"), n_("Hip, knee, ankle, foot; the IK leg"))]


def register_variant_item(vid, label, description=""):
    """an asset made by the artist brings its own variant id; the Variant enum takes it (the items are a callback: the
    list above stays alive)"""
    for i, it in enumerate(_VARIANT_ITEMS):
        if it[0] == vid:
            _VARIANT_ITEMS[i] = (vid, label, description or label)
            return
    _VARIANT_ITEMS.append((vid, label, description or label))


def _variant_items(self, context):
    return _VARIANT_ITEMS


def register():
    wm = bpy.types.WindowManager
    wm.bfa_rig_variant = EnumProperty(
        name="Variant", items=_variant_items,
        description="Which variant of the asset the drop builds (the mouse wheel changes it while dragging)")
    wm.bfa_rig_flip_root = BoolProperty(
        name="Flip root end", default=False,
        description="Make the other end of the limb the root (F while dragging)")
    wm.bfa_rig_max_radius = FloatProperty(
        name="Limb radius limit", default=0.12, min=0.02, max=2.0, unit='LENGTH',
        description="A mesh thicker than this under the cursor is not taken for a limb")
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    # the program drops a running operator without telling it: its draw handlers, timer, cursor and status text go here
    for session in list(_sessions):
        session.end()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    wm = bpy.types.WindowManager
    del wm.bfa_rig_variant, wm.bfa_rig_flip_root, wm.bfa_rig_max_radius
