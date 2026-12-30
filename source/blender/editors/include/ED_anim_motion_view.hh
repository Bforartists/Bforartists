/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edanimation
 *
 * BFA - Motion View: live motion paths and onion skins in the 3D view, public API. BFA-only.
 *
 * What it is: the editor side. It decides what is drawn (subjects, frame range, colours, key
 * frames, ghost frames, hover and fades) from the motion cache (#ED_anim_motion_cache.hh) and
 * publishes it as an immutable #Snapshot. The 3D view overlay (`overlay_motion_view.hh`) only
 * reads that snapshot.
 *
 * Words used here:
 * - Ghost: the meshes of a subject as they are at another frame, drawn see-through.
 * - Onion skins: ghosts before and after a centre frame, at a fixed step.
 * - Section: the onion skins around the frame of the hovered path point instead of the current
 * one.
 * - Hover ghost: the one highlighted ghost at the hovered frame.
 * It is the live counterpart of Blender's motion path overlay (`overlay_motion_path.hh`): same
 * switches (Overlays and its Motion Paths option), but nothing is baked.
 *
 * Threading: everything runs on the main thread. The snapshot pointer is swapped under a mutex and
 * the data behind it never changes, so a reader may keep it for as long as it needs.
 *
 * Invariants:
 * - The cache is only synced and filled from the window timer of this module (or the test
 *   action), never from drawing.
 * - The snapshot holds plain values and immutable shared frame blocks of the cache only: no ID or
 *   depsgraph pointers. Objects and scenes are named by their `ID::session_uid`, so a snapshot
 *   stays safe after undo or file load.
 * - Fades are computed by the timer and baked into the snapshot (#GhostEntry::alpha). A new
 *   snapshot is published only when something visible changed, so an idle view is not redrawn.
 * - The settings live on the scene as system properties (see anim_motion_view_settings.cc), the
 *   runtime only holds a copy that the timer step reads again every time.
 *
 * Known limits
 * ------------
 * - During a transform drag, the path of a keyed channel updates on release only: Blender writes
 *   the key when the transform ends. Drags on the path itself (ED_anim_motion_path.hh) are live.
 * - Keys on subframes get no dot.
 * - NLA strips outside tweak mode give no key dots.
 * - In X-ray and wireframe shading other objects do not hide ghosts: those modes have no depth of
 *   other objects (bones behave the same). The subjects themselves still do.
 * - The floor grid draws over ghosts.
 * - The GPU memory cap of the ghost batches is per 3D view.
 * - Meshes the cache excludes (simulated, hair bodies) have no ghost.
 */

#pragma once

#include <algorithm>
#include <cstdint>
#include <memory>
#include <string>

#include "BLI_array.hh"
#include "BLI_math_vector_types.hh"
#include "BLI_string_ref.hh"
#include "BLI_vector.hh"

#include "DNA_userdef_types.h"

#include "ED_anim_motion_cache.hh"

namespace blender {

struct BLFDrawParams;
struct BLFStyle;
struct Main;
struct Object;
struct Scene;
struct View3D;
struct ScrArea;
struct bContext;
struct wmOperatorType;

namespace ed::motion_view {

/**
 * The width of a one pixel line of Motion View in this UI: Preferences > Interface > Line Width as
 * other overlays and gizmos follow it (`U.pixelsize`), on top of the UI scale. `U.pixelsize` holds
 * the UI scale in whole steps only, the rest of it is added here, so at whole scales a line is as
 * wide as Blender's own lines. Every Motion View line takes its width from this.
 */
inline float line_scale()
{
  const float whole = float(std::max(1, int(U.dpi) / 64));
  return U.pixelsize * std::max(1.0f, U.scale_factor / whole);
}

/** Ghost shading (#Settings::ghost_shading). */
enum GhostShading : int {
  /** The mesh's own normals. */
  GHOST_SHADING_SMOOTH = 0,
  /** No normals are kept: less memory and fill time, faces show. */
  GHOST_SHADING_FLAT = 1,
};

enum PathColor : int {
  PATH_COLOR_SPEED = 0,
  PATH_COLOR_EVENNESS = 1,
  PATH_COLOR_PLAIN = 2,
};

/** Which frames get onion skins (#Settings::ghost_show_on). */
enum GhostShowOn : int {
  /** Every #Settings::ghost_step frames. */
  GHOST_ON_FRAMES = 0,
  /** At the keyframes, the ones the motion paths show as key points. */
  GHOST_ON_KEYFRAMES = 1,
};

/** Which subjects get onion skins (#Settings::ghost_objects). */
enum GhostObjects : int {
  GHOST_OBJECTS_ACTIVE = 0,
  GHOST_OBJECTS_SELECTED = 1,
};

enum PathRange : int {
  /** The scene (or preview) range. */
  PATH_RANGE_SCENE = 0,
  /** #Settings::path_before and #Settings::path_after frames around the current frame. */
  PATH_RANGE_AROUND = 1,
};

enum TracerColor : int {
  /** The theme's X, Y and Z colours. */
  TRACER_COLOR_AXIS = 0,
  /** Coloured like the paths (#PathColor), by the tracer's own motion. */
  TRACER_COLOR_PATH = 1,
};

/** Where the rotation axes and their tracers are drawn (#Settings::rotation_range). */
enum RotationRange : int {
  /** Fading out from the current frame, and from the hovered one. */
  ROTATION_RANGE_AROUND = 0,
  /** Over the whole path. */
  ROTATION_RANGE_PATH = 1,
};

/**
 * The settings in use. Those with an RNA property (`Scene.bfa_motion_view`) are stored per scene,
 * see #settings_read. The others (timing of the hover) are fixed.
 */
struct Settings {
  bool paths = true;
  /** A dot at every frame. Key points and the current frame are drawn without it too. */
  bool dots = true;
  /** A short mark across the path at every frame, so the spacing reads as timing. */
  bool ticks = true;
  bool keys = true;
  /** Key points and handles can be clicked and dragged. */
  bool path_edit = true;
  /** Tangent handles of the selected keys. */
  bool path_handles = true;
  /** The smooth brush (Shift-drag on a path): radius in pixels at UI scale 1, and strength. */
  float smooth_radius = 80.0f;
  float smooth_strength = 0.5f;
  int path_color = PATH_COLOR_SPEED;
  int path_range = PATH_RANGE_SCENE;
  int path_before = 24;
  int path_after = 24;
  float path_alpha = 1.0f;
  float path_thickness = 2.0f;
  /** Distance per frame that gets the hottest colour. 0: the 95th percentile of the path. */
  float speed_scale = 0.0f;
  /** With more than #focus_above moving paths in a view, only some are drawn in full there
   * (#Snapshot::path_focus). */
  bool focus_active = true;
  int focus_above = 12;
  /** Upper number of objects whose paths are followed (each has a cache of its own). */
  int max_objects = 32;
  /** Upper number of frames a path shows: a longer range is cut to this many around the current
   * frame. Onion skins keep the whole range. */
  int max_frames = 300;

  /* Rotation: a path shows only where a point is, not how the subject is turned. */

  /** Axes at the key points, the current and the hovered frame. The master switch of the rotation
   * display.
   * Size, range and frames hold for the axes and the tracers alike. */
  bool rotation_axes = false;
  /** Which of the local X, Y and Z axis are shown, for the axes and the tracers alike. */
  bool rotation_axis_x = true;
  bool rotation_axis_y = true;
  bool rotation_axis_z = true;
  /** Their length in pixels at UI scale 1. The tracers run through their tips. */
  float rotation_axes_size = 20.0f;
  /** #RotationRange. */
  int rotation_range = ROTATION_RANGE_AROUND;
  /** Frames before and after the current and the hovered frame with axes and tracers, with
   * #ROTATION_RANGE_AROUND. */
  int rotation_frames = 8;
  /** The tips of the shown axes traced through the frames. */
  bool axis_tracers = false;
  /** #TracerColor. */
  int tracer_color = TRACER_COLOR_AXIS;

  /* Ghosts. */

  /** Onion skins and the hover ghost. */
  bool ghosts = true;
  /** Resting on a path point shows the ghost of its frame and the section around it. */
  bool hover_ghost = true;
  /** Ghosts along the whole path instead of the section around one frame. */
  bool show_all = false;
  /** #GhostShowOn. With keyframes #ghosts_before and #ghosts_after count keys. */
  int ghost_show_on = GHOST_ON_FRAMES;
  /** #GhostObjects. */
  int ghost_objects = GHOST_OBJECTS_ACTIVE;
  /** Onion skins before and after the centre frame, and the frames between two of them. */
  int ghosts_before = 3;
  int ghosts_after = 3;
  int ghost_step = 2;
  /** Upper number of ghosts of #show_all, the step grows when the range needs more. */
  int show_all_max = 40;
  /** Draw ghosts while an animation plays. Off like Grease Pencil onion skins, paths stay. */
  bool ghosts_playback = false;
  /** Opacity of an onion skin, lowered when many are drawn. The hover ghost has a little more. */
  float ghost_opacity = 0.45f;
  /** Ghosts get weaker with their distance in time, by up to this share. */
  bool ghost_fade = true;
  float ghost_falloff = 0.6f;
  /** Tint every ghost with the path colour of its frame (the speed, or the evenness when the paths
   * show that). The rim keeps the before and after colour. */
  bool heat_ghosts = false;
  /** Use #ghost_before and #ghost_after instead of the theme's frame colours. */
  bool ghost_custom_colors = false;
  /** Display (sRGB) colours. */
  float3 ghost_before = float3(0.25f, 0.55f, 1.0f);
  float3 ghost_after = float3(1.0f, 0.55f, 0.15f);
  /** Highest viewport subdivision level of the ghost meshes, -1: as in the scene. */
  int ghost_subdiv_cap = -1;
  /** #GhostShading. */
  int ghost_shading = GHOST_SHADING_SMOOTH;
  /** Byte budget of the cached ghost meshes of one subject, 0: no limit. */
  int mesh_budget_mb = 256;
  /** The cache state and why something has no path or onion skin, as text at the top left of the
   * 3D view. */
  bool status_text = true;

  /* Calm hover, times in seconds. All fades are zero with Reduce Motion, and they ease in and
   * out. The three fade times are stored settings. */

  /** The mouse rests this long on a point before its ghost appears. */
  float dwell = 0.08f;
  float hover_fade_in = 0.35f;
  float hover_fade_out = 0.5f;
  float onion_fade = 0.3f;
  /** A point stays picked this long after the mouse left it. */
  float grace = 0.15f;
  /** How long a ghost stays while its replacement is not cached yet. */
  float keep_previous = 0.5f;
  /** Pick radius in pixels at UI scale 1, and its factor while the mouse moves faster than
   * #pick_fast_speed pixels per second. */
  float pick_radius = 14.0f;
  float pick_fast_factor = 2.0f;
  float pick_fast_speed = 500.0f;

  bool operator==(const Settings &other) const = default;
};

/** Bits of #PathData::flags. */
enum PathFrameFlag : uint8_t {
  /** The frame is cached: the position and colour are valid. */
  PATH_FRAME_CACHED = 1 << 0,
  PATH_FRAME_KEY = 1 << 1,
  /** An edit dropped the frame and it is not filled again yet: the position is the last known one.
   * Drawn like a cached frame, never set together with #PATH_FRAME_CACHED. */
  PATH_FRAME_HELD = 1 << 2,
  /** The key of the frame is selected. */
  PATH_FRAME_SELECTED = 1 << 3,
};

/** The tangent handles of one selected key, as points in the world. */
struct PathHandle {
  int frame = 0;
  float3 key = float3(0.0f);
  /** Left and right. */
  float3 pos[2] = {float3(0.0f), float3(0.0f)};
  bool has[2] = {false, false};
  /** #eBezTriple_Handle. */
  uint8_t type[2] = {0, 0};
  /** The handle itself is selected, as curve Edit Mode colours its end point. */
  bool selected[2] = {false, false};
};

/** The path of one bone point or object. Only points that move have one. Immutable after
 * publication. */
struct PathData {
  /** `ID::session_uid` of the original object. */
  uint32_t object_uid = 0;
  /** #motion_cache::Handle::id of the subject, names it for hover and ghosts. */
  uint64_t subject_id = 0;
  /** Object name, or `object:bone`. */
  std::string label;
  /** True when the point is the bone head (see the rule in anim_motion_view.cc). */
  bool use_head = false;
  /** Bone name, empty for the path of an object. */
  std::string bone;
  /** Shown because it is pinned, also while its owner is not selected (#pins_resolved). */
  bool pinned = false;
  /** A key of the path is selected: a faint path draws marks for those (#Snapshot::focus). */
  bool has_selected_keys = false;
  /** All positions are one point: the owner is keyed but rests in the shown frames. Drawn as that
   * point with its key mark instead of as a line. */
  bool still = false;
  /** The keys of this path can be edited in the view (see ED_anim_motion_path.hh). */
  bool editable = false;
  /** Why not, translated, for the note on the path under the pointer. Only set while editing is on
   * (#Settings::path_edit), else #editable is false for every path and this is empty. */
  std::string locked_reason;
  Vector<PathHandle> handles;
  int frame_start = 0;
  /* One entry per frame from #frame_start on. */
  Array<float3> positions;
  /** Display (sRGB) colours. */
  Array<float3> colors;
  Array<uint8_t> flags;
  /** Distance per frame, the value the speed colour is made of. */
  Array<float> speed;
  /** The world directions of the X, Y and Z axis of the bone or object at every frame, unit
   * length (zero where scaled to nothing). Empty unless #Settings::rotation_axes. */
  Array<float3x3> axes;
  /** Display (sRGB) colours of the tracers, one per frame. Empty unless they are coloured like the
   * paths (#TRACER_COLOR_PATH). */
  Array<float3> tracer_colors[3];
  /** The distance per frame of the hot end of the speed colours. */
  float speed_scale = 1.0f;
};

/** One ghost: all meshes of one subject at one frame. */
struct GhostEntry {
  uint64_t subject_id = 0;
  /** `ID::session_uid` of the subject, views that do not show it draw no ghost. */
  uint32_t object_uid = 0;
  int frame = 0;
  /** -1 before the centre frame, 1 after it, 0 for the hover ghost. */
  int side = 0;
  /** Final opacity, the fade is in it. */
  float alpha = 0.0f;
  bool use_heat = false;
  /** Display (sRGB) colour. */
  float3 heat = float3(1.0f);
  /** Immutable block of the cache, kept alive by the snapshot. */
  motion_cache::MeshPtr meshes;
};

/** Everything the overlay draws. */
struct Snapshot {
  /** `ID::session_uid` of the scene the paths belong to: views of other scenes draw nothing. */
  uint32_t scene_uid = 0;
  Settings settings;
  Vector<std::shared_ptr<const PathData>> paths;
  /**
   * How much of each path of #paths a view with Focus on Active draws: 1 in full, 0 faint (a thin
   * see-through line, its only marks are those of selected keys), in between while the pointer
   * brings it up or leaves it. Empty when no view focuses, else one value per path. Kept apart
   * from #PathData, which only changes with the animation. Read it through #path_focus.
   */
  Vector<float> focus;
  /**
   * Focus on Active is per 3D view, by the number of paths the view draws: a local view with two
   * paths shows them in full. #amount is how far that view has moved into focus, 0 to 1, in
   * between while it fades (#Settings::hover_fade_in and out, at once with Reduce Motion). The
   * view is only compared, never read: it can be gone.
   */
  struct ViewFocus {
    const View3D *view = nullptr;
    float amount = 0.0f;
  };
  Vector<ViewFocus> view_focus;
  float focus_amount(const View3D *view) const
  {
    for (const ViewFocus &item : view_focus) {
      if (item.view == view) {
        return item.amount;
      }
    }
    /* A view the runtime has not seen (made since its last step, or no view at all in a script):
     * by all paths. */
    return this->moving_paths_num() > settings.focus_above ? 1.0f : 0.0f;
  }
  /** The paths that count for #Settings::focus_above: a resting one is only a point. */
  int moving_paths_num() const
  {
    int num = 0;
    for (const std::shared_ptr<const PathData> &path : paths) {
      num += path->still ? 0 : 1;
    }
    return num;
  }
  /** How much of the path at \a index of #paths \a view draws, 0 to 1. */
  float path_focus(const int index, const View3D *view) const
  {
    return focus.is_empty() ? 1.0f : 1.0f + (focus[index] - 1.0f) * this->focus_amount(view);
  }
  /** The path is faint in \a view: its handles are neither drawn nor grabbed there. */
  bool is_faint(const int index, const View3D *view) const
  {
    return this->path_focus(index, view) <= 0.0f;
  }
  /** In draw order: far in time first, the hover ghost last. */
  Vector<GhostEntry> ghosts;
  /** `ID::session_uid` of all objects that belong to the subjects, of any type, with or without a
   * ghost: ghosts never draw over them. */
  Vector<uint32_t> mask_uids;
  /** The point under the mouse, subject 0 for none. */
  uint64_t hover_subject = 0;
  std::string hover_label;
  int hover_frame = 0;
  /** Text of a running path edit at its point, empty for none. */
  std::string edit_label;
  float3 edit_label_position = float3(0.0f);
  /** Cache state text, empty for none. */
  std::string status;
};

/** The current snapshot, null while Motion View is off. Safe to call from drawing. */
std::shared_ptr<const Snapshot> snapshot_get();
/** The paths as they were before the selection changed (paths and settings only), null when that
 * is longer ago than a double click takes: the first click may take the clicked path away. */
std::shared_ptr<const Snapshot> snapshot_before_click();

/* Settings stored in the scene, anim_motion_view_settings.cc. */

/** True when Motion View is switched on in the scene. */
bool enabled_get(const Scene &scene);
void enabled_store(Scene &scene, bool value);
/** Copy the stored settings of \a scene into \a r_settings. A setting that is not stored gets its
 * default, members without storage are left alone. */
void settings_read(const Scene &scene, Settings &r_settings);
/** Store one setting by its RNA identifier. False when there is no stored setting of that name. */
bool setting_store(Scene &scene, StringRef name, float value);
bool setting_store_color(Scene &scene, StringRef name, const float3 &value);
/** Keep the settings of all scenes over an undo or redo: call before and after it. */
void settings_undo_pre(Main &bmain);
/** Forget where the bones with a pin number are (anim_motion_view_settings.cc): after undo and
 * loading the data is another one, and before the program ends the memory goes. */
void pins_index_clear();
void settings_undo_post(Main &bmain);
void settings_undo_clear();

/* Pinned paths, anim_motion_view_settings.cc. A pinned bone or object keeps its path while it is
 * not selected. */

/** One pinned path whose owner exists. */
struct Pin {
  Object *ob = nullptr;
  /** Empty for the path of the object. */
  std::string bone;
};

/** The pins of \a scene whose bone or object exists, in the order they were made, no duplicates.
 * Those of deleted owners are left out, not removed: undo or a missing library may bring them
 * back. */
Vector<Pin> pins_resolved(Main &bmain, const Scene &scene);
/** True when \a scene stores a pin, also one that resolves to nothing. */
bool pins_exist(const Scene &scene);
/** Pin or unpin one path. False when nothing changed. */
bool pin_set(Main &bmain, Scene &scene, Object &ob, const std::string &bone, bool pinned);
bool pins_clear(Scene &scene);
/** Take the marks off the duplicates of pinned objects and bones, while the pinned one is there
 * to tell them apart: a copy must not take over the pin when the pinned one is deleted. */
void pins_drop_copies(Main &bmain, const Scene &scene);
/** After loading and before saving: write the present names of the owners into the pins and mark
 * the owners again, so that a later rename finds them. */
void pins_refresh(Main &bmain);
/** After loading: remove the pins of owners that were deleted, there is no undo that could bring
 * them back. Those of missing libraries stay. */
void pins_drop_dead(Main &bmain);

/* Runtime, anim_motion_view.cc. */

/** A setting was changed from the UI or Python: start or stop with the switch, and redraw. */
void settings_changed(bContext *C, Scene &scene);
/** Why meshes or paths of the current subjects of \a scene are missing, one line each, translated.
 * Empty when nothing is missing or Motion View does not run. */
std::string notices_get(const Scene &scene);
/** Why the path under the pointer can't be edited, translated, empty over an editable path or
 * none. Apart from #notices_get: it follows the mouse and would make the sidebar panel jump.
 * Only for the \a area under the pointer: the reason can be a switch of that view (Show Gizmos),
 * in another view with other switches it would be wrong. */
std::string pointer_note_get(const Scene &scene, const ScrArea *area);
/**
 * The cache state and the notices (#notices_get) as lines of the 3D view's text at the top left,
 * below the view name and statistics, drawn over the paths. Called once, by a hook in
 * `view3d_draw_region_info`, implemented in `view3d_gizmo_motion_path.cc`. Draws nothing in views
 * of other scenes, with text or motion paths hidden, or with the Cache Status setting off.
 */
void draw_view_status(const bContext *C,
                      const BLFStyle &font_style,
                      const BLFDrawParams &params,
                      int xoffset,
                      int *yoffset,
                      int line_height);
/** Start Motion View again after loading a file or undo. Called once at startup. */
void register_callbacks();

}  // namespace ed::motion_view

void ANIM_OT_bfa_motion_view_run(wmOperatorType *ot);
void ANIM_OT_bfa_motion_view_bake(wmOperatorType *ot);
#ifdef WITH_BFA_MOTION_VIEW_TESTS
void ANIM_OT_bfa_motion_view_set(wmOperatorType *ot);
#endif

}  // namespace blender
