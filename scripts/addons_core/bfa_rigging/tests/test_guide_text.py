# SPDX-FileCopyrightText: 2026 Bforartists Authors
#
# SPDX-License-Identifier: GPL-2.0-or-later

"""
The guide at the bottom of the view (#7201). Guards: what it says and which buttons it has in every state of the Build
Rig from Assets tool, plural forms, that every word is translatable, how its row shrinks and wraps in a narrow view,
its contrast in every shipped theme, the pass counting of its gizmos, the fade ending, its Overlays switch, where it
stands, and that a press on it is its own and acts once. Drawing and the look need a window.

    bforartists -b --factory-startup --python-exit-code 1 --python test_guide_text.py
"""

import glob
import os
import sys
import types

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit_tool as kit
from kit_tool import A, check, section

import bpy
from mathutils import Vector

from bfa_rigging import tool_ui, editor, entry, hint, overlay, tool


def view3d():
    """a context override of the 3D View, as the drawing has it"""
    window = bpy.context.window_manager.windows[0]
    area = max((a for a in window.screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.width)
    region = next(r for r in area.regions if r.type == 'WINDOW')
    return bpy.context.temp_override(window=window, area=area, region=region)


def scene():
    kit.open_body3d()
    return kit.new_armature()


def words():
    return hint.content(bpy.context)


def ops(c):
    return [b["op"].split(".")[1] for b in c["buttons"]]


def texts(c):
    return [b["text"] for b in c["buttons"]]


def known_buttons(c):
    """every button has its icon gizmos, else it is drawn without one"""
    keys = {(op, tuple(sorted(kw.items()))) for op, _icon, kw in overlay.BUTTONS}
    return all((b["op"], tuple(sorted(b["kwargs"].items()))) in keys for b in c["buttons"])


def said(tag, c, state, nxt, buttons):
    ok = c["state"] == state and c["next"] == nxt and texts(c) == buttons and known_buttons(c)
    check(tag, ok, state=c["state"], next=c["next"], buttons=texts(c))


def add(kind, side=None):
    return kit.add(kind, side)


DRAG = "Drag an asset from the shelf onto your model"
MORE = "Drag another asset, adjust handles, or Build"


@section
def states_waiting():
    scene()
    c = words()
    said("nothing dropped: says to drag, no buttons", c, "no assets on it yet", DRAG, [])
    check("nothing dropped: the title names the rig", c["title"] == "Rig 'Armature': no assets on it yet",
          title=c["title"])

    add("leg", "L")
    c = words()
    said("one waiting: singular, Build, Cancel, Remove", c, "1 asset waiting", MORE, ["Build", "Cancel", "Remove"])
    keys = c["lines"][-1][1]
    check("one waiting: the keys line names the active asset",
          "X: remove Leg.L" in keys and "Enter: Build" in keys and "F: flip root end" in keys, keys=keys)
    check("one waiting: the drag keys are a line of their own",
          c["lines"][0] == ('handle', "Drag a handle to move a joint (Shift: fine, Ctrl: snap off, G: move the "
                            "selected)"), line=c["lines"][0])
    check("one waiting: how it is bound is said once",
          [t for _k, t in c["lines"] if t and t.startswith("Build binds")] != [], lines=c["lines"])
    bpy.context.scene.bfa_rig_snap = False
    check("Snap off: the drag line says Ctrl turns it on", "Ctrl: snap," in words()["lines"][0][1])
    bpy.context.scene.bfa_rig_snap = True

    add("arm", "L")
    c = words()
    said("two waiting: plural, the counts on the buttons", c, "2 assets waiting", MORE,
         ["Build 2", "Cancel All", "Remove"])
    check("two waiting: the other one is offered by double click",
          any(k == 'other' and t == "Double-click another asset to switch to it" for k, t in c["lines"]))

    add("spine")
    c = words()
    said("three waiting", c, "3 assets waiting", MORE, ["Build 3", "Cancel All", "Remove"])

    A.select(A.parts()[0]["uid"])
    keys = words()["lines"][-1][1]
    check("one selected: its name is in the keys", "X: remove Leg.L" in keys, keys=keys)
    check("one selected: the title is the rig and the count, not a list",
          words()["name"] == "Rig 'Armature'" and words()["state"] == "3 assets waiting")


@section
def states_built():
    scene()
    add("leg", "L")
    kit.build_all()
    kit.back_to_edit()
    A.select(A.parts()[0]["uid"])
    c = words()
    said("built and selected: only Remove", c, "1 asset built",
         "Drag another asset, or a handle of Leg.L to adjust it", ["Remove"])
    check("built and selected: the short form for a narrow view", c["short"] == "Drag another asset, or a handle")
    check("built: no Build in the keys", "Enter" not in c["lines"][-1][1], keys=c["lines"][-1][1])

    A.select(None)
    c = words()
    said("built, none active: click one", c, "1 asset built", "Drag another asset, or click one to work on it", [])

    A.select(A.parts()[0]["uid"])
    p = A.current()
    name = p["joint_names"][1]
    p["pos"][name] = p["pos"][name] + Vector((0.02, 0, 0))
    p["moved"] = set(p["moved"]) | {name}
    c = words()
    said("a built joint moved: Apply", c, "adjusting Leg.L", "Drag more handles, then Apply",
         ["Apply", "Cancel", "Remove"])
    check("a built joint moved: Enter applies", "Enter: Apply" in c["lines"][-1][1], keys=c["lines"][-1][1])

    add("arm", "L")
    c = words()
    check("waiting beside a built one and a moved one: the Build count has both",
          c["state"] == "1 asset waiting" and texts(c)[0] == "Build 2", state=c["state"], buttons=texts(c))

    scene()
    add("leg", "L")
    add("arm", "L")
    kit.build_all()
    kit.back_to_edit()
    A.select(None)
    check("two built: plural", words()["state"] == "2 assets built", state=words()["state"])


@section
def mirrored_and_socket():
    rig = scene()
    rig.data.use_mirror_x = True
    add("arm", "L")
    c = words()
    said("mirrored pair: two wait", c, "2 assets waiting", MORE, ["Build 2", "Cancel All", "Remove"])
    check("mirrored pair: nothing about a missing side",
          not any(t and "has no other side" in t for _k, t in c["lines"]))

    rig = scene()
    add("arm", "L")
    rig.data.use_mirror_x = True
    check("X-Axis Mirror on, one side only: says how to add the other",
          any(t == "Arm.L has no other side: Mirror to Other Side adds one" for _k, t in words()["lines"]),
          lines=words()["lines"])

    rig = scene()
    lo, hi = kit.bounds()
    d = kit.definition("spine")
    st = kit.state(d, "spine", Vector((0, lo[1] - 20, lo[2] + 0.6 * (hi[2] - lo[2]))), Vector((0, 1, 0)), sockets=[])
    st["attach"] = None
    kit.drop.prepare_build(bpy.context, st)
    A.add_new(bpy.context, st, d)
    spine = A.parts()[0]
    d = kit.definition("leg")
    rig.update_from_editmode()
    socks = A.waiting_sockets(rig, d["plug"])
    sock = next(n for n in sorted(spine["sock_names"]) if "hip" in n and n.endswith("_L"))
    st = kit.state(d, "leg", spine["pos"][sock] + Vector((0, -20, 0)), Vector((0, 1, 0)), sockets=socks)
    st["attach"] = None
    kit.drop.prepare_build(bpy.context, st)
    leg, _note = A.add_new(bpy.context, st, d)
    A.select(leg["uid"])
    c = words()
    check("plugged into a socket: said in the title and as the attachment",
          "attached to" in c["attach"] and c["attach"] in c["title"], title=c["title"])


@section
def other_states():
    scene()
    add("leg", "L")
    A.ADJ["parts"][0]["skin"] = False
    c = words()
    check("not bound: the line says bones only",
          any(t and t.startswith("Build parents the pieces, no weights") for _k, t in c["lines"]), lines=c["lines"])
    kit.build_all()
    kit.back_to_edit()
    check("not bound, built: says built", words()["state"] == "1 asset built", state=words()["state"])

    scene()
    add("leg", "L")
    bpy.data.objects.remove(kit.body())
    c = words()
    check("mesh missing: still says what waits, Build stays", c["state"] == "1 asset waiting" and
          texts(c) == ["Build", "Cancel", "Remove"], state=c["state"], buttons=texts(c))

    rig = scene()
    add("leg", "L")
    add("arm", "L")
    A.ADJ["parts"][-1]["guess_kind"] = "default"
    A.ADJ["parts"][-1]["skin"] = True
    check("no limb found: a warning line, never silently",
          words()["alert"] == "No limb found here: place the joints. Build binds the mesh", alert=words()["alert"])
    A.ADJ["parts"][-1]["skin"] = False
    check("no limb found, not bound", words()["alert"].endswith("Build makes bones only"), alert=words()["alert"])

    scene()
    add("leg", "L")
    A.ADJ["parts"][0]["bias_note"] = "turned over: the foot was at the top"
    check("turned over: check the joints", words()["alert"].startswith("Check the joints of Leg.L, then Build ("),
          alert=words()["alert"])

    # another armature while assets wait on the first
    rig = scene()
    add("leg", "L")
    first = rig.name
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.armature_add(location=(2, 0, 0))
    bpy.ops.object.mode_set(mode='EDIT')
    A.ADJ["rig"] = first
    tool.activate(bpy.context)
    c = hint.content(bpy.context)
    if not tool.session_here(bpy.context):
        check("another armature: one waits there, Go to and Cancel", c["state"] == "1 asset waiting for Build"
              and c["next"] == "Go there, or Cancel it" and texts(c) == ["Go to %s" % first, "Cancel"]
              and known_buttons(c), state=c["state"], next=c["next"], buttons=texts(c))
        check("another armature: only Cancel gives up what waits there",
              [b["kwargs"] for b in c["buttons"]] == [{}, dict(cancel=True)], b=[b["kwargs"] for b in c["buttons"]])
    else:
        check("another armature: the session is elsewhere", False, note="session moved with the armature")

    bpy.ops.object.mode_set(mode='OBJECT')
    with view3d():
        bpy.ops.wm.tool_set_by_id(name="builtin.select_box")
    bpy.ops.object.mode_set(mode='EDIT')
    with view3d():
        bpy.ops.wm.tool_set_by_id(name="builtin.select_box")
    check("another tool: no guide", hint.content(bpy.context) is None)


@section
def translatable():
    """every word of the guide goes through the translation functions: with them marked, no plain word is left"""
    rig = scene()
    rig.data.use_mirror_x = False
    add("leg", "L")
    add("arm", "L")
    real = hint.iface_, overlay.iface_, overlay.tip_
    hint.iface_ = overlay.iface_ = overlay.tip_ = lambda s: "~" + s
    try:
        seen = [words()]
        A.ADJ["parts"][0]["guess_kind"] = "default"
        seen.append(words())
        kit.build_all()
        kit.back_to_edit()
        seen.append(words())
        A.select(None)
        seen.append(words())
        A.select(A.parts()[0]["uid"])
        p = A.current()
        name = p["joint_names"][1]
        p["pos"][name] = p["pos"][name] + Vector((0.02, 0, 0))
        p["moved"] = set(p["moved"]) | {name}
        seen.append(words())
        for n, c in enumerate(seen):
            loose = [c[k] for k in ("name", "state", "next", "short", "alert") if c.get(k) and "~" not in c[k]]
            loose += [b["text"] for b in c["buttons"] if "~" not in b["text"]]
            loose += [t for _k, t in c["lines"] if t and "~" not in t]
            check("state %d: every word is translatable" % n, not loose, loose=loose)
        check("legend names are translatable", overlay._legend_name("joint") == "~Joint")
        check("tooltips are translatable",
              overlay.tooltip_of(dict(op="bfa_rig.asset_remove", text="x")).startswith("~"))
    finally:
        hint.iface_, overlay.iface_, overlay.tip_ = real


@section
def narrowing():
    c = dict(name="Rig 'Armature'", state="2 assets waiting", attach="Leg.L attached to Spine: hip L", next=MORE,
             short="Drag more, adjust, or Build", alert="")
    buttons = [dict(text=t) for t in ("Build 2", "Cancel All", "Remove")]
    scale = overlay.ui
    overlay.ui = lambda: 1.0
    try:
        wide = overlay.compose(c, buttons, 1000, 1980)
        check("wide view: one row with name, state, attachment and what comes next",
              wide[1] == "" and all(x in wide[0] for x in ("Armature", "waiting", "attached to", "adjust")),
              row=wide[0], width=wide[4])
        seen = []
        for most in (1400, 800, 700, 620, 520, 420, 400, 300, 240, 180, 120, 60):
            made = overlay.compose(c, buttons, most / 2, most)
            if made is None:
                seen.append((most, None))
                continue
            row, second, labelled, widths, w, placed = made
            parts = [c[k] for k in ("name", "state", "attach", "next", "short")]
            ok = w <= most and placed <= most and (row.endswith("…") or all(x in parts for x in row.split("  ·  ")))
            if row.endswith(" …"):
                whole = (c["state"] + "  ·  " + c["attach"]).split(" ")
                ok = ok and row[:-2].split(" ") == whole[:len(row[:-2].split(" "))]          # cut between words only
            # the buttons and the words fit side by side
            taken = sum(widths) + overlay.GAP * (len(widths) - 1) + overlay.EDGE + overlay.ICON + 6 + 16
            ok = ok and overlay.width_of(row, overlay.font()) + taken <= w + 1
            seen.append((most, row, second, labelled, w, ok))
        check("narrowing: never over the room, cut only between words", all(s[1] is None or s[-1] for s in seen),
              seen=seen)
        check("narrowing: a 400 px view still has the guide", dict((s[0], s[1]) for s in seen)[400] is not None)
        check("narrowing: too narrow for the buttons, no guide", seen[-1][1] is None)
        order = [(bool(s[2]) or "Drag" in s[1], "Armature" in s[1], s[3]) for s in seen if s[1] is not None]
        check("narrowing gives up what comes next, then the rig's name, then the captions",
              order == sorted(order, reverse=True), order=order)
        # a translation three times as long: the row is cut, the buttons stay inside
        long = dict(c, state=(c["state"] + " ") * 3, attach=(c["attach"] + " ") * 3, next=(MORE + " ") * 3,
                    short=(c["short"] + " ") * 3)
        three = [dict(text=t * 3) for t in ("Build 2 ", "Cancel All ", "Remove ")]
        for most in (1600, 900, 400):
            made = overlay.compose(long, three, most / 2, most)
            row, _second, labelled, widths, w, _placed = made
            taken = sum(widths) + overlay.GAP * (len(widths) - 1) + overlay.EDGE + overlay.ICON + 6 + 16
            check("three times as long at %d: fits, buttons inside" % most,
                  w <= most and taken + overlay.width_of(row, overlay.font()) <= w + 1,
                  row=row[:40], labelled=labelled, width=w)
        q = overlay.compose(dict(c, question=True, next="Replace 2 parents? Kept pieces will not follow"), buttons,
                            800, 1600)
        check("a question stands on the second line", q[1].startswith("Replace 2 parents?"), second=q[1])
    finally:
        overlay.ui = scale


@section
def wrapping():
    size = overlay.font()
    text = "Drag another asset, or a handle of Leg.L to adjust it, or rest the mouse here"
    for width in (90, 150, 300, 2000):
        rows = overlay.wrap(text, size, width)
        check("wrap at %d: no row too wide, no word lost" % width,
              all(overlay.width_of(r, size) <= width for r in rows) and " ".join(rows) == text, rows=rows)
    check("wrap: one row where it fits", overlay.wrap(text, size, 5000) == [text])
    long = "Donaudampfschifffahrtsgesellschaftskapitänsmütze" * 2
    rows = overlay.wrap("Ein " + long, size, 100)
    check("wrap: a word wider than the room is cut into pieces, none lost",
          all(overlay.width_of(r, size) <= 100 for r in rows) and "".join(rows).replace(" ", "") == "Ein" + long,
          rows=rows[:3])
    check("fit: whole when it fits", overlay.fit("one two", size, 500) == "one two")
    cut = overlay.fit("one two three four five", size, overlay.width_of("one two …", size) + 1)
    check("fit: cut between words with an ellipsis", cut == "one two …", cut=cut)
    check("fit: nothing when not even a word fits", overlay.fit("Donaudampfschiff", size, 10) == "")


def themes():
    """the default theme and every shipped one"""
    base = bpy.utils.system_resource('SCRIPTS')
    return [None] + sorted(
        glob.glob(os.path.join(base, "presets", "interface_theme", "*.xml"))
        + glob.glob(os.path.join(base, "addons_core", "bfa_default_addons", "Default_Extensions", "theme_*", "*.xml")))


@section
def contrast_in_themes():
    import _rna_xml
    menu = bpy.types.USERPREF_MT_interface_theme_presets
    found = themes()
    check("shipped themes found", len(found) > 1, n=len(found))
    check("contrast of black on white", abs(overlay.contrast((0, 0, 0), (1, 1, 1)) - 21.0) < 0.01)
    report = []
    for path in found:
        name = os.path.basename(path) if path else "default"
        bpy.ops.preferences.reset_default_theme()
        if path:
            _rna_xml.xml_file_run(bpy.context, path, menu.preset_xml_map,
                                  secure_types=getattr(menu, "preset_xml_secure_types", None))
        theme = bpy.context.preferences.themes[0]
        back = tuple(theme.view_3d.space.header)[:3]
        ink, warm = overlay.ink_colours()
        a, b = overlay.contrast(ink, back), overlay.contrast(warm, back)
        own = overlay.contrast(tuple(theme.user_interface.wcol_tool.text), back)
        report.append((name, round(a, 1), round(b, 1), round(own, 1)))
        check("theme %s: words and warning at 4.5 or more" % name, a >= 4.5 and b >= 4.5, words=a, warning=b)
    bpy.ops.preferences.reset_default_theme()
    print("CONTRAST (theme, words, warning, the theme's own tool text):", report, file=sys.__stderr__)


@section
def passes():
    """the group's shapes are drawn once a redraw, in the last pass, on a build that draws 2D groups once or twice"""
    for n in (2, 1):
        key = 1000 + n
        overlay._PASS.pop(key, None)
        overlay._PASSES.pop(key, None)
        drawn = []
        for _redraw in range(4):
            this = 0
            for _pass in range(n):
                # as the gizmos do: the canvas first, then the bar
                canvas = not overlay.covered(key)
                this += canvas
                check("%d passes: the bar draws with the canvas" % n, overlay.last_pass(key) == canvas)
            drawn.append(this)
            overlay.passes_done(key)
        check("%d passes: once a redraw from the second redraw on" % n, drawn[1:] == [1, 1, 1], drawn=drawn)


@section
def said_once():
    """what the guide says is not reported a second time; a drop let go on the guide adds nothing"""
    reports = []
    op = types.SimpleNamespace(report=lambda kind, text: reports.append(text))
    key = 424243

    def drop_one():
        scene()
        op.defn, st = kit.drop_state("leg", "L")
        kit.drop.prepare_build(bpy.context, st)
        del reports[:]
        kit.drop.BFA_RIG_OT_asset_drop.add_to_tool(op, bpy.context, st)

    layout = overlay.layout
    c = dict(next=MORE, short="Drag more, adjust, or Build", alert="")
    with view3d():
        live = bpy.context.region.as_pointer()
    overlay.HINT[live] = dict(rect=(0, 0, 100, 30), mark=(0, 0, 1, 1))
    try:
        overlay.layout = lambda _context: None
        drop_one()
        check("no guide: the drop is reported", any("check the handles" in r for r in reports), reports=reports)
        overlay.layout = lambda _context: dict(c=c, row="1 asset waiting  ·  " + c["short"], second="")
        drop_one()
        check("the guide says what comes next: not reported again", reports == [], reports=reports)
        overlay.layout = lambda _context: dict(c=c, row="1 asset waiting", second="")
        drop_one()
        check("the guide has no room for what comes next: reported", any("check the handles" in r for r in reports))
        overlay.layout = lambda _context: dict(c=dict(c, alert="No limb"), row="1 asset waiting", second="No limb")
        drop_one()
        check("the guide shows the warning: not reported again", reports == [], reports=reports)

        overlay.HINT[key] = overlay.HINT[live]

        class View:
            x, y = 100, 100

            def as_pointer(self):
                return key

        real = kit.drop.view3d_under_mouse
        kit.drop.view3d_under_mouse = lambda *_a: (None, View(), None)
        try:
            on = kit.drop.BFA_RIG_OT_asset_drop.on_guide
            event = types.SimpleNamespace(mouse_x=150, mouse_y=115)
            check("let go on the guide: cancelled", on(op, bpy.context, event))
            event.mouse_y = 300
            check("let go above the guide: a drop", not on(op, bpy.context, event))
            did = []
            drag = types.SimpleNamespace(
                session=types.SimpleNamespace(stop_count=kit.drop.STOPPED[0]), release_mode=True,
                on_guide=lambda *_a: True, cancel_drop=lambda _c: did.append("cancel"),
                search=lambda *_a: did.append("search"), confirm=lambda _c: did.append("drop"))
            event.type, event.value = 'LEFTMOUSE', 'RELEASE'
            kit.drop.BFA_RIG_OT_asset_drop._modal(drag, bpy.context, event)
            check("a drag let go on the guide ends without a drop", did == ["cancel"], did=did)
        finally:
            kit.drop.view3d_under_mouse = real
    finally:
        overlay.layout = layout
        overlay.forget(live)
        overlay.forget(key)


class Region:
    def as_pointer(self):
        return 424242


@section
def clicks_and_switch():
    scene()
    add("leg", "L")
    r = Region()
    key = r.as_pointer()
    overlay.HIT[key] = [(100, 10, 120, 30, "bfa_rig.build_apply", {}, True)]
    overlay.HINT[key] = dict(rect=(10, 8, 130, 34), mark=(12, 12, 28, 28))
    check("a point on a button", overlay.button_under(r, (110, 20)) == 0)
    check("beside the buttons: no button, but the guide's", overlay.button_under(r, (60, 20)) is None
          and overlay.covers(r, (60, 20)) and overlay.over(r, (60, 20)))
    check("on the mark: covered, opens nothing", overlay.covers(r, (20, 20)) and not overlay.over(r, (20, 20)))
    check("above the guide: the view's", not overlay.covers(r, (60, 60)) and not overlay.over(r, (60, 60)))
    check("a guide of a view that is gone does not count", not overlay.shown() and key not in overlay.HINT)
    with view3d():
        live = bpy.context.region.as_pointer()
        overlay.HINT[live] = dict(rect=(10, 8, 130, 34), mark=(12, 12, 28, 28))
        check("a guide shows", overlay.shown())
        g = overlay.layout(bpy.context)
        check("a guide is laid out", g is not None and len(g["buttons"]) == 3, g=g and g["row"])
        x0, y0, x1, y1 = g["rect"]
        check("the buttons stand inside the guide",
              all(x0 <= b[0] < b[2] <= x1 and y0 <= b[1] < b[3] <= y1 for _it, b in g["buttons"]))
        check("the buttons do not overlap",
              all(a[2] <= b[0] for (_i, a), (_j, b) in zip(g["buttons"], g["buttons"][1:])))
        bpy.context.window_manager.bfa_rig_disp_guide = False
        check("switched off under Overlays: nothing laid out", overlay.layout(bpy.context) is None)
        check("switched off: no guide says what comes next", not overlay.shown())
    ids = [e[0] for e in tool_ui.entries(bpy.context) if e]
    check("switched off: Build, Cancel and Remove are still entries of the menu and tool shelf",
          {"bfa_rig.build_apply", "bfa_rig.build_cancel", "bfa_rig.asset_remove"} <= set(ids), ids=ids)
    bpy.context.window_manager.bfa_rig_disp_guide = True
    check("the switch is on by default", entry.DISPLAY["guide"])
    overlay.forget(live)
    overlay.HIT[key] = [(100, 10, 120, 30, "bfa_rig.build_apply", {}, True)]
    overlay.HINT[key] = dict(rect=(10, 8, 130, 34), mark=(12, 12, 28, 28))
    overlay.forget(key)
    check("a forgotten view takes no clicks", not overlay.covers(r, (60, 20)) and not overlay.shown()
          and overlay.button_under(r, (110, 20)) is None)


@section
def place():
    """the guide keeps clear of what lies over the view, and is left out where it would say or show nothing"""
    def region(kind, x, y, width, height):
        return types.SimpleNamespace(type=kind, x=x, y=y, width=width, height=height)

    def stand(regions, width=1200, height=800):
        view = region('WINDOW', 0, 0, width, height)
        g = overlay.layout(types.SimpleNamespace(region=view, region_data=True,
                                                 area=types.SimpleNamespace(regions=[view, *regions])))
        return g and g["rect"]

    c = hint.said("Rig", "2 assets waiting", MORE, short="Drag more", buttons=[
        hint.button(t, "bfa_rig.asset_remove", 'RIG_ASSET_REMOVE') for t in ("Build 2", "Cancel All", "Remove")])
    real = hint.content, overlay.in_gizmos, overlay.ui, overlay.unit
    hint.content = lambda _context: c
    overlay.in_gizmos = lambda _context: True
    overlay.ui, overlay.unit = lambda: 1.0, lambda: 20
    try:
        check("above the asset shelf", stand([region('ASSET_SHELF', 0, 0, 1200, 90),
                                              region('ASSET_SHELF_HEADER', 0, 90, 1200, 26)])[1] >= 116)
        check("above a header at the bottom", stand([region('HEADER', 0, 0, 1200, 26)])[1] >= 26)
        x0, _y0, x1, _y1 = stand([region('TOOLS', 0, 0, 420, 800), region('UI', 900, 0, 300, 800)])
        check("between the tool shelf and the sidebar", 420 <= x0 < x1 <= 900, x0=x0, x1=x1)
        head = [region('HEADER', 0, 54, 1200, 26)]
        check("a low view: under the header", stand(head, height=80) is not None)
        head[0].y = 30
        check("a view too low for it: none", stand(head, height=56) is None)
        check("icons only in a narrow view", stand([], width=400) is not None)
        overlay.in_gizmos = lambda _context: False
        check("no icons (gizmos off) and no room for captions: no blank buttons", stand([], width=400) is None)
        check("no icons, captions: shown", stand([]) is not None)
        one, high = sum(overlay.button_widths(c["buttons"], False)), overlay.row_height()
        overlay.ui, overlay.unit = lambda: 2.0, lambda: 40
        check("interface scale 2: the row and its buttons are twice as large",
              overlay.row_height() == 2 * high and sum(overlay.button_widths(c["buttons"], False)) == 2 * one)
    finally:
        hint.content, overlay.in_gizmos, overlay.ui, overlay.unit = real


class BFA_RIG_OT_test_count(bpy.types.Operator):
    bl_idname = "bfa_rig.test_count"
    bl_label = "Count"
    runs = []

    def execute(self, _context):
        self.runs.append(1)
        return {'FINISHED'}


def plain(operator, *names):
    """an object with methods of an operator, which cannot be made outside a running call"""
    cls = type("Plain", (), {n: operator.__dict__[n] for n in names})
    cls.report = lambda *_a: None
    return cls()


@section
def presses():
    """a press on the guide is the guide's, and a button acts once, when it is let go on it"""
    key = 434343
    region = types.SimpleNamespace(x=0, y=0, type='WINDOW', as_pointer=lambda: key, tag_redraw=lambda: None)
    context = types.SimpleNamespace(region=region, region_data=True, preferences=bpy.context.preferences,
                                    window_manager=types.SimpleNamespace(modal_handler_add=lambda _op: None))

    def event(type_, value, x, y=20):
        return types.SimpleNamespace(type=type_, value=value, mouse_x=x, mouse_y=y, mouse_region_x=x,
                                     mouse_region_y=y)

    def press(x_up, enabled=True):
        overlay.HIT[key] = [(100, 10, 120, 30, "bfa_rig.test_count", {}, enabled)]
        del runs[:]
        op = plain(editor.BFA_RIG_OT_guide_press, "invoke", "modal", "_on_it", "_let_go")
        if op.invoke(context, event('LEFTMOUSE', 'PRESS', 110)) == {'RUNNING_MODAL'}:
            held = len(runs)
            op.modal(context, event('MOUSEMOVE', 'NOTHING', x_up))
            op.modal(context, event('LEFTMOUSE', 'RELEASE', x_up))
            check("held down: nothing runs yet", held == 0)
        return len(runs)

    bpy.utils.register_class(BFA_RIG_OT_test_count)
    runs = BFA_RIG_OT_test_count.runs
    overlay.HINT[key] = dict(rect=(10, 8, 130, 34), mark=(12, 12, 28, 28))
    scene_hover, program = editor._hover_scene, editor.bpy
    try:
        check("a greyed button does nothing", press(110, enabled=False) == 0)
        check("let go beside the button: nothing", press(60) == 0, runs=len(runs))
        check("let go on the button: once", press(110) == 1, runs=len(runs))
        check("nothing is held afterwards", key not in overlay.PRESS)

        tool_press = plain(editor.BFA_RIG_OT_tool_press, "invoke")
        started = []
        editor.bpy = types.SimpleNamespace(ops=types.SimpleNamespace(bfa_rig=types.SimpleNamespace(
            guide_press=lambda *_a: started.append(1))))
        tool_press.invoke(context, event('LEFTMOUSE', 'DOUBLE_CLICK', 110))
        tool_press.invoke(context, event('LEFTMOUSE', 'PRESS', 110))
        check("the second press of a double click on a button is taken and does nothing", started == [])
        editor.STATE["button_click"] = None
        tool_press.invoke(context, event('LEFTMOUSE', 'PRESS', 110))
        check("a later press is a new one", started == [1])
        check("a press beside the buttons is taken: the view is not clicked",
              tool_press.invoke(context, event('LEFTMOUSE', 'PRESS', 60)) == {'FINISHED'} and started == [1])

        editor._hover_scene = lambda *_a: ('handle', (1, "joint"))
        check("a handle under the guide is not hovered", editor.hover_of(context, (60, 20)) == ('guide', None))
        check("a handle beside it is", editor.hover_of(context, (60, 200)) == ('handle', (1, "joint")))
        editor.STATE.update(hover=('button', 0), hover_region=key)
        leave = plain(editor.BFA_RIG_OT_tool_leave, "invoke")
        leave.invoke(context, None)
        check("the mouse moves in the view: still pointed at", editor.STATE["hover"] == ('button', 0))
        leave.invoke(types.SimpleNamespace(region=types.SimpleNamespace(as_pointer=lambda: key + 1)), None)
        check("the mouse left the view: nothing is pointed at", editor.STATE["hover"] is None)
    finally:
        editor._hover_scene, editor.bpy = scene_hover, program
        editor.STATE.update(hover=None, hover_region=None, button_click=None)
        overlay.forget(key)
        overlay.PRESS.clear()
        bpy.utils.unregister_class(BFA_RIG_OT_test_count)


@section
def fade():
    """the part above the guide fades in FADE_S seconds and then no timer asks for redraws"""
    now = [100.0]
    real = overlay.time.monotonic
    overlay.time.monotonic = lambda: now[0]
    try:
        overlay.FADE.clear()
        first = overlay._fade(7, True)
        check("fade starts at nothing", first == 0.0, a=first)
        now[0] += overlay.FADE_S / 2
        half = overlay._fade(7, True)
        check("fade is half way at half the time", 0.3 < half < 0.7, a=half)
        check("while it fades the tick goes on", overlay._fade_tick() is not None)
        now[0] += overlay.FADE_S
        check("fade ends at one", overlay._fade(7, True) == 1.0)
        overlay._fade_tick()
        check("after the fade the tick stops", overlay._fade_tick() is None)
        overlay._fade(7, False)
        now[0] += 1.0
        overlay._fade_tick()
        check("fades out to nothing and stops", overlay._fade(7, False) == 0.0 and overlay._fade_tick() is None)
    finally:
        overlay.time.monotonic = real
        overlay.FADE.clear()


kit.main("test_guide_text")
