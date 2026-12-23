/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * Puppet pose tool (BFA), part "Feedback" (#7368): two small panels drawn on top of the 3D views.
 *
 * 1. "Building Puppet": while the control scan runs (`puppet_scan.cc`) a panel in the centre of
 *    every 3D view that shows the Puppet tool of the armature being built: a rounded dark panel
 *    (the theme's tooltip colours), the title with the percentage, a progress bar and the line
 *    "Esc to stop". It is the signal that the controls are not ready yet (the hover shows body
 *    sections only until the build is done). It shows after 0.3 s, so a short build does not
 *    flash it. The status bar of the job stays as it was.
 * 2. Level pop-up: when Level, Auto or Full Body changes (Ctrl + wheel, the slider, the toggles of
 *    the header, popovers and right-click panel) a small panel shows the level as the highlight
 *    colours it: a wedge that grows and goes from blue to orange, the 40 step bar, one tick per
 *    control on offer under the pointer (Ctrl + wheel only), the handle and "NN %" (or "Full
 *    Body", and "Auto"). Holds 1.6 s, fades in 0.4 s, restarts on every change. Never permanent.
 *    Display setting "Level Pop-up" (Overlays popover, `pose.puppet_display`), on by default.
 *
 * How they are drawn, and why this way:
 * - The build panel is a POST_PIXEL draw callback of the 3D view's main region (the slot after the
 *   region was drawn, in region pixels), registered once at startup on the shared region type
 *   (#puppet_hud_register). It needs no active region, so it shows right after startup and file
 *   load, with the pointer on an area edge or in another window: the upstream cursor overlay it
 *   used before is only drawn for `screen->active_region`, which is null in those cases (review 6,
 *   N10). The price is a redraw of the 3D regions that show the panel, asked only when the whole
 *   percentage changed and at most 5 times a second (#puppet_hud_scan_tick), and one more when the
 *   scan ends so that the panel goes away.
 * - The pop-up is a WM cursor overlay (`WM_cursor_overlay_activate`, `SPACE_TYPE_ANY`,
 *   `RGN_TYPE_ANY`) registered only while a pop-up is alive. It is called once per window after
 * the regions were composed and draws into EVERY visible 3D view of that window in window
 *   coordinates: only the window is composed again (`do_draw_cursor_overlay`), the 3D regions are
 *   blitted from their buffers, so the 25 frames a second of the fade cost no region redraw. It
 *   always has an active region (the pop-up is anchored at the pointer, or the pointer is on a
 *   header or in a popover of the view).
 * - The pop-up fades with a main-thread timer (`BLI_timer_register`, the one `bpy.app.timers`
 *   uses): it tags a composite every 40 ms while the pop-up is alive and ends itself afterwards.
 *   It is not a wmJob: a scene-owned job shows up in the status bar ("Puppet Level 0 %" instead
 *   of the build) and disables redo while it lives (review 6, S1). The timer is not persistent
 *   (file load removes it) and `puppet_hud_free_all` unregisters it, nothing is left at exit.
 *   It is a timer and not a modal operator because the Level changes also come from RNA update
 *   callbacks, which have no context to start an operator with.
 *
 * Deviations of the pop-up from the Python prototype (`look.py` `draw_level`), complete as of
 * #7368 "Feedback" (the prototype is the reference, a merger should know where this differs):
 *  1. Position: at the pointer (Ctrl + wheel) or the last hover position, flipped and clamped into
 *     the view, not at the top centre. User requirement: it must not hide the part being judged.
 *  2. "Full Body" is written as text at the end of the bar (the prototype shows "100 %"), "Auto"
 *     as an orange line under the number; the pin dot (level held) is drawn as in the prototype.
 *  3. A line "Esc to stop" under the build panel's title; the prototype has no build panel of this
 *     kind (its scan runs in a modal with its own text).
 *  4. The text colour is the theme's tooltip text, not fixed white (custom themes), and the
 *     panel's width follows the measured text (translations of "Full Body" are wider than the
 *     English one) and shrinks in a small view. At the default size and in English it is the
 *     prototype's 310 px.
 *  5. The wedge, bar, handle and ticks are 1:1 (sizes, colours, alphas).
 *
 * Invariants:
 * - Everything here is runtime, nothing is saved. State is plain statics (no allocation).
 * - Region pointers kept here (`popup_region`, `hover_region`) are for pointer comparison only,
 *   against the live regions of the window being drawn, or looked up among the live regions
 *   first (`hud_find_region`). They are never dereferenced stale. A freed region's address can be
 *   reused by a new one (ABA): at worst a pop-up is anchored in a new view of the same window for
 *   its 2 seconds, which is harmless.
 * - The panels only draw in a 3D view whose tool is Puppet and whose active object is a pose
 *   armature (the build panel: the one being built); the pop-up also needs the display setting.
 * - Neither panel takes input. Nothing is blocked: the panel is the signal.
 * - Drawing only reads: no settings group of the tool is created from a draw callback.
 * - The overlay and the timer are removed on file load / exit (`puppet_hud_free_all`), nothing is
 *   left behind (checked with `--debug-memory`).
 */

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>

#include "MEM_guardedalloc.h"

#include "BLI_listbase.hh"
#include "BLI_math_base.hh"
#include "BLI_math_color_c.hh"
#include "BLI_rect.hh"
#include "BLI_string.hh"
#include "BLI_time.hh"
#include "BLI_timer.hh"
#include "BLI_utildefines.hh"

#include "BLF_api.hh"
#include "BLT_translation.hh"

#include "DNA_screen_types.h"
#include "DNA_theme_types.h" /* BFA - UI_SCALE_FAC (#7368) */
#include "DNA_userdef_types.h"
#include "DNA_windowmanager_types.h"
#include "DNA_workspace_types.h" /* BFA - bToolRef of the area (#7368) */

#include "BKE_context.hh"
#include "BKE_global.hh"
#include "BKE_main.hh"
#include "BKE_screen.hh"

#include "ED_screen.hh"
#include "ED_space_api.hh"

#include "GPU_immediate.hh"
#include "GPU_state.hh"
#include "GPU_vertex_format.hh"

#include "UI_interface.hh"
#include "UI_resources.hh"

#include "WM_api.hh"
#include "WM_toolsystem.hh"
#include "WM_types.hh"

#include "puppet_hud.hh"
#include "puppet_pick.hh"
#include "puppet_scan.hh"

namespace blender {

/* -------------------------------------------------------------------- */
/** \name Constants and State
 * \{ */

/** The panel shows after the build has run this long (seconds), so a short build does not flash.
 */
static constexpr double PANEL_DELAY = 0.3;
/** At most this often (seconds) the 3D regions are redrawn for a new percentage: 5 a second. */
static constexpr double PANEL_REDRAW_MIN_INTERVAL = 0.2;
/**
 * Pop-up: seconds fully visible after a change, then seconds of fade (prototype
 * `SLIDER_HOLD`).
 */
static constexpr double POPUP_HOLD = 1.6;
static constexpr double POPUP_FADE = 0.4;
/** Pop-up timer: composites per second while it is alive (the fade is smooth at 25). */
static constexpr double POPUP_TICK = 0.04;

/** The orange of the Puppet selector (prototype `C_HIGH`), the fill of the bar and Full Body. */
static const float3 HUD_ORANGE(1.0f, 0.55f, 0.0f);

struct HudState {
  /** The cursor overlay of the pop-up is registered. */
  bool overlay = false;
  /** The pop-up timer is registered (its `uuid` is the address of #g_hud). */
  bool timer = false;
  /** Last whole percentage that the 3D regions were redrawn for, -1 before the panel was shown. */
  int scan_percent = -1;
  /** `BLI_time_now_seconds()` of that redraw. */
  double scan_tag_time = 0.0;

  bool popup_active = false;
  double popup_start = 0.0;
  /** Pointer compare only. */
  const ARegion *popup_region = nullptr;
  /** Window coordinates of the pointer when the change started (Ctrl + wheel). */
  int2 popup_anchor = int2(0);
  bool popup_anchor_set = false;
  /** Candidate stops under the pointer when it started (ticks), 0 for none. */
  int popup_count = 0;

  /** Where the pointer last was over a 3D view (window coordinates), pointer compare only. */
  const ARegion *hover_region = nullptr;
  int2 hover_xy = int2(0);
};

static HudState g_hud;
/** Test numbers (`BFA_PUPPET_DEBUG` only): draws of the pop-up overlay, composite tags, draws of
 * the build panel and redraw requests of the 3D regions for it. */
static int g_debug_draws = 0;
static int g_debug_tags = 0;
static int g_debug_build_draws = 0;
static int g_debug_region_tags = 0;

static void hud_debug(const char *what, const int value = 0)
{
  if (puppet_debug_enabled()) {
    std::printf("PUPPET_HUD|%s|%d\n", what, value);
    std::fflush(stdout);
  }
}

static wmWindowManager *hud_wm()
{
  return G_MAIN ? G_MAIN->wm.first() : nullptr;
}

static bool hud_popup_alive(const double now)
{
  return g_hud.popup_active && now < g_hud.popup_start + POPUP_HOLD + POPUP_FADE;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Cursor Overlay
 * \{ */

static void hud_tag_redraw(wmWindowManager *wm)
{
  if (wm == nullptr) {
    return;
  }
  /* Every window: a 3D view can be in any of them. Only the composite, never a region. */
  for (wmWindow &win : wm->windows) {
    WM_cursor_overlay_tag_redraw(&win, nullptr);
  }
  g_debug_tags++;
}

static bool hud_poll(bContext * /*C*/)
{
  /* Called on every mouse move while registered: keep it to a few compares. */
  return hud_popup_alive(BLI_time_now_seconds());
}

static void hud_draw(bContext *C, const int2 &xy, const float2 &tilt, void *customdata);

/** Register the overlay when a pop-up is alive, remove it when not. */
static void hud_overlay_sync()
{
  wmWindowManager *wm = hud_wm();
  const bool want = g_hud.popup_active;
  if (want && !g_hud.overlay && wm != nullptr) {
    /* Never twice, whatever happened to the list before (file load, radial control). */
    WM_cursor_overlay_remove_by_type(wm, hud_draw, nullptr);
    WM_cursor_overlay_activate(SPACE_TYPE_ANY, RGN_TYPE_ANY, hud_poll, hud_draw, nullptr);
    g_hud.overlay = true;
    g_debug_draws = 0;
    g_debug_tags = 0;
    hud_debug("overlay_on");
  }
  else if (!want && g_hud.overlay) {
    if (wm != nullptr) {
      WM_cursor_overlay_remove_by_type(wm, hud_draw, nullptr);
    }
    g_hud.overlay = false;
    hud_debug("overlay_off_draws", g_debug_draws);
    hud_debug("overlay_off_tags", g_debug_tags);
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Drawing Helpers (window coordinates, pixels)
 * \{ */

static void hud_rect(const float x0,
                     const float y0,
                     const float x1,
                     const float y1,
                     const float rad,
                     const float4 &col)
{
  rctf rect;
  BLI_rctf_init(&rect, x0, x1, y0, y1);
  ui::draw_roundbox_4fv(&rect, true, rad, col);
}

static void hud_disc(const float cx, const float cy, const float r, const float4 &col)
{
  hud_rect(cx - r, cy - r, cx + r, cy + r, r, col);
}

static void hud_text(const char *str,
                     const float x,
                     const float y,
                     const float size,
                     const float4 &col,
                     const bool centre)
{
  BLFStyle style = ui::fontstyle_blf(UI_FSTYLE_WIDGET);
  style.size = size;
  BLFDrawParams params;
  const float width = BLF_width(style, str);
  params.position = float3(centre ? x - 0.5f * width : x, y, 0.0f);
  params.color = col;
  BLF_draw(style, params, str);
}

/** The panel of the prototype's `look.panel`: the tooltip colours and roundness of the theme. */
static void hud_panel(const float x0,
                      const float y0,
                      const float w,
                      const float h,
                      const float alpha,
                      const float scale)
{
  const uiWidgetColors *wcol = &ui::theme::theme_get()->tui.wcol_tooltip;
  float inner[4];
  rgba_uchar_to_float(inner, wcol->inner);
  const float4 col(inner[0], inner[1], inner[2], alpha);
  const float rad = std::max(2.0f,
                             std::min({wcol->roundness * 20.0f * scale, 0.5f * h, 0.5f * w}));
  hud_rect(x0, y0, x0 + w, y0 + h, rad, col);
}

/**
 * The visible part of a region (not under overlapping headers): in window coordinates for the
 * cursor overlay (the pop-up), in region coordinates for the region draw callback (the build
 * panel).
 */
static rcti hud_region_rect(ARegion &region, const bool window_coords)
{
  rcti rect = *ED_region_visible_rect(&region);
  if (window_coords) {
    BLI_rcti_translate(&rect, region.winrct.xmin, region.winrct.ymin);
  }
  return rect;
}

/** The text color of the theme's tooltip, the panel's own (never fixed white: custom themes). */
static float3 hud_theme_text_color()
{
  const uiWidgetColors *wcol = &ui::theme::theme_get()->tui.wcol_tooltip;
  float rgba[4];
  rgba_uchar_to_float(rgba, wcol->text);
  return float3(rgba[0], rgba[1], rgba[2]);
}

static float hud_text_width(const char *str, const float size)
{
  BLFStyle style = ui::fontstyle_blf(UI_FSTYLE_WIDGET);
  style.size = size;
  return BLF_width(style, str);
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name "Building Puppet" Panel
 * \{ */

static void hud_draw_build(ARegion &region, const float progress)
{
  /* Region coordinates: this runs in the region's draw callback. */
  const rcti vr = hud_region_rect(region, false);
  float scale = UI_SCALE_FAC;
  const float full_w = 328.0f * scale;
  /* A small view (Quad View): shrink the panel to fit instead of cutting it. */
  const float room = float(BLI_rcti_size_x(&vr)) - 8.0f * scale;
  if (room < full_w) {
    scale *= std::max(room, 40.0f * scale) / full_w;
  }
  const float w = 328.0f * scale;
  const float h = 58.0f * scale;
  const float x0 = 0.5f * float(vr.xmin + vr.xmax) - 0.5f * w;
  const float y0 = 0.5f * float(vr.ymin + vr.ymax) - 0.5f * h;
  const float cx = x0 + 0.5f * w;

  hud_panel(x0, y0, w, h, 0.75f, scale);

  const float3 text = hud_theme_text_color();

  /* The bar: a track (white, 18 %) and the orange fill. */
  const float bx0 = cx - 150.0f * scale;
  const float by0 = y0 + 22.0f * scale;
  hud_rect(bx0, by0, bx0 + 300.0f * scale, by0 + 6.0f * scale, 0.0f, float4(1, 1, 1, 0.18f));
  const float fill = 300.0f * scale * std::clamp(progress, 0.0f, 1.0f);
  if (fill > 0.0f) {
    hud_rect(bx0, by0, bx0 + fill, by0 + 6.0f * scale, 0.0f, float4(HUD_ORANGE, 1.0f));
  }

  char title[64];
  SNPRINTF(title,
           "%s   %d %%",
           IFACE_("Building Puppet"),
           int(std::lround(100.0f * std::clamp(progress, 0.0f, 1.0f))));
  hud_text(title, cx, y0 + 37.0f * scale, 13.0f * scale, float4(text, 0.95f), true);
  /* The way out, small and quiet. */
  hud_text(IFACE_("Esc to stop"), cx, y0 + 8.0f * scale, 11.0f * scale, float4(text, 0.6f), true);
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Level Pop-up
 * \{ */

/** The wedge icon: it grows and goes blue to orange with the level, a body for Full Body. */
static void hud_draw_wedge(const float x,
                           const float cy,
                           const float t,
                           const bool body,
                           const float scale,
                           const float a)
{
  if (body) {
    const float4 col(HUD_ORANGE, a);
    hud_disc(x + 14.0f * scale, cy + 8.0f * scale, 4.6f * scale, col);
    hud_rect(x + 2.0f * scale,
             cy - 11.5f * scale,
             x + 26.0f * scale,
             cy + 3.5f * scale,
             5.5f * scale,
             col);
    return;
  }
  const float4 col(puppet_level_color_at(t), a);
  const float h = (2.0f + 9.5f * t) * scale;
  const float len = 26.0f * scale;
  const float pts[3][2] = {{x, cy}, {x + len, cy + h}, {x + len, cy - h}};

  GPUVertFormat *format = immVertexFormat();
  const uint pos = GPU_vertformat_attr_add(format, "pos", gpu::VertAttrType::SFLOAT_32_32_32);
  GPU_blend(GPU_BLEND_ALPHA);
  immBindBuiltinProgram(GPU_SHADER_3D_UNIFORM_COLOR);
  immUniformColor4fv(col);
  immBegin(GPU_PRIM_TRIS, 3);
  for (const auto &p : pts) {
    immVertex3f(pos, p[0], p[1], 0.0f);
  }
  immEnd();
  immUnbindProgram();
  /* The antialiased rim, as the prototype. */
  float viewport[4];
  GPU_viewport_size_get_f(viewport);
  immBindBuiltinProgram(GPU_SHADER_3D_POLYLINE_UNIFORM_COLOR);
  immUniform2fv("viewportSize", &viewport[2]);
  immUniform1f("lineWidth", 1.6f * scale);
  immUniformColor4fv(col);
  immBegin(GPU_PRIM_LINE_LOOP, 3);
  for (const auto &p : pts) {
    immVertex3f(pos, p[0], p[1], 0.0f);
  }
  immEnd();
  immUnbindProgram();
}

/** Test only (`BFA_PUPPET_DEBUG` and the env var `name`): a text injected for a translation. */
static const char *hud_test_text(const char *name, const char *text)
{
  if (puppet_debug_enabled()) {
    if (const char *injected = std::getenv(name)) {
      return injected;
    }
  }
  return text;
}

static void hud_draw_popup(ARegion &region, const PuppetLevel &level, const float a)
{
  float scale = UI_SCALE_FAC;
  const bool body = level.level >= 100;
  const float t = std::clamp(float(level.level) / 100.0f, 0.0f, 1.0f);

  /* The texts first: the panel is as wide as they need (translations of "Full Body" are wider
   * than the English one, 92 px for the Spanish at 11 px), but never narrower than the
   * prototype's 66 px column. */
  char text[64];
  if (body) {
    SNPRINTF(text,
             "%s",
             hud_test_text("BFA_PUPPET_TEST_FULL_BODY",
                           CTX_IFACE_(BLT_I18NCONTEXT_OPERATOR_DEFAULT, "Full Body")));
  }
  else {
    SNPRINTF(text, "%d %%", level.level);
  }
  const char *auto_text = level.automatic ? hud_test_text("BFA_PUPPET_TEST_AUTO", IFACE_("Auto")) :
                                            nullptr;
  const float text_w = std::max(hud_text_width(text, 11.0f * scale),
                                auto_text ? hud_text_width(auto_text, 9.0f * scale) : 0.0f);
  float rail_w = 180.0f * scale;
  float w = rail_w + 64.0f * scale + std::max(66.0f * scale, text_w + 16.0f * scale);

  /* A small view (Quad View): shrink the whole panel to fit instead of cutting it, as the build
   * panel does. Everything in it is linear in the scale. */
  const rcti vr = hud_region_rect(region, true);
  const float room = float(BLI_rcti_size_x(&vr)) - 4.0f;
  if (room < w) {
    const float k = std::max(room, 40.0f * scale) / w;
    scale *= k;
    rail_w *= k;
    w *= k;
  }
  const float h = 40.0f * scale;
  if (puppet_debug_enabled()) {
    static int last_w = -1;
    if (int(w) != last_w) {
      last_w = int(w);
      hud_debug("popup_w", last_w);
      hud_debug("popup_text_w", int(text_w));
    }
  }

  /* Position: near the pointer (not covering what is under it), or the middle of the view. */
  float x0, y0;
  if (g_hud.popup_anchor_set) {
    const float off = 24.0f * scale;
    x0 = float(g_hud.popup_anchor.x) + off;
    y0 = float(g_hud.popup_anchor.y) + off;
    if (x0 + w > float(vr.xmax)) {
      x0 = float(g_hud.popup_anchor.x) - off - w;
    }
    if (y0 + h > float(vr.ymax)) {
      y0 = float(g_hud.popup_anchor.y) - off - h;
    }
    x0 = std::max(float(vr.xmin) + 2.0f, std::min(x0, float(vr.xmax) - w - 2.0f));
    y0 = std::max(float(vr.ymin) + 2.0f, std::min(y0, float(vr.ymax) - h - 2.0f));
  }
  else {
    x0 = 0.5f * float(vr.xmin + vr.xmax) - 0.5f * w;
    y0 = 0.5f * float(vr.ymin + vr.ymax) - 0.5f * h;
  }
  const float cy = y0 + 0.5f * h;
  const float3 ink = hud_theme_text_color();

  hud_panel(x0, y0, w, h, 0.7f * a, scale);
  hud_draw_wedge(x0 + 14.0f * scale, cy, t, body, scale, a);

  /* The bar: 40 steps of the level colour, blue to orange. */
  const float rx = x0 + 52.0f * scale;
  for (int k = 0; k < 40; k++) {
    hud_rect(rx + rail_w * float(k) / 40.0f,
             cy - 2.0f * scale,
             rx + rail_w * float(k + 1) / 40.0f + 0.5f,
             cy + 2.0f * scale,
             0.0f,
             float4(puppet_level_color_at(float(k) / 39.0f), 0.9f * a));
  }
  /* One tick per control on offer under the pointer. */
  if (g_hud.popup_count > 1) {
    for (int k = 0; k < g_hud.popup_count; k++) {
      const float tx = rx + rail_w * float(k) / float(g_hud.popup_count - 1);
      hud_rect(tx - 0.8f * scale,
               cy - 6.0f * scale,
               tx + 0.8f * scale,
               cy + 6.0f * scale,
               0.0f,
               float4(ink, 0.5f * a));
    }
  }
  /* The handle, in the level colour. */
  const float hx = rx + rail_w * t;
  hud_disc(hx, cy, 7.5f * scale, float4(ink, a));
  hud_disc(hx, cy, 5.2f * scale, float4(body ? HUD_ORANGE : puppet_level_color_at(t), a));

  /* The number (or Full Body), and Auto when the level follows the part under the pointer. */
  hud_text(text,
           rx + rail_w + 12.0f * scale,
           cy - 4.0f * scale,
           11.0f * scale,
           float4(ink, 0.75f * a),
           false);
  if (auto_text != nullptr) {
    hud_text(auto_text,
             rx + rail_w + 12.0f * scale,
             cy + 8.0f * scale,
             9.0f * scale,
             float4(HUD_ORANGE, 0.9f * a),
             false);
  }
  else {
    /* The pin dot of the prototype, with its ring: the level is held (Auto is off). */
    const float px = x0 + w - 12.0f * scale;
    const float py = cy + 9.0f * scale;
    hud_disc(px, py, 3.0f * scale, float4(HUD_ORANGE, a));
    rctf ring;
    BLI_rctf_init(
        &ring, px - 3.0f * scale, px + 3.0f * scale, py - 3.0f * scale, py + 3.0f * scale);
    ui::draw_roundbox_4fv_ex(
        &ring, nullptr, nullptr, 1.0f, float4(ink, 0.6f * a), 1.2f * scale, 3.0f * scale);
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Draw Callback
 * \{ */

/**
 * The build panel: the POST_PIXEL callback of the 3D view's main region (region pixels). Runs for
 * every 3D region that is drawn, so the first lines are the cheap rejects.
 */
static void hud_region_draw(const bContext *C, ARegion *region, void * /*arg*/)
{
  PuppetScanProgress sp;
  if (!puppet_scan_progress(sp) || sp.elapsed < PANEL_DELAY) {
    return;
  }
  const bToolRef *tref = WM_toolsystem_ref_from_context(C);
  if (tref == nullptr || !STREQ(tref->idname, "builtin.puppet")) {
    return;
  }
  const Object *ob_arm = puppet_active_pose_armature(C);
  if (ob_arm == nullptr || ob_arm->id.session_uid != sp.arm_uid) {
    return;
  }
  g_debug_build_draws++;
  const GPUBlend blend_prev = GPU_blend_get();
  GPU_blend(GPU_BLEND_ALPHA);
  hud_draw_build(*region, sp.progress);
  GPU_blend(blend_prev);
}

void puppet_hud_register()
{
  static bool done = false;
  if (done) {
    return;
  }
  const SpaceType *st = BKE_spacetype_from_id(SPACE_VIEW3D);
  ARegionType *art = st ? BKE_regiontype_from_id(st, RGN_TYPE_WINDOW) : nullptr;
  if (art == nullptr) {
    return;
  }
  done = true;
  /* Lives as long as the region type: freed with it at exit. */
  ED_region_draw_cb_activate(art, hud_region_draw, nullptr, REGION_DRAW_POST_PIXEL);
}

/** The pop-up: the cursor overlay, called for the active region, draws into every 3D view. */
static void hud_draw(bContext *C,
                     const int2 & /*xy*/,
                     const float2 & /*tilt*/,
                     void * /*customdata*/)
{
  const double now = BLI_time_now_seconds();
  if (!hud_popup_alive(now)) {
    return;
  }
  g_debug_draws++;
  const double fade_raw = std::clamp(
      (now - g_hud.popup_start - POPUP_HOLD) / POPUP_FADE, 0.0, 1.0);
  hud_debug("alpha_pct", int(std::lround(100.0 * (1.0 - fade_raw))));
  wmWindow *win = CTX_wm_window(C);
  bScreen *screen = win ? WM_window_get_active_screen(win) : nullptr;
  if (screen == nullptr) {
    return;
  }
  /* Fade: 1 for the hold time, then down to 0. */
  const float alpha = 1.0f - float(fade_raw);

  ScrArea *area_prev = CTX_wm_area(C);
  ARegion *region_prev = CTX_wm_region(C);
  GPU_blend(GPU_BLEND_ALPHA);
  for (ScrArea &area : screen->areabase) {
    if (area.spacetype != SPACE_VIEW3D) {
      continue;
    }
    for (ARegion &region : area.regionbase) {
      if (region.regiontype != RGN_TYPE_WINDOW || !region.runtime->visible ||
          &region != g_hud.popup_region)
      {
        continue;
      }
      /* The tool and the active object are read through the context of that view. */
      CTX_wm_area_set(C, &area);
      CTX_wm_region_set(C, &region);
      const bToolRef *tref = WM_toolsystem_ref_from_context(C);
      if (tref == nullptr || !STREQ(tref->idname, "builtin.puppet")) {
        continue;
      }
      if (puppet_active_pose_armature(C) == nullptr || alpha <= 0.0f) {
        continue;
      }
      GPU_scissor_test(true);
      GPU_scissor(region.winrct.xmin,
                  region.winrct.ymin,
                  BLI_rcti_size_x(&region.winrct) + 1,
                  BLI_rcti_size_y(&region.winrct) + 1);
      /* Read only: nothing is created in the tool's stored settings by drawing. */
      PuppetDisplay display;
      puppet_tool_display_get(C, display);
      PuppetLevel level;
      if (display.level_popup && puppet_tool_level_get(C, level, false)) {
        hud_draw_popup(region, level, alpha);
      }
    }
  }
  CTX_wm_area_set(C, area_prev);
  CTX_wm_region_set(C, region_prev);
  GPU_blend(GPU_BLEND_NONE);
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Scan Hooks
 * \{ */

/**
 * Ask the 3D regions that show the build panel to redraw. Only regions: the panel is drawn by
 * their own draw callback. The tool of a view is read from the area (`runtime.tool`) when known,
 * the draw callback checks it again with the full context.
 */
static void hud_tag_build_regions(wmWindowManager *wm)
{
  if (wm == nullptr) {
    return;
  }
  for (wmWindow &win : wm->windows) {
    bScreen *screen = WM_window_get_active_screen(&win);
    if (screen == nullptr) {
      continue;
    }
    for (ScrArea &area : screen->areabase) {
      if (area.spacetype != SPACE_VIEW3D) {
        continue;
      }
      if (area.runtime.is_tool_set && area.runtime.tool != nullptr &&
          !STREQ(area.runtime.tool->idname, "builtin.puppet"))
      {
        continue;
      }
      for (ARegion &region : area.regionbase) {
        if (region.regiontype == RGN_TYPE_WINDOW && region.runtime->visible) {
          ED_region_tag_redraw_no_rebuild(&region);
          g_debug_region_tags++;
        }
      }
    }
  }
}

void puppet_hud_scan_started()
{
  g_hud.scan_percent = -1;
  g_hud.scan_tag_time = 0.0;
  g_debug_build_draws = 0;
  g_debug_region_tags = 0;
}

void puppet_hud_scan_tick(wmWindowManager *wm, const float progress)
{
  PuppetScanProgress sp;
  if (!puppet_scan_progress(sp) || sp.elapsed < PANEL_DELAY) {
    return;
  }
  /* Whole percentages: a bar is not finer than that. At most 5 redraws a second on top of
   * that, whatever the speed of the build. The percentage is only stored when it was drawn, so a
   * change that came too early is picked up by a later tick. */
  const int percent = int(std::lround(100.0f * std::clamp(progress, 0.0f, 1.0f)));
  const double now = BLI_time_now_seconds();
  if (percent != g_hud.scan_percent &&
      (g_hud.scan_percent < 0 || now - g_hud.scan_tag_time >= PANEL_REDRAW_MIN_INTERVAL))
  {
    if (g_hud.scan_percent < 0) {
      hud_debug("first_panel_ms", int(sp.elapsed * 1000.0));
    }
    g_hud.scan_percent = percent;
    g_hud.scan_tag_time = now;
    hud_tag_build_regions(wm);
    hud_debug("pct", percent);
  }
}

void puppet_hud_scan_ended()
{
  const bool panel_was_up = g_hud.scan_percent >= 0;
  g_hud.scan_percent = -1;
  if (panel_was_up) {
    /* One more redraw, so the regions are drawn again without the panel. */
    hud_tag_build_regions(hud_wm());
    hud_debug("build_draws", g_debug_build_draws);
    hud_debug("build_region_tags", g_debug_region_tags);
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Level Pop-up: Triggers and Timer
 * \{ */

/**
 * The pop-up's timer (main thread): a composite every tick while it is alive, then it ends itself.
 * Not a wmJob, see the file header (review 6, S1).
 */
static double hud_timer(uintptr_t /*uuid*/, void * /*user_data*/)
{
  wmWindowManager *wm = hud_wm();
  if (hud_popup_alive(BLI_time_now_seconds())) {
    hud_tag_redraw(wm);
    return POPUP_TICK;
  }
  /* Over: one composite to remove the last frame, then the overlay goes. */
  g_hud.popup_active = false;
  g_hud.popup_region = nullptr;
  g_hud.timer = false;
  hud_debug("popup_end");
  hud_tag_redraw(wm);
  hud_overlay_sync();
  return -1.0;
}

/** Find the window and the live 3D region `region` points to, null when it is gone. */
static ARegion *hud_find_region(wmWindowManager *wm, const ARegion *region, wmWindow **r_win)
{
  for (wmWindow &win : wm->windows) {
    bScreen *screen = WM_window_get_active_screen(&win);
    if (screen == nullptr) {
      continue;
    }
    for (ScrArea &area : screen->areabase) {
      if (area.spacetype != SPACE_VIEW3D) {
        continue;
      }
      for (ARegion &candidate : area.regionbase) {
        if (&candidate == region && candidate.regiontype == RGN_TYPE_WINDOW) {
          *r_win = &win;
          return &candidate;
        }
      }
    }
  }
  return nullptr;
}

static ARegion *hud_first_region(wmWindowManager *wm, wmWindow **r_win)
{
  for (wmWindow &win : wm->windows) {
    bScreen *screen = WM_window_get_active_screen(&win);
    if (screen == nullptr) {
      continue;
    }
    for (ScrArea &area : screen->areabase) {
      if (area.spacetype != SPACE_VIEW3D) {
        continue;
      }
      for (ARegion &region : area.regionbase) {
        if (region.regiontype == RGN_TYPE_WINDOW && region.runtime->visible) {
          *r_win = &win;
          return &region;
        }
      }
    }
  }
  return nullptr;
}

static void hud_popup_start(wmWindowManager *wm,
                            const ARegion *region,
                            const bool anchor_set,
                            const int2 anchor,
                            const int count)
{
  g_hud.popup_active = true;
  g_hud.popup_start = BLI_time_now_seconds();
  g_hud.popup_region = region;
  g_hud.popup_anchor_set = anchor_set;
  g_hud.popup_anchor = anchor;
  g_hud.popup_count = count;
  hud_debug("popup_start", count);
  hud_overlay_sync();
  if (!g_hud.timer) {
    BLI_timer_register(uintptr_t(&g_hud), hud_timer, nullptr, nullptr, POPUP_TICK, false);
    g_hud.timer = true;
  }
  hud_tag_redraw(wm);
}

void puppet_hud_level_show_at_pointer(const bContext *C, const int count)
{
  wmWindowManager *wm = hud_wm();
  wmWindow *win = CTX_wm_window(C);
  const ARegion *region = CTX_wm_region(C);
  wmWindow *win_found = nullptr;
  if (wm == nullptr || win == nullptr || region == nullptr ||
      hud_find_region(wm, region, &win_found) == nullptr)
  {
    puppet_hud_level_show_from_panel();
    return;
  }
  hud_popup_start(wm, region, true, int2(win->runtime->eventstate->xy), count);
}

void puppet_hud_level_show_from_panel()
{
  wmWindowManager *wm = hud_wm();
  if (wm == nullptr) {
    return;
  }
  wmWindow *win = nullptr;
  ARegion *region = g_hud.hover_region ? hud_find_region(wm, g_hud.hover_region, &win) : nullptr;
  bool anchor_set = region != nullptr;
  if (region == nullptr) {
    region = hud_first_region(wm, &win);
  }
  if (region == nullptr) {
    return;
  }
  hud_popup_start(wm, region, anchor_set, g_hud.hover_xy, 0);
}

void puppet_hud_note_hover(const ARegion *region, const int mval[2])
{
  g_hud.hover_region = region;
  g_hud.hover_xy = int2(region->winrct.xmin + mval[0], region->winrct.ymin + mval[1]);
}

void puppet_hud_popup_end()
{
  if (!g_hud.popup_active) {
    return;
  }
  hud_debug("popup_cut_short");
  /* The timer sees it is over at its next tick and removes the overlay. */
  g_hud.popup_start = BLI_time_now_seconds() - (POPUP_HOLD + POPUP_FADE) - 1.0;
}

void puppet_hud_free_all()
{
  if (g_hud.timer) {
    /* A no-op when the timers are gone already (exit). */
    BLI_timer_unregister(uintptr_t(&g_hud));
  }
  wmWindowManager *wm = hud_wm();
  if (g_hud.overlay && wm != nullptr) {
    WM_cursor_overlay_remove_by_type(wm, hud_draw, nullptr);
  }
  g_hud = HudState();
}

/** \} */

}  // namespace blender
