/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7301): the "Building Armature" panel. A rounded panel in the theme's
 * tooltip colors at the center of every 3D view of the operator's window that shows the active
 * mesh: the title with the percentage, a progress bar and "Esc to stop".
 *
 * The drawing mirrors `hud_draw_build` and its helpers in `puppet_hud.cc` (#7368): same sizes,
 * colors, text layout and UI scale handling. Merge both into one shared helper when both tools are
 * in master. The one difference: the hint line goes away once the run can no longer be stopped.
 *
 * How it gets on screen is not the puppet's way: that tool runs as a job and its regions redraw
 * normally. This operator blocks inside exec (the redo panel needs that), so the window is
 * composed once and every update copies that picture and draws on top, see
 * #WM_window_snapshot_present.
 *
 * Invariants:
 * - Updates read no screen, view layer or scene data: the constructor takes what they need.
 * - Updates from other threads are ignored.
 * - The destructor tags the areas of the window, so the panel does not stay on screen when the
 *   operator changed nothing (stopped with Esc, refused).
 */

#include <algorithm>
#include <cmath>

#include "BLI_math_color_c.hh"
#include "BLI_string.hh"
#include "BLI_threads.hh"
#include "BLI_time.hh"

#include "BLF_api.hh"
#include "BLT_translation.hh"

#include "DNA_screen_types.h"
#include "DNA_theme_types.h"
#include "DNA_userdef_types.h"
#include "DNA_view3d_types.h"
#include "DNA_windowmanager_types.h"

#include "BKE_context.hh"
#include "BKE_layer.hh"
#include "BKE_screen.hh"

#include "ED_screen.hh"

#include "GPU_state.hh"

#include "UI_interface.hh"
#include "UI_resources.hh"

#include "WM_api.hh"
#include "WM_types.hh"

#include "from_mesh_progress_panel.hh"

namespace blender::ed::armature::from_mesh {

/** At most this often (seconds) the window is redrawn for a new percentage: 5 a second. */
static constexpr double PANEL_REDRAW_MIN_INTERVAL = 0.2;

/** The fill of the bar, the orange of the Puppet panel. */
static const float3 PANEL_ORANGE(1.0f, 0.55f, 0.0f);

static void panel_rect(const float x0,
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

/** Centered at \a x. */
static void panel_text(
    const char *str, const float x, const float y, const float size, const float4 &col)
{
  BLFStyle style = ui::fontstyle_blf(UI_FSTYLE_WIDGET);
  style.size = size;
  BLFDrawParams params;
  const float width = BLF_width(style, str);
  params.position = float3(x - 0.5f * width, y, 0.0f);
  params.color = col;
  BLF_draw(style, params, str);
}

/** One panel at the center of \a vr (window pixels). */
static void panel_draw(const rcti &vr, const float progress, const bool can_stop)
{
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

  const uiWidgetColors *wcol = &ui::theme::theme_get()->tui.wcol_tooltip;
  float inner[4], text_rgba[4];
  rgba_uchar_to_float(inner, wcol->inner);
  rgba_uchar_to_float(text_rgba, wcol->text);
  const float3 text(text_rgba[0], text_rgba[1], text_rgba[2]);
  const float rad = std::max(2.0f,
                             std::min({wcol->roundness * 20.0f * scale, 0.5f * h, 0.5f * w}));
  panel_rect(x0, y0, x0 + w, y0 + h, rad, float4(inner[0], inner[1], inner[2], 0.75f));

  /* The bar: a track (white, 18 %) and the orange fill. */
  const float bx0 = cx - 150.0f * scale;
  const float by0 = y0 + 22.0f * scale;
  panel_rect(bx0, by0, bx0 + 300.0f * scale, by0 + 6.0f * scale, 0.0f, float4(1, 1, 1, 0.18f));
  const float fill = 300.0f * scale * std::clamp(progress, 0.0f, 1.0f);
  if (fill > 0.0f) {
    panel_rect(bx0, by0, bx0 + fill, by0 + 6.0f * scale, 0.0f, float4(PANEL_ORANGE, 1.0f));
  }

  char title[64];
  SNPRINTF(title,
           "%s   %d %%",
           IFACE_("Building Armature"),
           int(std::lround(100.0f * std::clamp(progress, 0.0f, 1.0f))));
  panel_text(title, cx, y0 + 37.0f * scale, 13.0f * scale, float4(text, 0.95f));
  /* The way out, small and quiet. */
  if (can_stop) {
    panel_text(IFACE_("Esc to stop"), cx, y0 + 8.0f * scale, 11.0f * scale, float4(text, 0.6f));
  }
}

ProgressPanel::ProgressPanel(bContext *C, const bool enabled) : C_(C)
{
  wmWindow *win = CTX_wm_window(C);
  if (!enabled || win == nullptr) {
    return;
  }
  win_ = win;
  WM_cursor_modal_set(win, WM_CURSOR_WAIT);

  Scene *scene = WM_window_get_active_scene(win);
  ViewLayer *view_layer = WM_window_get_active_view_layer(win);
  BKE_view_layer_synced_ensure(*CTX_data_main(C), scene, view_layer);
  const Base *base = BKE_view_layer_active_base_get(view_layer);
  const bScreen *screen = WM_window_get_active_screen(win);
  ED_screen_areas_iter (win, screen, area) {
    if (area->spacetype != SPACE_VIEW3D) {
      continue;
    }
    const View3D *v3d = reinterpret_cast<const View3D *>(area->spacedata.first());
    /* Local view: only the views that show the mesh being rigged. */
    if (base != nullptr && !BKE_base_is_visible(v3d, base)) {
      continue;
    }
    for (ARegion &region : area->regionbase) {
      if (region.regiontype != RGN_TYPE_WINDOW || !region.runtime->visible) {
        continue;
      }
      View view;
      view.region = region.winrct;
      /* Not under the overlapping headers and sidebars. */
      view.visible = *ED_region_visible_rect(&region);
      BLI_rcti_translate(&view.visible, region.winrct.xmin, region.winrct.ymin);
      views_.append(view);
    }
  }
  if (views_.is_empty()) {
    return;
  }
  snapshot_ = WM_window_snapshot_new(C, win);
  this->update(0.0f);
}

ProgressPanel::~ProgressPanel()
{
  if (win_ == nullptr) {
    return;
  }
  if (snapshot_ != nullptr) {
    WM_window_snapshot_free(C_, win_, snapshot_);
    /* The panel must not stay on screen, and a message of a stopped run is to show at once (the
     * status bar is not tagged by anything else when nothing in the scene changed). */
    bScreen *screen = WM_window_get_active_screen(win_);
    ED_screen_areas_iter (win_, screen, area) {
      ED_area_tag_redraw(area);
    }
  }
  WM_cursor_modal_restore(win_);
}

void ProgressPanel::update(const float fraction, const bool can_stop)
{
  if (snapshot_ == nullptr || !BLI_thread_is_main()) {
    return;
  }
  const int percent = int(std::lround(100.0f * std::clamp(fraction, 0.0f, 1.0f)));
  const bool hint_changed = can_stop != can_stop_;
  if (!hint_changed &&
      (percent == percent_ || BLI_time_now_seconds() - time_ < PANEL_REDRAW_MIN_INTERVAL))
  {
    return;
  }
  this->present(percent, can_stop);
}

void ProgressPanel::present(const int percent, const bool can_stop)
{
  percent_ = percent;
  can_stop_ = can_stop;
  time_ = BLI_time_now_seconds();
  WM_window_snapshot_present(C_, win_, snapshot_, [&]() {
    for (const View &view : views_) {
      GPU_scissor_test(true);
      GPU_scissor(view.region.xmin,
                  view.region.ymin,
                  BLI_rcti_size_x(&view.region) + 1,
                  BLI_rcti_size_y(&view.region) + 1);
      panel_draw(view.visible, 0.01f * float(percent), can_stop);
      GPU_scissor_test(false);
    }
  });
}

}  // namespace blender::ed::armature::from_mesh
