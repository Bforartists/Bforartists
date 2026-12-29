# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
What the armature asset tools draw in the 3D View. One pair of draw handlers for all of it, live only while the
add-on is on (tool.py adds them, tool_on() is read at every draw), and the preview of a drag (drop.py adds that one).

  * a light veil over Blender's own bones of the edited armature, so that the handles stand out (the Overlays switches
    are not touched);
  * a name per asset; capsules for the bones an unbuilt asset will get, following the handles;
  * the handles, one look per meaning (KINDS), snap zones while dragging, the bend arrow and the selection box;
  * the guide: a slim bar at the bottom middle, one row: what is being made, where one is, what comes next, then
    buttons in the theme's tool button look (icons by Blender's button gizmos), which stay in place while the words
    change; a second small line only for a question or a warning; the keys and the legend open above it on hover. It
    lies over everything in the view by draw order: the tools' shapes, the bar and the icons are gizmos of one group,
    each drawn once (in_gizmos). The words come from hint.py, the clicks are taken by editor.py.

Everything is area fills and outlines of areas, never a wireframe. All shapes are drawn in region pixels, so they are
the same on a flat character and on a 3D body. Never drawn headless (tool.py adds the handlers only with a window).
"""
import colorsys
import contextlib
import json
import math
import time

import blf
import bpy
import gpu
from gpu_extras.batch import batch_for_shader
from bpy_extras import view3d_utils
from bpy.app.translations import pgettext_iface as iface_, pgettext_n as n_, pgettext_tip as tip_
from mathutils import Matrix, Vector

from . import session as A
from . import drop
from . import prefs_aa
from . import mirror

# the looks of the handles: one look, one meaning
KINDS = dict(
    joint=(n_("Joint"), (1.00, 0.80, 0.15)),             # filled disc: where you (or the build) put the joint
    proposed=(n_("Proposed: check it"), (1.00, 0.80, 0.15)),          # ring with a small centre: the add-on's guess
    asked=(n_("Click where it bends"), (1.00, 0.55, 0.10)),           # empty ring with a question mark
    # disc inside a second, orange ring: where the asset joins the rig
    plug=(n_("Attaches here"), (1.00, 0.80, 0.15)),
    socket=(n_("Socket: others plug in"), (0.35, 0.85, 1.00)),        # diamond
)
ASSET_COLOURS = ((0.35, 0.70, 1.00), (0.45, 0.90, 0.50), (0.85, 0.55, 1.00), (1.00, 0.55, 0.45),
                 (0.35, 0.90, 0.85), (0.95, 0.80, 0.30), (0.65, 0.65, 1.00), (1.00, 0.60, 0.80))
NEW_COLOUR = (0.80, 0.92, 1.00)
HANDLE_PX = 8
# region pointer -> [(x0, y0, x1, y1, operator, kwargs, enabled)], one per button of the guide
HIT = {}
LAYOUT = {}       # region pointer -> the guide's layout of the redraw under way (made once, read by its gizmos)
PRESS = {}        # region pointer -> index of the button held down
TIP_S = 0.6       # how long the mouse rests on a button before its tooltip shows
FADE = {}         # region pointer -> (opacity it started from, when, opacity it goes to) of the part above the guide
FADE_S = 0.15
LABELS = {}       # region pointer -> [rect] of the name tags of the last draw (tests read it)
HINT = {}         # region pointer -> what the guide said last (tests read it)
LAST_LINE = {}    # region pointer -> the last one-line hint, kept while it fades out


def ui():
    return A.ui_scale()


# --------------------------------------------------------------------------------------------- shapes (region pixels)
smooth = prefs_aa.smooth


# a filled shape and an outline are triangles with a colour at each corner, so that all of them that follow one another
# go to the GPU in one draw (a draw for each cost several times the frame). Anti-aliasing is a rim one pixel wide that
# fades out, only where the preferences ask for it
_POS, _COL, _HELD = [], [], [0]


def flush():
    """draws the shapes collected so far: before anything that is drawn another way, so that the order stays"""
    if not _POS:
        return
    sh = gpu.shader.from_builtin('SMOOTH_COLOR')
    sh.bind()
    batch_for_shader(sh, 'TRIS', {"pos": _POS, "color": _COL}).draw(sh)
    _POS.clear()
    _COL.clear()


_KEPT = {}          # name -> (key, batch): shapes that stay the same from redraw to redraw


def kept(name, key, draw):
    """what `draw()` collects, worked out again only when `key` is different: the tints of a rig with many assets cost
    more than the rest of the redraw"""
    flush()
    was = _KEPT.get(name)
    if was is None or was[0] != key:
        sh = gpu.shader.from_builtin('SMOOTH_COLOR')
        _HELD[0] += 1
        try:
            draw()
            was = _KEPT[name] = (key, batch_for_shader(sh, 'TRIS', {"pos": _POS, "color": _COL}) if _POS else None)
        finally:
            _HELD[0] -= 1
            _POS.clear()
            _COL.clear()
    if was[1] is not None:
        sh = gpu.shader.from_builtin('SMOOTH_COLOR')
        sh.bind()
        was[1].draw(sh)


@contextlib.contextmanager
def together():
    """the shapes drawn inside are collected (flush)"""
    _HELD[0] += 1
    try:
        yield
    finally:
        _HELD[0] -= 1
        if not _HELD[0]:
            flush()


def _put(pts, cols):
    _POS.extend(pts)
    _COL.extend(cols)
    if not _HELD[0]:
        flush()


def tris(pts, col):
    if not pts:
        return
    col = tuple(col) if len(col) > 3 else (*col, 1.0)
    _put([(p[0], p[1]) for p in pts], [col] * len(pts))


def _normals(pts):
    """for a closed outline: at each corner the vector that moves it one pixel to the side of both its edges"""
    out, n = [], len(pts)
    for i in range(n):
        a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
        x0, y0, x1, y1 = b[0] - a[0], b[1] - a[1], c[0] - b[0], c[1] - b[1]
        l0, l1 = math.hypot(x0, y0) or 1.0, math.hypot(x1, y1) or 1.0
        px, py = -y0 / l0, x0 / l0
        qx, qy = -y1 / l1, x1 / l1
        mx, my = px + qx, py + qy
        k = max(0.3, (mx * px + my * py))          # a miter, held short at a sharp corner
        out.append((mx / k, my / k))
    return out


def _band(pts, normals, d0, d1, f0, f1, pos, fade):
    """the band of a closed outline between the offsets d0 and d1, at the share f0 to f1 of the colour's alpha, added to
    pos and fade"""
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        a0 = (pts[i][0] + normals[i][0] * d0, pts[i][1] + normals[i][1] * d0)
        a1 = (pts[i][0] + normals[i][0] * d1, pts[i][1] + normals[i][1] * d1)
        b0 = (pts[j][0] + normals[j][0] * d0, pts[j][1] + normals[j][1] * d0)
        b1 = (pts[j][0] + normals[j][0] * d1, pts[j][1] + normals[j][1] * d1)
        pos += [a0, b0, b1, a0, b1, a1]
        fade += [f0, f0, f1, f0, f1, f1]


# the handles, buttons and capsules keep their shape from one redraw to the next, and working their bands out again was
# a large part of the redraw: a shape is kept by its corners as seen from the first one, so that it is found again
# wherever it has moved to
_SHAPES = {}


def _rim(pts, col, bands):
    """draws the bands [(d0, d1, f0, f1)] round the closed outline pts"""
    # two corners on one spot have no direction
    pts = [p for i, p in enumerate(pts) if abs(p[0] - pts[i - 1][0]) + abs(p[1] - pts[i - 1][1]) > 1e-4]
    if len(pts) < 2:
        return
    x, y = pts[0][0], pts[0][1]
    key = (bands, tuple((round(p[0] - x, 1), round(p[1] - y, 1)) for p in pts))
    shape = _SHAPES.get(key)
    if shape is None:
        if len(_SHAPES) > 400:          # a turning view makes new capsules at every step
            _SHAPES.clear()
        rel = key[1]
        normals, pos, fade = _normals(rel), [], []
        for band in bands:
            _band(rel, normals, *band, pos, fade)
        shape = _SHAPES[key] = (pos, fade)
    pos, fade = shape
    of = {f: (col[0], col[1], col[2], col[3] * f) for f in {f for band in bands for f in band[2:]}}
    _put([(x + u, y + v) for u, v in pos], [of[f] for f in fade])


def lines(pairs, col, width):
    if not pairs:
        return
    flush()
    sh = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
    vp = gpu.state.viewport_get()
    sh.bind()
    sh.uniform_bool("lineSmooth", (smooth(),))
    sh.uniform_float("viewportSize", (vp[2], vp[3]))
    sh.uniform_float("lineWidth", width)
    sh.uniform_float("color", col)
    batch_for_shader(sh, 'LINES', {"pos": [(p[0], p[1], 0.0) for p in pairs]}).draw(sh)


def coloured(shader, kind, corners):
    """[(point, colour), ...] in one draw"""
    if not corners:
        return
    flush()
    sh = gpu.shader.from_builtin(shader)
    sh.bind()
    if kind == 'LINES':
        vp = gpu.state.viewport_get()
        sh.uniform_bool("lineSmooth", (smooth(),))
        sh.uniform_float("viewportSize", (vp[2], vp[3]))
        sh.uniform_float("lineWidth", 1.0)
    pos = [(p[0], p[1], 0.0) for p, _c in corners]
    batch_for_shader(sh, kind, {"pos": pos, "color": [c for _p, c in corners]}).draw(sh)


def outline(pts, col, width):
    col = tuple(col) if len(col) > 3 else (*col, 1.0)
    half = width / 2
    if not smooth():
        _rim(pts, col, ((-half, half, 1.0, 1.0),))
        return
    core = max(0.0, half - 0.5)
    bands = ((core, core + 1.0, 1.0, 0.0), (-core - 1.0, -core, 0.0, 1.0))
    _rim(pts, col, (((-core, core, 1.0, 1.0),) if core else ()) + bands)


def fan(centre, ring, col, soft=True):
    col = tuple(col) if len(col) > 3 else (*col, 1.0)

    def spokes(middle):
        out = []
        for i in range(len(ring)):
            out += [middle, ring[i], ring[(i + 1) % len(ring)]]
        tris(out, col)
    spokes(centre)
    # gizmos are drawn with polygon smoothing (no Python switch), which on OpenGL lets what lies behind show through the
    # edges the triangles of a fill share: an opaque fill is drawn again from other middles, so that each of those edges
    # lies inside a triangle of another drawing
    if col[3] >= 1.0 and len(ring) > 4:
        # where two such edges cross, the third drawing covers
        for q in (ring[len(ring) // 5], ring[3 * len(ring) // 5]):
            spokes((centre[0] + 0.3 * (q[0] - centre[0]), centre[1] + 0.3 * (q[1] - centre[1])))
    # a filled shape has no anti-aliasing of its own: a fading rim round its edge gives it, only where the preferences
    # ask for it
    if soft and smooth() and len(ring) > 2:
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1]))
        _rim(ring, col, ((0.0, -1.0 if area > 0 else 1.0, 0.6, 0.0),))


def circle(c, r, n=20):
    return [(c[0] + r * math.cos(math.tau * i / n), c[1] + r * math.sin(math.tau * i / n)) for i in range(n)]


def disc(c, r, col):
    fan((c[0], c[1]), circle(c, r), col)


def ring(c, r, col, width):
    outline(circle(c, r, 24), col, width)


def diamond(c, r):
    return [(c[0] + r, c[1]), (c[0], c[1] + r), (c[0] - r, c[1]), (c[0], c[1] - r)]


def capsule_points(a, b, r):
    """the outline of a capsule between two points: two half circles"""
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    pts = []
    for end, start in ((b, ang - math.pi / 2), (a, ang + math.pi / 2)):
        pts += [(end[0] + r * math.cos(start + math.pi * i / 8), end[1] +
                 r * math.sin(start + math.pi * i / 8)) for i in range(9)]
    return pts


def capsule(a, b, r, fill, edge=None, width=1.5):
    pts = capsule_points(a, b, r)
    fan(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), pts, fill)
    if edge is not None:
        outline(pts, edge, width)


def rounded(x0, y0, x1, y1, r, col, soft=True):
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    pts = []
    for cx, cy, start in ((x1 - r, y1 - r, 0.0), (x0 + r, y1 - r, 0.5 * math.pi),
                          (x0 + r, y0 + r, math.pi), (x1 - r, y0 + r, 1.5 * math.pi)):
        pts += [(cx + r * math.cos(start + 0.5 * math.pi * i / 5), cy + r *
                 math.sin(start + 0.5 * math.pi * i / 5)) for i in range(6)]
    fan(((x0 + x1) / 2, (y0 + y1) / 2), pts, col, soft)
    return pts


def bevel(x0, y0, x1, y1, r, alpha=1.0):
    """the backdrop of the navigation gizmo's bar (view3d_gizmo_navigate.cc): the theme's header colour, rounded, with
    an edge; returns the theme's text colour on it"""
    view = bpy.context.preferences.themes[0].view_3d.space
    back = view.header
    pts = rounded(x0, y0, x1, y1, r, (back[0], back[1], back[2], alpha)
                  )          # opaque: the guide lies over everything
    outline(pts, (back[0], back[1], back[2], max(back[3], 0.5) * alpha), ui())
    return tuple(bpy.context.preferences.themes[0].user_interface.wcol_tool.text)


def text(x, y, s, size, col=(1.0, 1.0, 1.0, 1.0), centre=False, shadow=True):
    flush()
    blf.size(0, size)
    blf.color(0, *col)
    if centre:
        x -= blf.dimensions(0, s)[0] / 2
    blf.position(0, int(x), int(y), 0)
    if shadow:
        blf.enable(0, blf.SHADOW)
        blf.shadow(0, 5, 0.0, 0.0, 0.0, 0.9)
    blf.draw(0, s)
    blf.disable(0, blf.SHADOW)
    # drawing text leaves blending off: every area drawn after the first name came out solid
    gpu.state.blend_set('ALPHA')


def width_of(s, size):
    blf.size(0, size)
    return blf.dimensions(0, s)[0]


def tag(x, y, s, size, col, alpha=0.75):
    """a name tag: a small dark box with the name, a bar of the asset's colour on its left"""
    w, h, pad = width_of(s, size), size * 1.45, 5 * ui()
    rounded(x - w / 2 - pad, y - h / 2, x + w / 2 + pad, y + h / 2, 4 * ui(), (0.06, 0.06, 0.07, alpha))
    x0, y0, x1, y1 = x - w / 2 - pad, y - h / 2, x - w / 2 - pad + 3 * ui(), y + h / 2
    tris([(x0, y0), (x1, y0), (x1, y1), (x0, y0), (x1, y1), (x0, y1)], (col[0], col[1], col[2], 1.0))
    text(x, y - size * 0.36, s, size, centre=True, shadow=False)


# --------------------------------------------------------------------------------------------- where a tag goes
def overlap(a, b):
    return max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))


def around(q, r):
    return (q[0] - r, q[1] - r, q[0] + r, q[1] + r)


def tag_size(s, size):
    return width_of(s, size) + 10 * ui(), size * 1.45


def place(spots, w, h, taken, region):
    """the first of the centres `spots` where a w x h box covers nothing in `taken` and stays in the view, else the one
    that covers least. -> (x, y, rect)"""
    best = None
    area = bpy.context.area
    left, free = free_span(area, region)          # not under the tool shelf, the sidebar, a header or the asset shelf
    low, high = bottom(area, region), top_of(area, region)
    for x, y in spots:
        x = min(max(x, left + w / 2 + 2), left + free - w / 2 - 2)
        y = min(max(y, low + h / 2 + 2), high - h / 2 - 2)
        rect = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
        cost = sum(overlap(rect, t) for t in taken)
        if best is None or cost < best[0]:
            best = (cost, x, y, rect)
        if not cost:
            break
    return best[1], best[2], best[3]


def spots_around(box, w, h, first=0):
    """places around a rectangle: above, right, left, below, then the same further out"""
    x0, y0, x1, y1 = box
    out = []
    for step in (8 * ui(), 8 * ui() + h * 1.2, 8 * ui() + h * 2.4, 8 * ui() + h * 3.6):
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        ring_ = [(cx, y1 + step + h / 2), (x1 + step + w / 2, cy), (x0 - step - w / 2, cy), (cx, y0 - step - h / 2),
                 (x1 + step + w / 2, y1), (x0 - step - w / 2, y1), (x1 + step + w / 2, y0), (x0 - step - w / 2, y0)]
        out += ring_[first:] + ring_[:first]
    return out


def project(region, rv3d, p):
    q = view3d_utils.location_3d_to_region_2d(region, rv3d, p)
    return None if q is None else (q.x, q.y)


# --------------------------------------------------------------------------------------------- what handles stand for
def asset_colour(p):
    built = [q for q in A.parts() if q["kind"] == "built"]
    return ASSET_COLOURS[built.index(p) % len(ASSET_COLOURS)] if p in built else NEW_COLOUR


def asked_of(p):
    if p.get("model") is None:
        return ()
    from . import flat_ui
    return {p["model"]["names"][k] for k in flat_ui.pending(p)}


def kind_of(p, name, asked=None):
    if name in (asked if asked is not None else asked_of(p)):
        return 'asked'
    if name in p["sock_names"]:
        return 'socket'
    if name == p["joint_names"][0]:
        defn = p.get("defn")
        if not (defn and defn.get("plug") == "") and p["variant"] != "spine":
            return 'plug'
    if p["kind"] == "new" and name not in p["moved"]:
        return 'proposed'
    return 'joint'


def bone_radius_px(region, rv3d, p, a, b, pos):
    """the thickness a capsule is drawn with: the asset's measured radius, but never fatter than a fifth of the bone,
    between 4 and 24 pixels"""
    world = min(float(p.get("radius", 0.03)), 0.2 * (b - a).length)
    px = world / max(A.px_world(region, rv3d, pos, 1.0), 1e-9)
    return max(4.0 * ui(), min(24.0 * ui(), px))


def _rig_bones(rig):
    """[(name, head, tail, selected)] in world space, every bone, hidden ones too"""
    M = rig.matrix_world
    if rig.mode == 'EDIT':
        return [(b.name, M @ b.head, M @ b.tail, b.select and b.select_head and b.select_tail)
                for b in rig.data.edit_bones]
    return [(b.name, M @ b.head_local, M @ b.tail_local, False) for b in rig.data.bones]


_FIT = {}          # (uid, signature) -> the stored form of the asset's bones against the segments between its joints


def live_bones(rig, p, bones):
    """the built asset's own bones following its handles, by the rule the refit builds with (refit.py): each end is
    stored once against the chain's segments and evaluated again at the handles' places. -> {bone: (head, tail)} in
    world space"""
    from . import refit as R
    coll = rig.data.collections_all.get(p["coll"])
    if coll is None:
        return {}
    names = [n for n in json.loads(coll.get("bfa_rigging_bones", "[]")) if n in bones]
    rest = [p["pos0"][n] for n in p["joint_names"]]
    if not A.changed(p) or len(rest) < 2:
        return {n: bones[n] for n in names}
    key = (p["uid"], p["sig"])
    hint = Vector(p["hint"]) if p.get("hint") else Vector((0.0, -1.0, 0.0))
    store = _FIT.get(key)
    if store is None:
        if len(_FIT) > 32:
            _FIT.clear()
        frames, _ = R.placed_frames(rest, hint, rest)
        length = sum((b - a).length for a, b in zip(rest, rest[1:]))
        store = _FIT[key] = {n: (R.fit_point(rest, frames, bones[n][0], length),
                                 R.fit_point(rest, frames, bones[n][1], length)) for n in names}
    _fr, frames = R.placed_frames(rest, hint, [p["pos"][n] for n in p["joint_names"]])
    return {n: (R.eval_point(frames, a), R.eval_point(frames, b)) for n, (a, b) in store.items()}


def asset_capsules(region, rv3d, rig=None):
    """[(part uid, (ax, ay), (bx, by), radius px)] of every capsule on screen: what is drawn and what a click on an
    asset's area hits"""
    rig = rig or A.rig_of()
    out = []
    bones = {n: (h, t) for n, h, t, _s in _rig_bones(rig)} if rig is not None else {}
    deform = {b.name for b in rig.data.bones if b.use_deform} if rig is not None else set()
    for p in A.parts():
        if p["kind"] == "built":
            segs = [(a, b) for n, (a, b) in live_bones(rig, p, bones).items() if n in deform]
        else:
            pts = [p["pos"][n] for n in p["joint_names"]]
            segs = list(zip(pts, pts[1:]))
        for a, b in segs:
            qa, qb = project(region, rv3d, a), project(region, rv3d, b)
            if qa is not None and qb is not None:
                out.append((p["uid"], qa, qb, bone_radius_px(region, rv3d, p, a, b, (a + b) / 2)))
    return out


# --------------------------------------------------------------------------------------------- the draw handlers
def draw_view():
    """in world space: the area of the objects an unbuilt asset takes, and a flat character's pieces"""
    from . import picture, tool
    context = bpy.context
    if picture.taking() or not tool.tool_on(context) or not tool.session_here(context):
        return
    p = A.current()
    if p is not None and p["kind"] == "new":
        for n, taken in p.get("objs", {}).items():
            if taken:
                drop._draw_target(n)
    # the limb's pieces as area fills, the rest of the character dim
    if any(q.get("model") is not None for q in A.parts()):
        from . import flat_ui
        flat_ui.draw_adjust()


def _draw_veil(context, region, rv3d, rig):
    """Blender draws the bones (the Overlays switch is the artist's); where they are shown in front, a light veil over
    the unselected ones lets the handles lead"""
    sp = context.space_data
    if not (sp.overlay.show_overlays and sp.overlay.show_bones and rig.show_in_front and rig.data.display_type ==
            'OCTAHEDRAL') or rig.mode != 'EDIT':
        return
    M, fill = rig.matrix_world, []
    for bone in rig.data.edit_bones:
        if bone.hide or bone.select or (bone.collections and not any(c.is_visible for c in bone.collections)):
            continue
        a, b = project(region, rv3d, M @ bone.head), project(region, rv3d, M @ bone.tail)
        if a is None or b is None:
            continue
        d = (b[0] - a[0], b[1] - a[1])
        ln = math.hypot(*d)
        if ln < 1.0:
            continue
        px, py = -d[1] / ln * 0.115 * ln, d[0] / ln * 0.115 * ln
        m = (a[0] + 0.1 * d[0], a[1] + 0.1 * d[1])
        kite = [a, (m[0] + px, m[1] + py), b, (m[0] - px, m[1] - py)]
        fill += [kite[0], kite[1], kite[2], kite[0], kite[2], kite[3]]
    tris(fill, (0.20, 0.21, 0.23, 0.45))


def _draw_assets(region, rv3d, rig):
    s = ui()
    cur = A.ADJ.get("sel")
    caps = asset_capsules(region, rv3d, rig)
    from . import editor
    hover = editor.STATE.get("hover") or (None, None)
    for p in sorted(A.parts(), key=lambda q: q["uid"] == cur):
        col = asset_colour(p)
        on = p["uid"] == cur
        mine = [c for c in caps if c[0] == p["uid"]]
        if not mine:
            continue
        new = p["kind"] == "new"
        hovered = hover[0] == 'other' and hover[1] == p["uid"]          # a double click here would switch to it
        from . import entry
        if entry.disp("lines"):
            for _u, a, b, r in mine:
                if new:
                    fill = 0.34 if on else 0.24 if hovered else 0.14
                else:
                    fill = 0.30 if on else 0.22 if hovered else 0.14
                edge = 0.95 if on else 0.80 if hovered else 0.40
                capsule(a, b, r, (*col, fill), (*col, edge), (2.0 if on or hovered else 1.2) * s)


def _box_of(points, pad):
    xs, ys = [q[0] for q in points], [q[1] for q in points]
    return (min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad)


def _draw_names(region, rv3d, rig, taken):
    """the assets' names, each beside its own asset and clear of every handle, of the other names and of the strip"""
    s = ui()
    cur = A.ADJ.get("sel")
    caps = asset_capsules(region, rv3d, rig)
    handles = handle_points(region, rv3d)
    taken = list(taken) + [around(q, HANDLE_PX * s * 1.9) for _u, _n, q in handles]
    out = []
    for p in sorted(A.parts(), key=lambda q: q["uid"] != cur):          # the active one gets the best place
        mine = [c for c in caps if c[0] == p["uid"]]
        if not mine:
            continue
        name = p["label"]
        if p["kind"] == "new":
            name = iface_("%s  not built") % name
        elif A.changed(p):
            name = iface_("%s  changed") % name
        pts = [q for c in mine for q in (c[1], c[2])]
        box = _box_of(pts, max(c[3] for c in mine))
        w, h = tag_size(name, 11 * s)
        side = 2 if p["side"] == "R" else 1
        flat_limb = box[2] - box[0] > box[3] - box[1]
        x, y, rect = place(spots_around(box, w, h, 0 if flat_limb else side), w, h, taken, region)
        taken.append(rect)
        out.append(rect)
        tag(x, y, name, 11 * s, asset_colour(p), 0.85 if p["uid"] == cur else 0.55)
    LABELS[region.as_pointer()] = out
    return taken


ARROW_COLOUR = (1.0, 0.45, 0.9)
# in view space: from above and left, so that the four faces of a head seen face on get four tones
ARROW_LIGHT = Vector((-0.36, 0.82, 0.46)).normalized()


def arrow_faces(e, tip, px, side=None):
    """the bend arrow as a solid: a square shaft and a four-sided pyramid, never thinner than a few pixels. `side` (the
    bend plane's normal) turns the faces, so that they stay put as the view turns. -> [[corner, ...]] in world space,
    wound outwards: per side one face of the shaft, one of the pyramid's underside and one of the pyramid (every
    third one, from the first, is the shaft's), then the shaft's end"""
    d = tip - e
    length = d.length
    d.normalize()
    u = side - d * side.dot(d) if side is not None else d.orthogonal()
    if u.length < 1e-9:
        u = d.orthogonal()
    u.normalize()
    v = d.cross(u)
    head_r = max(7.0 * px, 0.14 * length)
    head_h = min(max(18.0 * px, 0.34 * length), 0.7 * length)
    shaft_r = 0.36 * head_r
    base = tip - d * head_h
    # the corners stand between the axes u and v, so the faces look along +-u and +-v
    ring_ = [(u * a + v * b) * math.sqrt(0.5) for a, b in ((1, -1), (1, 1), (-1, 1), (-1, -1))]
    low, high, wide = [e + c * shaft_r for c in ring_], [base + c *
                                                         shaft_r for c in ring_], [base + c * head_r for c in ring_]
    faces = []
    for i in range(4):
        j = (i + 1) % 4
        faces += [[low[i], low[j], high[j], high[i]], [high[i], high[j], wide[j], wide[i]], [wide[i], wide[j], tip]]
    faces.append(list(reversed(low)))
    return faces


def arrow_tone(normal, to_eye):
    """one flat tone per face: lit from ARROW_LIGHT, and brighter the more the face is seen at a slant (a Fresnel-like
    rim), so that a head pointing at the viewer still shows its apex and faces. Both vectors in view space, of length
    1"""
    lit = 0.34 + 0.66 * (0.5 + 0.5 * normal.dot(ARROW_LIGHT))
    rim = 0.45 * (1.0 - max(0.0, normal.dot(to_eye))) ** 2
    return tuple(c * lit * (1.0 - rim) + rim for c in ARROW_COLOUR)


def _draw_arrow(region, rv3d, p):
    """the direction the middle joint bends to, flat shaded so that it reads as a solid from the side and, as a pyramid
    seen from above, when it points at the viewer"""
    arrow = A.bend_arrow(p)
    if not arrow:
        return
    e, tip = arrow[0][0], arrow[0][1]
    if (tip - e).length < 1e-9:
        return
    side = arrow[1][0] - arrow[1][2] if len(arrow) > 1 else None
    view = rv3d.view_matrix
    persp = rv3d.is_perspective
    # the shaft and the head are convex, so the faces of each that look at the viewer never cover one another: two draws
    # each, not two for every face
    solids = ([], [])
    faces = arrow_faces(e, tip, A.px_world(region, rv3d, tip, 1.0) * ui(), side)
    for k, face in enumerate(faces):
        q = [project(region, rv3d, c) for c in face]
        if None in q:
            return
        if sum(m[0] * n[1] - n[0] * m[1] for m, n in zip(q, q[1:] + q[:1])) <= 0.0:          # turned away
            continue
        n = view.to_3x3() @ (face[1] - face[0]).cross(face[2] - face[0])
        if n.length < 1e-12:
            continue
        eye = -(view @ (sum(face, Vector()) / len(face))).normalized() if persp else Vector((0.0, 0.0, 1.0))
        solids[0 if k % 3 == 0 or k == len(faces) - 1 else 1].append((q, (*arrow_tone(n.normalized(), eye), 1.0)))
    for group in solids if (view @ tip).z >= (view @ e).z else solids[::-1]:          # the far one first
        # a four-cornered face is drawn along both its diagonals, else what lies behind shows through the one its
        # triangles share (OpenGL, see fan)
        coloured('FLAT_COLOR', 'TRIS', [(x, col) for q, col in group for r in (
            (q, q[1:] + q[:1]) if len(q) == 4 else (q,)) for i in range(1, len(r) - 1) for x in (r[0], r[i], r[i + 1])])
        if smooth():
            coloured('POLYLINE_FLAT_COLOR', 'LINES', [(x, col)
                     for q, col in group for pair in zip(q, q[1:] + q[:1]) for x in pair])


def make_colour():
    """the Make Armature Asset tool's handles and bones, so that it never looks like Build's yellow ones: the theme's
    Freestyle edge colour (green)"""
    return tuple(bpy.context.preferences.themes[0].view_3d.freestyle)[:3]


def draw_handle(c, kind, r, alpha=1.0, selected=False, hot=False, tint=None):
    s = ui()
    col = tint or KINDS[kind][1]
    dark = (0.03, 0.03, 0.03, 0.85 * alpha)
    fill = (col[0], col[1], col[2], alpha)
    if kind == 'socket':
        d = diamond(c, r * 1.3)
        fan(c, d, (col[0], col[1], col[2], 0.75 * alpha))
        outline(d, dark, 3.5 * s)
        outline(d, fill, 1.8 * s)
    elif kind == 'proposed':
        ring(c, r, dark, 5.0 * s)
        ring(c, r, fill, 2.5 * s)
        disc(c, r * 0.3, fill)
    elif kind == 'asked':
        disc(c, r * 1.15, (0.03, 0.03, 0.03, 0.55 * alpha))
        ring(c, r * 1.15, fill, 2.5 * s)
        text(c[0], c[1] - 5 * s, "?", 13 * s, fill, centre=True, shadow=False)
    else:
        disc(c, r, fill)
        ring(c, r, dark, 2.0 * s)
        if kind == 'plug':
            ring(c, r * 1.65, dark, 4.5 * s)
            ring(c, r * 1.65, (1.0, 0.50, 0.10, alpha), 2.2 * s)
    if selected:
        ring(c, r * 2.0, (1.0, 1.0, 1.0, alpha), 2.0 * s)
    if hot:
        ring(c, r * 2.0 + 3 * s, (1.0, 1.0, 1.0, 0.8), 1.2 * s)


def handle_points(region, rv3d):
    """[(uid, name, (x, y))] of every handle on screen"""
    out = []
    for p in A.parts():
        for n in p["joint_names"] + p["sock_names"]:
            q = project(region, rv3d, p["pos"][n])
            if q is not None:
                out.append((p["uid"], n, q))
    return out


def _draw_handles(region, rv3d):
    from . import editor, entry
    s = ui()
    cur = A.ADJ.get("sel")
    hover = editor.STATE.get("hover") or (None,)
    hot = hover[1] if hover[0] == 'handle' else None
    asked = {p["uid"]: asked_of(p) for p in A.parts()}
    pts = sorted(handle_points(region, rv3d), key=lambda h: h[0] == cur)
    if entry.disp("dots"):
        for uid, n, q in pts:
            p = A.part(uid)
            on = uid == cur or n in asked[uid] or cur is None
            draw_handle(q, kind_of(p, n, asked[uid]), HANDLE_PX * s * (1.0 if on else 0.65),
                        1.0 if on else 0.45, (uid, n) in A.ADJ["selected"], hot == (uid, n))
    show = [hot] if hot is not None else []
    drag = editor.STATE.get("drag")
    if drag and drag.get("primary"):
        show = [drag["primary"]]
    if entry.disp("labels"):
        taken = [around(q, HANDLE_PX * s * 1.6) for _u, _n, q in pts] + list(LABELS.get(region.as_pointer(), ()))
        for uid, n, q in pts:
            if (uid, n) in show:
                p = A.part(uid)
                kind = KINDS[kind_of(p, n, asked[uid])][0]
                what = A.lower_(iface_(kind), kind)
                joint = A.lower_(A.shown(A.friendly(n), iface_), A.shown(A.friendly(n), str))
                words = "%s: %s, %s" % (p["label"], joint, what)
                w, h = tag_size(words, 11 * s)
                x, y, _rect = place(spots_around(around(q, HANDLE_PX * s * 1.6), w, h), w, h, taken, region)
                tag(x, y, words, 11 * s, KINDS[kind_of(p, n, asked[uid])][1])


def _draw_zones(region, rv3d):
    from . import editor
    drag = editor.STATE.get("drag")
    if not drag:
        return
    s = ui()
    for z in drag.get("zones", ()):
        q = project(region, rv3d, z["pos"])
        if q is None:
            continue
        lit = z["key"] == drag.get("lit")
        disc(q, editor.ZONE_PX * s, (0.35, 0.95, 1.0, 0.45 if lit else 0.13))
        ring(q, editor.ZONE_PX * s, (0.6, 1.0, 1.0, 1.0 if lit else 0.45), (2.5 if lit else 1.0) * s)
        if lit:
            tag(q[0], q[1] - 28 * s, iface_("snaps: %s") % z["label"], 11 * s, (0.35, 0.95, 1.0))


def in_gizmos(context):
    """True where the guide's gizmo group draws this view's shapes: its button icons are gizmos, drawn after the draw
    handlers, so the guide lies on top by draw order alone. With the view's gizmos off (or no tool) the draw handlers
    draw them, and there the guide has no icons and is drawn last"""
    from . import tool
    space = context.space_data
    return (context.mode == 'EDIT_ARMATURE' and tool.tool_on(context) and space is not None
            and getattr(space, "show_gizmo", False))


# BFA - #7451: this build draws a Python 2D gizmo group in both of its 2D passes, one over the other, which doubles
# every see-through colour and text edge. The group's shapes are drawn in the last pass only; how many passes there are
# is counted from one redraw to the next, so that a build that draws once works too. Remove once the fix is merged.
_PASS, _PASSES = {}, {}


def covered(key):
    """counts a pass of the guide's group; True where a later one draws over this one"""
    _PASS[key] = _PASS.get(key, 0) + 1
    return _PASS[key] < _PASSES.get(key, 1)


def last_pass(key):
    """True from the pass of this redraw that nothing is drawn over"""
    return _PASS.get(key, 0) >= _PASSES.get(key, 1)


def passes_done(key):
    """once a redraw, after the gizmos: how many passes it had is what the next one is expected to have"""
    if _PASS.get(key):
        _PASSES[key], _PASS[key] = _PASS[key], 0


def draw_canvas(context):
    """everything of the two tools that is drawn in region pixels, under the guide"""
    region, rv3d = context.region, context.region_data
    if rv3d is None:
        return
    from . import asset_details
    with together():
        _draw_over(context, region, rv3d, region.as_pointer())
    if asset_details._shown():
        gpu.state.blend_set('ALPHA')
        asset_details._draw_labels()
        gpu.state.blend_set('NONE')
    if drop._session_handles:          # an asset is being dragged
        with together():
            _draw_drop()


def draw_pixel():
    from . import picture, tool
    context = bpy.context
    region, rv3d = context.region, context.region_data
    if rv3d is None:
        return
    if picture.taking():          # a shot for the asset's picture: the model and the asset's bones, nothing else
        picture.draw_asset(region, rv3d)
        return
    key = region.as_pointer()
    passes_done(key)
    if not tool.tool_on(context):
        forget(key)
        return
    if in_gizmos(context):
        return
    _draw_over(context, region, rv3d, key)
    gpu.state.blend_set('ALPHA')          # without gizmos there are no icons; the words still stand, drawn last
    _draw_strip(context, region, key)
    gpu.state.blend_set('NONE')


def forget(key):
    """a view without a guide takes no clicks for one"""
    for d in (_KEPT, HIT, HINT, FADE, LAYOUT, LAST_LINE):
        d.pop(key, None)
    FADE.pop((key, "line"), None)
    _KEPT.pop((key, "tints"), None)


def _draw_over(context, region, rv3d, key):
    """everything of the two tools that lies over the model"""
    from . import editor, tool, guided_steps
    rig = context.edit_object
    gpu.state.blend_set('ALPHA')
    if tool.make_on(context):          # which bones are an asset, under everything else the tool draws
        from . import states
        states.draw_tints(context, region, rv3d, rig)
        flush()
        gpu.state.blend_set('ALPHA')
    if tool.guided_on(context) and tool.session_here(context):
        gpu.state.blend_set('NONE')
        guided_steps.draw(context)
        return
    if tool.details_on(context) and tool.session_here(context):
        return          # the joint editor draws itself (asset_details.py)
    here = tool.session_here(context) and tool.build_on(context)
    if tool.build_on(context) and rig is not None and rig.type == 'ARMATURE':
        _draw_veil(context, region, rv3d, rig)
    if here:
        _draw_assets(region, rv3d, rig)
        g = (LAYOUT.get(key) if in_gizmos(context) else None) or layout(context)
        _draw_names(region, rv3d, rig, [g["rect"]] if g else [])
        p = A.current()
        if p is not None:
            _draw_arrow(region, rv3d, p)
        _draw_zones(region, rv3d)
        _draw_handles(region, rv3d)
    box = editor.STATE.get("box")
    if box and box[4] == key:
        x0, y0, x1, y1 = box[:4]
        tris([(x0, y0), (x1, y0), (x1, y1), (x0, y0), (x1, y1), (x0, y1)], (1.0, 1.0, 1.0, 0.10))
        outline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], (1.0, 1.0, 1.0, 0.8), 1.0 * ui())
    flush()
    gpu.state.blend_set('NONE')


def draw_drop():
    if not in_gizmos(bpy.context):
        _draw_drop()


def _draw_drop():
    """while an asset is dragged in Armature Edit Mode: the bones it will get, as the capsules the handle editor shows
    after the drop, with X-Axis Mirror both sides"""
    context = bpy.context
    region, rv3d = context.region, context.region_data
    st = drop._preview["state"]
    t = st.get("tube") or {}
    rig = context.edit_object
    if rv3d is None or rig is None or rig.type != 'ARMATURE':
        return
    gpu.state.blend_set('ALPHA')
    # the hot zones of the sockets; the one the release will plug into is filled and named
    for k, so in enumerate(st.get("sockets", ())):
        q = project(region, rv3d, Vector(so["pos"]))
        if q is None:
            continue
        hot = k == st.get("socket_index")
        col = KINDS['socket'][1]
        disc(q, drop.SNAP_PX * ui(), (col[0], col[1], col[2], 0.30 if hot else 0.10))
        ring(q, drop.SNAP_PX * ui(), (col[0], col[1], col[2], 1.0 if hot else 0.55), (2.5 if hot else 1.2) * ui())
        if hot:
            label = so["label"] if "waiting" in so else iface_("socket %s") % so["bone"].replace("SOCK-", "")
            tag(q[0] + drop.SNAP_PX * ui(), q[1] + 4 * ui(), iface_("attaches to %s") % label, 11 * ui(), col)
    flush()
    gpu.state.blend_set('NONE')
    if st.get("kind") != "ok" or not t.get("joints"):
        return
    pts = [Vector(j[1]) for j in t["joints"]]
    sides = [(pts, 0.42)]
    if rig.data.use_mirror_x:
        # where the other side will land: the mirror, on a model beside the armature's middle its own other limb
        if st.get("flat") is not None:
            centre = mirror.centre_of(rig, st["flat"])
            other = [mirror.reflect(rig, p, centre) for p in pts]
        else:
            names = st.get("targets") or []
            meshes = [bpy.data.objects[n] for n in names if n in bpy.data.objects]
            other = mirror.preview_points(context, rig, meshes, pts, t.get("r0", 0.03))
        if max((a - b).length for a, b in zip(pts, other)) > 0.1 * sum((b - a).length for a, b in zip(pts, pts[1:])):
            sides.append((other, 0.22))
    r_world = sorted(t["radii"])[len(t["radii"]) // 2] if t.get("radii") else 0.03
    gpu.state.blend_set('ALPHA')
    for chain, alpha in sides:
        for a, b in zip(chain, chain[1:]):
            qa, qb = project(region, rv3d, a), project(region, rv3d, b)
            if qa is None or qb is None:
                continue
            r = min(r_world, 0.2 * (b - a).length) / max(A.px_world(region, rv3d, (a + b) / 2, 1.0), 1e-9)
            capsule(qa, qb, max(4.0 *
                                ui(), min(24.0 *
                                          ui(), r)), (NEW_COLOUR[0], NEW_COLOUR[1], NEW_COLOUR[2], alpha *
                                                      0.6), (NEW_COLOUR[0], NEW_COLOUR[1], NEW_COLOUR[2], alpha *
                                                             2), 1.5 *
                    ui())
    flush()
    gpu.state.blend_set('NONE')


# --------------------------------------------------------------------------------------------- the room in the view
def free_span(area, region, whole=True):
    """(left, width) of the part of the viewport that the tool shelf and the sidebar do not lie over, in region
    pixels"""
    left, right = 0, region.width
    for r in area.regions:
        if r.type in ('TOOLS', 'UI') and r.width > 1:
            if r.x + r.width / 2 < region.x + region.width / 2:
                left = max(left, r.x + r.width - region.x)
            else:
                right = min(right, r.x - region.x)
    # the strip asks with whole=False: what lies under the sidebar cannot be read
    if right - left > 100 or not whole:
        return (left, max(0, right - left))
    return (0, region.width)


def top_of(area, region):
    """the highest pixel of the viewport that no header lies over"""
    top = region.height
    for r in area.regions:
        if r.type in (
            'HEADER',
            'TOOL_HEADER',
                'ASSET_SHELF_HEADER') and r.height > 1 and r.y > region.y + region.height / 2:
            top = min(top, r.y - region.y)
    return top


def bottom(area, region):
    """pixels of the viewport's bottom that an asset shelf or a header flipped to the bottom lies over: what is drawn
    down there starts above it"""
    top = region.y
    for r in area.regions:
        if (r.type in ('ASSET_SHELF', 'ASSET_SHELF_HEADER', 'HEADER', 'TOOL_HEADER') and r.height > 1 and r.width > 1
                and r.y < region.y + region.height / 2):
            top = max(top, r.y + r.height)
    return top - region.y


# --------------------------------------------------------------------------------------------- the guide
def wrap(s, size, width):
    """`s` in lines of at most `width`; a word wider than that (a long translated word) is cut into pieces"""
    words = []
    for word in s.split(" "):
        while len(word) > 1 and width_of(word, size) > width:
            n = next((n for n in range(len(word) - 1, 0, -1) if width_of(word[:n], size) <= width), 1)
            words.append(word[:n])
            word = word[n:]
        words.append(word)
    rows = [""]
    for word in words:
        longer = (rows[-1] + " " + word) if rows[-1] else word
        if rows[-1] and width_of(longer, size) > width:
            rows.append(word)
        else:
            rows[-1] = longer
    return rows


def fit(words, size, width):
    """`words` in one line of at most `width`: cut at a word and marked with an ellipsis, never inside a word; "" when
    not even the first word fits"""
    if width_of(words, size) <= width:
        return words
    parts = words.split(" ")
    while parts:
        parts.pop()
        short = " ".join(parts).rstrip(" ·:,-")
        if short and width_of(short + " …", size) <= width:
            return short + " …"
    return ""


STRIP_PAD, ICON, GAP, EDGE, LINE = 4, 16, 4, 8, 16          # the guide's measures in interface units
SEP = "  ·  "
CONTRAST = 4.5          # the least contrast of the guide's words against its bar


def luminance(col):
    """relative luminance of a colour as WCAG defines it"""
    lin = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in col[:3]]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a, b):
    lo, hi = sorted((luminance(a), luminance(b)))
    return (hi + 0.05) / (lo + 0.05)


def ink_colours():
    """(words, warning) on the guide's bar. The words are the theme's tool button text, black or white where a theme
    has that too close to its header colour; the warning is a warm yellow, a dark amber on a light bar"""
    theme = bpy.context.preferences.themes[0]
    back = tuple(theme.view_3d.space.header)[:3]
    ink = tuple(theme.user_interface.wcol_tool.text)[:3]
    if contrast(ink, back) < CONTRAST:
        ink = max(((0.0, 0.0, 0.0), (1.0, 1.0, 1.0)), key=lambda c: contrast(c, back))
    warm = max(((1.0, 0.85, 0.35), (0.30, 0.17, 0.0)), key=lambda c: contrast(c, back))
    if contrast(warm, back) < CONTRAST:          # a bar of middle brightness
        warm = ink
    return (*ink, 1.0), (*warm, 1.0)


def unit():
    """the height of a button of the interface in pixels (UI_UNIT_Y): header buttons have it"""
    system = bpy.context.preferences.system
    return int(18 * system.ui_scale + 0.5) + 2 * int(system.pixel_size)          # halves go up as in C, not to even


def font():
    """the size of the text on the interface's buttons"""
    return bpy.context.preferences.ui_styles[0].widget.points * ui()


def row_height():
    return unit() + 2 * round(STRIP_PAD * ui())


def strip_height():
    """the guide at its tallest: the row and the line for a question or a warning"""
    return row_height() + round(LINE * ui())


def button_widths(buttons, labelled):
    s, size = ui(), font()
    if labelled:          # `wide` is the longest caption the button will get, so that a new count moves no button
        return [round(max(width_of(t, size) for t in (b["text"], b.get("wide") or "")) + (ICON + 6 + GAP + 8) * s)
                for b in buttons]
    return [round((ICON + 8) * s)] * len(buttons)


# the room for the guide's words, in text sizes: what it gets, at most, and before the captions go
ROOM, ROOM_MOST, ROOM_LEAST = 28, 52, 20


def compose(c, buttons, half, most):
    """what of the guide's words stands where, for a view whose half is `half` pixels wide and that has `most` pixels
    free. With buttons its width comes from the view and the buttons alone, never from the words: it stands still and
    its buttons keep their place while the words change. One row; what does not fit is given up in this order: what
    comes next, the rig's name; state and attachment stay, cut at a word with an ellipsis (all of it opens above on
    hover). In the guided steps the name goes before what to do. The last step: where the captions would leave less
    than `room` text sizes for the words, the buttons are icons (their tooltips stay). `c["hold"]` are buttons the
    guide keeps room for whether they show or not: width and captions or icons then come out the same in all those
    states. The second small line is for a question or a warning only.
    -> (row words, second line, buttons labelled, button widths, width, width the guide is placed by) or None where
    not even the buttons fit"""
    s, size = ui(), font()
    small = size * 0.9
    name, state, attach = c.get("name", ""), c.get("state", ""), c.get("attach", "")
    full, short = c.get("next", ""), c.get("short") or c.get("next", "")
    second = c.get("alert", "")
    if c.get("question"):
        second, full, short = second or full, "", ""          # the question or the warning is the second line

    def fixed(widths):
        buttons_ = 10 * s + sum(widths) + GAP * s * (len(widths) - 1) if widths else 0.0
        return (EDGE + ICON + 6) * s + buttons_ + 6 * s

    def join(*words):
        return SEP.join(w for w in words if w)

    hold = c.get("hold", ())
    widths, keep, labelled = button_widths(buttons, True), button_widths(hold, True), True
    if (buttons or hold) and max(fixed(widths), fixed(keep)) + c.get("room", ROOM_LEAST) * size > most:
        widths, keep, labelled = button_widths(buttons, False), button_widths(hold, False), False
    held = fixed(widths)

    def wide(taken):
        return min(most, max(taken + ROOM * size, min(half, taken + ROOM_MOST * size)))

    if buttons or hold:
        width = wide(max(held, fixed(keep)))
        # a row longer than the held one (Replace, Keep) grows to the left, so Cancel and Remove stay
        placed = wide(fixed(keep)) if hold else width
    else:          # nothing to click that could move: as wide as the words
        width = placed = min(most, held + width_of(join(name, state, attach, full), size) + 1)
    rows = [join(name, state, attach, full), join(name, state, attach, short)]
    rows += [join(state, short)] if c.get("steps") else []
    rows += [join(name, state, attach), join(state, attach)]
    if not labelled:
        rows = rows[-1:]
    room = width - held
    row = next((r for r in rows if width_of(r, size) <= room), None)
    if row is None:
        row = fit(rows[-1], size, room)
        if not row:
            return None
        if row.endswith(" …") and " " not in row[:-2]:          # one word of it says nothing: the mark alone
            row = "…"
    return (row, fit(second, small, width - 2 * EDGE * s) if second else "", labelled, widths, round(width),
            round(placed))


def layout(context):
    """where the guide stands and what is on it: the bottom middle of the view, above an asset shelf, wherever the
    mouse is and whatever it says. None without a guide (switched off under Overlays) or in a view too narrow for it.
    Used by the drawing and by the icon gizmos, so both always agree."""
    from . import entry, hint
    region, area = context.region, context.area
    if region is None or context.region_data is None or not entry.disp("guide"):
        return None
    c = hint.content(context)
    if c is None:
        return None
    s = ui()
    left, free = free_span(area, region, whole=False)
    buttons = c.get("buttons", ())
    most = free - 16 * s
    made = compose(c, buttons, region.width / 2, most) if most > 0 else None
    if made is None:          # no strip rather than half a one; the tool settings and the tool shelf keep the operators
        return None
    row, second, labelled, widths, w, placed = made
    if not labelled and not in_gizmos(context):          # no captions and, with the view's gizmos off, no icons: blank
        return None
    # the middle of the view; only a tool shelf or sidebar that would lie over it moves it aside
    cx = min(max(region.width / 2, left + placed / 2 + 8 * s), left + free - placed / 2 - 8 * s)
    # the right end, where the buttons stand, is set by `placed`; only the left end follows a longer row
    x1, y0 = max(round(cx - placed / 2) + placed, round(left + 8 * s) + w), round(bottom(area, region) + 8 * s)
    x0 = x1 - w
    pad, u = round(STRIP_PAD * s), unit()
    y1 = y0 + row_height() + (round(LINE * s) if second else 0)
    if y1 > top_of(area, region):          # a view so low that it would lie over the headers
        return None
    # the guided steps' mark: not a button, it says what the strip is and leads the row, apart from the buttons at the
    # other end; a second line does not move it
    mark = (x0 + round(EDGE * s), y0 + pad + (u - round(ICON * s)) // 2)
    mark = (*mark, mark[0] + round(ICON * s), mark[1] + round(ICON * s))
    bx = x1 - 6 * s - (sum(widths) + GAP * s * (len(widths) - 1) if widths else 0.0)
    spots = []
    for it, width in zip(buttons, widths):
        at = round(bx)
        spots.append((it, (at, y0 + pad, at + width, y0 + pad + u)))
        bx += width + GAP * s
    return dict(c=c, rect=(x0, y0, x1, y1), mark=mark, buttons=spots, free=(left, free), row=row, second=second,
                labelled=labelled)


def _fade(key, want):
    """the opacity of the part that opens above the guide: to 1 or 0 in FADE_S seconds, by the clock (a view draws as
    often as it likes). A timer asks for redraws only while it changes, nothing runs afterwards"""
    now = time.monotonic()
    start, since, target = FADE.get(key, (0.0, now, 0.0))
    alpha = start + (now - since) / FADE_S * (1.0 if target > start else -1.0) if target != start else target
    alpha = min(max(alpha, min(start, target)), max(start, target))
    if (1.0 if want else 0.0) != target:
        start, since, target = alpha, now, 1.0 if want else 0.0
    FADE[key] = (start, since, target)
    if alpha != target or start != target and now - since < FADE_S:
        if not bpy.app.timers.is_registered(_fade_tick):
            bpy.app.timers.register(_fade_tick, first_interval=1.0 / 60.0)
    return alpha


def redraw_views(keys):
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            for region in area.regions:
                if region.type == 'WINDOW' and region.as_pointer() in keys:
                    region.tag_redraw()


def _fade_tick():
    now = time.monotonic()
    moving = set()
    for key, (start, since, target) in list(FADE.items()):
        if start == target:
            continue
        moving.add(key[0] if isinstance(key, tuple) else key)          # one redraw more after the end: the final value
        if now - since >= FADE_S:
            FADE[key] = (target, since, target)
    if not moving:
        return None
    redraw_views(moving)
    return 1.0 / 60.0


def _tip_tick():
    """one redraw when the mouse has rested on a button long enough for its tooltip"""
    from . import editor
    key = editor.STATE.get("hover_region")
    if key is not None:
        redraw_views({key})


def button_under(region, mouse):
    """the index of the guide's button under the mouse, else None"""
    for i, (x0, y0, x1, y1, _op, _kwargs, _en) in enumerate(HIT.get(region.as_pointer(), ())):
        if x0 <= mouse[0] <= x1 and y0 <= mouse[1] <= y1:
            return i
    return None


def _inside(box, mouse):
    return box is not None and box[0] <= mouse[0] <= box[2] and box[1] <= mouse[1] <= box[3]


def covers(region, mouse):
    """True anywhere on the guide: a click there is the guide's, the view under it is not clicked or dropped on"""
    return _inside(HINT.get(region.as_pointer(), {}).get("rect"), mouse)


def over(region, mouse):
    """True on the guide's words and background, which open the keys and the legend; not on the guided steps' mark,
    which answers to nothing"""
    return covers(region, mouse) and not _inside(HINT.get(region.as_pointer(), {}).get("mark"), mouse)


def _views():
    """(window, area, region) of every 3D View on the screen"""
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == 'VIEW_3D':
                yield from ((window, area, region) for region in area.regions if region.type == 'WINDOW')


def shown():
    """True while a view shows the guide"""
    from . import entry
    live = {region.as_pointer() for _window, _area, region in _views()}
    for key in [k for k in HINT if k not in live]:          # a view that was closed, or of another workspace or file
        forget(key)
    return bool(HINT) and entry.disp("guide")


def says_next(context):
    """True when a view's guide has room for what comes next, or for the warning that says it: beside a limb's
    attachment there often is none"""
    if not shown():
        return False
    for window, area, region in _views():
        with context.temp_override(window=window, area=area, region=region):
            g = layout(bpy.context)
        if g is None:
            continue
        c = g["c"]
        if any(w and w in g["row"] for w in (c["next"], c["short"])) or c["alert"] and c["alert"] == g["second"]:
            return True
    return False


def _brighter(col, value):
    """as the interface lights a widget up under the mouse: a little more saturated and brighter"""
    h, lightness, sat = colorsys.rgb_to_hls(*col[:3])
    return (*colorsys.hls_to_rgb(h, min(1.0, lightness * value), min(1.0, sat * 1.15)),
            col[3] if len(col) > 3 else 1.0)


def button_look(state):
    """the colours of a button from the theme's tool widget, the one of the header buttons: state is '', 'hover' or
    'pressed'. -> (inner, outline, text, roundness)"""
    w = bpy.context.preferences.themes[0].user_interface.wcol_tool
    inner, edge, ink = tuple(w.inner), tuple(w.outline), tuple(w.text)
    if state == 'pressed':
        inner, edge, ink = tuple(w.inner_sel), tuple(w.outline_sel), tuple(w.text_sel)
    elif state == 'hover':
        dark = sum(ink[:3]) > sum(inner[:3])
        inner = _brighter(inner, 1.2 if dark else 1.1)
        edge = tuple((a + b) / 2 for a, b in zip(edge, tuple(w.outline_sel)))
    return inner, edge, ink, w.roundness


def _button_shapes(rect, it, state, labelled):
    x0, y0, x1, y1 = rect
    en = it.get("enabled", True)
    inner, edge, _ink, roundness = button_look(state if en else '')
    share = (inner[3] if len(inner) > 3 else 1.0) * (1.0 if en else 0.5)
    back = bpy.context.preferences.themes[0].view_3d.space.header
    # as the interface's widget shader draws it: corners of half the theme's roundness and a crisp edge of one
    # interface pixel inside the button. The edge is a filled shape under the body, not a line: a line this thin nearly
    # vanishes on OpenGL. A quarter pixel in, so that the edge's fading rim (fan) stays off the next pixel; the body
    # has none, it would wash the edge out
    px, r = float(bpy.context.preferences.system.pixel_size), 0.5 * roundness * (y1 - y0)
    body = tuple(a * share + b * (1.0 - share) for a, b in zip(inner[:3], back))          # opaque, as the guide (fan)
    strong = (edge[3] if len(edge) > 3 else 1.0) * (1.0 if en else 0.5)
    rim = tuple(a * strong + b * (1.0 - strong) for a, b in zip(edge[:3], back))
    for inset, col in ((0.25, rim), (px + 0.25, body)):
        rounded(x0 + inset, y0 + inset, x1 - inset, y1 - inset, max(0.0, r - inset), (*col, 1.0), soft=inset < px)
    if it["icon"] == 'X' and contrast((1.0, 1.0, 1.0), body) < 2.0:          # a white icon: a dark edge round it
        s = ui()
        cx, cy, arm = x0 + (6 + ICON / 2) * s if labelled else (x0 + x1) / 2, (y0 + y1) / 2, 3.6 * s
        for d in (arm, -arm):
            capsule((cx - arm, cy - d), (cx + arm, cy + d), 2.2 * s, (*_ink[:3], 1.0 if en else 0.4))


def _button_text(rect, it, state):
    x0, y0, _x1, y1 = rect
    en = it.get("enabled", True)
    ink = button_look(state if en else '')[2]
    size = font()
    text(x0 + (6 + ICON + GAP) * ui(), (y0 + y1) / 2 - size * 0.36, it["text"], size,
         (*ink[:3], 1.0 if en else 0.4), shadow=False)


def _strip_look(g, states):
    """what the shapes of the bar and its buttons depend on: they are kept from redraw to redraw while it is the same"""
    theme = bpy.context.preferences.themes[0]
    w = theme.user_interface.wcol_tool
    colours = tuple(tuple(c) for c in (theme.view_3d.space.header, w.inner, w.outline, w.inner_sel, w.outline_sel,
                                       w.text))
    return (g["rect"], g["labelled"], tuple((rect, it["icon"], it.get("enabled", True), state)
                                            for (it, rect), state in zip(g["buttons"], states)),
            colours, w.roundness, ui(), bpy.context.preferences.system.pixel_size, smooth(), row_height())


def tooltip_of(it):
    """the operator's own words"""
    mod, name = it["op"].split(".")
    try:
        words = getattr(getattr(bpy.ops, mod), name).get_rna_type().description
    except (AttributeError, KeyError):
        words = ""
    return tip_(words) if words else it["text"]


def _draw_tooltip(free, rect, it):
    """a button's tooltip, in the theme's tooltip colours above it. Drawn by us: a button that acts on release is not
    one the gizmo system can explain. `free` (left, width): it stays in the part of the view no tool shelf or sidebar
    lies over, else its words are cut off exactly where the buttons are icons only"""
    s, size = ui(), font()
    theme = bpy.context.preferences.themes[0].user_interface.wcol_tooltip
    rows = wrap(tooltip_of(it), size, min(260 * s, free[1] - 24 * s))
    w = max(width_of(r, size) for r in rows) + 16 * s
    h = len(rows) * LINE * s + 10 * s
    x0 = max(free[0] + 4 * s, min((rect[0] + rect[2] - w) / 2, free[0] + free[1] - w - 4 * s))
    y0 = rect[3] + 10 * s
    pts = rounded(x0, y0, x0 + w, y0 + h, theme.roundness * unit(), (*tuple(theme.inner)[:3], 1.0))          # opaque
    outline(pts, (*tuple(theme.outline)[:3], 1.0), s)
    for k, r in enumerate(rows):
        text(x0 + 8 * s, y0 + h - 5 * s - (k + 0.75) * LINE * s, r, size, (*tuple(theme.text)[:3], 1.0), shadow=False)
    return (x0, x0 + w)


def _legend_name(k):
    """a handle kind, or "st_<state>" for the tint of an asset's state (states.py)"""
    if k.startswith("st_"):
        from . import states
        return iface_("asset: %s") % iface_(states.WORDS[k[3:]])
    return iface_(KINDS[k][0])


def _legend_mark(c, k, r, alpha):
    if not k.startswith("st_"):
        draw_handle(c, k, r, alpha)
        return
    from . import states
    col, (fill, edge) = states.colour(k[3:]), states.ALPHA[k[3:]]
    capsule((c[0] - 0.6 * r, c[1]), (c[0] + 0.6 * r, c[1]), 0.8 * r, (*col, fill * alpha), (*col, edge * alpha),
            1.3 * ui())


def _hint_box(context, region, key, g):
    """the hint part above the guide, for the drawing and for its INFO icon: what a click, a drag and the keys do and
    the handle looks while the mouse rests on the guide's words, else the one line for what is under the cursor. Its
    place never changes: on the guide's left edge, just above it, so it never covers the guide. Both forms fade the
    same way. None while there is nothing to show or a button's tooltip stands there"""
    from . import editor
    c = g["c"]
    s = ui()
    x0, _y0, x1, y1 = g["rect"]
    small = font() * 0.9
    hovered = editor.STATE.get("hover_region") == key
    what = (editor.STATE.get("hover") or (None, None))[0] if hovered else None
    lit = what if what not in ('button', 'guide') else None
    alpha = _fade(key, not c.get("closed") and what == 'guide')
    body = min(max(x1 - x0, 420 * s), g["free"][1] - 16 * s) - (2 * EDGE + ICON + 6) * s
    said = list(c.get("lines", ()))
    if c.get("next") and c["next"] not in g["row"] and c["next"] != g["second"]:          # left out above: here in full
        said.insert(0, (None, c["next"]))
    if c.get("alert") and g["second"] != c["alert"]:
        said.insert(0, (None, c["alert"]))
    if g["row"].endswith("…"):          # what was cut stands above in full
        said.insert(0, (None, SEP.join(w for w in (c.get("state"), c.get("attach")) if w)))
    rows, foot = [(tag_, part) for tag_, line in said for part in wrap(line, small, body)], []
    for k in c.get("legend", ()):
        w = width_of(_legend_name(k), small) + 26 * s
        if not foot or sum(v[1] for v in foot[-1]) + w > body:
            foot.append([])
        foot[-1].append((k, w))
    one = [r for r in rows if r[0] is not None and r[0] == lit][:1]
    line = _fade((key, "line"), bool(one) and alpha <= 0.0)
    if one:
        LAST_LINE[key] = one
    if alpha > 0.0:
        shown_ = alpha
    else:          # closed: the one line for what is under the cursor, fading out with its last words
        rows, foot, shown_ = one or LAST_LINE.get(key, []), [], line
    tip = (what == 'button' and time.monotonic() - editor.STATE.get("hover_since", 0.0) >= TIP_S
           and PRESS.get(key) is None)
    if shown_ <= 0.0 or tip or not (rows or foot):
        return None
    w = (2 * EDGE + ICON + 6) * s + max([width_of(r[1], small) for r in rows] + [sum(v[1] for v in r) for r in foot])
    h = 12 * s + len(rows) * LINE * s + len(foot) * (LINE + 4) * s
    left = min(x0, g["free"][0] + g["free"][1] - 8 * s - w)          # only a view with no room to the right moves it
    a0 = y1 + 5 * s
    rect = (round(left), round(a0), round(left + w), round(a0 + h))
    mid = rect[3] - 6 * s - LINE * s / 2          # the first row's middle
    return dict(rect=rect, rows=rows, foot=foot, shown=shown_, alpha=alpha, lit=lit, lit_row=bool(one),
                icon=(rect[0] + (EDGE + ICON / 2) * s, mid))


def _draw_strip(context, region, key):
    with together():
        _strip(context, region, key)


def _strip(context, region, key):
    from . import editor
    g = LAYOUT.get(key) if in_gizmos(context) else None
    g = g or layout(context)
    if g is None:
        forget(key)
        return
    c = g["c"]
    s = ui()
    x0, y0, x1, y1 = g["rect"]
    cx = (x0 + x1) / 2
    size = font()
    small = size * 0.9
    hovered = editor.STATE.get("hover_region") == key          # only the view under the mouse opens
    what, which = (editor.STATE.get("hover") or (None, None)) if hovered else (None, None)
    pressed = PRESS.get(key)
    states = []
    for i, (it, _rect) in enumerate(g["buttons"]):
        on = what == 'button' and which == i
        states.append('pressed' if pressed == i and on or it.get("down") else 'hover' if on else '')

    def shapes():
        bevel(x0, y0, x1, y1, row_height() / 2)
        for (it, rect), state in zip(g["buttons"], states):
            _button_shapes(rect, it, state, g["labelled"])

    # the bar and the button bodies are one batch, built anew only when they change: it is most of the guide's cost
    kept(key, _strip_look(g, states), shapes)
    ink, warm = ink_colours()
    pad, u = round(STRIP_PAD * s), unit()
    text(x0 + (EDGE + ICON + 6) * s, y0 + pad + u / 2 - size * 0.36, g["row"], size, ink, shadow=False)
    if g["second"]:
        text(cx, y0 + row_height() + (LINE * s - small) / 2 - 2 * s, g["second"], small,
             warm if c.get("question") or c.get("alert") else ink, centre=True, shadow=False)
    hits, tip = [], None
    for i, (it, rect) in enumerate(g["buttons"]):
        if g["labelled"]:
            _button_text(rect, it, states[i])
        hits.append((*rect, it["op"], it.get("kwargs", {}), it.get("enabled", True)))
        if what == 'button' and which == i and pressed is None:
            tip = (rect, it)
    HIT[key] = hits
    if tip is not None and time.monotonic() - editor.STATE.get("hover_since", 0.0) < TIP_S:
        if not bpy.app.timers.is_registered(_tip_tick):
            bpy.app.timers.register(_tip_tick, first_interval=TIP_S)
        tip = None
    span = _draw_tooltip(g["free"], *tip) if tip is not None else None
    box = _hint_box(context, region, key, g)
    top = y1
    if box is not None:
        a0, a1, bx0, bx1 = box["rect"][1], box["rect"][3], box["rect"][0], box["rect"][2]
        shown_ = box["shown"]
        bevel(bx0, a0, bx1, a1, 8 * s, shown_)          # neutral, as the guide under it; its icon is a gizmo
        tx, y = bx0 + (EDGE + ICON + 6) * s, a1 - 6 * s
        for tag_, part in box["rows"]:
            y -= LINE * s
            # the line for what is under the cursor is in full ink, the others step back: nothing looks selected
            strong = tag_ is not None and tag_ == box["lit"]
            text(tx, y + (LINE * s - 0.7 * small) / 2, part, small,
                 (*ink[:3], shown_ * (1.0 if strong or not box["lit_row"] else 0.7)), shadow=False)
        for r in box["foot"]:
            y -= (LINE + 4) * s
            mx = tx
            for k, w in r:
                _legend_mark((mx + 9 * s, y + 5 * s), k, 4.5 * s, shown_)
                text(mx + 19 * s, y + 1 * s, _legend_name(k), small, (*ink[:3], shown_), shadow=False)
                mx += w
        if box["alpha"] > 0.0:
            top = a1
    alpha = box["alpha"] if box is not None else FADE.get(key, (0.0, 0.0, 0.0))[0]
    HINT[key] = dict(
        tip_span=span, title=c["title"], next=". ".join(x for x in (c.get("next", ""), c.get("alert", "")) if x),
        lines=[line for _t, line in c.get("lines", ())], lit=what, buttons=[b["text"] for b in c.get("buttons", ())],
        legend=list(c.get("legend", ())), expanded=alpha > 0.0, alpha=alpha, rect=(x0, y0, x1, y1), open_top=top,
        top=top_of(context.area, region), region=(region.width, region.height), free=g["free"], row=g["row"],
        second=g["second"], labelled=g["labelled"], mark=g["mark"], tooltip=tip is not None,
        panel=box and box["rect"], panel_alpha=box["shown"] if box else 0.0)


# The guide's gizmos, one group, drawn from the last made to the first: the canvas (handles and the rest), the bar with
# words and button bodies, the icons. The icons are Blender's own 2D button gizmos: they draw any icon of the program,
# which an add-on cannot do itself. They take no part in picking and never light up: the buttons are clicked by the
# tool's keymap (editor.py), which presses and releases as a button does. A button gizmo keeps the icon it was made
# with: two per button that can ever show
BUTTONS = (
    ("bfa_rig.build_apply", 'RIG_ASSET_BUILD', dict(parents='ASK')),
    ("bfa_rig.build_apply", 'RIG_ASSET_BUILD', dict(parents='REPLACE')),
    ("bfa_rig.build_apply", 'PINNED', dict(parents='KEEP')),
    ("bfa_rig.build_cancel", 'X', {}), ("bfa_rig.asset_remove", 'RIG_ASSET_REMOVE', {}),
    ("bfa_rig.asset_goto", 'FORWARD', {}), ("bfa_rig.asset_goto", 'X', dict(cancel=True)),
    ("bfa_rig.make_asset", 'RIG_ASSET_START', {}), ("bfa_rig.asset_edit", 'RIG_ASSET_EDIT', {}),
    ("bfa_rig.asset_mark", 'RIG_ASSET_SAVE', {}), ("bfa_rig.asset_done", 'CHECKMARK', {}),
    ("bfa_rig.asset_cancel", 'X', {}), ("bfa_rig.asset_duplicate", 'DUPLICATE', {}),
    ("bfa_rig.test_back", 'LOOP_BACK', {}), ("bfa_rig.test_again", 'PLAY', {}), ("bfa_rig.asset_test", 'PLAY', {}),
    ("bfa_rig.guided_step", 'TRIA_LEFT', dict(action='BACK')),
    ("bfa_rig.guided_step", 'TRIA_RIGHT', dict(action='NEXT')),
    ("bfa_rig.guided_step", 'FORWARD', dict(action='SKIP')),
    ("bfa_rig.guided_bends", 'REMOVE', dict(delta=-1)), ("bfa_rig.guided_bends", 'ADD', dict(delta=1)),
    ("bfa_rig.guided_save", 'RIG_ASSET_SAVE', {}), ("bfa_rig.guided_leave", 'X', {}),
    ("bfa_rig.picture_capture", 'MAKE_SCREENSHOT', {}), ("bfa_rig.picture_load", 'FILE_FOLDER', {}),
)


def _button_key(op, kwargs):
    return (op, tuple(sorted(kwargs.items())))


class BFA_RIG_GT_guide(bpy.types.Gizmo):
    """the guide's bar, words and button bodies"""
    bl_idname = "BFA_RIG_GT_guide"

    def draw(self, context):
        region = context.region
        key = region.as_pointer()
        if not last_pass(key):
            return
        gpu.state.blend_set('ALPHA')
        _draw_strip(context, region, key)
        gpu.state.blend_set('NONE')


class BFA_RIG_GT_canvas(bpy.types.Gizmo):
    """the handles, capsules, arrow and names, as a gizmo so that the guide can be drawn after them without drawing
    them again"""
    bl_idname = "BFA_RIG_GT_canvas"

    def draw(self, context):
        if not covered(context.region.as_pointer()):
            draw_canvas(context)


class BFA_RIG_GGT_guide(bpy.types.GizmoGroup):
    bl_idname = "BFA_RIG_GGT_guide"
    bl_label = "Armature asset guide"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'WINDOW'
    # SHOW_MODAL_ALL: the handles stay while another gizmo (the move arrows) is dragged
    bl_options = {'PERSISTENT', 'SCALE', 'SHOW_MODAL_ALL'}

    @classmethod
    def poll(cls, context):
        from . import tool
        return context.mode == 'EDIT_ARMATURE' and tool.tool_on(context)

    def _icon(self, icon):
        gz = self.gizmos.new("GIZMO_GT_button_2d")
        gz.icon = icon
        gz.draw_options = set()
        gz.hide_select = True
        gz.scale_basis = ICON / 2
        gz.alpha = 1.0
        return gz

    def setup(self, context):
        self.by_key = {}
        self.mark = self._icon('WIZARD')          # not a button: says that this strip is the guided workflow
        self.info = self._icon('INFO')          # the mark of the hint part above the guide, not a button either
        for op, icon, kwargs in BUTTONS:
            # a button gizmo draws its icon at 60 % while not pointed at; two on one spot bring it near the strength
            # of a button's icon
            self.by_key[_button_key(op, kwargs)] = (self._icon(icon), self._icon(icon))
        self.bar = self.gizmos.new("BFA_RIG_GT_guide")
        self.bar.hide_select = True
        self.canvas = self.gizmos.new("BFA_RIG_GT_canvas")          # made last, so drawn first: under bar and icons
        self.canvas.hide_select = True

    def draw_prepare(self, context):
        key = context.region.as_pointer()
        if _PASS.get(key) and key in LAYOUT:          # the second pass of the same redraw: all stands where it did
            return
        g = layout(context)
        for gz in self.gizmos:
            gz.hide = True
        self.canvas.hide = self.bar.hide = False
        if g is None:
            forget(key)
            return
        LAYOUT[key] = g
        x0, y0, x1, y1 = g["mark"]
        self.mark.matrix_basis = Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, 0.0))
        self.mark.hide = False
        box = _hint_box(context, context.region, key, g)
        if box is not None:
            self.info.matrix_basis = Matrix.Translation((*box["icon"], 0.0))
            self.info.alpha = box["shown"]
            self.info.hide = False
        for it, rect in g["buttons"]:
            pair = self.by_key.get(_button_key(it["op"], it.get("kwargs", {})))
            if pair is None:
                continue
            x = (rect[0] + rect[2]) / 2 if not g["labelled"] else rect[0] + (6 + ICON / 2) * ui()
            at = (x, (rect[1] + rect[3]) / 2, 0.0)
            for n, gz in enumerate(pair):
                gz.matrix_basis = Matrix.Translation(at)
                gz.hide = n > 0 and not it.get("enabled", True)          # a greyed button keeps the faint icon


classes = (BFA_RIG_GT_guide, BFA_RIG_GT_canvas, BFA_RIG_GGT_guide)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for t in (_fade_tick, _tip_tick):
        if bpy.app.timers.is_registered(t):
            bpy.app.timers.unregister(t)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    for d in (_KEPT, _SHAPES, _FIT, HIT, LAYOUT, FADE, LABELS, HINT, LAST_LINE, PRESS, _PASS, _PASSES):
        d.clear()
