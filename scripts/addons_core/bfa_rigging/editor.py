# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
The handle editor of the armature asset tools, the same straight after a drop and when a built asset is adjusted again:
hover, press, drag, box select, move (G), the keys and the optional move gizmo.

No handle is an object of its own (no per-handle gizmos): every press is answered from the session as it is at that
moment, so an asset dropped a moment ago can be dragged at once. A press is answered in this order, and a press on a
handle never does anything but the handle: a double click on another asset; Move Selected; a handle of the active
asset; a piece of the active flat limb; an object of the active 3D drop; a capsule of the active asset; nothing (box
select, or pick a bone). A single click or drag works on the ACTIVE asset only: on another asset's handle, piece or area
it changes nothing; a double click there switches to that asset.
"""
import math
import time

import bpy
from bpy.props import EnumProperty, IntProperty
from bpy_extras import view3d_utils
from mathutils import Matrix, Vector
from bpy.app.translations import pgettext_rpt as rpt_

from . import session as A
from . import drop
from . import heard
from . import hint
from . import mirror
from . import overlay
from . import guided_steps as W

STATE = dict(hover=None, drag=None, box=None, busy=False, click=None)
HANDLE_PICK = 15          # px: a press this close to a handle is on the handle
ZONE_PX = 15              # px: a snap zone
DRAG_PX = 4               # px: a press that moved less is a click
FINE = 0.1                # Shift: the handle moves a tenth of what the mouse does
SOCKET_KINDS = "limb_root,leg_root,digit_root,head_root,tail_root,other"


def busy():
    return STATE["busy"]


def ui():
    return A.ui_scale()


def _making(context):
    from . import tool
    return tool.making(context)


def _session(context):
    from . import tool
    return tool.tool_on(context) and tool.session_here(context)


def _project(context, p):
    q = view3d_utils.location_3d_to_region_2d(context.region, context.region_data, p)
    return None if q is None else Vector((q.x, q.y))


def _ray(context, mouse):
    return drop.RegionView(context.region, context.region_data).ray_at((mouse[0], mouse[1]))


# --------------------------------------------------------------------------------------------- what is under the mouse
def handle_at(context, mouse):
    """(uid, name) of the handle under the mouse: the active asset's first, then the nearest"""
    best = None
    for uid, name, q in overlay.handle_points(context.region, context.region_data):
        d = math.hypot(q[0] - mouse[0], q[1] - mouse[1])
        if d <= HANDLE_PICK * ui():
            rank = (uid != A.ADJ.get("sel"), d)
            if best is None or rank < best[0]:
                best = (rank, (uid, name))
    return best[1] if best else None


def _segment_distance(p, a, b):
    ab = (b[0] - a[0], b[1] - a[1])
    l2 = ab[0] ** 2 + ab[1] ** 2
    t = 0.0 if l2 < 1e-9 else max(0.0, min(1.0, ((p[0] - a[0]) * ab[0] + (p[1] - a[1]) * ab[1]) / l2))
    return math.hypot(p[0] - a[0] - ab[0] * t, p[1] - a[1] - ab[1] * t)


def asset_at(context, mouse):
    """uid of the asset whose capsule lies under the mouse (the nearest axis wins)"""
    best = None
    for uid, a, b, r in overlay.asset_capsules(context.region, context.region_data):
        d = _segment_distance(mouse, a, b)
        if d <= r and (best is None or d < best[0]):
            best = (d, uid)
    return best[1] if best else None


def piece_at(context, mouse):
    """(uid of the flat asset a click works on, ray origin, ray direction) when a piece of a flat character waiting for
    Build lies under the mouse, else None. With an asset active it is always that one; with none, the asset that
    holds the piece."""
    new = [p for p in A.pending_new() if p.get("model") is not None]
    if not new:
        return None
    cur = A.current()
    if cur is not None and cur not in new:
        return None
    p = cur if cur is not None else new[-1]
    o, d = _ray(context, mouse)
    picks = p["model"]["F"].pick_all(o, d)
    if not picks:
        return None
    pid = picks[0][1].id
    if not any(pid in (q["model"].get("comp") or ()) or pid in q["model"]["chosen"] for q in new):
        return None
    if cur is None:
        p = next((q for q in new if pid in q["model"]["chosen"]), p)
    return p["uid"], o, d


def other_at(context, mouse, shift=False):
    """uid of ANOTHER asset than the active one whose handle, piece or area lies under the mouse: a single click leaves
    it alone, a double click switches to it. None when no asset is active (then a click picks one) or when what lies
    there is the active asset's."""
    cur = A.current()
    if cur is None:
        return None
    sel = cur["uid"]
    h = handle_at(context, mouse)          # the active asset's handles come first
    if h is not None:
        return None if h[0] == sel else h[0]
    new = [p for p in A.pending_new() if p.get("model") is not None]
    if new:
        o, d = _ray(context, mouse)
        if cur in new:
            from . import flat_ui
            uid = flat_ui.other_limb(o, d, shift)
            if uid is not None:
                return uid
            if piece_at(context, mouse) is not None:
                return None
        else:
            picks = new[0]["model"]["F"].pick_all(o, d)
            if picks:
                q = next((q for q in new if picks[0][1].id in q["model"]["chosen"]), None)
                if q is not None:
                    return q["uid"]
    a = asset_at(context, mouse)
    return a if a is not None and a != sel else None


def object_at(context, mouse):
    """the name of an object of the active 3D drop under the mouse (click: take it into the parenting or leave it
    out)"""
    p = A.current()
    if p is None or p["kind"] != "new" or p.get("model") is not None or len(p.get("objs", {})) < 2:
        return None
    o, d = _ray(context, mouse)
    hits = A.placement_hits(context.evaluated_depsgraph_get(), o, d, list(p["objs"]))
    return hits[0]["obj"].name if hits else None


def bone_at(context, mouse):
    rig = context.edit_object
    M = rig.matrix_world
    best = None
    for b in rig.data.edit_bones:
        a, c = _project(context, M @ b.head), _project(context, M @ b.tail)
        if a is None or c is None:
            continue
        d = _segment_distance(mouse, a, c)
        if d <= 9 * ui() and (best is None or d < best[0]):
            best = (d, b.name)
    return best[1] if best else None


def hover_of(context, mouse):
    """(what, which) under the mouse, for the hint's lit line and the handle's label"""
    i = overlay.button_under(context.region, mouse)
    if i is not None:
        return ('button', i)
    # nothing under the guide can be clicked: on it the mouse opens its keys and legend, on its mark nothing
    if overlay.covers(context.region, mouse):
        return ('guide', None) if overlay.over(context.region, mouse) else None
    return _hover_scene(context, mouse)


def _hover_scene(context, mouse):
    if not _session(context) or _making(context):
        return None
    other = other_at(context, mouse)
    if other is not None:
        return ('other', other)
    h = handle_at(context, mouse)
    if h is not None:
        return ('handle', h)
    a = asset_at(context, mouse)
    if piece_at(context, mouse) is not None:
        return ('piece', None)
    if object_at(context, mouse) is not None:
        return ('object', None)
    return ('asset', a) if a is not None else None


def _hovered(context, h):
    """what is under the mouse, and in which view: with several 3D Views only that one opens its guide"""
    key = context.region.as_pointer()
    if h != STATE["hover"] or key != STATE.get("hover_region"):
        if key != STATE.get("hover_region"):
            A._redraw()          # the view the mouse left folds its guide again
        STATE["hover"], STATE["hover_region"], STATE["hover_since"] = h, key, time.monotonic()
        context.region.tag_redraw()


class BFA_RIG_OT_tool_hover(bpy.types.Operator):
    """Shows what a click here would do"""
    bl_idname = "bfa_rig.tool_hover"
    bl_label = "Armature Asset Hover"
    bl_options = {'INTERNAL'}

    def invoke(self, context, event):
        if context.region_data is None:
            return {'PASS_THROUGH'}
        from . import tool
        if tool.guided_on(context):
            if W.BFA_RIG_OT_guided_hover.poll(context):
                bpy.ops.bfa_rig.guided_hover('INVOKE_DEFAULT')
            mouse = (event.mouse_region_x, event.mouse_region_y)          # a button of the guide, or the guide itself
            i = overlay.button_under(context.region, mouse)
            there = ('guide', None) if overlay.over(context.region, mouse) else None
            _hovered(context, ('button', i) if i is not None else there)
            return {'PASS_THROUGH'}
        _hovered(context, hover_of(context, (event.mouse_region_x, event.mouse_region_y)))
        return {'PASS_THROUGH'}


class BFA_RIG_OT_tool_leave(bpy.types.Operator):
    """Ends the hover when the mouse leaves the view: the view itself gets no event then, and a tooltip or the opened
    guide would stay"""
    bl_idname = "bfa_rig.tool_leave"
    bl_label = "Armature Asset Hover End"
    bl_options = {'INTERNAL'}

    @classmethod
    def poll(cls, _context):
        return STATE.get("hover") is not None

    def invoke(self, context, _event):
        key = STATE.get("hover_region")
        if context.region is None or context.region.as_pointer() != key:
            STATE["hover"] = STATE["hover_region"] = None
            overlay.redraw_views({key})
        return {'PASS_THROUGH'}


def _is_double(context, event, mouse, last="click"):
    """a second click: the event says so, or this press follows the last click soon and in the same place (simulated
    events carry no double click)"""
    if event.value == 'DOUBLE_CLICK':
        return True
    last = STATE.get(last)
    return bool(last and time.monotonic() - last[0] <= context.preferences.inputs.mouse_double_click_time / 1000.0
                and math.hypot(mouse[0] - last[1][0], mouse[1] - last[1][1]) <= 8 * ui())


# --------------------------------------------------------------------------------------------- snapping
def _zones(context, moving, primary):
    """hot snap zones of a drag: the armature's sockets, its root bone where it is offered as one, the other handles,
    the guess the leading handle started from"""
    out = []
    rig = A.rig_of()
    if rig is not None:
        for s in drop.find_sockets(context.scene, SOCKET_KINDS):
            if s["armature"] == rig.name:
                out.append(dict(key=("socket", s["bone"]), pos=Vector(s["pos"]), label=rpt_("socket %s") % s["bone"]))
        root = A.root_bone_socket(rig)
        if root is not None:
            out.append(dict(key=("root", root), pos=rig.matrix_world @ rig.data.edit_bones[root].head,
                            label=rpt_("root bone %s") % root))
    mine = {u for u, _n in moving}
    twins = {p.get("twin") for p in A.parts() if p["uid"] in mine} if mirror.on() else set()
    for p in A.parts():
        if p["uid"] in mine or p["uid"] in twins:
            continue
        for n in p["joint_names"] + p["sock_names"]:
            out.append(dict(key=("handle", p["uid"], n), pos=p["pos"][n].copy(),
                            label="%s %s" % (p["label"], A.lower_(A.shown(A.friendly(n), rpt_),
                                                                  A.shown(A.friendly(n), str)))))
    p = A.part(primary[0])
    if p["kind"] == "new" and primary[1] in p["moved"]:
        out.append(dict(key=("guess",), pos=p["pos0"][primary[1]].copy(), label=rpt_("proposed place")))
    return out


def _increment(context, at):
    """the step of the view at this depth: 1, 0.1, 0.01 ... m, the one nearest to 25 px"""
    w = A.px_world(context.region, context.region_data, at, 25.0)
    return 10.0 ** round(math.log10(max(w, 1e-6)))


def scene_snap(context, mouse, start, at, fine):
    """the scene's own snap settings (the elements of the snap popover) applied to a handle -> (position, word)"""
    els = context.scene.tool_settings.snap_elements_base
    o, d = _ray(context, mouse)
    dg = context.evaluated_depsgraph_get()
    ok, loc, _nrm, face, obj, matrix = context.scene.ray_cast(dg, o, d)
    if ok and els & {'VERTEX', 'EDGE', 'EDGE_MIDPOINT', 'FACE_MIDPOINT', 'EDGE_PERPENDICULAR'}:
        me = obj.evaluated_get(dg).data
        if face < len(me.polygons):
            co = [matrix @ me.vertices[i].co for i in me.polygons[face].vertices]
            sides = list(zip(co, co[1:] + co[:1]))
            cands = []
            if 'VERTEX' in els:
                cands += [(q, rpt_("vertex")) for q in co]
            if 'EDGE_MIDPOINT' in els:
                cands += [((a + b) / 2, rpt_("edge middle")) for a, b in sides]
            if els & {'EDGE', 'EDGE_PERPENDICULAR'}:
                for a, b in sides:
                    ab = b - a
                    t = max(0.0, min(1.0, (loc - a).dot(ab) / max(ab.length_squared, 1e-12)))
                    cands.append((a + ab * t, rpt_("edge")))
            if 'FACE_MIDPOINT' in els:
                cands.append((sum(co, Vector()) / len(co), rpt_("face middle")))
            best = None
            for q, word in cands:
                s = _project(context, q)
                if s is not None:
                    dist = (s - Vector(mouse)).length
                    if dist <= 22 * ui() and (best is None or dist < best[0]):
                        best = (dist, q, word)
            if best:
                return best[1], best[2]
    if ok and 'VOLUME' in els:
        hits = A.placement_hits(dg, o, d, [obj.name])
        mid = A.middle_of_hits(hits, 2.0 * context.window_manager.bfa_rig_max_radius)
        if mid is not None:
            return mid, rpt_("middle of the volume")
    if ok and 'FACE' in els:
        return loc, rpt_("surface")
    if els & {'INCREMENT', 'GRID'}:
        step = _increment(context, at) * (0.1 if fine else 1.0)
        if 'GRID' in els:
            return Vector(tuple(round(x / step) * step for x in at)), rpt_("grid %g m") % step
        return start + Vector(tuple(round(x / step) * step for x in (at - start))), rpt_("steps of %g m") % step
    return at, ""


# --------------------------------------------------------------------------------------------- the gesture
class _Drag:
    """a move of the selected handles, by a press-drag (the handle under the mouse leads) or by G"""

    def start_drag(self, context, mouse, primary, keys, press=None):
        p = A.part(primary[0])
        self.primary = primary
        self.starts = {k: A.part(k[0])["pos"][k[1]].copy() for k in keys}
        at = Vector(press if press is not None else mouse)
        s = _project(context, self.starts[primary])
        self.offset = (s if s is not None else at) - at
        self.virtual = at.copy()
        self.last = at.copy()
        self.plane = None
        if p.get("model") is not None:
            self.plane = Vector(p["model"]["F"].n)
        elif p.get("flat_plane") is not None:          # built flat: stays on its plane
            self.plane = Vector(p["flat_plane"]).normalized()
        self.axis = None
        A.push_history()
        self.zones = _zones(context, list(keys), primary)
        STATE["drag"] = dict(primary=primary, zones=self.zones, lit=None, snapped="")

    def move_to(self, context, event):
        mouse = Vector((event.mouse_region_x, event.mouse_region_y))
        delta = mouse - self.last
        self.last = mouse
        self.virtual += delta * (FINE if event.shift else 1.0)
        start = self.starts[self.primary]
        target = self.virtual + self.offset
        p = A.part(self.primary[0])
        lit, word = None, ""
        if self.plane is not None:
            o, d = _ray(context, target)
            k = d.dot(self.plane)
            at = o + d * ((start - o).dot(self.plane) / k) if abs(k) > 1e-6 else start.copy()
        else:
            at = view3d_utils.region_2d_to_location_3d(context.region, context.region_data, target, start)
        if self.axis is not None:
            o, d = _ray(context, target)
            a = Vector([1.0 if i == self.axis else 0.0 for i in range(3)])
            w = start - o
            b = a.dot(d)
            den = 1.0 - b * b
            at = start + a * ((b * d.dot(w) - a.dot(w)) / den) if den > 1e-6 else start.copy()
        # the tool's Snap toggle, inverted while Ctrl is held (as the program's own snapping is). Off: the handle moves
        # freely, also beside a socket or a joint. On: the program's snap settings where its magnet is on, else the
        # sockets, joints and the middle of the mesh
        snap = context.scene.bfa_rig_snap != event.ctrl
        program = snap and context.scene.tool_settings.use_snap
        if self.axis is not None:
            if program or snap and event.ctrl:
                step = _increment(context, at)
                at = start + Vector(tuple(round(x / step) * step for x in (at - start)))
        elif program:
            at, word = scene_snap(context, tuple(target), start, at, event.shift)
        elif snap:
            best = ZONE_PX * ui()
            for z in self.zones:          # the nearest one; of two at the same place the first
                q = _project(context, z["pos"])
                far = (q - target).length if q is not None else math.inf
                if far < best or lit is None and far == best:
                    at, lit, word, best = z["pos"].copy(), z["key"], z["label"], far
            if (lit is None and self.plane is None and not event.shift and p["kind"] == "new"
                    and context.window_manager.bfa_rig_adj_snap and A.ADJ.get("snap")):
                c = A.snap_to_middle(context, context.region, context.region_data, tuple(target), A.ADJ["snap"],
                                     2.0 * context.window_manager.bfa_rig_max_radius)
                if c is not None:
                    at, word = c, rpt_("middle of the mesh")
        shift = at - start
        for key, s in self.starts.items():
            A.move_anchor(key[0], key[1], s + shift)
        STATE["drag"].update(lit=lit, snapped=word, zones=self.zones if snap else [])
        ws = context.workspace
        if ws is not None:
            joint = A.friendly(self.primary[1])
            words = rpt_("%s %s: %.3f m") % (p["label"], A.lower_(A.shown(joint, rpt_), A.shown(joint, str)),
                                             shift.length)
            if word:
                words += "    " + rpt_("snapped to %s") % word
            words += "    " + rpt_("Shift: fine")
            words += "    " + hint.ctrl_words(context)
            if self.grab:
                words += "    " + rpt_("X/Y/Z: axis")
            ws.status_text_set(words)
        context.region.tag_redraw()

    def finish(self, context, cancel):
        if cancel:
            A.history_undo()
            if A.ADJ.get("redo"):
                A.ADJ["redo"].pop()
        elif all((A.part(k[0])["pos"][k[1]] - s).length < 1e-6 for k, s in self.starts.items()):
            A.drop_history()
        STATE["drag"] = None

    def cancel(self, _context):
        """the program ends the gesture (another file is opened): left busy, the tool would wait for its end for
        good"""
        STATE.update(drag=None, box=None, busy=False)


class BFA_RIG_OT_tool_press(_Drag, bpy.types.Operator):
    """Armature Asset: drag a handle, click an asset or a piece"""
    bl_idname = "bfa_rig.tool_press"
    bl_label = "Armature Asset"
    bl_options = {'INTERNAL'}
    grab = False

    def invoke(self, context, event):
        if context.region_data is None or context.region.type != 'WINDOW':
            return {'PASS_THROUGH'}
        mouse = (event.mouse_region_x, event.mouse_region_y)
        # a button of the guide; anywhere else on the guide the press is taken and does nothing, so that the view
        # under it is not clicked (no deselecting, no box select)
        if overlay.button_under(context.region, mouse) is not None:
            # a double click is one click: a second Remove would take the next asset, and after a question came up the
            # buttons are others
            if _is_double(context, event, mouse, "button_click"):
                return {'FINISHED'}
            bpy.ops.bfa_rig.guide_press('INVOKE_DEFAULT')
            return {'FINISHED'}
        if overlay.covers(context.region, mouse):
            return {'FINISHED'}
        from . import tool
        if tool.guided_on(context) and tool.session_here(context):
            if W.BFA_RIG_OT_guided_pick.poll(context):
                bpy.ops.bfa_rig.guided_pick('INVOKE_DEFAULT', socket=event.shift)
            return {'FINISHED'}
        if tool.details_on(context) and tool.session_here(context):
            if bpy.ops.bfa_rig.asset_pick.poll():
                return {'PASS_THROUGH'} if 'PASS_THROUGH' in bpy.ops.bfa_rig.asset_pick('INVOKE_DEFAULT') else {
                    'FINISHED'}
            return {'PASS_THROUGH'}
        if event.alt or not tool.session_here(context):
            return {'PASS_THROUGH'}
        self.press = mouse
        self.shift0 = event.shift
        self.moving = False
        sel = A.ADJ.get("selected", set())
        other = other_at(context, mouse, event.shift)
        h = handle_at(context, mouse)
        if h is not None and A.current() is not None and h[0] != A.ADJ.get("sel"):
            h = None          # another asset's handle: not for a single click or drag
        if other is not None and _is_double(context, event, mouse):
            STATE["click"], STATE["hover"] = None, None
            A.select(other)
            self.report({'INFO'}, rpt_("%s is the active asset") % A.part(other)["label"])
            A._redraw()
            return {'FINISHED'}
        if context.window_manager.bfa_rig_adj_mode == 'MOVE' and sel and not event.shift:
            self.primary_key = h if h in sel else sorted(sel)[0]
            self.keys = set(sel)
            self.act = ('move',)
        elif h is not None:          # a press on a handle is the handle's, whatever lies under it
            if not event.shift:
                if h not in sel:
                    A.ADJ["selected"] = {h}
                if A.ADJ.get("sel") != h[0]:
                    A.select(h[0], keep_handles=True)
            self.primary_key = h
            self.keys = set(A.ADJ["selected"]) | {h}
            self.act = ('handle',)
        elif other is not None:
            self.act = ('other', other)
        else:
            uid = asset_at(context, mouse)
            piece = piece_at(context, mouse)
            obj = object_at(context, mouse)
            if piece is not None:
                self.act = ('piece',) + piece
            elif obj is not None:
                self.act = ('object', obj)
            elif uid is not None:
                self.act = ('asset', uid)
            else:
                self.act = ('empty',)
        context.region.tag_redraw()
        context.window_manager.modal_handler_add(self)
        STATE["busy"] = True
        return {'RUNNING_MODAL'}

    def _click(self, context):
        kind = self.act[0]
        if kind == 'handle':
            if self.shift0:
                A.ADJ["selected"] ^= {self.primary_key}
            else:
                A.ADJ["selected"] = {self.primary_key}
            A.select(self.primary_key[0], keep_handles=True)
            uid, name = self.primary_key
            p = A.part(uid)
            # a click on the ring of a question keeps the joint where it was read
            if not self.shift0 and name in overlay.asked_of(p):
                A.push_history()
                p["moved"].add(name)
                A.sync_part(p)
                self.report({'INFO'}, rpt_("%s kept where it is") % A.shown(A.friendly(name), rpt_))
        elif kind == 'asset':
            A.select(self.act[1])          # no asset was active, or it is the active one
        elif kind == 'other':          # a single click never switches
            if not overlay.shown():          # the guide's line says the same
                self.report({'INFO'}, rpt_("Double-click to switch to %s") % A.part(self.act[1])["label"])
        elif kind == 'piece':
            from . import flat_ui
            uid, o, d = self.act[1:]
            if A.ADJ.get("sel") != uid:
                A.select(uid)
            msg = flat_ui.click(context, o, d, shift=self.shift0)
            if msg:
                self.report({'INFO'}, msg[0].upper() + msg[1:])
        elif kind == 'object':
            p = A.current()
            name = self.act[1]
            A.push_history()
            p["objs"][name] = not p["objs"][name]
            # clicked out: its loose pieces stay too
            p["out"] = [n for n in p.get("out", []) if n != name] + ([] if p["objs"][name] else [name])
            p["parent"] = any(p["objs"].values())
            words = rpt_("%s will follow the bones") if p["objs"][name] else rpt_("%s is left out")
            self.report({'INFO'}, words % name)
        elif kind == 'empty':
            rig = context.edit_object
            name = bone_at(context, self.press)
            if not self.shift0:
                for b in rig.data.edit_bones:
                    b.select = b.select_head = b.select_tail = False
                A.ADJ["selected"] = set()
            if name is not None:
                b = rig.data.edit_bones[name]
                b.select = b.select_head = b.select_tail = True
                rig.data.edit_bones.active = b
                coll = A._asset_of_active_bone(rig)
                p = next((q for q in A.parts() if q.get("coll") == coll), None)
                if coll is None:
                    A.select(None)          # a hand-made bone: no asset is active
                elif p is not None and (A.current() is None or A.current() is p):
                    A.select(p["uid"])

    def _box(self, context, event):
        x0, y0 = self.press
        x1, y1 = event.mouse_region_x, event.mouse_region_y
        STATE["box"] = (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1), context.region.as_pointer())

    def _box_select(self, context):
        x0, y0, x1, y1 = STATE["box"][:4]
        cur = A.current()          # a drag works on the active asset only
        inside = {(u, n) for u, n, q in overlay.handle_points(context.region, context.region_data)
                  if x0 <= q[0] <= x1 and y0 <= q[1] <= y1 and (cur is None or u == cur["uid"])}
        A.ADJ["selected"] = (set(A.ADJ["selected"]) if self.shift0 else set()) | inside
        if inside and A.ADJ.get("sel") not in {u for u, _n in inside}:
            A.select(sorted(inside)[0][0], keep_handles=True)

    def _end(self, context):
        STATE["busy"] = False
        STATE["box"] = None
        from . import tool
        tool.status(context.workspace)
        if context.region is not None:
            context.region.tag_redraw()

    def modal(self, context, event):
        try:
            return self._modal(context, event)
        except Exception as ex:
            import traceback
            traceback.print_exc()
            STATE["drag"] = None
            self._end(context)
            self.report({'ERROR'}, rpt_("Armature Asset: %s") % ex)
            return {'CANCELLED'}

    def _modal(self, context, event):
        kind = self.act[0]
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            if self.moving and kind in ('handle', 'move'):
                self.finish(context, True)
            self._end(context)
            return {'CANCELLED'}
        if event.type == 'MOUSEMOVE':
            mouse = (event.mouse_region_x, event.mouse_region_y)
            if not self.moving and math.hypot(mouse[0] - self.press[0], mouse[1] - self.press[1]) > DRAG_PX * ui():
                self.moving = True
                if kind in ('handle', 'move'):
                    self.start_drag(context, mouse, self.primary_key, self.keys, press=self.press)
                elif kind != 'empty':
                    self.act = ('empty',)
                    kind = 'empty'
            if self.moving:
                if kind in ('handle', 'move'):
                    self.move_to(context, event)
                else:
                    self._box(context, event)
                    context.region.tag_redraw()
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            if not self.moving:
                STATE["click"] = (time.monotonic(), self.press)
                self._click(context)
            elif kind in ('handle', 'move'):
                self.finish(context, False)
            else:
                self._box_select(context)
            self._end(context)
            A._redraw()
            return {'FINISHED'}
        return {'RUNNING_MODAL'}


class BFA_RIG_OT_tool_grab(_Drag, bpy.types.Operator):
    """Move the selected handles with the mouse. X, Y, Z: along one axis. Click or Enter confirms, Esc cancels"""
    bl_idname = "bfa_rig.tool_grab"
    bl_label = "Move Handles"
    bl_options = {'INTERNAL'}
    grab = True
    axis_from: IntProperty(default=-1, options={'HIDDEN', 'SKIP_SAVE'})          # the optional gizmo: drag one arrow

    def invoke(self, context, event):
        if not _session(context) or _making(context) or context.region_data is None or not A.ADJ.get("selected"):
            return {'PASS_THROUGH'}
        keys = set(A.ADJ["selected"])
        primary = sorted(keys, key=lambda k: (k[0] != A.ADJ.get("sel"), k))[0]
        mouse = (event.mouse_region_x, event.mouse_region_y)
        self.start_drag(context, mouse, primary, keys)
        self.release = False
        if self.axis_from >= 0:
            self.axis, self.release = self.axis_from, True
        STATE["busy"] = True
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def _done(self, context, cancel):
        self.finish(context, cancel)
        STATE["busy"] = False
        from . import tool
        tool.status(context.workspace)
        A._redraw()

    def modal(self, context, event):
        if event.type == 'MOUSEMOVE' or event.type in {'LEFT_SHIFT', 'RIGHT_SHIFT', 'LEFT_CTRL', 'RIGHT_CTRL'}:
            self.move_to(context, event)
        elif event.type in {'X', 'Y', 'Z'} and event.value == 'PRESS':
            k = "XYZ".index(event.type)
            self.axis = None if self.axis == k else k
            self.move_to(context, event)
        elif ((event.type == 'LEFTMOUSE' and event.value == ('RELEASE' if self.release else 'PRESS'))
              or (event.type in {'RET', 'NUMPAD_ENTER'} and event.value == 'PRESS')):
            self._done(context, False)
            return {'FINISHED'}
        elif event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            self._done(context, True)
            return {'CANCELLED'}
        elif event.type in {'MIDDLEMOUSE', 'WHEELUPMOUSE', 'WHEELDOWNMOUSE'}:
            return {'PASS_THROUGH'}
        return {'RUNNING_MODAL'}


# --------------------------------------------------------------------------------------------- keys
class BFA_RIG_OT_tool_key(bpy.types.Operator):
    """The keys of the two armature asset tools"""
    bl_idname = "bfa_rig.tool_key"
    bl_label = "Armature Asset Key"
    bl_options = {'INTERNAL'}
    action: EnumProperty(items=[(k, k.title(), "") for k in ('ENTER', 'ESC', 'BACK', 'REMOVE', 'FLIP', 'UNDO', 'REDO')],
                         options={'SKIP_SAVE'})

    def invoke(self, context, event):
        return self.execute(context)

    def execute(self, context):
        from . import tool
        a = self.action
        # Edit Asset for bones that are one, else Start
        if tool.make_on(context) and not tool.making(context) and a == 'ENTER':
            from . import states
            fn = bpy.ops.bfa_rig.asset_edit if states.selected_entry(context) else bpy.ops.bfa_rig.make_asset
            if not fn.poll():
                return {'PASS_THROUGH'}
            fn('INVOKE_DEFAULT')
            return {'FINISHED'}
        if not tool.tool_on(context) or not tool.session_here(context):
            return {'PASS_THROUGH'}

        def run(name, **kw):
            fn = getattr(bpy.ops.bfa_rig, name)
            if not fn.poll():
                return {'PASS_THROUGH'}
            fn('INVOKE_DEFAULT', **kw)
            return {'FINISHED'}
        if tool.guided_on(context):
            # a bone was moved or deleted by hand during the steps: Ctrl+Z is for that first
            if a == 'UNDO' and W.bones_now() != W.WZ["bones"]:
                return {'PASS_THROUGH'}
            if a in ('UNDO', 'BACK'):
                return run("guided_step", action='BACK')
            if a == 'ENTER':
                return run("guided_step", action='NEXT')
            if a == 'ESC':
                return run("guided_leave")
            return {'FINISHED'} if a == 'REDO' else {'PASS_THROUGH'}
        if tool.details_on(context):
            names = dict(ENTER="asset_done", ESC="asset_cancel", REMOVE="asset_remove_joint", UNDO="asset_undo",
                         REDO="asset_redo")
            name = names.get(a)
            if name is None:
                return {'PASS_THROUGH'}
            done = run(name)
            return {'FINISHED'} if a in ('UNDO', 'REDO') else done
        if a == 'UNDO':          # while the handles have their own history the file is not undone underneath
            return run("build_undo") if A.ADJ.get("undo") else {'PASS_THROUGH'}
        if a == 'REDO':
            return run("build_redo") if A.ADJ.get("redo") else {'PASS_THROUGH'}
        if a == 'ENTER':
            return run("build_apply", parents='ASK') if A.pending() else {'PASS_THROUGH'}
        # Esc cancels a running drag (the drag's own modal), else nothing: it never drops the waiting assets. In a Test
        # Drop everything is for trying only, and Esc leads back
        if a == 'ESC':
            from . import testdrop
            if testdrop.info(context.edit_object) is not None:
                return run("test_back")
            return {'FINISHED'}
        if a == 'REMOVE':
            return run("asset_remove") if A.current() is not None else {'PASS_THROUGH'}
        if a == 'FLIP':
            p = A.current()
            return run("build_flip") if p is not None and p["kind"] == "new" else {'PASS_THROUGH'}
        return {'PASS_THROUGH'}


# ------------------------------------------------------------------------------------------- the guide's buttons
class BFA_RIG_OT_guide_press(bpy.types.Operator):
    """a button of the guide, as a button of the interface: down while held, its operator runs when the mouse is let go
    on it, not when dragged off"""
    bl_idname = "bfa_rig.guide_press"
    bl_label = "Armature Asset Guide Button"
    bl_options = {'INTERNAL'}

    def invoke(self, context, event):
        self.index = overlay.button_under(context.region, (event.mouse_region_x, event.mouse_region_y))
        if self.index is None:
            return {'CANCELLED'}
        self.item = overlay.HIT[context.region.as_pointer()][self.index][4:]
        if not self.item[2]:          # greyed: takes the click, does nothing
            return {'FINISHED'}
        overlay.PRESS[context.region.as_pointer()] = self.index
        _hovered(context, ('button', self.index))
        context.window_manager.modal_handler_add(self)
        context.region.tag_redraw()
        return {'RUNNING_MODAL'}

    def _on_it(self, context, event):
        region = context.region
        return overlay.button_under(region, (event.mouse_x - region.x, event.mouse_y - region.y)) == self.index

    def _let_go(self, context):
        overlay.PRESS.pop(context.region.as_pointer(), None)
        context.region.tag_redraw()

    def cancel(self, context):
        overlay.PRESS.clear()

    def modal(self, context, event):
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            self._let_go(context)
            return {'CANCELLED'}
        if event.type == 'MOUSEMOVE':
            _hovered(context, ('button', self.index) if self._on_it(context, event) else None)
            return {'RUNNING_MODAL'}
        if event.type != 'LEFTMOUSE' or event.value != 'RELEASE':
            return {'RUNNING_MODAL'}
        on = self._on_it(context, event)
        self._let_go(context)
        if not on:
            return {'CANCELLED'}
        op, kwargs, _enabled = self.item
        mod, name = op.split(".")
        fn = getattr(getattr(bpy.ops, mod), name)
        heard.SAID.clear()
        try:
            if fn.poll():
                fn('INVOKE_DEFAULT', True, **kwargs)
        except RuntimeError as ex:
            if not heard.SAID:
                self.report({'WARNING'}, str(ex))
        for kind, words in heard.SAID:
            self.report(kind, words)
        heard.SAID.clear()
        STATE["button_click"] = (time.monotonic(), (event.mouse_region_x, event.mouse_region_y))
        return {'FINISHED'}


# --------------------------------------------------------------------------- the optional move gizmo, off by default
class BFA_RIG_GGT_move(bpy.types.GizmoGroup):
    bl_idname = "BFA_RIG_GGT_move"
    bl_label = "Armature Asset move gizmo"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'WINDOW'
    bl_options = {'3D', 'PERSISTENT'}

    @classmethod
    def poll(cls, context):
        if not context.window_manager.bfa_rig_adj_gizmo or not A.ADJ.get("selected"):
            return False
        return _session(context) and not _making(context)

    def setup(self, context):
        for k in range(3):
            gz = self.gizmos.new("GIZMO_GT_arrow_3d")
            gz.color = ((1.0, 0.2, 0.32), (0.55, 0.86, 0.0), (0.16, 0.56, 1.0))[k]
            gz.alpha, gz.color_highlight, gz.alpha_highlight = 0.9, (1.0, 1.0, 1.0), 1.0
            gz.line_width = 3.0
            gz.target_set_operator("bfa_rig.tool_grab").axis_from = k

    def draw_prepare(self, context):
        sel = [k for k in A.ADJ.get("selected", ()) if A.part(k[0]) is not None]
        if not sel:
            return
        mid = sum((A.part(u)["pos"][n] for u, n in sel), Vector()) / len(sel)
        rot = (Matrix.Rotation(math.pi / 2, 4, 'Y'), Matrix.Rotation(-math.pi / 2, 4, 'X'), Matrix.Identity(4))
        for gz, r in zip(self.gizmos, rot):
            gz.matrix_basis = Matrix.Translation(mid) @ r


classes = (BFA_RIG_OT_tool_hover, BFA_RIG_OT_tool_leave, BFA_RIG_OT_tool_press, BFA_RIG_OT_tool_grab,
           BFA_RIG_OT_tool_key, BFA_RIG_OT_guide_press, BFA_RIG_GGT_move)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    STATE.update(hover=None, drag=None, box=None, busy=False, click=None)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
