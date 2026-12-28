/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7301): the "Building Armature" panel. A rounded panel in the theme's
 * tooltip colors in every 3D view of the operator's window that shows the active mesh: the title
 * with the percentage, a progress bar and "Esc to stop".
 *
 * The look mirrors `hud_draw_build` and its helpers in `puppet_hud.cc` (#7368): same sizes and
 * colors. Merge both into one shared helper when both tools are in master. The differences:
 * - The text always has the size of the interface's widget text. In a narrow view the bar gets
 *   shorter; a view too narrow for the text gets no panel, and when none has room the largest one
 *   shows it over its sidebars. (The puppet panel shrinks its text until it cannot be read.)
 * - It is centered, but moves beside the redo panel and open popups instead of covering them, if
 *   need be over a sidebar: the operator is mostly run again from there, and its settings should
 *   stay readable meanwhile.
 * - The hint line goes away once the run can no longer be stopped, and the title names the
 *   weights, which can take long.
 *
 * How it gets on screen is not the puppet's way: that tool runs as a job and its regions redraw
 * normally. This operator blocks inside exec (the redo panel needs that), so the window is
 * composed once and every update copies that picture and draws on top, see #WindowSnapshot.
 *
 * Invariants:
 * - Updates read no screen, view layer or scene data: the constructor takes what they need.
 * - Updates from other threads are ignored.
 * - The destructor tags the areas of the window, so the panel does not stay on screen when the
 *   operator changed nothing (stopped with Esc, refused).
 */

#include <algorithm>
#include <cmath>
#include <optional>

#include "BLI_math_color_c.hh"
#include "BLI_string_utf8.hh"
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

#include "UI_interface.hh"
#include "UI_interface_c.hh"
#include "UI_resources.hh"

#include "WM_api.hh"
#include "WM_types.hh"
#include "WM_window_snapshot.hh"

#include "from_mesh_progress_panel.hh"

namespace blender::ed::armature::from_mesh {

/** At most this often (seconds) the window is redrawn for a new percentage: 5 a second. */
static constexpr double PANEL_REDRAW_MIN_INTERVAL = 0.2;

/** The fill of the bar, the orange of the Puppet panel. */
static const float3 PANEL_ORANGE(1.0f, 0.55f, 0.0f);

/* Sizes at UI scale 1 and the default text size. */
static constexpr float PANEL_WIDTH = 328.0f, PANEL_HEIGHT = 58.0f;
/** Left and right of the bar and the text. */
static constexpr float PANEL_MARGIN = 14.0f;
/** Kept free around the panel. */
static constexpr float PANEL_GAP = 8.0f;
static constexpr float TITLE_SIZE = 13.0f;
/** The puppet panel has 0.75: too little over the vertices of Edit Mode and over buttons. */
static constexpr float PANEL_OPACITY = 0.9f;

/* -------------------------------------------------------------------- */
/** \name Drawing
 * \{ */

/** Pixels per unit of the sizes above. Follows the UI scale and the widget text size. */
static float panel_scale()
{
  return ui::fontstyle_blf(UI_FSTYLE_WIDGET).size / UI_DEFAULT_TEXT_POINTS;
}

static const char *stage_title(const ProgressStage stage)
{
  return stage == ProgressStage::Weights ? IFACE_("Building Armature - Weights") :
                                           IFACE_("Building Armature");
}

static float text_width(const char *str, const float size)
{
  BLFStyle style = ui::fontstyle_blf(UI_FSTYLE_WIDGET);
  style.size = size;
  return BLF_width(style, str);
}

/** Width of the widest title and hint: no text ever leaves the panel, translated or not. */
static float text_width_max(const float scale)
{
  float width = text_width(IFACE_("Esc to stop"), UI_DEFAULT_TEXT_POINTS * scale);
  for (const ProgressStage stage : {ProgressStage::Analysis, ProgressStage::Weights}) {
    char title[256];
    SNPRINTF_UTF8(title, "%s   %d %%", stage_title(stage), 100);
    width = std::max(width, text_width(title, TITLE_SIZE * scale));
  }
  return width;
}

static void panel_rect(const rctf &rect, const float rad, const float4 &col)
{
  ui::draw_roundbox_4fv(&rect, true, rad, col);
}

/** Centered at \a x. */
static void panel_text(
    const char *str, const float x, const float y, const float size, const float4 &col)
{
  BLFStyle style = ui::fontstyle_blf(UI_FSTYLE_WIDGET);
  style.size = size;
  BLFDrawParams params;
  params.position = float3(x - 0.5f * BLF_width(style, str), y, 0.0f);
  params.color = col;
  BLF_draw(style, params, str);
}

static void panel_draw(const rctf &rect, const int percent, const ProgressStage stage)
{
  const float scale = panel_scale();
  const float cx = BLI_rctf_cent_x(&rect);

  const uiWidgetColors *wcol = &ui::theme::theme_get()->tui.wcol_tooltip;
  float inner[4], text_rgba[4];
  rgba_uchar_to_float(inner, wcol->inner);
  rgba_uchar_to_float(text_rgba, wcol->text);
  const float3 text(text_rgba[0], text_rgba[1], text_rgba[2]);
  const float rad = std::clamp(
      wcol->roundness * 20.0f * scale, 2.0f, 0.5f * BLI_rctf_size_y(&rect));
  panel_rect(rect, rad, float4(inner[0], inner[1], inner[2], PANEL_OPACITY));

  /* The bar: a track (white, 18 %) and the orange fill. */
  rctf bar;
  bar.xmin = rect.xmin + PANEL_MARGIN * scale;
  bar.xmax = rect.xmax - PANEL_MARGIN * scale;
  bar.ymin = rect.ymin + 22.0f * scale;
  bar.ymax = bar.ymin + 6.0f * scale;
  panel_rect(bar, 0.0f, float4(1.0f, 1.0f, 1.0f, 0.18f));
  if (percent > 0) {
    bar.xmax = bar.xmin + BLI_rctf_size_x(&bar) * 0.01f * float(percent);
    panel_rect(bar, 0.0f, float4(PANEL_ORANGE, 1.0f));
  }

  char title[256];
  SNPRINTF_UTF8(title, "%s   %d %%", stage_title(stage), percent);
  panel_text(title, cx, rect.ymin + 37.0f * scale, TITLE_SIZE * scale, float4(text, 0.95f));
  /* The way out, small and quiet. */
  if (stage == ProgressStage::Analysis) {
    panel_text(IFACE_("Esc to stop"),
               cx,
               rect.ymin + 8.0f * scale,
               UI_DEFAULT_TEXT_POINTS * scale,
               float4(text, 0.6f));
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Placing
 * \{ */

/** Size of the panel in pixels: the bar can be shorter than #width, never than #width_min. */
struct PanelSize {
  float width;
  float width_min;
  float height;
  float gap;
};

/** The panel in the middle of \a room, as wide as fits. */
static std::optional<rctf> place_centered(const rctf &room, const PanelSize &size)
{
  const float width = std::min(size.width, BLI_rctf_size_x(&room) - 2.0f * size.gap);
  if (width < size.width_min || BLI_rctf_size_y(&room) < size.height + 2.0f * size.gap) {
    return std::nullopt;
  }
  const float x = std::round(BLI_rctf_cent_x(&room) - 0.5f * width);
  const float y = std::round(BLI_rctf_cent_y(&room) - 0.5f * size.height);
  rctf rect;
  BLI_rctf_init(&rect, x, x + width, y, y + size.height);
  return rect;
}

static bool is_free(const rctf &rect, const Span<rctf> covers)
{
  return std::none_of(covers.begin(), covers.end(), [&](const rctf &cover) {
    return BLI_rctf_isect(&rect, &cover, nullptr);
  });
}

/**
 * The middle of \a room; when that covers one of \a covers (redo panel, popups), the middle of
 * what is left of the room on one side of a cover, the one nearest to the middle of the room.
 * Nothing when every side is too small.
 */
static std::optional<rctf> place_free(const rctf &room,
                                      const Span<rctf> covers,
                                      const PanelSize &size)
{
  const std::optional<rctf> middle = place_centered(room, size);
  if (middle && is_free(*middle, covers)) {
    return middle;
  }
  std::optional<rctf> best;
  float best_distance = 0.0f;
  for (const rctf &cover : covers) {
    rctf sides[4] = {room, room, room, room};
    sides[0].xmin = std::max(room.xmin, cover.xmax);
    sides[1].xmax = std::min(room.xmax, cover.xmin);
    sides[2].ymin = std::max(room.ymin, cover.ymax);
    sides[3].ymax = std::min(room.ymax, cover.ymin);
    for (const rctf &side : sides) {
      const std::optional<rctf> rect = place_centered(side, size);
      if (!rect || !is_free(*rect, covers)) {
        continue;
      }
      const float distance = std::hypot(BLI_rctf_cent_x(&*rect) - BLI_rctf_cent_x(&room),
                                        BLI_rctf_cent_y(&*rect) - BLI_rctf_cent_y(&room));
      if (!best || distance < best_distance) {
        best = rect;
        best_distance = distance;
      }
    }
  }
  return best;
}

void ProgressPanel::find_places(bContext *C)
{
  const float scale = panel_scale();
  PanelSize size;
  size.width_min = text_width_max(scale) + 2.0f * PANEL_MARGIN * scale;
  size.width = std::max(PANEL_WIDTH * scale, size.width_min);
  size.height = PANEL_HEIGHT * scale;
  size.gap = PANEL_GAP * scale;

  Scene *scene = WM_window_get_active_scene(win_);
  ViewLayer *view_layer = WM_window_get_active_view_layer(win_);
  BKE_view_layer_synced_ensure(*CTX_data_main(C), scene, view_layer);
  const Base *base = BKE_view_layer_active_base_get(view_layer);
  const bScreen *screen = WM_window_get_active_screen(win_);

  auto add_cover = [](Vector<rctf> &covers, const ARegion &region) {
    if (region.runtime->visible) {
      rctf cover;
      BLI_rctf_rcti_copy(&cover, &region.winrct);
      covers.append(cover);
    }
  };
  /* Open popups, also the redo panel as a popup (F9). */
  Vector<rctf> popups;
  for (const ARegion &region : screen->regionbase) {
    add_cover(popups, region);
  }

  /* The largest view, for when none has room. */
  std::optional<rctf> largest;
  rctf largest_region = {};
  Vector<rctf> largest_covers;
  ED_screen_areas_iter (win_, screen, area) {
    if (area->spacetype != SPACE_VIEW3D) {
      continue;
    }
    const View3D *v3d = reinterpret_cast<const View3D *>(area->spacedata.first());
    /* Local view: only the views that show the mesh being rigged. */
    if (base != nullptr && !BKE_base_is_visible(v3d, base)) {
      continue;
    }
    Vector<rctf> covers = popups;
    for (const ARegion &region : area->regionbase) {
      if (region.regiontype == RGN_TYPE_HUD) {
        add_cover(covers, region);
      }
    }
    for (ARegion &region : area->regionbase) {
      if (region.regiontype != RGN_TYPE_WINDOW || !region.runtime->visible) {
        continue;
      }
      /* Not under the overlapping headers and sidebars. */
      rctf room;
      BLI_rctf_rcti_copy(&room, ED_region_visible_rect(&region));
      BLI_rctf_translate(&room, float(region.winrct.xmin), float(region.winrct.ymin));
      rctf whole;
      BLI_rctf_rcti_copy(&whole, &region.winrct);
      /* Rather over the sidebars than over the redo panel, rather over that than nowhere. */
      if (const std::optional<rctf> rect = place_free(room, covers, size)) {
        places_.append(*rect);
      }
      else if (const std::optional<rctf> middle = place_centered(room, size)) {
        places_.append(place_free(whole, covers, size).value_or(*middle));
      }
      if (!largest || BLI_rctf_size_x(&room) * BLI_rctf_size_y(&room) >
                          BLI_rctf_size_x(&*largest) * BLI_rctf_size_y(&*largest))
      {
        largest = room;
        largest_region = whole;
        largest_covers = covers;
      }
    }
  }
  if (!places_.is_empty() || !largest) {
    return;
  }
  /* No view has room: over the sidebars of the largest one, at last over its neighbors. */
  if (const std::optional<rctf> free = place_free(largest_region, largest_covers, size)) {
    places_.append(*free);
    return;
  }
  const float x = BLI_rctf_cent_x(&*largest) - 0.5f * size.width_min;
  const float y = BLI_rctf_cent_y(&*largest) - 0.5f * size.height;
  rctf rect;
  BLI_rctf_init(&rect, x, x + size.width_min, y, y + size.height);
  rctf window;
  BLI_rctf_rcti_copy(&window, &snapshot_->rect());
  float offset[2];
  BLI_rctf_clamp(&rect, &largest_region, offset);
  BLI_rctf_clamp(&rect, &window, offset);
  places_.append(rect);
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Progress Panel
 * \{ */

ProgressPanel::ProgressPanel(bContext *C, const bool enabled)
{
  wmWindow *win = CTX_wm_window(C);
  if (!enabled || win == nullptr) {
    return;
  }
  win_ = win;
  WM_cursor_modal_set(win, WM_CURSOR_WAIT);
  snapshot_ = std::make_unique<WindowSnapshot>(C, win);
  if (snapshot_->is_valid()) {
    this->find_places(C);
    this->update(0.0f);
  }
}

ProgressPanel::~ProgressPanel()
{
  if (win_ == nullptr) {
    return;
  }
  if (!places_.is_empty()) {
    /* The panel must not stay on screen, and a message of a stopped run is to show at once (the
     * status bar is not tagged by anything else when nothing in the scene changed). */
    const bScreen *screen = WM_window_get_active_screen(win_);
    ED_screen_areas_iter (win_, screen, area) {
      ED_area_tag_redraw(area);
    }
  }
  WM_cursor_modal_restore(win_);
}

void ProgressPanel::update(const float fraction, const ProgressStage stage)
{
  if (win_ == nullptr || !BLI_thread_is_main()) {
    return;
  }
  /* Code the operator calls can end the busy cursor early (#WM_cursor_wait around bone heat). */
  if (win_->modalcursor != WM_CURSOR_WAIT) {
    WM_cursor_modal_set(win_, WM_CURSOR_WAIT);
  }
  if (places_.is_empty()) {
    return;
  }
  const int percent = int(std::lround(100.0f * std::clamp(fraction, 0.0f, 1.0f)));
  if (stage == stage_ &&
      (percent == percent_ || BLI_time_now_seconds() - time_ < PANEL_REDRAW_MIN_INTERVAL))
  {
    return;
  }
  percent_ = percent;
  stage_ = stage;
  time_ = BLI_time_now_seconds();
  snapshot_->present([&]() {
    for (const rctf &rect : places_) {
      panel_draw(rect, percent, stage);
    }
  });
}

/** \} */

}  // namespace blender::ed::armature::from_mesh
