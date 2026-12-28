/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7301): the "Building Armature" panel shown in the 3D views while the
 * operator runs. Its look mirrors the "Building Puppet" panel of `puppet_hud.cc` (#7368): when
 * both tools are in master, merge the two into one shared helper.
 */

#pragma once

#include "BLI_rect.hh"
#include "BLI_vector.hh"

namespace blender {

struct bContext;
struct GPUOffScreen;
struct wmWindow;

namespace ed::armature::from_mesh {

/**
 * The panel of one run, drawn while the operator blocks inside its exec callback; the busy cursor
 * with it. Both end with the object (every exit path of the operator).
 *
 * The window is composed once, when the object is made, so make it before anything in the scene is
 * changed. The updates only copy that picture and draw the panel on it (see
 * #WM_window_snapshot_present), so they may come at any time. Without a 3D view in the window, or
 * where the window cannot be drawn like this (stereo), only the busy cursor shows.
 */
class ProgressPanel {
 public:
  /** \a enabled false (short run, background): nothing at all happens. */
  ProgressPanel(bContext *C, bool enabled);
  ~ProgressPanel();
  ProgressPanel(const ProgressPanel &) = delete;
  ProgressPanel &operator=(const ProgressPanel &) = delete;

  /**
   * Progress of the whole run, 0..1. The window is redrawn when the whole percentage changed, at
   * most 5 times a second. \a can_stop false says that Esc no longer stops the run: the hint line
   * goes away, and it is drawn at once.
   */
  void update(float fraction, bool can_stop = true);

 private:
  /** The visible part of one 3D view region, in window pixels. */
  struct View {
    rcti region;
    rcti visible;
  };

  void present(int percent, bool can_stop);

  bContext *C_;
  wmWindow *win_ = nullptr;
  GPUOffScreen *snapshot_ = nullptr;
  Vector<View> views_;
  int percent_ = -1;
  bool can_stop_ = true;
  double time_ = 0.0;
};

}  // namespace ed::armature::from_mesh
}  // namespace blender
