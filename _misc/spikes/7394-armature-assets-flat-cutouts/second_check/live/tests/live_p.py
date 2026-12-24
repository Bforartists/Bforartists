# SPDX-License-Identifier: GPL-2.0-or-later
"""Helpers of the Part Edit live tests (#7324): framing points, mouse gestures, buttons of the header block found by their position, the shelf. Runs inside the test window only."""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_lib as L
import bpy
from mathutils import Vector, Euler

HEADER_BTN = {}          # name -> (x, y): filled by locate_header_buttons from the header's layout (see there)


def frame_points(points, width_px=620, centre_px=(520, 420), rot=(math.radians(78), 0.0, math.radians(-18))):
    """ortho view from `rot` (Euler of the view) with the points' extent about width_px wide, centred at centre_px. A generator (yield from)."""
    w, a = L.area3d()
    r = L.region(a, 'WINDOW')
    rv = r.data
    c = sum((Vector(p) for p in points), Vector()) / len(points)
    rv.view_perspective = 'ORTHO'
    rv.view_rotation = Euler(rot).to_quaternion()
    rv.view_location = c
    ext = max((Vector(p) - c).length for p in points) * 2.0
    rv.view_distance = max(ext * 1.3, 0.3)
    for _ in range(4):
        for rr in a.regions:
            rr.tag_redraw()
        yield L.sleep(0.35)
        ps = [L.view_to_window(p) for p in points]
        ps = [q for q in ps if q is not None]
        if len(ps) < 2:
            continue
        span = max(max(q[0] for q in ps) - min(q[0] for q in ps), max(q[1] for q in ps) - min(q[1] for q in ps))
        if span > 1:
            rv.view_distance = rv.view_distance * span / width_px
    for rr in a.regions:
        rr.tag_redraw()
    yield L.sleep(0.4)
    pc = L.view_to_window(c)
    if pc is not None:
        m = rv.view_matrix.inverted().to_3x3()
        q = L.view_to_window(c + m @ Vector((1, 0, 0)))
        ppm = abs(q[0] - pc[0]) if q else 300.0
        rv.view_location = c - m @ Vector(((centre_px[0] - pc[0]) / ppm, (centre_px[1] - pc[1]) / ppm, 0))
    for rr in a.regions:
        rr.tag_redraw()
    yield L.sleep(0.5)


def click(p, hold=0.08, settle=0.6):
    """move, press and release the left button at window position p"""
    L.send('MOUSEMOVE', 'NOTHING', p[0] + 2, p[1] + 2)
    yield L.sleep(0.15)
    L.send('MOUSEMOVE', 'NOTHING', *p)
    yield L.sleep(0.3)
    L.send('LEFTMOUSE', 'PRESS', *p)
    yield L.sleep(hold)
    L.send('LEFTMOUSE', 'RELEASE', *p)
    yield L.sleep(settle)
    L.CUR[0] = tuple(p)


def drag(p0, p1, steps=10, dt=0.06):
    L.send('MOUSEMOVE', 'NOTHING', *p0)
    yield L.sleep(0.3)
    L.send('LEFTMOUSE', 'PRESS', *p0)
    yield L.sleep(0.2)
    for k in range(1, steps + 1):
        L.send('MOUSEMOVE', 'NOTHING', *L.lerp(p0, p1, k / steps))
        yield L.sleep(dt)
    yield L.sleep(0.2)
    L.send('LEFTMOUSE', 'RELEASE', *p1)
    yield L.sleep(0.6)
    L.CUR[0] = tuple(p1)


def end_px(rig, bone, end):
    from bfa_rigging import partedit as P
    return L.view_to_window(P.world_pos(bone, end))


def header_xy(frac_x=0.5):
    """a point in the 3D View's header (y: the middle of the header region), x as a share of its width"""
    w, a = L.area3d()
    h = L.region(a, 'HEADER')
    return (h.x + h.width * frac_x, h.y + h.height / 2)


def shelf_tile_pos(index):
    return L.shelf_item_pos(index)


WIN_H = 800          # the test window's height: screenshot y (from the top) -> event y (from the bottom)


def sy(y_img):
    """a y read off a screenshot (origin top left) as the y the simulated events use (origin bottom left)"""
    return WIN_H - y_img


def type_text(text, x=0, y=0):
    """type letters, digits and spaces into the text field being edited (key events with their characters), then Enter"""
    for ch in text:
        if ch == " ":
            typ, uni = 'SPACE', " "
        elif ch.isdigit():
            typ, uni = {"0": 'ZERO', "1": 'ONE', "2": 'TWO', "3": 'THREE', "4": 'FOUR', "5": 'FIVE', "6": 'SIX', "7": 'SEVEN', "8": 'EIGHT', "9": 'NINE'}[ch], ch
        else:
            typ, uni = ch.upper(), ch
        L.win().event_simulate(type=typ, value='PRESS', unicode=uni, x=int(x), y=int(y), shift=ch.isupper())
        yield L.sleep(0.06)
        L.win().event_simulate(type=typ, value='RELEASE', x=int(x), y=int(y))
        yield L.sleep(0.04)
    L.send('RET', 'PRESS', x, y)
    yield L.sleep(0.05)
    L.send('RET', 'RELEASE', x, y)
    yield L.sleep(0.4)


def key(k, x, y, **kw):
    L.send(k, 'PRESS', x, y, **kw)
    yield L.sleep(0.08)
    L.send(k, 'RELEASE', x, y, **kw)
    yield L.sleep(0.4)


def colour_in_shelf(path, rgb, tol=30):
    """how many pixels of colour rgb the asset shelf strip of the screenshot holds (the strip: the lower left of the 3D View)"""
    return L.colour_count(path, rgb, (0, 673, 700, 748), tol)


LIVE_LIB = os.path.join(L.W, "library", "live")


def register_user_library(folder=None):
    """the user parts library folder as an asset library in this window's session (what the add-on preference does for the artist)"""
    from bfa_rigging import partedit as P
    P.register_library(bpy.context, folder or LIVE_LIB)


def drag_named_part(name, target_px, max_tiles=8):
    """press on the shelf tile of the part called `name` (found by trying tiles: the drop operator reports which asset it started with), drag to target_px, button held.
    A generator; sets L.OUT["tile_index"]. Returns True when the right tile was found."""
    from bfa_rigging import drop
    for k in range(max_tiles):
        n0 = len(drop.INVOKES)
        yield from L.drag_to(L.shelf_item_pos(k), target_px, steps=10)
        if len(drop.INVOKES) > n0:
            rid = (drop.INVOKES[-1].get("relative_id") or "").replace("\\", "/").split("/")[-1]
            if rid == name:
                L.OUT.setdefault("tile_index", {})[name] = k
                L.CUR[0] = tuple(target_px)
                for dx in (3, -3, 0):                      # a few small moves at the target: the drop searches again at each (the last move of the drag may have been throttled)
                    L.send('MOUSEMOVE', 'NOTHING', target_px[0] + dx, target_px[1] + dx)
                    yield L.sleep(0.2)
                return True
            L.send('ESC', 'PRESS', *target_px)
            yield L.sleep(0.3)
            L.send('LEFTMOUSE', 'RELEASE', *target_px)
            yield L.sleep(0.6)
        else:
            L.send('LEFTMOUSE', 'RELEASE', *L.shelf_item_pos(k))
            yield L.sleep(0.5)
    return False


def green_check_x(path, y_img=(84, 102)):
    """x (image = event coordinates) of the green check mark of the Build / Apply / Done button in the header of a screenshot, or None"""
    import numpy as np
    a = L._load_rgb(path)[y_img[0]:y_img[1], :1060].astype(float)
    m = (a[..., 1] > 150) & (a[..., 0] < 110) & (a[..., 2] < 130) & (a[..., 1] - a[..., 0] > 60)
    xs = np.nonzero(m.any(axis=0))[0]
    return float(xs.mean()) if len(xs) else None


def click_header_green(label):
    """take a screenshot, find the green check button of the header block and click it (Build / Apply). A generator; returns the x it clicked or None."""
    shot = L.screenshot("%s_apply_search" % label)
    x = green_check_x(shot)
    if x is None:
        return None
    yield from click((x + 42, sy(93)), settle=1.5)
    return x


def build_released(label):
    """after a release: when the adjust mode opened by itself press its Build button; returns "adjust" or "built" """
    from bfa_rigging import adjust as A
    if A.active() and A.ADJ.get("kind") == "drop":
        x = yield from click_header_green(label)
        L.check("%s: Build pressed in the adjust mode (button found at x=%s)" % (label, x), not A.active(), x=x)
        return "adjust"
    return "built"


def settle_view(t=0.7):
    """after framing: redraw and wait, so view_to_window reads the final view (the last shift of frame_on shows at the next redraw)"""
    w, a = L.area3d()
    for rr in a.regions:
        rr.tag_redraw()
    yield L.sleep(t)
    for rr in a.regions:
        rr.tag_redraw()
    yield L.sleep(0.3)


# the Part Edit header block (screenshot coordinates, 1300 px window, header 1080 px wide): the settings arrow comes first, so these do not depend on the part's name
HDR = dict(arrow=(594, 93), mark=(778, 93), test=(884, 93), done=(958, 93), cancel=(1037, 93))          # #7382: the tool settings bar


def hdr(name):
    x, y = HDR[name]
    return (x, sy(y))
