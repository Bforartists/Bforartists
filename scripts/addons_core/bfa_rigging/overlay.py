# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA #7405: what the Armature Asset tool draws in the 3D View. One pair of draw handlers for all of it, live only while the tool is on (tool.py adds and keeps them,
tool_on() is read at every draw).

  * a light veil over Blender's own bones of the edited armature, so that the handles stand out (the Overlays switches are not touched);
  * a soft area tint and a name per built asset; capsules for the bones an unbuilt asset will get, following the handles;
  * the handles, one look per meaning (KINDS), snap zones while dragging;
  * the hint: a letterboxed strip at the top centre with the step, what a click, a drag and the keys do (the line for what is under the cursor is lit), a legend for the
    handle looks, and buttons.

Everything is area fills and outlines of areas, never a wireframe. All shapes are drawn in region pixels, so they are the same on a flat character and on a 3D body.
Never drawn headless (tool.py adds the handlers only with a window).
"""
import json
import math

import blf
import bpy
import gpu
from gpu_extras.batch import batch_for_shader
from bpy_extras import view3d_utils
from mathutils import Vector

from . import adjust as A
from . import drop
from . import mirror

# the looks of the handles: one look, one meaning
KINDS = dict(
    joint=("Joint", (1.00, 0.80, 0.15)),             # filled disc: where you (or the build) put the joint
    proposed=("Proposed: check it", (1.00, 0.80, 0.15)),          # ring with a small centre: the add-on's guess
    asked=("Click where it bends", (1.00, 0.55, 0.10)),           # empty ring with a question mark
    plug=("Attaches here", (1.00, 0.80, 0.15)),      # disc inside a second, orange ring: where the asset joins the rig
    socket=("Socket: others plug in", (0.35, 0.85, 1.00)),        # diamond
)
ASSET_COLOURS = ((0.35, 0.70, 1.00), (0.45, 0.90, 0.50), (0.85, 0.55, 1.00), (1.00, 0.55, 0.45), (0.35, 0.90, 0.85), (0.95, 0.80, 0.30), (0.65, 0.65, 1.00), (1.00, 0.60, 0.80))
NEW_COLOUR = (0.80, 0.92, 1.00)
HANDLE_PX = 8
HIT = {}          # region pointer -> [(x0, y0, x1, y1, operator, kwargs, enabled)], the whole strip as the last entry with operator None
SPOT = {}         # BFA #7405: region pointer -> where the strip stands (kept while something is dragged)
LABELS = {}       # region pointer -> [rect] of the name tags of the last draw (tests read it)
HINT = {}         # region pointer -> what the strip said last (tests read it)


def ui():
    return A.ui_scale()


# --------------------------------------------------------------------------------------------- shapes (region pixels)
def _shader():
    return gpu.shader.from_builtin('UNIFORM_COLOR')


def tris(pts, col):
    if not pts:
        return
    sh = _shader()
    sh.bind()
    sh.uniform_float("color", col)
    batch_for_shader(sh, 'TRIS', {"pos": [(p[0], p[1]) for p in pts]}).draw(sh)


def lines(pairs, col, width):
    if not pairs:
        return
    sh = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
    vp = gpu.state.viewport_get()
    sh.bind()
    sh.uniform_float("viewportSize", (vp[2], vp[3]))
    sh.uniform_float("lineWidth", width)
    sh.uniform_float("color", col)
    batch_for_shader(sh, 'LINES', {"pos": [(p[0], p[1], 0.0) for p in pairs]}).draw(sh)


def outline(pts, col, width):
    lines([q for i in range(len(pts)) for q in (pts[i], pts[(i + 1) % len(pts)])], col, width)


def fan(centre, ring, col):
    out = []
    for i in range(len(ring)):
        out += [centre, ring[i], ring[(i + 1) % len(ring)]]
    tris(out, col)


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
        pts += [(end[0] + r * math.cos(start + math.pi * i / 8), end[1] + r * math.sin(start + math.pi * i / 8)) for i in range(9)]
    return pts


def capsule(a, b, r, fill, edge=None, width=1.5):
    pts = capsule_points(a, b, r)
    fan(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), pts, fill)
    if edge is not None:
        outline(pts, edge, width)


def rounded(x0, y0, x1, y1, r, col):
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    pts = []
    for cx, cy, start in ((x1 - r, y1 - r, 0.0), (x0 + r, y1 - r, 0.5 * math.pi), (x0 + r, y0 + r, math.pi), (x1 - r, y0 + r, 1.5 * math.pi)):
        pts += [(cx + r * math.cos(start + 0.5 * math.pi * i / 5), cy + r * math.sin(start + 0.5 * math.pi * i / 5)) for i in range(6)]
    fan(((x0 + x1) / 2, (y0 + y1) / 2), pts, col)
    return pts


def text(x, y, s, size, col=(1.0, 1.0, 1.0, 1.0), centre=False, shadow=True):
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
    gpu.state.blend_set('ALPHA')          # BFA #7405: drawing text leaves blending off: every area drawn after the first name came out solid


def width_of(s, size):
    blf.size(0, size)
    return blf.dimensions(0, s)[0]


def tag(x, y, s, size, col, alpha=0.75):
    """a name tag: a small dark box with the name, a bar of the asset's colour on its left"""
    w, h, pad = width_of(s, size), size * 1.45, 5 * ui()
    rounded(x - w / 2 - pad, y - h / 2, x + w / 2 + pad, y + h / 2, 4 * ui(), (0.06, 0.06, 0.07, alpha))
    tris([(x - w / 2 - pad, y - h / 2), (x - w / 2 - pad + 3 * ui(), y - h / 2), (x - w / 2 - pad + 3 * ui(), y + h / 2), (x - w / 2 - pad, y - h / 2),
          (x - w / 2 - pad + 3 * ui(), y + h / 2), (x - w / 2 - pad, y + h / 2)], (col[0], col[1], col[2], 1.0))
    text(x, y - size * 0.36, s, size, centre=True, shadow=False)


# --------------------------------------------------------------------------------------------- where a tag or the strip can stand
def overlap(a, b):
    return max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))


def around(q, r):
    return (q[0] - r, q[1] - r, q[0] + r, q[1] + r)


def tag_size(s, size):
    return width_of(s, size) + 10 * ui(), size * 1.45


def place(spots, w, h, taken, region):
    """BFA #7405: the first of the centres `spots` where a w x h box covers nothing in `taken` and stays in the view, else the one that covers least. -> (x, y, rect)"""
    best = None
    area = bpy.context.area
    left, free = free_span(area, region)          # not under the tool shelf, the sidebar, a header or the asset shelf
    from . import wizard
    low, high = wizard.bottom(area, region), top_of(area, region)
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
        ring_ = [(cx, y1 + step + h / 2), (x1 + step + w / 2, cy), (x0 - step - w / 2, cy), (cx, y0 - step - h / 2), (x1 + step + w / 2, y1), (x0 - step - w / 2, y1),
                 (x1 + step + w / 2, y0), (x0 - step - w / 2, y0)]
        out += ring_[first:] + ring_[:first]
    return out


def project(region, rv3d, p):
    q = view3d_utils.location_3d_to_region_2d(region, rv3d, p)
    return None if q is None else (q.x, q.y)


# --------------------------------------------------------------------------------------------- what the handles and assets are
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
    """the thickness a capsule is drawn with: the asset's measured radius, but never fatter than a fifth of the bone, between 4 and 24 pixels"""
    world = min(float(p.get("radius", 0.03)), 0.2 * (b - a).length)
    px = world / max(A.px_world(region, rv3d, pos, 1.0), 1e-9)
    return max(4.0 * ui(), min(24.0 * ui(), px))


def _rig_bones(rig):
    """[(name, head, tail, selected)] in world space, every bone, hidden ones too"""
    M = rig.matrix_world
    if rig.mode == 'EDIT':
        return [(b.name, M @ b.head, M @ b.tail, b.select and b.select_head and b.select_tail) for b in rig.data.edit_bones]
    return [(b.name, M @ b.head_local, M @ b.tail_local, False) for b in rig.data.bones]


_FIT = {}          # (uid, signature) -> the stored form of the asset's bones against the segments between its joints


def live_bones(rig, p, bones):
    """BFA #7405: the built asset's own bones following its handles, by the rule the refit builds with (refit.py): each end is stored once against the chain's segments and
    evaluated again at the handles' places. -> {bone: (head, tail)} in world space"""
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
        store = _FIT[key] = {n: (R.fit_point(rest, frames, bones[n][0], length), R.fit_point(rest, frames, bones[n][1], length)) for n in names}
    _fr, frames = R.placed_frames(rest, hint, [p["pos"][n] for n in p["joint_names"]])
    return {n: (R.eval_point(frames, a), R.eval_point(frames, b)) for n, (a, b) in store.items()}


def asset_capsules(region, rv3d, rig=None):
    """[(part uid, (ax, ay), (bx, by), radius px)] of every capsule on screen: what is drawn and what a click on an asset's area hits"""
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
    if any(q.get("model") is not None for q in A.parts()):          # BFA #7394 - the limb's pieces as area fills, the rest of the character dim
        from . import flat_ui
        flat_ui.draw_adjust()


def _draw_veil(context, region, rv3d, rig):
    """BFA #7405: Blender draws the bones (the Overlays switch is the artist's); where they are shown in front, a light veil over the unselected ones lets the handles lead"""
    sp = context.space_data
    if not (sp.overlay.show_overlays and sp.overlay.show_bones and rig.show_in_front and rig.data.display_type == 'OCTAHEDRAL') or rig.mode != 'EDIT':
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
        hovered = hover[0] == 'other' and hover[1] == p["uid"]          # BFA #7405: a double click here would switch to it
        from . import entry
        if entry.disp("lines"):
            for _u, a, b, r in mine:
                capsule(a, b, r, (col[0], col[1], col[2], (0.34 if on else 0.24 if hovered else 0.14) if new else (0.30 if on else 0.22 if hovered else 0.14)),
                        (col[0], col[1], col[2], 0.95 if on else 0.80 if hovered else 0.40), (2.0 if on or hovered else 1.2) * s)


def _box_of(points, pad):
    return (min(q[0] for q in points) - pad, min(q[1] for q in points) - pad, max(q[0] for q in points) + pad, max(q[1] for q in points) + pad)


def _draw_names(region, rv3d, rig, taken):
    """BFA #7405: the assets' names, each beside its own asset and clear of every handle, of the other names and of the strip"""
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
        name = p["label"] + ("  not built" if p["kind"] == "new" else "  changed" if A.changed(p) else "")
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


def _draw_arrow(region, rv3d, p):
    for pts in A.bend_arrow(p):
        q = [project(region, rv3d, v) for v in pts]
        if None not in q:
            lines([x for a, b in zip(q, q[1:]) for x in (a, b)], (1.0, 0.45, 0.9, 0.9), 2.5 * ui())


def draw_handle(c, kind, r, alpha=1.0, selected=False, hot=False):
    s = ui()
    col = KINDS[kind][1]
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
            draw_handle(q, kind_of(p, n, asked[uid]), HANDLE_PX * s * (1.0 if on else 0.65), 1.0 if on else 0.45, (uid, n) in A.ADJ["selected"], hot == (uid, n))
    show = [hot] if hot is not None else []
    drag = editor.STATE.get("drag")
    if drag and drag.get("primary"):
        show = [drag["primary"]]
    if entry.disp("labels"):
        taken = [around(q, HANDLE_PX * s * 1.6) for _u, _n, q in pts] + list(LABELS.get(region.as_pointer(), ()))
        for uid, n, q in pts:
            if (uid, n) in show:
                p = A.part(uid)
                words = "%s: %s, %s" % (p["label"], A.friendly(n).lower(), KINDS[kind_of(p, n, asked[uid])][0].lower())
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
            tag(q[0], q[1] - 28 * s, "snaps: %s" % z["label"], 11 * s, (0.35, 0.95, 1.0))


def draw_pixel():
    from . import editor, tool, wizard, partedit
    context = bpy.context
    region, rv3d = context.region, context.region_data
    if rv3d is None:
        return
    key = region.as_pointer()
    if not tool.tool_on(context):
        HIT.pop(key, None)
        HINT.pop(key, None)
        return
    rig = context.edit_object
    gpu.state.blend_set('ALPHA')
    if wizard.active() and tool.session_here(context):
        wizard.draw(context)
    elif partedit.active() and tool.session_here(context):
        pass          # the joint editor draws itself (partedit.py)
    else:
        if rig is not None and rig.type == 'ARMATURE':
            _draw_veil(context, region, rv3d, rig)
        here = tool.session_here(context)
        if here:
            _draw_assets(region, rv3d, rig)
        active = []          # the strip keeps clear of the asset being worked on
        if here and A.current() is not None:
            uid = A.current()["uid"]
            active = [around(q, 14 * ui()) for u, _n, q in handle_points(region, rv3d) if u == uid]
            active += [_box_of((a, b), r) for u, a, b, r in asset_capsules(region, rv3d, rig) if u == uid]
        others = [around(q, 14 * ui()) for u, _n, q in handle_points(region, rv3d) if A.current() is None or u != A.current()["uid"]] if here else []
        _draw_strip(context, region, key, active, others)          # the handles come after it: one that lies under the strip stays visible and can be dragged
        if here:
            r = HINT.get(key, {}).get("rect")
            _draw_names(region, rv3d, rig, [r] if r else [])
        if tool.session_here(context):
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
        gpu.state.blend_set('NONE')
        return
    gpu.state.blend_set('ALPHA')          # BFA #7405: the wizard's drawing leaves blending off
    _draw_strip(context, region, key, wizard.covered(context) if wizard.active() else ())
    gpu.state.blend_set('NONE')


def draw_drop():
    """while an asset is dragged in Armature Edit Mode: the bones it will get, as the capsules the handle editor shows after the drop, with X-Axis Mirror both sides"""
    from . import mirror
    context = bpy.context
    region, rv3d = context.region, context.region_data
    st = drop._preview["state"]
    t = st.get("tube") or {}
    rig = context.edit_object
    if rv3d is None or rig is None or rig.type != 'ARMATURE' or st.get("kind") != "ok" or not t.get("joints"):
        return
    pts = [Vector(j[1]) for j in t["joints"]]
    sides = [(pts, 0.42)]
    if rig.data.use_mirror_x:
        centre = mirror.centre_of(rig, st["flat"]) if st.get("flat") is not None else 0.0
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
            capsule(qa, qb, max(4.0 * ui(), min(24.0 * ui(), r)), (NEW_COLOUR[0], NEW_COLOUR[1], NEW_COLOUR[2], alpha * 0.6), (NEW_COLOUR[0], NEW_COLOUR[1], NEW_COLOUR[2], alpha * 2), 1.5 * ui())
    gpu.state.blend_set('NONE')


# --------------------------------------------------------------------------------------------- the hint strip
def free_span(area, region, whole=True):
    """(left, width) of the part of the viewport that the tool shelf and the sidebar do not lie over, in region pixels"""
    left, right = 0, region.width
    for r in area.regions:
        if r.type in ('TOOLS', 'UI') and r.width > 1:
            if r.x + r.width / 2 < region.x + region.width / 2:
                left = max(left, r.x + r.width - region.x)
            else:
                right = min(right, r.x - region.x)
    if right - left > 100 or not whole:          # BFA #7405: the strip asks with whole=False: what lies under the sidebar cannot be read
        return (left, max(0, right - left))
    return (0, region.width)


def top_of(area, region):
    """the highest pixel of the viewport that no header lies over"""
    top = region.height
    for r in area.regions:
        if r.type in ('HEADER', 'TOOL_HEADER', 'ASSET_SHELF_HEADER') and r.height > 1 and r.y > region.y + region.height / 2:
            top = min(top, r.y - region.y)
    return top


def wrap(s, size, width):
    rows = [""]
    for word in s.split(" "):
        longer = (rows[-1] + " " + word) if rows[-1] else word
        if rows[-1] and width_of(longer, size) > width:
            rows.append(word)
        else:
            rows[-1] = longer
    return rows


def _draw_strip(context, region, key, keep_clear=(), rather_clear=()):
    from . import editor, hint
    c = hint.content(context)
    if c is None:
        HIT.pop(key, None)
        HINT.pop(key, None)
        return
    s = ui()
    left, free = free_span(context.area, region, whole=False)
    big, small = 13 * s, 11 * s
    pad = 10 * s
    cx = left + free / 2
    limit = min(free - 16 * s, 820 * s)
    # BFA #7405: a free span narrower than the widest button or legend entry: no strip rather than half a one (the tool shelf and tool settings keep the buttons)
    if limit < max([width_of(b["text"], small) + 20 * s for b in c.get("buttons", ())] + [width_of(KINDS[k][0], small) + 26 * s for k in c.get("legend", ())] + [80 * s]) + 2 * pad:
        HIT.pop(key, None)
        HINT.pop(key, None)
        return
    sp = context.space_data
    below = 0.0
    if sp.show_gizmo and sp.show_gizmo_navigate:          # the navigation gizmo and its buttons take the top right corner of what is free
        room = 2 * (left + free - 240 * s - cx)          # as wide as the strip may be and stay centred beside them
        if room >= 420 * s:
            limit = min(limit, room)
        else:
            below = 100 * s          # too narrow to stand beside them: under the navigation gizmo
    inner = limit - 2 * pad
    bh, gap, apart = 22 * s, 6 * s, 20 * s
    lh, sh = big * 1.4, small * 1.6
    hover = (editor.STATE.get("hover") or (None,))[0] if editor.STATE.get("hover_region") == key else None          # BFA #7405: only the view under the mouse opens
    # BFA #7405: one row (the step or question, and the buttons). The rest shows while the mouse is on the strip or a question waits; the first row never moves with it
    over_strip = hover == 'button'
    expanded = over_strip or bool(c.get("question"))
    buttons = [(b, width_of(b["text"], small) + 20 * s) for b in c.get("buttons", ())]
    bw = sum(w for _b, w in buttons) + gap * max(0, len(buttons) - 1)
    tw = width_of(c["title"], big)
    if buttons and tw + 14 * s + bw <= inner:
        head_title, button_rows, one_row, head_w, head_h = [c["title"]], [buttons], True, tw + 14 * s + bw, bh
    else:
        head_title = wrap(c["title"], big, inner)
        button_rows = [[]] if buttons else []
        for it, w in buttons:
            if button_rows[-1] and sum(x[1] for x in button_rows[-1]) + gap * len(button_rows[-1]) + w > inner:
                button_rows.append([])
            button_rows[-1].append((it, w))
        one_row = False
        head_w = max([width_of(r, big) for r in head_title] + [sum(x[1] for x in r) + gap * (len(r) - 1) for r in button_rows])
        head_h = len(head_title) * lh + len(button_rows) * (bh + 4 * s)
    body = min(inner, max(head_w, 400 * s))          # BFA #7405: the lines and the legend wrap narrow, so that the strip can also stand beside the asset
    def wrapped(lines_):          # [[(tag, text, width)]], short lines sharing a row
        rows_ = [[]]
        for tag_, line in lines_:
            for part in wrap(line, small, body):
                w = width_of(part, small)
                if rows_[-1] and sum(x[2] for x in rows_[-1]) + apart * len(rows_[-1]) + w > body:
                    rows_.append([])
                rows_[-1].append((tag_, part, w))
        return [r for r in rows_ if r]

    def legend_rows(keys):          # the legend of the handle looks
        out = [[]]
        for k in keys:
            w = width_of(KINDS[k][0], small) + 26 * s
            if out[-1] and sum(x[1] for x in out[-1]) + gap * len(out[-1]) + w > body:
                out.append([])
            out[-1].append((k, w))
        return [r for r in out if r]
    rows = wrapped(c.get("lines", ()) if expanded else [x for x in c.get("lines", ()) if x[0] == 'other' and hover == 'other'][:1])
    foot = legend_rows(c.get("legend", ()) if expanded else ())
    # its height when open: where it stands is chosen for that, so that opening it under the mouse covers nothing either
    open_h = len(wrapped(c.get("lines", ()))) * sh + len(legend_rows(c.get("legend", ()))) * (bh + 4 * s) + pad * 0.5
    open_w = min(limit, max([head_w] + [sum(x[2] for x in r) + apart * (len(r) - 1) for r in wrapped(c.get("lines", ()))]
                            + [sum(x[1] for x in r) + gap * (len(r) - 1) for r in legend_rows(c.get("legend", ()))]) + 2 * pad)          # its width open: the first row stays put
    head_h += pad
    extra_h = len(rows) * sh + len(foot) * (bh + 4 * s) + (pad * 0.5 if rows or foot else 0.0)
    width = min(limit, max([head_w] + [sum(x[2] for x in r) + apart * (len(r) - 1) for r in rows] + [sum(x[1] for x in r) + gap * (len(r) - 1) for r in foot]) + 2 * pad)
    # where: at the top centre; if that covers the asset being worked on, at a side or at the bottom
    top = top_of(context.area, region) - 6 * s - below
    from . import wizard
    bottom = wizard.bottom(context.area, region) + 10 * s
    head_box = head_w + 2 * pad          # the folded strip: what stands there all the time; opened it may reach further in, the first row stays where it is

    def within(x_, w_):
        return min(max(x_, left + w_ / 2 + 2 * s), left + free - w_ / 2 - 2 * s)
    lx, rx = left + 8 * s + head_box / 2, left + free - 8 * s - head_box / 2
    # (x, at the top, how far in from that edge): the top centre first, then its sides, the bottom, and a little further in
    spots = [(cx, True, 0.0), (lx, True, 0.0), (rx - (0 if below else 240 * s), True, 0.0), (cx, False, 0.0), (lx, False, 0.0), (rx, False, 0.0)]
    spots += [(x_, at_top_, d * s) for d in (60.0, 120.0) for at_top_ in (True, False) for x_ in (cx, lx, rx)]
    def box(spot):          # opened
        x, at_top, d = spot
        a_, b_ = within(x, head_box) - head_box / 2, within(x, head_box) + head_box / 2
        x0_, x1_ = min(a_, within(x, open_w) - open_w / 2), max(b_, within(x, open_w) + open_w / 2)
        if at_top:
            return (x0_, top - d - head_h - open_h, x1_, top - d)
        return (x0_, bottom + d, x1_, bottom + d + head_h + open_h)

    def closed(spot):
        x, at_top, d = spot
        m_ = within(x, head_box)
        if at_top:
            return (m_ - head_box / 2, top - d - head_h, m_ + head_box / 2, top - d)
        return (m_ - head_box / 2, bottom + d, m_ + head_box / 2, bottom + d + head_h)
    # BFA #7405: the view's own text at the top left (view name, statistics): two texts on top of each other cannot be read
    rather_clear = list(rather_clear)
    if sp.overlay.show_overlays and (sp.overlay.show_text or sp.overlay.show_stats):
        rather_clear.append((left, top_of(context.area, region) - (150 if sp.overlay.show_stats else 70) * s, left + 130 * s, top_of(context.area, region)))
    # the row that is always there counts first, the active asset before the others' handles; what opening it would cover counts less (handles under it stay usable)
    costs = [sum(100.0 * overlap(closed(sp_), k) + 10.0 * overlap(box(sp_), k) for k in keep_clear)
             + sum(20.0 * overlap(closed(sp_), k) + overlap(box(sp_), k) for k in rather_clear) for sp_ in spots]
    best = next((i for i, v in enumerate(costs) if not v), min(range(len(spots)), key=lambda i: costs[i]))
    old = SPOT.get(key)          # (spot, title)
    # it does not move during a drag, nor from under the mouse while it says the same thing
    n = old[0] if old is not None and old[0] < len(spots) and (editor.busy() or (over_strip and old[1] == c["title"])) else best
    SPOT[key] = (n, c["title"])
    hx, at_top, inset = spots[n]
    top, bottom = top - inset, bottom + inset
    height = head_h + extra_h
    x = within(hx, head_box)          # the first row
    xb = within(hx, max(width, head_box))          # what is below it may reach further in from a side
    x0, x1 = min(x - head_box / 2, xb - width / 2), max(x + head_box / 2, xb + width / 2)
    y0, y1 = (top - height, top) if at_top else (bottom, bottom + height)
    head_top = y1 if at_top else y0 + head_h
    under = any(x0 < q[0] < x1 and y0 < q[1] < y1 for _u, _n, q in handle_points(region, context.region_data))          # it lets the handles under it be seen
    rounded(x0, y0, x1, y1, 9 * s, (0.05, 0.05, 0.06, 0.70 if under else 0.86))          # BFA #7405: the view's own text (statistics) shone through the words
    hits = []
    title_col = (1.0, 0.85, 0.35, 1.0) if c.get("question") else (1.0, 1.0, 1.0, 1.0)

    def draw_button(bx, by, w, it):
        en = it.get("enabled", True)
        col = (0.22, 0.45, 0.75, 0.95) if it.get("primary") and en else (0.25, 0.25, 0.28, 0.95 if en else 0.45)
        rounded(bx, by, bx + w, by + bh, 5 * s, col)
        text(bx + w / 2, by + bh * 0.5 - small * 0.36, it["text"], small, (1.0, 1.0, 1.0, 1.0 if en else 0.4), centre=True, shadow=False)
        hits.append((bx, by, bx + w, by + bh, it["op"], it.get("kwargs", {}), en))
    y = head_top - pad / 2
    if one_row:
        y -= bh
        bx = x - head_w / 2
        text(bx, y + bh * 0.5 - big * 0.36, c["title"], big, title_col, shadow=False)
        bx += tw + 14 * s
        for it, w in button_rows[0]:
            draw_button(bx, y, w, it)
            bx += w + gap
    else:
        for r in head_title:
            y -= lh
            text(x, y + lh * 0.3, r, big, title_col, centre=True, shadow=False)
        for r in button_rows:
            y -= bh + 4 * s
            bx = x - (sum(v[1] for v in r) + gap * (len(r) - 1)) / 2
            for it, w in r:
                draw_button(bx, y + 2 * s, w, it)
                bx += w + gap
    y = (head_top - head_h) if at_top else y1 - pad * 0.3
    for r in rows:
        y -= sh
        bx = xb - (sum(v[2] for v in r) + apart * (len(r) - 1)) / 2
        for tag_, part, w in r:
            lit = tag_ is not None and tag_ == hover
            if lit:
                rounded(bx - 5 * s, y, bx + w + 5 * s, y + sh, 4 * s, (0.30, 0.55, 0.85, 0.65))
            text(bx, y + sh * 0.3, part, small, (1.0, 1.0, 1.0, 1.0) if lit else (0.78, 0.80, 0.84, 1.0), shadow=False)
            bx += w + apart
    for r in foot:
        y -= bh + 4 * s
        bx = xb - (sum(v[1] for v in r) + gap * (len(r) - 1)) / 2
        for k, w in r:
            draw_handle((bx + 9 * s, y + 2 * s + bh * 0.5), k, 4.5 * s)
            text(bx + 19 * s, y + 2 * s + bh * 0.5 - small * 0.36, KINDS[k][0], small, (0.70, 0.72, 0.76, 1.0), shadow=False)
            bx += w + gap
    hits.append((x0, y0, x1, y1, None, {}, False))
    HIT[key] = hits
    HINT[key] = dict(title=c["title"], lines=[line for _t, line in c.get("lines", ())], lit=hover, buttons=[b["text"] for b in c.get("buttons", ())], legend=list(c.get("legend", ())),
                     expanded=expanded, spot=n, rect=(x0, y0, x1, y1), top=top_of(context.area, region), region=(region.width, region.height), free=(left, free))


def hit(region, mouse):
    """what of the strip is under the mouse: (operator, kwargs, enabled), ('', {}, False) on the strip itself, None beside it"""
    for x0, y0, x1, y1, op, kwargs, en in HIT.get(region.as_pointer(), ()):
        if x0 <= mouse[0] <= x1 and y0 <= mouse[1] <= y1:
            return (op or "", kwargs, en)
    return None
