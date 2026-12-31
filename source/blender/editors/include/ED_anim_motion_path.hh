/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edanimation
 *
 * BFA - Motion View: editing the live motion paths in the 3D view. BFA-only.
 *
 * Purpose: what the path gizmo (`view3d_gizmo_motion_path.cc`), the operators
 * (`anim_motion_path_ops.cc`) and the runtime (`anim_motion_view.cc`) share: which point of which
 * path is meant, how it is picked, and the edit session that writes keys.
 *
 * Words: a "column" is all F-Curves of one bone or one object in the assigned action slot. A "key
 * point" is a path point on a frame where the column has a key, a "frame dot" any other point. The
 * "driving channels" are the ones that move the point: the location channels (#PointMode::Loc) or
 * the channels of the current rotation mode (#PointMode::Aim, the bone tip turns around the head).
 *
 * Threading: main thread only. Nothing here runs from drawing except the read-only queries.
 *
 * Invariants:
 * - The only selection is the BezTriple select flags of the F-Curves.
 * - Edits of a point in space write key values only, edits in time write key times only. The
 *   smooth brush also sets the keys it moves to Auto Clamped handles.
 * - A session never stores F-Curve or ID pointers between events: curves are found again by path
 *   and index, IDs by `session_uid`. It does not outlive the operator that owns it.
 * - Keys are only written through the animation API of Blender, so they are normal keys.
 */

#pragma once

#include <memory>
#include <string>

#include "BLI_function_ref.hh"
#include "BLI_math_vector_types.hh"
#include "BLI_set.hh"
#include "BLI_span.hh"
#include "BLI_vector.hh"

namespace blender {

struct ARegion;
struct Object;
struct View3D;
struct bContext;
struct wmKeyConfig;
struct wmKeyMap;
struct wmOperatorType;

namespace ed::motion_view {

struct Snapshot;

/** What moves a path point. */
enum class PointMode : int8_t {
  /** Object origin or bone head, moved by the location channels. */
  Loc = 0,
  /** Bone tip, moved by the rotation channels. */
  Aim = 1,
};

/** One point of one path, by names: safe to store in operator properties. */
struct KeyRef {
  std::string object;
  /** Empty for the path of an object. */
  std::string bone;
  int frame = 0;
};

enum class PickKind : int8_t { None = 0, Key = 1, Dot = 2, Handle = 3 };

struct PickHit {
  PickKind kind = PickKind::None;
  /** Index into #Snapshot::paths. */
  int path = -1;
  /** Index into the path (frame - frame_start). */
  int point = -1;
  /** Handles: 0 left, 1 right. */
  int side = 0;
  float distance = 0.0f;
  /** Picked on the line between two points, not on a point: #point is the nearer end. */
  bool on_line = false;
};

/** `ID::session_uid` of the objects the 3D view of \a C shows. The paths of other objects (hidden,
 * local view, hidden collection or object type) are not drawn by the overlay: whatever else draws
 * or picks on them has to leave them out too. */
Set<uint32_t> view_visible_objects(const bContext *C);

/**
 * The point of the snapshot under \a mval in the region, the single pick of the gizmo, the
 * operators and tests. Paths of objects the view does not show are not picked.
 */
PickHit pick_path_point(bContext *C,
                        ARegion *region,
                        const Snapshot &snapshot,
                        const float2 &mval);
/**
 * The frame dot of an editable path whose line is under \a mval, between two points too: the
 * nearer end of the segment. Kind #PickKind::Dot, or #PickKind::Key when that end has a key.
 */
PickHit pick_path_segment(bContext *C,
                          ARegion *region,
                          const Snapshot &snapshot,
                          const float2 &mval);
/** What a drag at \a mval edits: the point under it, else the line under it. */
PickHit pick_path_target(bContext *C,
                         ARegion *region,
                         const Snapshot &snapshot,
                         const float2 &mval);
/**
 * The path gizmo tells what it decided at \a mval, so that the hover highlights the same point.
 * \param blocked: a handle of the transform gizmo comes first there, nothing is to light up.
 */
void edit_pick_report(const ARegion *region, const float2 &mval, const PickHit &hit, bool blocked);
/** The hit as a name reference, false for no hit. */
bool pick_to_ref(const Snapshot &snapshot, const PickHit &hit, KeyRef &r_ref);

/* Sizes at UI scale 1, in pixels (design: a click must be forgiving, a bone beside a dot must
 * still be selectable). The key radius is the "Pick Radius" setting. */
constexpr float PICK_HANDLE_RATIO = 10.0f / 14.0f;
constexpr float PICK_DOT_RATIO = 9.0f / 14.0f;
/** A visible bone this close wins over a frame dot the mouse is not on. */
constexpr float PICK_BONE_WINS = 6.0f;
/** A resting path, one point on the joint of its bone, reaches only this part of a key's radius:
 * beside it a click is for the bone or object. */
constexpr float PICK_RESTING_RATIO = 0.5f;

enum class EditKind : int8_t {
  /** Drag a key point: the pose at the key follows. */
  Move = 0,
  /** Ctrl-drag a key point: the key moves in time, the path keeps its shape. */
  Slip = 1,
  /** Alt-drag a key point: the key takes a pose further along the arc. */
  Slide = 2,
  /** Drag a tangent handle. */
  Handle = 3,
  /** Drag a frame dot: the spacing bunches or spreads on the same curve. */
  Spacing = 4,
  /** Shift-drag on a path: the smooth brush, see #smooth_begin. */
  Smooth = 5,
};

struct EditInput {
  /** Move: world movement of the pressed point from where it was at the start. */
  float3 delta = float3(0.0f);
  /** Slip: whole frames. */
  int frame_delta = 0;
  /** Slide and Spacing: the frame of the start arc that is aimed at. */
  float frame_at = 0.0f;
  /** Handle: world position the handle is dragged to. */
  float3 position = float3(0.0f);
};

class EditSession;
struct EditSessionDeleter {
  void operator()(EditSession *session) const;
};
using EditSessionPtr = std::unique_ptr<EditSession, EditSessionDeleter>;

/**
 * Start an edit at \a ref. Null with the reason in \a r_error when the point can't be edited.
 * Nothing is written yet, except the selection (an unselected key is selected first).
 */
EditSessionPtr edit_begin(
    bContext *C, EditKind kind, const KeyRef &ref, int side, std::string &r_error);
/** Write the edit from the start state (never from the last step). */
void edit_update(bContext *C, EditSession &session, const EditInput &input);
/** Keep what was written. Returns false when nothing changed (no undo step is wanted). */
bool edit_finish(bContext *C, EditSession &session);
/** Put every key, handle and selection flag back exactly. */
void edit_cancel(bContext *C, EditSession &session);
/** A line for the status bar: the frame of a slip, "(limit)", notes. */
std::string edit_status(const EditSession &session);
/** The frame the pressed key is at now, after the clamping of a time slip. */
int edit_frame(const EditSession &session);
/** True when the pressed point is the tip of a bone that moves by rotation only. */
bool edit_point_aims(const EditSession &session);

/* The smooth brush. A stroke is an edit session like a drag: #edit_cancel puts everything back and
 * #edit_finish keeps it. In between, #smooth_dab evens out the keys under the brush and
 * #smooth_apply writes them. Each key goes a share of the way to the arc through its neighbouring
 * keys, so a stroke removes jitter and keeps the overall curve. Positions only: key times and the
 * first and last key of a path do not change. */

/**
 * Start a stroke on the paths the view of \a C draws in full and on the one of \a start, the path
 * the stroke starts on (empty: none). Other faint paths (Focus on Active) are never smoothed: with
 * no marks of their keys the artist would not see what changes. Null with the reason in \a
 * r_error.
 */
EditSessionPtr smooth_begin(bContext *C, const KeyRef &start, std::string &r_error);
/**
 * One dab. \a weight gives the share of the brush at a world position: 0 outside, 1 in the centre.
 * Nothing is written. Returns true when a key moved. \a r_ref: the key with the largest weight,
 * untouched when the brush is over none.
 */
bool smooth_dab(EditSession &session,
                float strength,
                FunctionRef<float(const float3 &)> weight,
                KeyRef &r_ref);
/** Write the dabs since the last call. */
void smooth_apply(bContext *C, EditSession &session);
/** The reason when nothing under the brush could be edited during the whole stroke, else empty. */
std::string smooth_refusal(const EditSession &session);

/** What a drag shows while it runs, read by the gizmo. */
struct EditFeedback {
  EditKind kind = EditKind::Move;
  /** World positions of the arc from before the edit (Slip, Slide, Spacing), one each
   * #frame_step frames from #frame_first on. */
  Vector<float3> guide;
  float frame_first = 0.0f;
  float frame_step = 1.0f;
  /** The pressed frame and its neighbouring keys, equal to it on a side without one. */
  int frame = 0, frame_prev = 0, frame_next = 0;
  /** Move and Handle: the lines of a locked axis (one) or plane (two) through #lock_origin, the
   * point as it was when the drag began. Empty without a lock. #lock_axis: 0, 1, 2 for the theme
   * colour of X, Y and Z. Drawn in #lock_region only, the region of the drag, as the Move tool
   * does (only compared, never read: it can be gone). */
  const ARegion *lock_region = nullptr;
  float3 lock_origin = float3(0.0f);
  Vector<float3> lock_dirs;
  Vector<int> lock_axis;
};
const EditFeedback *edit_feedback_get();
/** The lock the drag of \a session runs with, for drawing (#EditFeedback::lock_dirs). Empty spans
 * take the lines away. */
void edit_lock_set(EditSession &session,
                   const ARegion *region,
                   const float3 &origin,
                   Span<float3> directions,
                   Span<int> axes);

/* Runtime hooks, anim_motion_view.cc. */

/**
 * While a drag runs: onion skins and the highlight stay at this point, paths of the object stay
 * even while they don't move. \a label is shown at the point, empty for none.
 */
void edit_hold_set(const KeyRef &ref, const std::string &label);
void edit_hold_clear();
/** Show why a drag of a path point was refused in the view of the context, for a few seconds. Only
 * for a reason the hover note on the path does not give: of one frame only, or playback. */
void edit_refusal_note(bContext *C, const std::string &reason);
/** One runtime step right away, so the path follows a drag without waiting for the timer. */
void refresh_now(bContext *C);
/**
 * The rule of the two viewport switches, everything else refers to these two functions:
 *
 * - DISPLAY is what is drawn without the pointer, it follows Show Overlays (and the Motion Paths
 *   checkbox in its drop-down): path lines, frame dots, ticks, key marks, rotation axes and
 *   tracers, onion skins and status notes. Without it nothing is drawn, and so nothing is lit or
 *   edited either.
 * - Everything that reacts to the pointer follows Show Gizmos: handles, highlights, the drags on
 *   points, lines and frame dots, double click, the smooth brush, the point menu, box select and
 *   the key operators, and the hover display too (the hover onion skin, the rotation axes and
 *   tracers around the hovered frame), as it needs the pick under the pointer, which is part of
 *   editing. Without it the paths are read-only: drawn, with unlit key marks, and every click and
 *   drag goes to the active tool and to selection as if there was no path.
 *
 * Pinning a path is display, it needs no gizmos.
 */
bool view_shows_motion(const View3D &v3d);
/** The view shows the paths and lets them be edited, see #view_shows_motion. */
bool view_edits_motion(const View3D &v3d);
/** Path editing is on, the view of the context (if it is a 3D view) allows it
 * (#view_edits_motion), and the current snapshot has a path for the mode of the context. */
bool path_edit_available(const bContext *C);

/** Whether the path of the point the menu was opened on was pinned then. */
bool menu_point_pinned();

/* Registration. */

wmKeyMap *path_keymap_ensure(wmKeyConfig *keyconf);

}  // namespace ed::motion_view

void ANIM_OT_motion_path_select(wmOperatorType *ot);
void ANIM_OT_motion_path_select_all(wmOperatorType *ot);
void ANIM_OT_motion_path_select_box(wmOperatorType *ot);
void ANIM_OT_motion_path_edit(wmOperatorType *ot);
void ANIM_OT_motion_path_smooth(wmOperatorType *ot);
void ANIM_OT_motion_path_key_insert(wmOperatorType *ot);
void ANIM_OT_motion_path_key_delete(wmOperatorType *ot);
void ANIM_OT_motion_path_handle_type(wmOperatorType *ot);
void ANIM_OT_motion_path_pin(wmOperatorType *ot);
void ANIM_OT_motion_path_pin_clear(wmOperatorType *ot);

}  // namespace blender
