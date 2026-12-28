# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
What the armature asset tools draw in the 3D View. One pair of draw handlers for all of it, live only while the
add-on is on (tool.py adds them, tool_on() is read at every draw), and the preview of a drag (drop.py adds that one).

  * a light veil over Blender's own bones of the edited armature, so that the handles stand out (the Overlays switches
    are not touched);
  * a name per asset; capsules for the bones an unbuilt asset will get, following the handles;
  * the handles, one look per meaning (KINDS), the bend arrow and the selection box.

Everything is area fills and outlines of areas, never a wireframe. All shapes are drawn in region pixels, so they are
the same on a flat character and on a 3D body. Never drawn headless. The guide at the bottom of the view is added to
this module; until then there is none and it takes no clicks.
"""
import contextlib
import json
import math

import blf
import bpy
import gpu
from gpu_extras.batch import batch_for_shader
from bpy_extras import view3d_utils
from bpy.app.translations import pgettext_iface as iface_
from mathutils import Vector

from . import adjust as A
from . import drop
from . import prefs_aa
from . import mirror

# the looks of the handles: one look, one meaning
KINDS = dict(
    joint=("Joint", (1.00, 0.80, 0.15)),             # filled disc: where you (or the build) put the joint
    proposed=("Proposed: check it", (1.00, 0.80, 0.15)),          # ring with a small centre: the add-on's guess
    asked=("Click where it bends", (1.00, 0.55, 0.10)),           # empty ring with a question mark
    plug=("Attaches here", (1.00, 0.80, 0.15)),      # disc inside a second, orange ring: where the asset joins the rig
    socket=("Socket: others plug in", (0.35, 0.85, 1.00)),        # diamond
)
ASSET_COLOURS = ((0.35, 0.70, 1.00), (0.45, 0.90, 0.50), (0.85, 0.55, 1.00), (1.00, 0.55, 0.45),
                 (0.35, 0.90, 0.85), (0.95, 0.80, 0.30), (0.65, 0.65, 1.00), (1.00, 0.60, 0.80))
NEW_COLOUR = (0.80, 0.92, 1.00)
HANDLE_PX = 8
HIT = {}          # region pointer -> the guide's buttons
LAYOUT = {}       # region pointer -> the guide's layout of the redraw under way
FADE = {}         # region pointer -> the fade of the part that opens above the guide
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
    from . import tool
    context = bpy.context
    if not tool.tool_on(context) or not tool.session_here(context):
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
                what = iface_(KINDS[kind_of(p, n, asked[uid])][0]).lower()
                words = "%s: %s, %s" % (p["label"], iface_(A.friendly(n)).lower(), what)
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


# BFA - slice 9 (#7201): the guide's gizmo group draws the shapes where the view shows gizmos; until then the draw
# handlers always do
def in_gizmos(_context):
    return False


def draw_pixel():
    from . import tool
    context = bpy.context
    region, rv3d = context.region, context.region_data
    if rv3d is None:
        return
    key = region.as_pointer()
    if not tool.tool_on(context):
        forget(key)
        return
    if in_gizmos(context):
        return
    _draw_over(context, region, rv3d, key)
    gpu.state.blend_set('ALPHA')          # the guide's words stand over everything else, so they are drawn last
    _draw_strip(context, region, key)
    gpu.state.blend_set('NONE')


def forget(key):
    """a view without a guide takes no clicks for one"""
    for d in (_KEPT, HIT, HINT, FADE, LAYOUT, LAST_LINE):
        d.pop(key, None)
    FADE.pop((key, "line"), None)


def _draw_over(context, region, rv3d, key):
    """everything of the two tools that lies over the model"""
    from . import editor, tool, wizard
    rig = context.edit_object
    gpu.state.blend_set('ALPHA')
    if tool.make_on(context):          # which bones are an asset, under everything else the tool draws
        from . import states
        states.draw_tints(context, region, rv3d, rig)
        flush()
        gpu.state.blend_set('ALPHA')
    if tool.wizard_on(context) and tool.session_here(context):
        gpu.state.blend_set('NONE')
        wizard.draw(context)
        return
    if tool.details_on(context) and tool.session_here(context):
        return          # the joint editor draws itself (partedit.py)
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
        else:
            names = st.get("targets") or []
            centre = mirror.model_middle(rig, [bpy.data.objects[n] for n in names if n in bpy.data.objects], pts)
        other = [mirror.reflect(rig, p, centre) for p in pts]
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
    """pixels of the viewport's bottom that an asset shelf lies over: what is drawn down there starts above it"""
    top = region.y
    for r in area.regions:
        if (r.type in ('ASSET_SHELF', 'ASSET_SHELF_HEADER') and r.height > 1 and r.width > 1
                and r.y < region.y + region.height / 2):
            top = max(top, r.y + r.height)
    return top - region.y


# --------------------------------------------------------------------------------------------- the guide
# BFA - slice 9 (#7201): there is no guide yet: nothing to lay out, to draw or to click
def layout(_context):
    return None


def button_under(_region, _mouse):
    return None


def over(_region, _mouse):
    return False


def _draw_strip(_context, _region, _key):
    pass


def register():
    pass


def unregister():
    for d in (_KEPT, _SHAPES, _FIT, HIT, LAYOUT, FADE, LABELS, HINT, LAST_LINE):
        d.clear()
