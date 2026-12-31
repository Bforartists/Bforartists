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

#include <memory>
#include <string>

#include "BLI_map.hh"
#include "BLI_math_vector_types.hh"
#include "BLI_set.hh"
#include "BLI_span.hh"
#include "BLI_string_ref.hh"
#include "BLI_vector.hh"

#include "ED_anim_motion_path.hh"
#include "ED_anim_motion_view.hh"

namespace blender {

struct AnimData;
struct bAction;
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

/* Editing over NLA strips, anim_motion_path_nla.cc. */

/**
 * The frames of the keys: in NLA tweak mode the Action is played by a strip that can be moved,
 * scaled, repeated and reversed. Everything that takes or gives a key frame in path editing means
 * a *scene* frame, the one the artist sees, and asks this for the frame on the curve.
 */
struct KeyTime {
  bool mapped = false;
  bool reversed = false;
  /** The strip follows the length of the Action. */
  bool sync = false;
  /** \a end is the end of the pass that shows the keys when \a reversed. */
  float start = 0.0f, end = 0.0f, actstart = 0.0f, scale = 1.0f, length = 1.0f;
  float strip_end = 0.0f;

  float to_scene(float action_frame) const;
  float to_action(float scene_frame) const;
  /** The scene frames of the one pass of the strip that shows the keys. Repeats of it and the held
   * frames outside are not edited: a key is at one place only. */
  void pass(float &r_first, float &r_last) const;
  bool plays(float scene_frame) const;
};
KeyTime key_time(const Object &ob);

/** True when the object has NLA tracks and the stack is on. */
bool nla_has_stack(const Object &ob);
/** True when the values on the curves and the pose can differ. */
bool nla_mixes(const Object &ob);
/** The blend mode of the edited keys (#eNlaStrip_Blend_Mode). */
int nla_blend_mode(const Object &ob);
/** True when the edited keys add to the strips below in place of replacing them. */
bool nla_additive(const Object &ob);
/** Why the stack rules out every edit of the keys, null when it does not. */
const char *nla_refusal(const Object &ob);
/** True when a strip below the edited keys plays this channel. */
bool nla_below_has_channel(const Object &ob, StringRef path, int index);
/** True when a strip above the edited keys plays this channel. */
bool nla_above_has_channel(const Object &ob, StringRef path, int index);
/** False when the Action stops to play outside its keys, so a key there would change the motion.
 */
bool nla_action_extrapolates(const Object &ob);
/** False when there are frames where the edited keys do not count: the strip or Action does not
 * hold, or blends in or out. */
bool nla_keys_play_everywhere(const Object &ob);
/** True when a strip that plays uses the Action. */
bool nla_plays_action(const AnimData &adt, const bAction &action);

/**
 * Translates the values of one transform property (all of its channels) between the pose and the
 * curves, at a scene frame. Only for the time of one operation: it keeps pointers into the strips.
 * While a #NlaDragCache lives, the contexts are kept in it instead.
 */
class NlaValues {
 public:
  explicit NlaValues(Object &ob);
  ~NlaValues();
  /** Pose values to the values the keys need. False when no key can give them. */
  bool to_action(float frame, const char *path, MutableSpan<float> values);
  /**
   * Key values to the pose values they give. Only the channels in \a solve (all when empty) are
   * turned; the others hold their pose value and keep it. A channel nobody asked about may have no
   * solution, Multiply over zero, and must not spoil the others.
   */
  bool to_final(float frame, const char *path, MutableSpan<float> values, Span<bool> solve = {});
  /**
   * #to_action for a quaternion that Combine mixes. With less than full influence a strip can only
   * turn the pose by a part of the way round, and the two signs of a quaternion are not the same
   * key. \a pose0 and \a keys0 are a pose and its keys at this frame: they tell where the stack
   * below is. False when the pose is out of reach.
   */
  bool quaternion_to_action(float frame,
                            const char *path,
                            const float pose0[4],
                            const float keys0[4],
                            MutableSpan<float> values);
  bool mixes() const
  {
    return mixes_;
  }

 private:
  friend class NlaDragCache;
  struct Frame;
  using Frames = Map<float, std::unique_ptr<Frame>>;
  bool remap(float frame, const char *path, MutableSpan<float> values);
  Object &ob_;
  bool mixes_;
  Frames own_frames_;
  /** #own_frames_, or those of the #NlaDragCache. */
  Frames *frames_;
};

/**
 * Keeps the NLA keyframing contexts for the length of a drag. Building one evaluates the whole
 * stack below, and every mouse move needs one for each frame it edits or draws handles at: with
 * many keys over many strips that was most of the time of a move. A drag only writes keys of the
 * edited Action, which is no part of the context.
 *
 * One case can't keep them: a strip below that plays an Action the drag edits, through another
 * object. Its values change with every move, see #edits.
 *
 * A script can still change the stack while the drag runs. The contexts point into the strips, so
 * each #NlaValues compares the stack with the one they were built from and drops them when it
 * differs. Keys a script changes in a strip below are only seen by the next drag.
 */
class NlaDragCache {
 public:
  NlaDragCache();
  ~NlaDragCache();
  NlaDragCache(const NlaDragCache &) = delete;
  NlaDragCache &operator=(const NlaDragCache &) = delete;
  /** The keys of \a action change during this drag. */
  void edits(const bAction *action)
  {
    edited_.add(action);
  }

 private:
  friend class NlaValues;
  struct Owner {
    Vector<uint64_t> stack;
    NlaValues::Frames frames;
  };
  /** Null when the contexts of this object must not be kept. */
  NlaValues::Frames *frames_of(Object &ob);
  /** By the session uid of the object. */
  Map<uint32_t, std::unique_ptr<Owner>> owners_;
  Set<const bAction *> edited_;
  NlaDragCache *previous_;
};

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
