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

#include <memory>

#include "BLI_rect.hh"
#include "BLI_vector.hh"

namespace blender {

class WindowSnapshot;
struct bContext;
struct wmWindow;

namespace ed::armature::from_mesh {

/** What the operator is doing: the title and the hint line follow it. */
enum class ProgressStage {
  /** Can be stopped with Esc. */
  Analysis,
  /** The scene is being changed, Esc is no longer looked for. */
  Armature,
  /** The weights can take long in one step (bone heat), so the title names them. */
  Weights,
};

/**
 * The panel of one run, drawn while the operator blocks inside its exec callback; the busy cursor
 * with it. Both end with the object (every exit path of the operator).
 *
 * The window is composed once, when the object is made, so make it before anything in the scene is
 * changed. The updates only copy that picture and draw the panel on it (see #WindowSnapshot), so
 * they may come at any time. Without a 3D view in the window, or where the window cannot be drawn
 * like this (stereo), only the busy cursor shows.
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
   * most 5 times a second; a new stage is drawn at once.
   */
  void update(float fraction, ProgressStage stage = ProgressStage::Analysis);

 private:
  void find_places(bContext *C);

  wmWindow *win_ = nullptr;
  std::unique_ptr<WindowSnapshot> snapshot_;
  /** Where the panel is drawn, in window pixels: one per 3D view with room for it. */
  Vector<rctf> places_;
  int percent_ = -1;
  ProgressStage stage_ = ProgressStage::Analysis;
  double time_ = 0.0;
};

}  // namespace ed::armature::from_mesh
}  // namespace blender
