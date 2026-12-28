/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup wm
 *
 * BFA - see `WM_window_snapshot.hh` for what this is and why it is a file of its own.
 */

#include <cstring>

#include "MEM_guardedalloc.h"

#include "DNA_screen_types.h"
#include "DNA_windowmanager_types.h"

#include "BLI_math_vector_types.hh"
#include "BLI_rect.hh"
#include "BLI_threads.hh"

#include "BKE_context.hh"
#include "BKE_global.hh"
#include "BKE_screen.hh"

#include "ED_screen.hh"

#include "GHOST_IWindow.hh"

#include "GPU_context.hh"
#include "GPU_framebuffer.hh"
#include "GPU_state.hh"
#include "GPU_texture.hh"

#include "WM_api.hh"
#include "WM_types.hh"
#include "WM_window_snapshot.hh" /* Own include. */
#include "wm_window.hh"
#include "wm_window_private.hh"

namespace blender {

static bool window_is_shown(const wmWindow *win)
{
  if (G.background || win == nullptr || win->runtime->ghostwin == nullptr) {
    return false;
  }
  const GHOST_IWindow *ghost_window = static_cast<GHOST_IWindow *>(win->runtime->ghostwin);
  return ghost_window->getState() != GHOST_kWindowStateMinimized;
}

/** A visible region that was never drawn has no buffer: the picture would have a hole. */
static bool window_has_all_buffers(const wmWindow *win)
{
  const bScreen *screen = WM_window_get_active_screen(win);
  ED_screen_areas_iter (win, screen, area) {
    for (const ARegion &region : area->regionbase) {
      if (region.runtime->visible && region.runtime->draw_buffer == nullptr) {
        return false;
      }
    }
  }
  return true;
}

/** Make the window drawable, run \a fn as one frame of it, restore the drawable and context. */
void WindowSnapshot::run_frame(const FunctionRef<void()> fn)
{
  wmWindowManager *wm = CTX_wm_manager(C_);
  wmWindow *win_prev = CTX_wm_window(C_);
  ScrArea *area_prev = CTX_wm_area(C_);
  ARegion *region_prev = CTX_wm_region(C_);
  wmWindow *drawable_prev = wm->runtime->windrawable;

  GPU_context_main_lock();
  GPU_render_begin();
  CTX_wm_window_set(C_, win_);
  wm_window_make_drawable(wm, win_);
  GPU_context_begin_frame(static_cast<GPUContext *>(win_->runtime->gpuctx));

  fn();

  GPU_context_end_frame(static_cast<GPUContext *>(win_->runtime->gpuctx));
  if (drawable_prev != nullptr && drawable_prev != win_) {
    wm_window_make_drawable(wm, drawable_prev);
  }
  GPU_render_end();
  GPU_context_main_unlock();

  CTX_wm_window_set(C_, win_prev);
  CTX_wm_area_set(C_, area_prev);
  CTX_wm_region_set(C_, region_prev);
}

WindowSnapshot::WindowSnapshot(bContext *C, wmWindow *win) : C_(C), win_(win)
{
  /* Stereo windows are composed per eye, they get no picture. */
  if (!BLI_thread_is_main() || !window_is_shown(win) || WM_stereo3d_enabled(win, false) ||
      !window_has_all_buffers(win))
  {
    return;
  }
  /* Decorations are not in the picture, #present draws them. */
  WM_window_rect_calc(win, &rect_);

  this->run_frame([&]() {
    int size[2];
    /* The existing way to compose a window from inside an operator. It reads the pixels back,
     * once per run; in return the static functions of `wm_draw.cc` stay as they are. */
    uint8_t *pixels = WM_window_pixels_read_from_offscreen(C_, win_, size);
    if (pixels == nullptr) {
      return;
    }
    const int width = BLI_rcti_size_x(&rect_);
    const int height = BLI_rcti_size_y(&rect_);
    if (width > 0 && height > 0 && rect_.xmin >= 0 && rect_.ymin >= 0 && rect_.xmax <= size[0] &&
        rect_.ymax <= size[1])
    {
      /* The rows of `rect_` to the front of the buffer (nothing moves without decorations), and
       * opaque: 3D views leave alpha 0 where nothing was rendered. */
      for (int y = 0; y < height; y++) {
        uint8_t *row = pixels + size_t(y) * width * 4;
        const uint8_t *source = pixels +
                                (size_t(y + rect_.ymin) * size[0] + size_t(rect_.xmin)) * 4;
        if (row != source) {
          std::memmove(row, source, size_t(width) * 4);
        }
        for (int x = 0; x < width; x++) {
          row[x * 4 + 3] = 255;
        }
      }
      picture_ = GPU_offscreen_create(width,
                                      height,
                                      false,
                                      gpu::TextureFormat::UNORM_8_8_8_8,
                                      GPU_TEXTURE_USAGE_SHADER_READ,
                                      false,
                                      nullptr);
      if (picture_ != nullptr) {
        GPU_texture_update(GPU_offscreen_color_texture(picture_), GPU_DATA_UBYTE, pixels);
      }
    }
    MEM_delete(pixels);
  });
}

WindowSnapshot::~WindowSnapshot()
{
  if (picture_ != nullptr) {
    this->run_frame([&]() { GPU_offscreen_free(picture_); });
  }
}

bool WindowSnapshot::present(const FunctionRef<void()> draw_over)
{
  if (picture_ == nullptr || !BLI_thread_is_main() || !window_is_shown(win_)) {
    return false;
  }
  /* Resized (or decorated differently) during the run: the picture no longer fits. */
  rcti rect;
  WM_window_rect_calc(win_, &rect);
  if (!BLI_rcti_compare(&rect, &rect_)) {
    return false;
  }
  this->run_frame([&]() {
    const GPUBlend blend_prev = GPU_blend_get();
    wm_window_swap_buffer_acquire(win_);
#ifdef WITH_GHOST_CSD
    /* First, it clears the window. */
    if (WM_window_is_csd(win_)) {
      WM_window_csd_draw_titlebar(win_);
    }
#endif
    wmWindowViewport(win_);
    GPU_offscreen_draw_to_screen(picture_, rect_.xmin, rect_.ymin);
    draw_over();
#ifdef WITH_GHOST_CSD
    if (WM_window_is_csd(win_)) {
      WM_window_csd_draw_corner_mask(win_);
    }
#endif
    wmWindowViewport(win_);
    GPU_blend(blend_prev);
    wm_window_swap_buffer_release(win_);
  });
  return true;
}

}  // namespace blender
