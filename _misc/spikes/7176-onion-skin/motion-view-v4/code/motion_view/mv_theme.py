"""Motion View: colours and sizes. Everything comes from the user's theme and preferences, read live (so a theme change shows at once).

Why: the handles must look like curve handles of this theme and keys like mesh vertices, so no colour or size is hard-coded. A constant
is only the fall-back when an attribute does not exist in this build (wrapped in getattr so a renamed theme item cannot break drawing).
Also holds the hover fade constants (HOVER_FADE_IN / OUT / GRACE) and the UI scale used for every size and hit radius.
No gpu here.

Native mapping: nothing. Native code reads the theme directly (UI_GetThemeColor*, U.pixelsize, UI_SCALE_FAC) where it draws.
"""
import bpy

_FALLBACK = dict(
    handle_free=(0.45, 0.35, 0.0), handle_auto=(0.45, 0.05, 0.0), handle_vect=(0.14, 0.14, 0.45), handle_align=(0.08, 0.44, 0.0),
    handle_auto_clamped=(0.5, 0.19, 0.38),
    handle_sel_free=(1.0, 0.76, 0.0), handle_sel_auto=(1.0, 0.1, 0.0), handle_sel_vect=(0.27, 0.27, 1.0), handle_sel_align=(0.45, 1.0, 0.34),
    handle_sel_auto_clamped=(0.94, 0.56, 0.63),
    handle_vertex=(0.0, 0.0, 0.0), handle_vertex_select=(1.0, 0.52, 0.0), handle_vertex_size=6,
    vertex=(0.0, 0.0, 0.0), vertex_select=(1.0, 0.52, 0.0), vertex_size=4,
    gizmo_hi=(1.0, 1.0, 1.0), gizmo_primary=(0.96, 0.95, 0.30), gizmo_secondary=(0.39, 1.0, 1.0),
)
_TYPE_ATTR = {'FREE': 'free', 'AUTO': 'auto', 'VECTOR': 'vect', 'ALIGNED': 'align', 'AUTO_CLAMPED': 'auto_clamped'}
OUTLINE = (0.93, 0.93, 0.93)
# hover fades (see mv_fade): settings-free constants, in seconds
HOVER_FADE_IN = 0.10
HOVER_FADE_OUT = 0.20
HOVER_GRACE = 0.25         # the handles / edit ghost of a hovered key wait this long before they fade out
HOVER_DWELL = 0.04         # v4 (was 0.15): the edit ghost of a hovered point appears once the mouse rested on that same point this long: short enough to scrub
GHOST_FADE_IN = 0.05       # v4: the edit ghost fades in / out quicker than the highlight (HOVER_FADE_*)
GHOST_FADE_OUT = 0.08


SLIM = 0.7                 # v3: the default points are about two thirds of v2's (the animator: "quite thick"); Handle Size scales them again


def handle_size():
    """Handle Size setting (0.5 to 2.0): a scale for key points, handle dots, frame dots and the hit radii. 1.0 without the settings."""
    try:
        return float(bpy.context.window_manager.motion_view.handle_size)
    except Exception:   # no settings (add-on unregistered, stand-in context): the default
        return 1.0


def reduce_motion():
    """Preferences > Interface > Reduce Motion (USER_REDUCE_MOTION, RNA preferences.view.use_reduce_motion): no fades, things switch"""
    try:
        return bool(bpy.context.preferences.view.use_reduce_motion)
    except Exception:   # a build without the preference (or no preferences): fade as usual
        return False


def ghost_in():
    return 0.0 if reduce_motion() else GHOST_FADE_IN


def ghost_out():
    return 0.0 if reduce_motion() else GHOST_FADE_OUT


def fade_in():
    return 0.0 if reduce_motion() else HOVER_FADE_IN


def fade_out():
    return 0.0 if reduce_motion() else HOVER_FADE_OUT
GP_FALLBACK = dict(before=(0.25, 0.55, 1.0), after=(1.0, 0.55, 0.15))     # v1 colours, used only if Grease Pencil's defaults cannot be read


def _themes():
    try:
        return bpy.context.preferences.themes[0]
    except Exception:   # no preferences (background, stand-in): the constants
        return None


def _rgb(v, fb):
    try:
        return (float(v[0]), float(v[1]), float(v[2]))
    except Exception:   # not a colour: the constant fall-back
        return fb


def curves():
    t = _themes()
    return getattr(getattr(t, "common", None), "curves", None) if t is not None else None


def handle_color(htype, selected):
    name = "handle_%s%s" % ("sel_" if selected else "", _TYPE_ATTR.get(htype, "free"))
    c = curves()
    return _rgb(getattr(c, name, None), _FALLBACK[name])


def handle_dot(selected):
    """-> (rgb, size px unscaled)"""
    c = curves()
    nm = "handle_vertex_select" if selected else "handle_vertex"
    return _rgb(getattr(c, nm, None), _FALLBACK[nm]), float(getattr(c, "handle_vertex_size", _FALLBACK["handle_vertex_size"])) * SLIM * handle_size()


def key_dot(selected):
    """-> (rgb, size px unscaled). Key points are a little bigger than the theme's vertex size."""
    t = _themes()
    v3 = getattr(t, "view_3d", None)
    nm = "vertex_select" if selected else "vertex"
    return _rgb(getattr(v3, nm, None), _FALLBACK[nm]), (float(getattr(v3, "vertex_size", _FALLBACK["vertex_size"])) + 3.0) * SLIM * handle_size()


def frame_dot_size():
    t = _themes()
    return float(getattr(getattr(t, "view_3d", None), "vertex_size", _FALLBACK["vertex_size"])) * SLIM * handle_size()


def gizmo(name):
    """'gizmo_hi' (hover), 'gizmo_primary' (dragged handle), 'gizmo_secondary' (a frame dot being slipped)"""
    t = _themes()
    ui = getattr(t, "user_interface", None)
    return _rgb(getattr(ui, name, None), _FALLBACK[name])


def current_frame_color():
    t = _themes()
    v3 = getattr(t, "view_3d", None)
    c = getattr(v3, "frame_current", None)             # not in every theme: white then
    return _rgb(c, (1.0, 1.0, 1.0)) if c is not None else (1.0, 1.0, 1.0)


def scale():
    """UI scale for sizes and hit radii: ui_scale and the pixel size of the screen"""
    try:
        s = bpy.context.preferences.system
        us = float(s.ui_scale)
        us = us if us > 0.05 else 1.0                     # headless: no window, the scale reads 0
        return max(0.5, us * float(getattr(s, "pixel_size", 1.0)))
    except Exception:   # no preferences: scale 1
        return 1.0


def gizmo_size_factor():
    """hit radius grows a little with the gizmo size preference (75 is the default)"""
    try:
        return 0.75 + 0.25 * float(bpy.context.preferences.view.gizmo_size) / 75.0
    except Exception:   # no preferences: factor 1
        return 1.0


def axis_colors():
    """the theme's axis colours (preferences.themes[0].user_interface.axis_x / axis_y / axis_z) for the spin trail axes: red, green, blue by default"""
    t = _themes()
    ui = getattr(t, "user_interface", None)
    fb = ((1.0, 0.2, 0.32), (0.0, 1.0, 0.0), (0.0, 0.5, 0.86))
    return [_rgb(getattr(ui, n, None), f) for n, f in zip(("axis_x", "axis_y", "axis_z"), fb)]


def hit_scale():
    return scale() * gizmo_size_factor() * handle_size()


def gp_onion_default(side):
    """Grease Pencil's onion colour defaults ('before' / 'after') read from RNA, so our onion skins are the same family"""
    try:
        p = bpy.types.GreasePencil.bl_rna.properties["before_color" if side == 'before' else "after_color"]
        d = p.default_array
        return (float(d[0]), float(d[1]), float(d[2]))
    except Exception:   # another build without Grease Pencil defaults: v1's colours
        return GP_FALLBACK[side]
