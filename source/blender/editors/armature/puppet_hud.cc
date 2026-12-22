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
 *    flash it. The status bar bar of the job stays as it was.
 * 2. Level pop-up: when Level, Auto or Full Body changes (Ctrl + wheel, the slider, the toggles of
 *    the header, popovers and right-click panel) a small panel shows the level as the highlight
 *    colours it: a wedge that grows and goes from blue to orange, the 40 step bar, one tick per
 *    control on offer under the pointer (Ctrl + wheel only), the handle and "NN %" (or "Full
 *    Body", and "Auto"). Holds 1.6 s, fades in 0.4 s, restarts on every change. Never permanent.
 *    Display setting "Level Pop-up" (Overlays popover, `pose.puppet_display`), on by default.
 *
 * How it is drawn, and why this way:
 * - One WM cursor overlay (`WM_cursor_overlay_activate`, `SPACE_TYPE_ANY`, `RGN_TYPE_ANY`)
 *   registered only while a scan runs or a pop-up is alive, removed when both are over. It is
 *   called once per window after the regions were composed, for the active region whatever
 *   editor that is, and draws into EVERY visible 3D view of that window in window coordinates. A
 *   region callback would need the whole 3D region (scene, overlay engine) to redraw for every
 *   frame of the panel; here only the window is composed again (`do_draw_cursor_overlay`), the
 *   3D regions are blitted from their buffers: no change to the draw engine, no region redraw.
 * - The scan job tags a composite only when the whole percentage changes (at most 100 times for a
 *   build), never a region. The pop-up fades with a tiny wmJob (`WM_JOB_TYPE_PUPPET_HUD`) whose
 *   worker only waits: its main-thread timer tags a composite every 40 ms while the pop-up is
 *   alive and ends the job when it is over. A job and not a modal operator because the Level
 *   changes also come from RNA update callbacks, which have no context to start an operator
 *   with, and a job needs no event handling: it can never swallow or delay an event. File load
 *   and exit kill it with the other jobs.
 *
 * Invariants:
 * - Everything here is runtime, nothing is saved. State is plain statics (no allocation).
 * - Region pointers kept here (`popup_region`, `hover_region`) are for pointer comparison only,
 *   against the live regions of the window being drawn. They are never dereferenced stale.
 * - The panels only draw in a 3D view whose tool is Puppet and whose active object is a pose
 *   armature (the build panel: the one being built); the pop-up also needs the display setting.
 * - Neither panel takes input. Nothing is blocked: the panel is the signal.
 * - The overlay is removed on file load / exit (`puppet_hud_free_all`) and the job is killed by
 *   the job system, so nothing is left behind (checked with `--debug-memory`).
 */

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>

#include "MEM_guardedalloc.h"

#include "BLI_listbase.hh"
#include "BLI_math_base.hh"
#include "BLI_math_color_c.hh"
#include "BLI_rect.hh"
#include "BLI_string.hh"
#include "BLI_time.hh"
#include "BLI_utildefines.hh"

#include "BLF_api.hh"
#include "BLT_translation.hh"

#include "DNA_screen_types.h"
#include "DNA_theme_types.h" /* BFA - UI_SCALE_FAC (#7368) */
#include "DNA_userdef_types.h"
#include "DNA_windowmanager_types.h"

#include "BKE_context.hh"
#include "BKE_global.hh"
#include "BKE_main.hh"
#include "BKE_screen.hh"

#include "ED_screen.hh"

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
/** Pop-up: seconds fully visible after a change, then seconds of fade (prototype `SLIDER_HOLD`).
 */
static constexpr double POPUP_HOLD = 1.6;
static constexpr double POPUP_FADE = 0.4;
/** Pop-up timer: composites per second while it is alive (the fade is smooth at 25). */
static constexpr double POPUP_TICK = 0.04;

/** The orange of the Puppet selector (prototype `C_HIGH`), the fill of the bar and Full Body. */
static const float3 HUD_ORANGE(1.0f, 0.55f, 0.0f);

struct HudState {
  /** The cursor overlay is registered. */
  bool overlay = false;
  /** A scan runs (set at its start, cleared at its end): the overlay must be there. */
  bool scan_active = false;
  /** Last whole percentage that was drawn, -1 before the panel was shown. */
  int scan_percent = -1;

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
/** Test numbers (`BFA_PUPPET_DEBUG` only): how often the overlay drew, how often it was tagged. */
static int g_debug_draws = 0;
static int g_debug_tags = 0;

static void hud_debug(const char *what, const int value = 0)
{
  if (puppet_debug_enabled()) {
    std::printf("PUPPET_HUD|%s|%d\n", what, value);
    std::fflush(stdout);
  }
}

/** The job that ticks the pop-up. Owned by the job system, this is only its customdata. */
struct HudJob {
  std::atomic<bool> done = false;
};
static HudJob *g_job = nullptr;
/** True while `hud_popup_job_ensure` replaces a job that was about to leave. */
static bool g_job_replacing = false;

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
  PuppetScanProgress sp;
  if (puppet_scan_progress(sp) && sp.elapsed >= PANEL_DELAY) {
    return true;
  }
  return hud_popup_alive(BLI_time_now_seconds());
}

static void hud_draw(bContext *C, const int2 &xy, const float2 &tilt, void *customdata);

/** Register the overlay when something wants it, remove it when nothing does. */
static void hud_overlay_sync()
{
  wmWindowManager *wm = hud_wm();
  const bool want = g_hud.scan_active || g_hud.popup_active;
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

/** The visible part of a region (not under overlapping headers), in window coordinates. */
static rcti hud_region_rect(ARegion &region)
{
  rcti rect = *ED_region_visible_rect(&region);
  BLI_rcti_translate(&rect, region.winrct.xmin, region.winrct.ymin);
  return rect;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name "Building Puppet" Panel
 * \{ */

static void hud_draw_build(ARegion &region, const float progress)
{
  const rcti vr = hud_region_rect(region);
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

  const uiWidgetColors *wcol = &ui::theme::theme_get()->tui.wcol_tooltip;
  float text_rgba[4];
  rgba_uchar_to_float(text_rgba, wcol->text);
  const float3 text(text_rgba[0], text_rgba[1], text_rgba[2]);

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

static void hud_draw_popup(ARegion &region, const PuppetLevel &level, const float a)
{
  const float scale = UI_SCALE_FAC;
  const bool body = level.level >= 100;
  const float t = std::clamp(float(level.level) / 100.0f, 0.0f, 1.0f);
  const float rail_w = 180.0f * scale;
  const float w = rail_w + 130.0f * scale;
  const float h = 40.0f * scale;

  /* Position: near the pointer (not covering what is under it), or the middle of the view. */
  const rcti vr = hud_region_rect(region);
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
               float4(1, 1, 1, 0.5f * a));
    }
  }
  /* The handle, in the level colour. */
  const float hx = rx + rail_w * t;
  hud_disc(hx, cy, 7.5f * scale, float4(1, 1, 1, a));
  hud_disc(hx, cy, 5.2f * scale, float4(body ? HUD_ORANGE : puppet_level_color_at(t), a));

  /* The number (or Full Body), and Auto when the level follows the part under the pointer. */
  char text[64];
  if (body) {
    SNPRINTF(text, "%s", CTX_IFACE_(BLT_I18NCONTEXT_OPERATOR_DEFAULT, "Full Body"));
  }
  else {
    SNPRINTF(text, "%d %%", level.level);
  }
  hud_text(text,
           rx + rail_w + 12.0f * scale,
           cy - 4.0f * scale,
           11.0f * scale,
           float4(1, 1, 1, 0.75f * a),
           false);
  if (level.automatic) {
    hud_text(IFACE_("Auto"),
             rx + rail_w + 12.0f * scale,
             cy + 8.0f * scale,
             9.0f * scale,
             float4(HUD_ORANGE, 0.9f * a),
             false);
  }
  else {
    /* The pin dot of the prototype: the level is held (Auto is off). */
    hud_disc(x0 + w - 12.0f * scale, cy + 9.0f * scale, 3.0f * scale, float4(HUD_ORANGE, a));
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Draw Callback
 * \{ */

static void hud_draw(bContext *C,
                     const int2 & /*xy*/,
                     const float2 & /*tilt*/,
                     void * /*customdata*/)
{
  const double now = BLI_time_now_seconds();
  PuppetScanProgress sp;
  const bool build = puppet_scan_progress(sp) && sp.elapsed >= PANEL_DELAY;
  const bool popup = hud_popup_alive(now);
  if (!build && !popup) {
    return;
  }
  g_debug_draws++;
  if (popup) {
    const double fade = std::clamp((now - g_hud.popup_start - POPUP_HOLD) / POPUP_FADE, 0.0, 1.0);
    hud_debug("alpha_pct", int(std::lround(100.0 * (1.0 - fade))));
  }
  wmWindow *win = CTX_wm_window(C);
  bScreen *screen = win ? WM_window_get_active_screen(win) : nullptr;
  if (screen == nullptr) {
    return;
  }
  /* Fade: 1 for the hold time, then down to 0. */
  const float fade = float(
      std::clamp((now - g_hud.popup_start - POPUP_HOLD) / POPUP_FADE, 0.0, 1.0));
  const float alpha = popup ? 1.0f - fade : 0.0f;

  ScrArea *area_prev = CTX_wm_area(C);
  ARegion *region_prev = CTX_wm_region(C);
  GPU_blend(GPU_BLEND_ALPHA);
  for (ScrArea &area : screen->areabase) {
    if (area.spacetype != SPACE_VIEW3D) {
      continue;
    }
    for (ARegion &region : area.regionbase) {
      if (region.regiontype != RGN_TYPE_WINDOW || !region.runtime->visible) {
        continue;
      }
      /* The tool and the active object are read through the context of that view. */
      CTX_wm_area_set(C, &area);
      CTX_wm_region_set(C, &region);
      const bToolRef *tref = WM_toolsystem_ref_from_context(C);
      if (tref == nullptr || !STREQ(tref->idname, "builtin.puppet")) {
        continue;
      }
      const Object *ob_arm = puppet_active_pose_armature(C);
      if (ob_arm == nullptr) {
        continue;
      }
      GPU_scissor_test(true);
      GPU_scissor(region.winrct.xmin,
                  region.winrct.ymin,
                  BLI_rcti_size_x(&region.winrct) + 1,
                  BLI_rcti_size_y(&region.winrct) + 1);
      if (build && ob_arm->id.session_uid == sp.arm_uid) {
        hud_draw_build(region, sp.progress);
      }
      if (popup && alpha > 0.0f && &region == g_hud.popup_region) {
        PuppetDisplay display;
        puppet_tool_display_get(C, display);
        PuppetLevel level;
        if (display.level_popup && puppet_tool_level_get(C, level)) {
          hud_draw_popup(region, level, alpha);
        }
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

void puppet_hud_scan_started()
{
  g_hud.scan_active = true;
  g_hud.scan_percent = -1;
  hud_overlay_sync();
}

void puppet_hud_scan_tick(wmWindowManager *wm, const float progress)
{
  PuppetScanProgress sp;
  if (!puppet_scan_progress(sp) || sp.elapsed < PANEL_DELAY) {
    return;
  }
  /* Whole percentages: a bar is not finer than that, and it caps the composites at 101. */
  const int percent = int(std::lround(100.0f * std::clamp(progress, 0.0f, 1.0f)));
  if (percent != g_hud.scan_percent) {
    if (g_hud.scan_percent < 0) {
      hud_debug("first_panel_ms", int(sp.elapsed * 1000.0));
    }
    g_hud.scan_percent = percent;
    hud_tag_redraw(wm);
    hud_debug("pct", percent);
  }
}

void puppet_hud_scan_ended()
{
  if (!g_hud.scan_active) {
    return;
  }
  g_hud.scan_active = false;
  g_hud.scan_percent = -1;
  /* One more composite, so the regions' own buffers (without the panel) are shown again. */
  hud_tag_redraw(hud_wm());
  hud_overlay_sync();
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Level Pop-up: Triggers and Timer
 * \{ */

static void hud_job_run(void *customdata, wmJobWorkerStatus *worker_status)
{
  /* Only waits: the main thread says when the pop-up is over. Killed jobs leave through `stop`. */
  HudJob *job = static_cast<HudJob *>(customdata);
  while (!job->done && !worker_status->stop) {
    BLI_time_sleep_ms(10);
  }
}

static void hud_job_timer(void *customdata)
{
  HudJob *job = static_cast<HudJob *>(customdata);
  wmWindowManager *wm = hud_wm();
  if (hud_popup_alive(BLI_time_now_seconds())) {
    hud_tag_redraw(wm);
    return;
  }
  /* Over: one composite to remove the last frame, then the job and the overlay go. */
  g_hud.popup_active = false;
  g_hud.popup_region = nullptr;
  hud_debug("popup_end");
  job->done = true;
  hud_tag_redraw(wm);
  hud_overlay_sync();
}

static void hud_job_free(void *customdata)
{
  if (g_job == customdata) {
    g_job = nullptr;
  }
  MEM_delete(static_cast<HudJob *>(customdata));
  if (!g_job_replacing && g_hud.popup_active) {
    /* Killed before the pop-up was over (file load, exit): it ends with its timer. The window
     * manager is still alive here, so the overlay can go now. */
    g_hud.popup_active = false;
    g_hud.popup_region = nullptr;
    hud_overlay_sync();
  }
}

/** Start the timer job in `win` (nothing when one runs already: it ticks until the end time). */
static void hud_popup_job_ensure(wmWindowManager *wm, wmWindow *win)
{
  Scene *scene = WM_window_get_active_scene(win);
  if (g_job != nullptr && g_job->done) {
    /* The worker is leaving (a change came in the few milliseconds before the job was reaped):
     * it cannot be woken up, the job system waits for it and a new one takes over. */
    g_job_replacing = true;
    WM_jobs_kill_type(wm, nullptr, WM_JOB_TYPE_PUPPET_HUD);
    g_job_replacing = false;
  }
  wmJob *wm_job = WM_jobs_get(
      wm, win, scene, "Puppet Level", eWM_JobFlag(0), WM_JOB_TYPE_PUPPET_HUD);
  if (WM_jobs_is_running(wm_job)) {
    return;
  }
  g_job = MEM_new<HudJob>(__func__);
  WM_jobs_customdata_set(wm_job, g_job, hud_job_free);
  WM_jobs_timer(wm_job, POPUP_TICK, 0, 0, hud_job_timer);
  WM_jobs_callbacks(wm_job, hud_job_run, nullptr, nullptr, nullptr);
  WM_jobs_start(wm, wm_job);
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
                            wmWindow *win,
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
  hud_popup_job_ensure(wm, win);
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
  hud_popup_start(wm, win_found, region, true, int2(win->runtime->eventstate->xy), count);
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
  hud_popup_start(wm, win, region, anchor_set, g_hud.hover_xy, 0);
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
  /* The timer sees it is over at its next tick, ends the job and removes the overlay. */
  g_hud.popup_start = BLI_time_now_seconds() - (POPUP_HOLD + POPUP_FADE) - 1.0;
}

void puppet_hud_free_all()
{
  wmWindowManager *wm = hud_wm();
  if (g_hud.overlay && wm != nullptr) {
    WM_cursor_overlay_remove_by_type(wm, hud_draw, nullptr);
  }
  g_hud = HudState();
}

/** \} */

}  // namespace blender
