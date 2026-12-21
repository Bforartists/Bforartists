"""look.py - v6.11 slice B (LOOK): everything the prototype DRAWS that is not a hook inside another file.
Drawing only: nothing here changes what a drag does.

  * weight_shader()      ONE skin highlight shader for the face / finger areas and the body sections. The vertex alpha carries the 0..1 influence
                         weight; the fragment shader turns it into opacity: SOFT = w^1.2 (the gradient as before), CRISP = a smoothstep between two
                         thresholds (the edge hardens but stays smooth and round). No per-triangle on/off anywhere (B1, B2).
  * rounded_box / panel  the one rounded panel helper with theme colour and roundness, used by the HUD boxes, the level gizmo, the mode badge (B8).
  * glyph()              mode glyphs (point, ring, square, arc, spiral; smaller and thinner for Fine) used at the cursor and in the badge (B5, B6).
  * draw_extras()        hover glyph, drag line + glyph (face drags), mode badge under the navigation gizmo.
  * draw_level()         the level gizmo as a wedge icon (B7).
  * bend_look()          bendy bone: whole bone skin orange, the part the drag changes in blue on top (B4).
  * hand_weights()       smooth skin weights of a whole hand with all its fingers (B3).
Invariants: every function is called from a draw handler or from a hover update; nothing heavy per mouse move (weights are cached per mesh)."""
import bpy, gpu, blf, math, time
import numpy as np
from gpu_extras.batch import batch_for_shader
from mathutils import Vector
from bpy_extras import view3d_utils

ORANGE = (1.0, 0.55, 0.0); BLUE = (0.20, 0.45, 0.95)
_SH = {}

# ------------------------------------------------------------------ the weight shader (B1, B2)
_WV = "void main() { v_col = color; gl_Position = u_mvp * vec4(pos, 1.0); }"
_WF = """void main() {
    float w = clamp(v_col.a, 0.0, 1.0);
    float a = mix(pow(w, 1.2), smoothstep(u_lo, u_hi, w), u_k);
    float fa = min(1.0, a * u_gain * u_fade);
    if (u_line > 0.0) {   // V611 (L-1): Crisp outline: a screen-space band (u_line = half width in px) on the contour w = 0.5 of the interpolated weight, antialiased, in the patch colour at full strength; follows the Highlight opacity (u_lop) and the fades. One threshold, so no line from weight noise inside the patch; an open mesh border or a back face has no crossing of 0.5, so no line there
        float gw = fwidth(w);   // V611 (S5): where the weight does not change (a flat 0.5 across a triangle, a plateau) there is no contour: d was 0 there and the whole triangle was painted in the line colour
        float d = abs(w - 0.5) / max(gw, 1e-5);
        float cov = (1.0 - smoothstep(u_line - 0.5, u_line + 0.5, d)) * smoothstep(1e-4, 4e-4, gw);   // V611 (S5): no line where the gradient is ~0
        fa = max(fa, cov * min(1.0, u_lop) * u_fade * step(0.02, w)); }
    vec4 c = vec4(v_col.rgb, fa);   // V611 (R-N2): Opacity above 1 must not push the alpha past 1 (dark, odd colours with ALPHA blending)
    if (srgbTarget) c.rgb = mix(c.rgb / 12.92, pow((c.rgb + 0.055) / 1.055, vec3(2.4)), step(vec3(0.04045), c.rgb));
    FragColor = c; }"""

_WF_NOGUARD = _WF.replace(" * smoothstep(1e-4, 4e-4, gw)", "")   # V611 (S5): the shader as it was before the zero-gradient guard; only the L test builds it (weight_shader(guard=False)) to show its check fails without the fix

def weight_shader(guard=True):
    key = "w" if guard else "w_noguard"
    if key not in _SH:
        i = gpu.types.GPUShaderCreateInfo(); f = gpu.types.GPUStageInterfaceInfo("look_weight_iface" if guard else "look_weight_iface_ng"); f.smooth('VEC4', "v_col")
        i.push_constant('MAT4', "u_mvp"); i.push_constant('BOOL', "srgbTarget")
        for n in ("u_fade", "u_gain", "u_lo", "u_hi", "u_k", "u_line", "u_lop"): i.push_constant('FLOAT', n)   # V611 (L-1): u_line, u_lop = the Crisp outline
        i.vertex_in(0, 'VEC3', "pos"); i.vertex_in(1, 'VEC4', "color"); i.vertex_out(f); i.fragment_out(0, 'VEC4', "FragColor")
        i.vertex_source(_WV); i.fragment_source(_WF if guard else _WF_NOGUARD); _SH[key] = gpu.shader.create_from_info(i)
    return _SH[key]

OUTLINE = [True]   # V611 (L-1): switch of the Crisp outline (the test draws Crisp with and without it: the difference is exactly the line)

def style_params():
    """(k, lo, hi, opacity): k = share of the crisp curve (0 = soft), lo / hi = the smoothstep thresholds. Any old saved style value counts as Soft."""
    wm = bpy.context.window_manager; op = float(getattr(wm, "facegrab_opacity", 1.0))
    if getattr(wm, "facegrab_style", "SOFT") != 'CRISP': return 0.0, 0.0, 1.0, op
    t = min(1.0, max(0.0, float(getattr(wm, "facegrab_tight", 0.6)))); hw = max(0.03, 0.5 * (1.0 - t) ** 0.55)   # t 0 -> (0, 1), 0.6 -> (0.2, 0.8), 1 -> a 0.06 wide antialiased edge
    return min(1.0, t * 5.0), 0.5 - hw, 0.5 + hw, op

def set_style(sh, gain, fade=1.0, mvp=None, line=None):   # V611 (S5): line = strength factor of the outline for the body sections (None = 1: the face patches, which fade by u_fade)
    k, lo, hi, op = style_params()
    if mvp is not None: sh.uniform_float("u_mvp", mvp)
    sh.uniform_float("u_gain", float(gain) * op); sh.uniform_float("u_fade", float(fade)); sh.uniform_float("u_lo", lo); sh.uniform_float("u_hi", hi); sh.uniform_float("u_k", k)
    crisp = getattr(bpy.context.window_manager, "facegrab_style", "SOFT") == 'CRISP'   # V611 (L-1): Soft stays without a line, Crisp gets one 1.5 px wide at UI scale 1
    sh.uniform_float("u_line", 0.75 * line_scale() if (crisp and OUTLINE[0]) else 0.0); sh.uniform_float("u_lop", op * (1.0 if line is None else max(0.0, min(1.0, float(line)))))   # V611 (S5): the body sections pass their own fill factor (hover fade x tint strength x gizmo opacity) so the line fades and dims like the fill; the width is 1.5 px x UI scale x pixel size (HiDPI)

# ------------------------------------------------------------------ theme and the rounded shapes (B8)
def ui_scale(): return max(0.8, bpy.context.preferences.system.ui_scale)
def line_scale():
    """V611 (S5): the scale of a 1 px line: UI scale x pixel size (Retina / HiDPI), unclamped"""
    sy = bpy.context.preferences.system; return max(0.2, float(sy.ui_scale)) * max(1.0, float(sy.pixel_size))
def theme_ui(): return bpy.context.preferences.themes[0].user_interface

def panel_color(alpha):
    c = theme_ui().wcol_tooltip.inner; return (c[0], c[1], c[2], alpha)

def panel_radius(h, w=None):
    r = theme_ui().wcol_tooltip.roundness * 20.0 * ui_scale(); return max(2.0, min(r, h / 2.0, (w if w is not None else h) / 2.0))

_SDF_V = "void main() { v_p = u_c + pos * u_ext; gl_Position = u_mvp * vec4(v_p, 0.0, 1.0); }"
_SDF_F = """void main() {
    vec2 q = abs(v_p - u_c) - u_h + vec2(u_r);
    float sd = length(max(q, vec2(0.0))) + min(max(q.x, q.y), 0.0) - u_r;
    if (u_w > 0.0) sd = abs(sd) - 0.5 * u_w;
    float cov = clamp(0.5 - sd, 0.0, 1.0);
    vec4 c = vec4(u_color.rgb, u_color.a * cov); vec3 s = max(c.rgb, vec3(0.0));
    if (srgbTarget) c.rgb = mix(s / 12.92, pow((s + 0.055) / 1.055, vec3(2.4)), step(vec3(0.04045), s));
    FragColor = c; }"""

def _sdf():
    if "sdf" not in _SH:
        i = gpu.types.GPUShaderCreateInfo(); f = gpu.types.GPUStageInterfaceInfo("look_sdf_iface"); f.smooth('VEC2', "v_p")
        i.push_constant('MAT4', "u_mvp"); i.push_constant('VEC4', "u_color"); i.push_constant('VEC2', "u_c"); i.push_constant('VEC2', "u_h"); i.push_constant('VEC2', "u_ext"); i.push_constant('FLOAT', "u_r"); i.push_constant('FLOAT', "u_w"); i.push_constant('BOOL', "srgbTarget")
        i.vertex_in(0, 'VEC2', "pos"); i.vertex_out(f); i.fragment_out(0, 'VEC4', "FragColor"); i.vertex_source(_SDF_V); i.fragment_source(_SDF_F)
        sh = gpu.shader.create_from_info(i); _SH["sdf"] = (sh, batch_for_shader(sh, 'TRI_FAN', {"pos": [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)]}))
    return _SH["sdf"]

def _shape(cx, cy, hx, hy, r, w, col):
    sh, b = _sdf(); ex, ey = hx + w * 0.5 + 2.0, hy + w * 0.5 + 2.0; prev = gpu.state.blend_get(); gpu.state.blend_set('ALPHA'); sh.bind()
    sh.uniform_float("u_mvp", gpu.matrix.get_projection_matrix() @ gpu.matrix.get_model_view_matrix()); sh.uniform_float("u_color", col)
    sh.uniform_float("u_c", (cx, cy)); sh.uniform_float("u_h", (hx, hy)); sh.uniform_float("u_ext", (ex, ey)); sh.uniform_float("u_r", r); sh.uniform_float("u_w", w)
    b.draw(sh); gpu.state.blend_set(prev)

def rounded_box(x, y, w, h, radius, color):
    """Filled rounded rectangle, (x, y) = lower left corner, antialiased. The one helper of every panel of the prototype."""
    _shape(x + w / 2, y + h / 2, w / 2, h / 2, min(radius, w / 2, h / 2), 0.0, color)

def panel(x, y, w, h, alpha):
    """A HUD box: theme tooltip colour and roundness, the given alpha."""
    rounded_box(x, y, w, h, panel_radius(h, w), panel_color(alpha))

def disc(cx, cy, r, col): _shape(cx, cy, r, r, r, 0.0, col)
def ring(cx, cy, r, w, col): _shape(cx, cy, r, r, r, w, col)
def rsquare(cx, cy, hf, r, col): _shape(cx, cy, hf, hf, r, 0.0, col)

def strip(pts, width, col):
    """Antialiased polyline through pts (the built-in smooth line shader)."""
    sh = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR'); seg = [p for i in range(len(pts) - 1) for p in (pts[i], pts[i + 1])]
    sh.bind(); sh.uniform_float("viewportSize", gpu.state.viewport_get()[2:]); sh.uniform_float("lineWidth", width); sh.uniform_float("color", col)
    gpu.state.blend_set('ALPHA'); batch_for_shader(sh, 'LINES', {"pos": seg}).draw(sh)

# ------------------------------------------------------------------ the real mode icons (M17)
ICON_FILES = dict(MOVE='transform_move', ROTATE='transform_rotate', SCALE='transform_scale', BEND='bend', TWIST='mod_screw', SMOOTH='mod_smooth')   # the icons the tool header buttons show (enum items of facegrab_mode)
_ICON_TEX = {}

def icon_texture(mode):
    """V611 (M17): the artwork of the header button of `mode` as a gpu texture. R-S13: only READS the cache (never creates anything inside a draw callback); preload_icons() makes the textures. None = missing (the traced glyph below is the fallback)."""
    return _ICON_TEX.get(mode)

def preload_icons():
    """V611 (R-S13): make the six textures once, at tool start. The PNGs next to this file (icons_png/, 128 px, premultiplied, rendered from the Bforartists SVG sources with Inkscape) are read through a temporary image whose pixels go into a GPUTexture of
    their own (RGBA8, no colour management: the numbers reach the screen untouched, which is what the header icons look like, P3); the image is removed at once. Nothing is left in bpy.data (no fake user, nothing saved into the user's file)."""
    import os
    for mode, nm in ICON_FILES.items():
        if _ICON_TEX.get(mode) is not None: continue
        try:
            img = bpy.data.images.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons_png", nm + ".png"), check_existing=False)
            try:
                img.colorspace_settings.name = 'Non-Color'; img.alpha_mode = 'CHANNEL_PACKED'; w, h = img.size; px = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(px)
            finally: bpy.data.images.remove(img)
            _ICON_TEX[mode] = gpu.types.GPUTexture((w, h), format='RGBA8', data=gpu.types.Buffer('FLOAT', w * h * 4, px.tolist()))
        except Exception as e: print("look.preload_icons", mode, repr(e))

def release_icons():
    """V611 (R-S13): the textures go when the tool ends (and the pin icon previews with them)."""
    _ICON_TEX.clear()
    if _PREV[0] is not None:
        try: bpy.utils.previews.remove(_PREV[0])
        except Exception: pass
        _PREV[0] = None

def draw_icon(mode, cx, cy, dia, alpha=1.0):
    """V611 (M17): the mode icon centred on (cx, cy), `dia` pixels wide. False when there is no texture."""
    tex = icon_texture(mode)
    if tex is None: return False
    sh = gpu.shader.from_builtin('IMAGE_COLOR'); h = dia * 0.5
    b = batch_for_shader(sh, 'TRI_FAN', {"pos": ((cx - h, cy - h), (cx + h, cy - h), (cx + h, cy + h), (cx - h, cy + h)), "texCoord": ((0, 0), (1, 0), (1, 1), (0, 1))})
    gpu.state.blend_set('ALPHA_PREMULT'); sh.bind(); sh.uniform_sampler("image", tex); sh.uniform_float("color", (alpha, alpha, alpha, alpha)); b.draw(sh)   # V611 (R-S13): the alpha argument counts now (premultiplied: every channel scaled)
    gpu.state.blend_set('ALPHA'); return True   # V611 (SC-3): this call and the return were inside the comment of the line above (the function returned None, the blend mode stayed ALPHA_PREMULT); the PNGs are stored premultiplied (colour x alpha)

# ------------------------------------------------------------------ V611 (P8): Bone Colors
def bone_color(rig_name, bone_name):
    """V611 (P8): the colour of a bone for the highlights and lines (overlay option Bone Colors, wm.puppet_bone_colors). The pose bone's own colour wins, else the bone's (a rig's colour sets); a palette is resolved here: CUSTOM = the bone's own custom set, THEMEnn = the theme's bone colour set nn (the lighter "selected" tone of the set, readable on skin). None = option off, no such bone, or the default colour: the caller then keeps the level colour.
    Cheap on purpose: a few attribute reads, only called when the hovered control changes or when a drag line is drawn."""
    try:
        if not bpy.context.window_manager.puppet_bone_colors: return None
        ob = bpy.data.objects.get(rig_name); pb = ob.pose.bones.get(bone_name) if ob else None
        if pb is None: return None
        for c in (pb.color, pb.bone.color):
            if c.palette == 'CUSTOM': return tuple(float(x) for x in c.custom.select)[:3]
            if c.palette != 'DEFAULT': return tuple(float(x) for x in bpy.context.preferences.themes[0].bone_color_sets[int(c.palette[5:]) - 1].select)[:3]   # THEME01..THEME20: the theme's colour set
    except Exception: pass
    return None

# ------------------------------------------------------------------ V611 (P7): menu icons of the pin and lock entries
PIN_ICON_FILES = dict(PIN_LOC="pin_loc", PIN_ROT="pin_rot", LOCK_STOP="lock_stop", LOCK_ROT="lock_rot", LOCK_JOINT="lock_joint")   # made by make_pin_icons.py (the mode icon + a corner mark)
_PREV = [None]

def pin_icon(what):
    """V611 (P7): icon_value of a pin / lock entry of the puppet context menu (bpy.utils.previews, loaded once), 0 when there is none (the caller then uses the stock icon name)."""
    name = PIN_ICON_FILES.get(what)
    if name is None: return 0
    try:
        if _PREV[0] is None:
            import bpy.utils.previews, os
            pc = bpy.utils.previews.new(); d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons_png")
            for n in PIN_ICON_FILES.values(): pc.load(n, os.path.join(d, n + ".png"), 'IMAGE')
            _PREV[0] = pc
        return _PREV[0][name].icon_id
    except Exception as e: print("look.pin_icon", what, repr(e)); return 0

# ------------------------------------------------------------------ mode glyphs (B5, B6)
def glyph(mode, x, y, ui, fine=False, col=ORANGE, alpha=1.0, size=1.0, casing=True):
    """One small glyph centred on (x, y): MOVE point, ROTATE ring, SCALE square, BEND arc, TWIST spiral. Fine = smaller and thinner."""
    k = (0.68 if fine else 1.0) * size; s = 6.5 * ui * k; lw = 2.3 * ui * k; cc = (0, 0, 0, 0.55 * alpha); cl = (*col, alpha); ex = 2.2 * ui
    if mode in ICON_FILES and icon_texture(mode) is not None:   # V611 (M17): the same artwork as the header buttons, not a look-alike
        if casing: disc(x, y, 1.75 * s, (0, 0, 0, 0.45 * alpha))
        draw_icon(mode, x, y, 3.0 * s, alpha); return
    if mode == 'ROTATE':
        if casing: ring(x, y, s, lw + ex, cc)
        ring(x, y, s, lw, cl)
    elif mode == 'SCALE':
        if casing: rsquare(x, y, 0.82 * s + ex * 0.5, 0.3 * s, cc)
        rsquare(x, y, 0.82 * s, 0.22 * s, cl)
    elif mode == 'BEND':
        R = 1.25 * s; c0 = y - 0.75 * R; pts = [(x + R * math.cos(a), c0 + R * math.sin(a)) for a in np.linspace(math.radians(25), math.radians(155), 14)]
        if casing: strip(pts, lw + ex, cc); disc(*pts[0], lw * 0.5 + ex * 0.5, cc); disc(*pts[-1], lw * 0.5 + ex * 0.5, cc)
        strip(pts, lw, cl); disc(*pts[0], lw * 0.5, cl); disc(*pts[-1], lw * 0.5, cl)
    elif mode == 'SMOOTH':   # V611 (M5): the Smooth brush (slice C) had no glyph: a soft ring with a small wave inside, "relax towards calm"
        if casing: ring(x, y, s * 1.05, lw * 0.8 + ex, cc)
        ring(x, y, s * 1.05, lw * 0.8, (*col, alpha * 0.8)); w_ = [(x + u * s * 0.62, y + 0.28 * s * math.sin(u * math.pi * 2.0)) for u in np.linspace(-1, 1, 14)]; strip(w_, lw * 0.8, cl)
    elif mode == 'TWIST':   # V611 (M11): the T-like twist shape of the header's Twist button (a bar on a stem with a screw thread across the stem) instead of the small spiral that was hard to read
        bar = [(x - 1.05 * s, y + 0.95 * s), (x + 1.05 * s, y + 0.95 * s)]; stem = [(x, y + 0.95 * s), (x, y - 1.05 * s)]; th_ = [[(x - 0.55 * s, y + 0.25 * s - j * 0.55 * s), (x + 0.55 * s, y - 0.05 * s - j * 0.55 * s)] for j in range(2)]
        for seg in ([bar, stem] + th_):
            if casing: strip(seg, lw * 1.15 + ex, cc)
        for seg in ([bar, stem] + th_): strip(seg, lw * 1.15, cl)
    else:   # MOVE
        if casing: disc(x, y, 0.6 * s + ex * 0.5, cc)
        disc(x, y, 0.6 * s, cl)

def mode_now(wm): return getattr(wm, "facegrab_mode", "MOVE"), bool(getattr(wm, "facegrab_fine", False))

def drag_end(context, x, y, ui, col):
    """The mode glyph at the end of a body drag's line (puppet_window draws the line itself)."""
    return   # V611 (P2): no mode icon at the pointer any more (the user: the bubble in the navigation row is the only mode feedback); the drag line ends plain at the pointer

def drag_line(p0, p1, ui, mode, fine, col=ORANGE):
    """The line from the grab point to the mouse with a dot at the grab point and the mode glyph at the mouse (no X)."""
    strip([p0, p1], 5.0 * ui, (0, 0, 0, 0.8)); strip([p0, p1], 3.0 * ui, (*col, 1.0)); disc(p0[0], p0[1], 5 * ui, (0, 0, 0, 1)); disc(p0[0], p0[1], 3.6 * ui, (*col, 1.0))
    # V611 (P2): no glyph at the pointer end: just the line and the small point at the grabbed place

# ------------------------------------------------------------------ the top right corner (B6)
def corner(context, area, region):
    """(right, top, nav_h): the right edge of the free 3D view (left of the sidebar when it overlaps) and the top (below the headers when they overlap), and the height of the navigation gizmo block."""
    ui = ui_scale(); right = region.width; top = region.height; sp = area.spaces.active
    for r in area.regions:
        if r.type == 'UI' and r.width > 1 and region.width >= area.width - 1: right -= r.width
        if r.type in {'HEADER', 'TOOL_HEADER'} and r.height > 1 and r.alignment == 'TOP' and region.height >= area.height - 1: top -= r.height
    pv = context.preferences.view; nav = 0.0
    if getattr(sp, "show_gizmo", True) and getattr(sp, "show_gizmo_navigate", True):
        mt = getattr(pv, "mini_axis_type", 'GIZMO')
        if mt == 'GIZMO': nav = (float(getattr(pv, "gizmo_size_navigate_v3d", 80)) + 6.0) * ui
        elif mt == 'MINIMAL': nav = (float(getattr(pv, "mini_axis_size", 25)) * 2.0 + 14.0) * ui
    return right, top, nav

def badge_lit(S): return bool(S.get("held") or S.get("held_t") or S.get("held_fine") is not None or S.get("rmb"))

def draw_badge(context, area, region, S, mode, fine):
    """Rounded dark circle in the look of the navigation buttons, under the navigation gizmo; lights while a momentary key (Ctrl, Alt, Shift) or a right button drag holds the mode."""
    ui = ui_scale(); right, top, nav = corner(context, area, region); th = theme_ui().wcol_tool; lit = badge_lit(S)
    # V611 (M10): its own round bubble in the row of the navigation buttons, directly left of the button pill (the axis gizmo sits right of the pill). Measured at ui scale 1 and gizmo size 80: the axis centre is 50 px left of the free edge,
    # the pill spans 170 px to the left of that centre, its middle line is 20 px below the top; every size scales with the gizmo size and the ui scale. Without navigation buttons the bubble takes the place the pill would start at.
    pv = context.preferences.view; k = float(getattr(pv, "gizmo_size_navigate_v3d", 80)) / 80.0; r = 14 * k * ui; gap = 4 * ui; sp_ = area.spaces.active   # V611 (M17): measured in screenshots at ui scale 1 and 1.5: the nav pill is 28 px high x scale, its left edge 223 px x scale left of the free edge, its middle line 21.5 px x scale below the top; the bubble has the pill's height
    pill = nav and getattr(pv, "mini_axis_type", 'GIZMO') == 'GIZMO'
    if pill: cx = right - 223 * k * ui - gap - r; cy = top - 21.5 * k * ui
    elif nav: cx = right - nav - gap - r; cy = top - 20 * ui
    else: cx = right - 30 * ui; cy = top - 8 * ui - r
    bg = tuple(th.inner_sel) if lit else (0.224, 0.224, 0.224, 1.0); bg = (bg[0], bg[1], bg[2], max(bg[3], 0.85))   # V611 (M17): the resting bubble has the colour of the navigation pill (measured 57 / 255 on screen = 0.224: the shapes take sRGB values as they are)
    disc(cx, cy, r, bg)   # V611 (M17): no outer shadow ring any more, so the bubble is exactly as high as the pill
    if lit: ring(cx, cy, r - 1.0 * ui, 2.0 * ui, (*ORANGE, 0.95))
    glyph(mode, cx, cy, ui, fine, ORANGE if lit else tuple(th.text)[:3], 1.0, size=0.95 * (r / (14.0 * ui)), casing=False)   # V611 (M17): the real icon, about 70 % of the bubble

# ------------------------------------------------------------------ the shared extras of the face_grab 2D draw (B5, B6)
def draw_extras(ov, S, bridge, context):
    """Hover glyph (mode visible before pressing), drag line + glyph of a face drag, and the mode badge. Called at the end of Overlay.draw2d."""
    area = ov.area; region = context.region; wm = context.window_manager; ui = ui_scale()
    if area is None or region is None or not S.get("ready"): return
    if context.area != area: return   # V611 (R-N1): the badge, the brush ring and the drag line belong to the view of the tool, not to every 3D view or quad view of the window
    if bridge is not None and not bridge["tool"](context): return
    mode, fine = mode_now(wm); sp_ = area.spaces.active; rv3d = context.region_data
    gpu.state.depth_test_set('NONE'); gpu.state.blend_set('ALPHA')
    op = S.get("ops"); dr = getattr(op, "dr", None) if op else None
    if bridge is None or not bridge["busy"]():   # a body drag draws its own line and glyph in puppet_window
        xy = getattr(ov, "mouse_xy", None)
        if dr is not None and xy is not None and rv3d is not None and getattr(dr, "v", None) is not None:
            p = view3d_utils.location_3d_to_region_2d(region, rv3d, Vector(op.P[dr.v]))
            if p is not None: drag_line((p.x, p.y), xy, ui, mode, fine, bone_color(S["rig"], getattr(dr, "name", "")) or ORANGE)   # V611 (P8)
        # V611 (P2): the hover glyph beside the pointer is gone (the navigation row bubble is the mode feedback)
    draw_badge(context, area, region, S, mode, fine)
    st_ = S.get("smooth")   # V611 (M5): during a Smooth stroke a thin ring at the mouse shows the brush radius (the skin under it lights as on hover)
    if st_ is not None and rv3d is not None:
        r_px = st_.radius_px(region, rv3d)
        if r_px: ring(st_.last[0], st_.last[1], r_px, 1.6 * ui, (0, 0, 0, 0.55)); ring(st_.last[0], st_.last[1], r_px, 1.0 * ui, (1, 1, 1, 0.9))
    gpu.state.blend_set('NONE')

# ------------------------------------------------------------------ the level gizmo (B7)
def level_color(t):
    import face_grab as fg
    c = fg.C_LOW + (fg.C_MID - fg.C_LOW) * (2 * t) if t < 0.5 else fg.C_MID + (fg.C_HIGH - fg.C_MID) * (2 * t - 1); return tuple(float(x) for x in c)

def draw_wedge(x, cy, t, body, ui, a):
    """The level icon: a wedge that grows fatter and goes from blue to orange; Full body: a body silhouette in full orange."""
    if body:
        col = (*ORANGE, a); disc(x + 14 * ui, cy + 8 * ui, 4.6 * ui, col); _shape(x + 14 * ui, cy - 4 * ui, 12 * ui, 7.5 * ui, 5.5 * ui, 0.0, col); return
    col = (*level_color(t), a); h = (2.0 + 9.5 * t) * ui; L = 26 * ui; p = [(x, cy), (x + L, cy + h), (x + L, cy - h)]
    sh = gpu.shader.from_builtin('UNIFORM_COLOR'); sh.bind(); sh.uniform_float("color", col); gpu.state.blend_set('ALPHA'); batch_for_shader(sh, 'TRIS', {"pos": p}).draw(sh)
    strip([p[0], p[1], p[2], p[0]], 1.6 * ui, col)   # the antialiased rim

def draw_level(ov, cx, top, ui, a, S):
    """Level gizmo: rounded panel, wedge icon, the blue-to-orange rail with the handle, the percent as small text, a pin dot while the level is held."""
    import face_grab as fg
    pos, n, name = ov.slider; share = getattr(ov, "share", None); body = name == "Full body"; t = share if share is not None else fg.level_share(pos, n)
    rw = 180 * ui; W = rw + 130 * ui; H = 40 * ui; x0 = cx - W / 2; y0 = top - 14 * ui
    panel(x0, y0, W, H, 0.7 * a); cyy = y0 + H / 2
    draw_wedge(x0 + 14 * ui, cyy, t, body, ui, a); rx = x0 + 52 * ui
    for k in range(40): ov.rect(rx + rw * k / 40, cyy - 2 * ui, rx + rw * (k + 1) / 40 + 0.5, cyy + 2 * ui, (*fg.level_color(k, 40), 0.9 * a))
    if share is None and n > 1:
        for k in range(n): x = rx + rw * k / (n - 1); ov.rect(x - 0.8 * ui, cyy - 6 * ui, x + 0.8 * ui, cyy + 6 * ui, (1, 1, 1, 0.5 * a))
    hx = rx + rw * t; disc(hx, cyy, 7.5 * ui, (1, 1, 1, a)); disc(hx, cyy, 5.2 * ui, (*(ORANGE if body else level_color(t)), a))
    ov.text("%d %%" % round(100 * t), rx + rw + 12 * ui, cyy - 4 * ui, 11 * ui, (1, 1, 1, 0.75 * a))
    if S.get("level") is not None: disc(x0 + W - 12 * ui, cyy + 9 * ui, 3 * ui, (*ORANGE, a)); ring(x0 + W - 12 * ui, cyy + 9 * ui, 3 * ui, 1.2 * ui, (1, 1, 1, 0.6 * a))

# ------------------------------------------------------------------ mesh weights (B3, B4)
_wc = {}; _GW = {}   # V611 (R-S12): _GW[(mesh object name, vertex count, mesh data name)] = {group name: (vertex indices, weights)}, made once per mesh by prime_weights (at the end of the scan)
def _mesh_groups(ob):
    """V611 (R-S12): one pass over the mesh's vertices makes the index / weight arrays of EVERY vertex group (it was a full Python loop per newly hovered bone)."""
    key = (ob.name, len(ob.data.vertices), ob.data.name); t = _GW.get(key)
    if t is None:
        gname = {g.index: g.name for g in ob.vertex_groups}; ix = {n: [] for n in gname.values()}; wt = {n: [] for n in gname.values()}
        for v in ob.data.vertices:
            for g in v.groups:
                n = gname.get(g.group)
                if n is not None: ix[n].append(v.index); wt[n].append(g.weight)
        t = _GW[key] = {n: (np.array(ix[n], np.int64), np.array(wt[n], np.float32)) for n in ix}
    return t

def prime_weights(world):
    """V611 (R-S12): read every group weight of every target mesh once (called when the scan ends), so the first Bend hover or Full Body hover does not stall."""
    for nm in world.names:
        a, b = world.obj_of(nm); ob = bpy.data.objects.get(nm)
        if ob is not None and len(ob.data.vertices) == b - a: _mesh_groups(ob)

def group_weight(op, names):
    """(N,) float32 sum of the vertex group weights of `names` over all target meshes (cached: weights do not change with the pose)."""
    out = np.zeros(op.world.N, np.float32); names = frozenset(names)
    for nm in op.world.names:
        a, b = op.world.obj_of(nm); ob = bpy.data.objects.get(nm)
        if ob is None or len(ob.data.vertices) != b - a: continue   # subdivided view: no weights to read (as hand_bend.bend_target)
        key = (nm, b - a, names, ob.data.name); w = _wc.get(key)
        if w is None:
            groups = _mesh_groups(ob); w = np.zeros(b - a, np.float32)
            for n in names:
                if n in groups: i_, w_ = groups[n]; np.add.at(w, i_, w_)
            _wc[key] = w
        out[a:b] = np.minimum(1.0, out[a:b] + w)
    return out

def hand_weights(op, rig, bone, hands_xyz, i, finger_re):
    """Smooth weights (0..1) of the hand of `bone` with every finger: the bone and all its descendants, plus the finger-named bones that sit nearest to this hand."""
    pb = rig.pose.bones[bone]; names = set(); st = [pb]
    while st: x = st.pop(); names.add(x.name); st += list(x.children)
    M = np.array(rig.matrix_world)
    for x in rig.pose.bones:
        if finger_re.search(x.name) and x.name not in names:
            h = M[:3, :3] @ np.array(x.head) + M[:3, 3]
            if int(np.argmin(np.linalg.norm(hands_xyz - h, axis=1))) == i: names.add(x.name)
    return group_weight(op, names)

def bend_look(op, bt, key=None):
    """Bend feedback: the whole bendy bone's skin in orange, the part this drag changes (start / middle / end tangent) in blue on top."""
    ov = op.ov
    if bt is None: ov.set_area(op.P, op.world.tris, None); ov.set_sub(None, None, None, None); return
    g, u, W = bt; cw_ = getattr(bt, "chain_W", None); raw = cw_ if cw_ is not None else group_weight(op, {g}); raw = np.maximum(raw, W) * (1.0 - 0.75 * np.clip(W, 0, 1))   # V611 (F7): the orange is dimmed UNDER the blue part (25 % left): blue over full orange mixed to a muddy lilac on the tube arm; now the changed part reads blue, the rest of the chain orange   # V611 (BB6/F1): orange = the whole bendy CHAIN (bend2 BendTarget.chain_W), not the first bone's weight; a plain tuple still works
    ov.set_area(op.P, op.world.tris, raw, ORANGE, key=key if key is not None else (g, "bend", ov.label)); ov.set_sub(op.P, op.world.tris, W, BLUE)

