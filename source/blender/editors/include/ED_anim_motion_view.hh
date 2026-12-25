/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edanimation
 *
 * BFA - Motion View: live motion paths in the 3D view, public API. BFA-only.
 *
 * What it is: the editor side of the paths. It decides what is drawn (subjects, frame range,
 * colours, key frames) from the motion cache (#ED_anim_motion_cache.hh) and publishes it as an
 * immutable #Snapshot. The 3D view overlay (`overlay_motion_view.hh`) only reads that snapshot.
 * It is the live counterpart of Blender's motion path overlay (`overlay_motion_path.hh`): same
 * switches (Overlays and its Motion Paths option), but nothing is baked.
 *
 * Threading: everything runs on the main thread. The snapshot pointer is swapped under a mutex and
 * the data behind it never changes, so a reader may keep it for as long as it needs.
 *
 * Invariants:
 * - The cache is only synced and filled from the window timer of this module (or the test
 *   action), never from drawing.
 * - The snapshot holds plain values only: no ID or depsgraph pointers. Objects and scenes are
 *   named by their `ID::session_uid`, so a snapshot stays safe after undo or file load.
 * - Nothing is saved: the settings are a runtime struct.
 *
 * Known limits
 * ------------
 * - During a transform drag, the path of a keyed channel updates on release only: Blender writes
 *   the key when the transform ends. A live preview during the drag is planned together with path
 *   editing (#7415).
 * - Keys on subframes get no dot.
 * - NLA strips outside tweak mode give no key dots.
 * - A file that fails to open still turns Motion View off.
 */

#pragma once

#include <cstdint>
#include <memory>
#include <string>

#include "BLI_array.hh"
#include "BLI_math_vector_types.hh"
#include "BLI_vector.hh"

namespace blender {

struct wmOperatorType;

namespace ed::motion_view {

enum PathColor : int {
  PATH_COLOR_SPEED = 0,
  PATH_COLOR_EVENNESS = 1,
  PATH_COLOR_PLAIN = 2,
};

/** Runtime settings, shared by all windows. Not saved. */
struct Settings {
  bool paths = true;
  /** A dot at every frame. Key points and the current frame are drawn without it too. */
  bool dots = true;
  /** A short mark across the path at every frame, so the spacing reads as timing. */
  bool ticks = true;
  bool keys = true;
  int path_color = PATH_COLOR_SPEED;
  /** 0: the scene (or preview) range, else this many frames each side of the current frame. */
  int path_window = 0;
  float path_alpha = 1.0f;
  float path_thickness = 2.0f;
  /** Distance per frame that gets the hottest colour. 0: the 95th percentile of the path. */
  float speed_scale = 0.0f;
  /** Upper number of objects whose paths are followed (each has a cache of its own). */
  int max_objects = 32;
};

/** Bits of #PathData::flags. */
enum PathFrameFlag : uint8_t {
  /** The frame is cached: the position and colour are valid. */
  PATH_FRAME_CACHED = 1 << 0,
  PATH_FRAME_KEY = 1 << 1,
  /** An edit dropped the frame and it is not filled again yet: the position is the last known one.
   * Drawn like a cached frame, never set together with #PATH_FRAME_CACHED. */
  PATH_FRAME_HELD = 1 << 2,
};

/** The path of one bone point or object. Only points that move have one. Immutable after
 * publication. */
struct PathData {
  /** `ID::session_uid` of the original object. */
  uint32_t object_uid = 0;
  /** Object name, or `object:bone`. */
  std::string label;
  /** True when the point is the bone head (see the rule in anim_motion_view.cc). */
  bool use_head = false;
  int frame_start = 0;
  /* One entry per frame from #frame_start on. */
  Array<float3> positions;
  /** Display (sRGB) colours. */
  Array<float3> colors;
  Array<uint8_t> flags;
  /** Distance per frame, the value the speed colour is made of. */
  Array<float> speed;
};

/** Everything the overlay draws. */
struct Snapshot {
  /** `ID::session_uid` of the scene the paths belong to: views of other scenes draw nothing. */
  uint32_t scene_uid = 0;
  Settings settings;
  Vector<std::shared_ptr<const PathData>> paths;
};

/** The current snapshot, null while Motion View is off. Safe to call from drawing. */
std::shared_ptr<const Snapshot> snapshot_get();

}  // namespace ed::motion_view

void ANIM_OT_bfa_motion_view_run(wmOperatorType *ot);
void ANIM_OT_bfa_motion_view_set(wmOperatorType *ot);

}  // namespace blender
