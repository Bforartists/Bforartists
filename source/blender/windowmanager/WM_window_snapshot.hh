/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup wm
 *
 * BFA - drawing on top of the last frame of a window while an operator blocks inside its exec
 * callback, for a progress panel (first user: Armature from Mesh, #7301).
 *
 * A file of its own, so that no upstream file changes in a weekly merge. It is in the window
 * manager because it needs its private parts: making a window drawable, swapping its buffers and
 * drawing client side decorations.
 */

#pragma once

#include "BLI_function_ref.hh"
#include "BLI_rect.hh"

namespace blender {

struct bContext;
struct GPUOffScreen;
struct wmWindow;

/**
 * A picture of one window, composed ONCE when the object is made, from the region buffers that
 * already exist. #present copies it to the window, draws on top and swaps.
 *
 * #WM_redraw_windows is not used for this: it lays out regions (also the popup whose button may
 * have started the operator) and runs notifiers and region drawing in the middle of the operator.
 *
 * Invariants:
 * - No events, handlers, timers, notifiers or layouts run here.
 * - #present reads no screen, scene or depsgraph data, so the operator may be half way through
 *   its changes. Make the object before the first change.
 * - The context and the drawable window are as before after every call.
 * - Main thread only. The window must outlive the object.
 */
class WindowSnapshot {
 public:
  WindowSnapshot(bContext *C, wmWindow *win);
  ~WindowSnapshot();
  WindowSnapshot(const WindowSnapshot &) = delete;
  WindowSnapshot &operator=(const WindowSnapshot &) = delete;

  /** False when there is no picture: background, minimized, stereo, a region never drawn. */
  bool is_valid() const
  {
    return picture_ != nullptr;
  }

  /** The part of the window the picture covers (all of it but client side decorations). */
  const rcti &rect() const
  {
    return rect_;
  }

  /**
   * Show the picture with \a draw_over on top (window pixels). Returns false and leaves the window
   * alone when it is minimized or was resized meanwhile.
   */
  bool present(FunctionRef<void()> draw_over);

 private:
  void run_frame(FunctionRef<void()> fn);

  bContext *C_;
  wmWindow *win_;
  GPUOffScreen *picture_ = nullptr;
  rcti rect_ = {};
};

}  // namespace blender
