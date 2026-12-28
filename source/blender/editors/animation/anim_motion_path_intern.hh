/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edanimation
 *
 * BFA - Motion View: path editing, internal to `editors/animation`. BFA-only, the public side is
 * ED_anim_motion_path.hh. Implemented in anim_motion_path_edit.cc.
 *
 * Also the place of the design choices of path editing that may still change after testing, so
 * that each can be changed in one line.
 */

#pragma once

#include <string>

#include "BLI_math_vector_types.hh"
#include "BLI_set.hh"
#include "BLI_span.hh"
#include "BLI_vector.hh"

#include "ED_anim_motion_path.hh"
#include "ED_anim_motion_view.hh"

namespace blender {

struct Main;
struct Object;
struct ReportList;

namespace ed::motion_view {

namespace choice {
/** A click selects the whole key column of the bone or object. False: only the channels that move
 * the point. */
constexpr bool SELECT_WHOLE_COLUMN = true;
/** Timing edits make the handles they stretch Free, Automatic ones would change the arc. */
constexpr bool TIMING_FREES_HANDLES = true;
/** Dragging a selected key moves the selected keys of all shown paths, not only of its own. */
constexpr bool MOVE_ACROSS_PATHS = true;
/** Arc and timing edits with NLA tweak mode: not yet. */
constexpr bool ALLOW_NLA_TWEAK = false;
/** Keys may be slipped this many frames beyond the scene range. */
constexpr int SLIP_REACH = 1000;
/** Without an arc to follow (single key, hold) a slip takes this many pixels per frame. */
constexpr float SLIP_PIXELS_PER_FRAME = 8.0f;
/** Smooth brush: share of the way to the arc of its neighbours that a key goes per dab at full
 * strength in the brush centre. Above 0.375 a zigzag would overshoot and grow. */
constexpr float SMOOTH_STEP = 0.25f;
/** Smooth brush: mouse travel between two dabs, as a share of the radius. */
constexpr float SMOOTH_SPACING = 0.25f;
}  // namespace choice

/** True when the location curves of a bone really move it (more than noise, handles included):
 * then an unconnected bone shows its head and is moved by location, else its tip by rotation. */
bool bone_location_moves(Object &ob, const std::string &bone);
PointMode column_point_mode(Object &ob, const std::string &bone);

/** The frames where the column counts as selected (see #ED_anim_motion_path.hh). */
Set<int> column_selected_frames(Object &ob, const std::string &bone);
/** A hash of all select flags of the slot: tells the runtime that the selection changed. */
uint64_t slot_selection_hash(const Object &ob);

/** False with the reason: this path can never be edited in the current state. */
bool column_editable(Object &ob, const std::string &bone, std::string &r_reason);

/** A hash of what the user can lock or mute without changing the motion: tells the runtime to ask
 * #column_editable again. */
uint64_t object_lock_hash(const Object &ob);

/** The handles of the selected keys at \a frames of an editable column, for drawing and picking.
 * Keys without one are left out. For all frames at once: finding the curves of a column walks the
 * whole slot. \param bone_names: of \a cache. */
Vector<PathHandle> column_handles(Object &ob,
                                  const std::string &bone,
                                  Span<int> frames,
                                  motion_cache::Handle cache,
                                  Span<std::string> bone_names);

/** The bones or objects the selection shows paths of, as the object and the bone name. */
Vector<std::pair<Object *, std::string>> selected_paths(bContext *C);

/* Selection and key operations of the operators. All return false when nothing changed. */

bool select_column(bContext *C, const KeyRef &ref, bool toggle, bool keep_selected);
/** \param action: #SEL_SELECT, #SEL_DESELECT, #SEL_TOGGLE or #SEL_INVERT. */
bool select_all_columns(bContext *C, int action);
/** Box select: \a refs are the key points inside the box. */
bool select_columns(bContext *C, const Vector<KeyRef> &refs, int select_op);
bool insert_key_column(bContext *C, const KeyRef &ref, ReportList *reports);
/** \param ref: one column, or null for all selected keys of the shown paths. */
bool delete_key_columns(bContext *C, const KeyRef *ref, ReportList *reports);
bool set_handle_type_selected(bContext *C, int handle_type, ReportList *reports);

}  // namespace ed::motion_view
}  // namespace blender
