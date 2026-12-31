/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edanimation
 *
 * BFA - Motion View: path editing over NLA strips. BFA-only, see anim_motion_path_intern.hh.
 *
 * With an NLA stack the keys of the Action are not the pose. The pose is the Action mixed with the
 * strips, and in tweak mode the keys are also in the time of the tweaked strip. Path editing works
 * in *final* values and *scene* frames, what the artist sees, and translates at the curves:
 *
 * - values: #NlaValues, built on Blender's NLA keyframing functions, the same that Auto Key and
 *   Insert Keyframe use. Nothing of the NLA evaluation is copied here.
 * - frames: #KeyTime, the mapping of the tweaked strip.
 *
 * Invariant: the functions here read the data and write nothing. The NLA evaluation stores the
 * influence and time of each strip on the strip itself, #StripRestore puts those back.
 */

#include <cmath>
#include <memory>
#include <string>

#include "BLI_bit_vector.hh"
#include "BLI_listbase.hh"
#include "BLI_math_matrix.hh"
#include "BLI_math_rotation_c.hh"
#include "BLI_math_vector.hh"
#include "BLI_math_vector_c.hh"

#include "DNA_anim_types.h"
#include "DNA_object_types.h"

#include "BKE_anim_data.hh"
#include "BKE_animsys.hh"
#include "BKE_nla.hh"

#include "BLT_translation.hh"

#include "ANIM_action.hh"
#include "ANIM_action_iterators.hh"

#include "RNA_access.hh"
#include "RNA_prototypes.hh"

#include "anim_motion_path_intern.hh"

namespace blender::ed::motion_view {

namespace {

/** True when \a track takes part in the pose. Tweak mode disables the tracks it does not play, the
 * mute flag alone does not tell. */
bool track_plays(const AnimData &adt, const NlaTrack &track)
{
  return BKE_nlatrack_is_enabled(adt, track) && !(track.flag & NLATRACK_DISABLED);
}

bool stack_on(const AnimData &adt)
{
  return !BLI_listbase_is_empty(&adt.nla_tracks) && !(adt.flag & ADT_NLA_EVAL_OFF);
}

bool tweaking(const AnimData &adt)
{
  return (adt.flag & ADT_NLA_EDIT_ON) && adt.actstrip;
}

/** True when a strip that plays is below or above the edited keys. */
bool any_strip_plays(const AnimData &adt)
{
  for (const NlaTrack &track : adt.nla_tracks) {
    if ((!tweaking(adt) || &track != adt.act_track) && track_plays(adt, track) &&
        !BLI_listbase_is_empty(&track.strips))
    {
      return true;
    }
  }
  return false;
}

/** \a match is asked for the strips that play, also those inside meta strips. A meta strip has no
 * Action itself. Muted strips add nothing. */
bool strips_any(const ListBaseT<NlaStrip> &strips, const FunctionRef<bool(const NlaStrip &)> match)
{
  for (const NlaStrip &strip : strips) {
    if (strip.flag & NLASTRIP_FLAG_MUTED) {
      continue;
    }
    if (match(strip) || strips_any(strip.strips, match)) {
      return true;
    }
  }
  return false;
}

/** The strips below the edited keys: all that play, or in tweak mode those before the tweaked
 * track. */
bool strips_below_any(const AnimData &adt, const FunctionRef<bool(const NlaStrip &)> match)
{
  if (!stack_on(adt)) {
    return false;
  }
  for (const NlaTrack &track : adt.nla_tracks) {
    if (tweaking(adt) && &track == adt.act_track) {
      break;
    }
    if (track_plays(adt, track) && strips_any(track.strips, match)) {
      return true;
    }
  }
  return false;
}

/** True when the Action of \a strip animates the channel. */
bool strip_has_channel(const NlaStrip &strip, const StringRef path, const int index)
{
  bool found = false;
  if (strip.act) {
    animrig::foreach_fcurve_in_action_slot(
        strip.act->wrap(), strip.action_slot_handle, [&](const FCurve &fcu) {
          found |= fcu.rna_path_ptr && path == fcu.rna_path_ptr && fcu.array_index == index;
        });
  }
  return found;
}

/** The blend mode of the edited keys: of the active Action, or of the tweaked strip. */
int edit_blend_mode(const AnimData &adt)
{
  return tweaking(adt) ? adt.actstrip->blendmode : adt.act_blendmode;
}

/** True when the edited keys always count in full, so that quaternions may change their sign. */
bool edit_influence_full(const AnimData &adt)
{
  if (!tweaking(adt)) {
    return adt.act_influence >= 1.0f;
  }
  const NlaStrip &strip = *adt.actstrip;
  return !(strip.flag & NLASTRIP_FLAG_USR_INFLUENCE) && strip.blendin == 0.0f &&
         strip.blendout == 0.0f;
}

/** The influence and time of each strip. The NLA evaluation writes those of its frame into the
 * strips, and the remap reads the influence of the strips above from them again. */
class StripStates {
  struct State {
    NlaStrip *strip;
    float influence, strip_time;
  };
  Vector<State> states_;

  void add(ListBaseT<NlaStrip> &strips)
  {
    for (NlaStrip &strip : strips) {
      states_.append({&strip, strip.influence, strip.strip_time});
      this->add(strip.strips);
    }
  }

 public:
  void save(AnimData &adt)
  {
    states_.clear();
    for (NlaTrack &track : adt.nla_tracks) {
      this->add(track.strips);
    }
  }
  void apply() const
  {
    for (const State &state : states_) {
      state.strip->influence = state.influence;
      state.strip->strip_time = state.strip_time;
    }
  }
};

/** Puts the strips back as they were. */
class StripRestore {
  StripStates states_;

 public:
  StripRestore(AnimData &adt)
  {
    states_.save(adt);
  }
  ~StripRestore()
  {
    states_.apply();
  }
};

}  // namespace

/* -------------------------------------------------------------------- */
/** \name Time of the tweaked strip
 * \{ */

float KeyTime::to_scene(const float action_frame) const
{
  if (!mapped) {
    return action_frame;
  }
  return reversed ? end - scale * (action_frame - actstart) :
                    start + scale * (action_frame - actstart);
}

float KeyTime::to_action(const float scene_frame) const
{
  if (!mapped) {
    return scene_frame;
  }
  return reversed ? (end + actstart * scale - scene_frame) / scale :
                    actstart + (scene_frame - start) / scale;
}

void KeyTime::pass(float &r_first, float &r_last) const
{
  const float one = length * scale;
  r_first = reversed ? std::max(start, end - one) : start;
  r_last = reversed ? std::min(end, strip_end) : std::min(end, start + one);
  /* The frame where the next repeat starts shows the first value again, not the last key. */
  if (reversed ? strip_end > end + 1e-3f : end > start + one + 1e-3f) {
    r_last = (reversed ? end : start + one) - 2e-3f;
  }
}

bool KeyTime::plays(const float scene_frame) const
{
  if (!mapped) {
    return true;
  }
  float first, last;
  this->pass(first, last);
  return scene_frame >= first - 1e-3f && scene_frame <= last + 1e-3f;
}

KeyTime key_time(const Object &ob)
{
  KeyTime time;
  const AnimData *adt = BKE_animdata_from_id(&ob.id);
  /* The same conditions as the evaluation of the tweaked strip: with the mapping switched off,
   * with animated strip time or with the NLA stack off, the keys play at their own frames. */
  if (!adt || !tweaking(*adt) || (adt->flag & (ADT_NLA_EDIT_NOMAP | ADT_NLA_EVAL_OFF)) ||
      (adt->actstrip->flag & NLASTRIP_FLAG_USR_TIME))
  {
    return time;
  }
  NlaStrip strip = *adt->actstrip;
  /* The evaluation plays a copy with the length of the Action as it is now, not as it was when
   * tweak mode started. Do the same, on a copy too. */
  if ((strip.flag & NLASTRIP_FLAG_SYNC_LENGTH) && strip.act) {
    BKE_nlastrip_recalculate_bounds_sync_action(&strip);
    time.sync = true;
  }
  time.mapped = true;
  time.reversed = strip.flag & NLASTRIP_FLAG_REVERSE;
  time.start = strip.start;
  time.end = strip.end;
  time.actstart = strip.actstart;
  time.scale = strip.scale == 0.0f ? 1.0f : std::abs(strip.scale);
  time.length = BKE_nla_clip_length_get_nonzero(&strip);
  time.strip_end = strip.end;
  if (time.reversed) {
    /* Every repeat starts at the end of the Action, counted from the start of the strip. The end
     * of the strip is the first frame of the Action only when the repeats are whole: take the last
     * whole one. */
    const float one = time.length * time.scale;
    time.end = strip.start +
               one * std::max(1.0f, std::floor((strip.end - strip.start) / one + 1e-3f));
  }
  return time;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name What the stack allows
 * \{ */

bool nla_has_stack(const Object &ob)
{
  const AnimData *adt = BKE_animdata_from_id(&ob.id);
  return adt && stack_on(*adt);
}

bool nla_additive(const Object &ob)
{
  const AnimData *adt = BKE_animdata_from_id(&ob.id);
  return adt && edit_blend_mode(*adt) != NLASTRIP_MODE_REPLACE;
}

int nla_blend_mode(const Object &ob)
{
  const AnimData *adt = BKE_animdata_from_id(&ob.id);
  return adt ? edit_blend_mode(*adt) : NLASTRIP_MODE_REPLACE;
}

/** The condition of #BKE_animsys_get_nla_keyframing_context. */
bool nla_mixes(const Object &ob)
{
  const AnimData *adt = BKE_animdata_from_id(&ob.id);
  if (!adt || !adt->action || !stack_on(*adt)) {
    return false;
  }
  return (adt->flag & (ADT_NLA_EDIT_ON | ADT_NLA_EVAL_UPPER_TRACKS)) ||
         adt->act_blendmode != NLASTRIP_MODE_REPLACE || adt->act_influence != 1.0f;
}

const char *nla_refusal(const Object &ob)
{
  const AnimData *adt = BKE_animdata_from_id(&ob.id);
  if (!adt || !adt->action || !stack_on(*adt)) {
    return nullptr;
  }
  const bool tweak = tweaking(*adt);
  /* A soloed track silences everything else, the active Action too. Only the tweaked strip of the
   * soloed track still plays. */
  if ((adt->flag & ADT_NLA_SOLO_TRACK) &&
      !(tweak && adt->act_track && (adt->act_track->flag & NLATRACK_SOLO)))
  {
    return TIP_("A soloed NLA track hides these keys");
  }
  if (tweak && ((adt->act_track && !BKE_nlatrack_is_enabled(*adt, *adt->act_track)) ||
                (adt->actstrip->flag & NLASTRIP_FLAG_MUTED)))
  {
    return TIP_("The tweaked NLA strip is muted");
  }
  if (!nla_mixes(ob)) {
    return nullptr;
  }
  /* Influence only counts when there are strips, else the Action plays in full. */
  if (!tweak && adt->act_influence <= 0.0f && any_strip_plays(*adt)) {
    return TIP_("The Action has no influence");
  }
  /* A strip that plays the same curves changes with the keys: the value for a wanted pose would
   * move away under the edit. */
  if (edit_blend_mode(*adt) != NLASTRIP_MODE_REPLACE || !edit_influence_full(*adt) ||
      (tweak && (adt->flag & ADT_NLA_EVAL_UPPER_TRACKS)))
  {
    auto same = [&](const NlaStrip &strip) {
      return &strip != adt->actstrip && strip.act == adt->action &&
             strip.action_slot_handle == adt->slot_handle;
    };
    bool shared = tweak && (adt->flag & ADT_NLA_EVAL_UPPER_TRACKS) && adt->tmpact == adt->action &&
                  adt->tmp_slot_handle == adt->slot_handle;
    for (const NlaTrack &track : adt->nla_tracks) {
      shared |= (!tweak || &track != adt->act_track) && track_plays(*adt, track) &&
                strips_any(track.strips, same);
    }
    if (shared) {
      return TIP_("An NLA strip plays the same Action");
    }
  }
  return nullptr;
}

bool nla_below_has_channel(const Object &ob, const StringRef path, const int index)
{
  const AnimData *adt = BKE_animdata_from_id(&ob.id);
  return adt && strips_below_any(*adt, [&](const NlaStrip &strip) {
           return strip_has_channel(strip, path, index);
         });
}

bool nla_keys_play_everywhere(const Object &ob)
{
  const AnimData *adt = BKE_animdata_from_id(&ob.id);
  if (!adt || !stack_on(*adt) || !tweaking(*adt)) {
    return nla_action_extrapolates(ob);
  }
  const NlaStrip &strip = *adt->actstrip;
  if (!(strip.flag & NLASTRIP_FLAG_USR_INFLUENCE) &&
      (strip.blendin != 0.0f || strip.blendout != 0.0f))
  {
    return false;
  }
  /* Without the mapping the evaluation holds the strip. */
  return !key_time(ob).mapped || strip.extendmode == NLASTRIP_EXTEND_HOLD;
}

bool nla_plays_action(const AnimData &adt, const bAction &action)
{
  if (!stack_on(adt)) {
    return false;
  }
  for (const NlaTrack &track : adt.nla_tracks) {
    if (track_plays(adt, track) &&
        strips_any(track.strips, [&](const NlaStrip &strip) { return strip.act == &action; }))
    {
      return true;
    }
  }
  return false;
}

/** Only tweak mode with upper stack evaluation plays strips above the edited keys. */
bool nla_above_has_channel(const Object &ob, const StringRef path, const int index)
{
  const AnimData *adt = BKE_animdata_from_id(&ob.id);
  if (!adt || !stack_on(*adt) || !tweaking(*adt)) {
    return false;
  }
  bool above = false;
  for (const NlaTrack &track : adt->nla_tracks) {
    if (above && track_plays(*adt, track) &&
        strips_any(track.strips,
                   [&](const NlaStrip &strip) { return strip_has_channel(strip, path, index); }))
    {
      return true;
    }
    above |= &track == adt->act_track;
  }
  return false;
}

bool nla_action_extrapolates(const Object &ob)
{
  const AnimData *adt = BKE_animdata_from_id(&ob.id);
  /* Tweak mode has its own rule (#KeyTime::plays). Without strips the Action plays alone, its
   * extrapolation setting is not used then. */
  return !adt || !stack_on(*adt) || tweaking(*adt) || !any_strip_plays(*adt) ||
         adt->act_extendmode == NLASTRIP_EXTEND_HOLD;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Values through the stack
 * \{ */

struct NlaValues::Frame {
  ListBaseT<NlaKeyframingContext> cache = {nullptr, nullptr};
  NlaKeyframingContext *context = nullptr;
  /** The strips as the evaluation of this frame left them. */
  StripStates strips;
  ~Frame()
  {
    BKE_animsys_free_nla_keyframing_context_cache(&cache);
  }
};

namespace {

/** The cache of the running drag, null without one. Main thread only, like all of path editing. */
NlaDragCache *active_drag_cache = nullptr;

void stack_strips(const ListBaseT<NlaStrip> &strips, Vector<uint64_t> &r_stack)
{
  for (const NlaStrip &strip : strips) {
    r_stack.append(uint64_t(uintptr_t(&strip)));
    r_stack.append(uint64_t(uintptr_t(strip.act)));
    r_stack.append(uint64_t(uint32_t(strip.action_slot_handle)));
    r_stack.append(uint64_t(strip.flag));
    r_stack.append((uint64_t(strip.blendmode) << 8) | uint64_t(strip.extendmode));
    for (const float value : {strip.start,
                              strip.end,
                              strip.actstart,
                              strip.actend,
                              strip.repeat,
                              strip.scale,
                              strip.blendin,
                              strip.blendout})
    {
      r_stack.append(get_default_hash(value));
    }
    stack_strips(strip.strips, r_stack);
  }
}

/** All that a keyframing context is built from and points into. Not the influence and time of the
 * strips, every evaluation writes those. */
Vector<uint64_t> stack_state(const Object &ob)
{
  const AnimData &adt = *BKE_animdata_from_id(&ob.id);
  Vector<uint64_t> stack = {uint64_t(uintptr_t(&adt)),
                            uint64_t(uintptr_t(ob.pose ? ob.pose->chanbase.first() : nullptr)),
                            uint64_t(uintptr_t(adt.action)),
                            uint64_t(uint32_t(adt.slot_handle)),
                            uint64_t(uintptr_t(adt.actstrip)),
                            uint64_t(uintptr_t(adt.act_track)),
                            uint64_t(adt.flag),
                            (uint64_t(adt.act_blendmode) << 8) | uint64_t(adt.act_extendmode),
                            get_default_hash(adt.act_influence)};
  for (const NlaTrack &track : adt.nla_tracks) {
    stack.append(uint64_t(uintptr_t(&track)));
    stack.append(uint64_t(track.flag));
    stack_strips(track.strips, stack);
  }
  return stack;
}

}  // namespace

NlaDragCache::NlaDragCache() : previous_(active_drag_cache)
{
  active_drag_cache = this;
}

NlaDragCache::~NlaDragCache()
{
  active_drag_cache = previous_;
}

NlaValues::Frames *NlaDragCache::frames_of(Object &ob)
{
  const AnimData &adt = *BKE_animdata_from_id(&ob.id);
  for (const NlaTrack &track : adt.nla_tracks) {
    /* The keys of the tweaked strip itself are not part of the context. */
    if (strips_any(track.strips,
                   [&](const NlaStrip &strip) {
                     return &strip != adt.actstrip && edited_.contains(strip.act);
                   }))
    {
      return nullptr;
    }
  }
  std::unique_ptr<Owner> &owner = owners_.lookup_or_add_cb(
      ob.id.session_uid, []() { return std::make_unique<Owner>(); });
  Vector<uint64_t> stack = stack_state(ob);
  if (stack.as_span() != owner->stack.as_span()) {
    owner->frames.clear();
    owner->stack = std::move(stack);
  }
  return &owner->frames;
}

NlaValues::NlaValues(Object &ob) : ob_(ob), mixes_(nla_mixes(ob)), frames_(&own_frames_)
{
  if (mixes_ && active_drag_cache) {
    if (Frames *kept = active_drag_cache->frames_of(ob)) {
      frames_ = kept;
    }
  }
}
NlaValues::~NlaValues() = default;

bool NlaValues::remap(const float frame, const char *path, MutableSpan<float> values)
{
  AnimData *adt = BKE_animdata_from_id(&ob_.id);
  const StripRestore restore(*adt);
  PointerRNA id_ptr = RNA_id_pointer_create(&ob_.id);
  const AnimationEvalContext eval = BKE_animsys_eval_context_construct(nullptr, frame);
  /* The context is of one frame, Blender finds it again by the animation data alone. */
  std::unique_ptr<Frame> &item = frames_->lookup_or_add_cb(frame, [&]() {
    std::unique_ptr<Frame> result = std::make_unique<Frame>();
    result->context = BKE_animsys_get_nla_keyframing_context(&result->cache, &id_ptr, adt, &eval);
    result->strips.save(*adt);
    return result;
  });
  /* Another frame or call may have left other values on the strips. */
  item->strips.apply();
  PointerRNA ptr;
  PropertyRNA *prop = nullptr;
  if (!RNA_path_resolve_property(&id_ptr, path, &ptr, &prop) ||
      RNA_property_array_length(&ptr, prop) != values.size())
  {
    return false;
  }
  BitVector<> done(values.size(), false);
  bool force_all = false;
  BKE_animsys_nla_remap_keyframe_values(
      item->context, &ptr, prop, values, -1, &eval, &force_all, done);
  for (const int i : values.index_range()) {
    if (!done[i] || !std::isfinite(values[i])) {
      return false;
    }
  }
  return true;
}

bool NlaValues::to_action(const float frame, const char *path, MutableSpan<float> values)
{
  return !mixes_ || this->remap(frame, path, values);
}

bool NlaValues::quaternion_to_action(const float frame,
                                     const char *path,
                                     const float pose0[4],
                                     const float keys0[4],
                                     MutableSpan<float> values)
{
  auto needed = [&](const float q[4], float r_keys[4]) {
    copy_qt_qt(r_keys, q);
    if (!this->remap(frame, path, {r_keys, 4})) {
      return false;
    }
    normalize_qt(r_keys);
    return true;
  };
  /* The turn from \a a to \a b as a rotation vector, for small ones. */
  auto turn_between = [](const float a[4], const float b[4]) {
    float inverse[4], diff[4];
    invert_qt_qt_normalized(inverse, a);
    mul_qt_qtqt(diff, inverse, b);
    return float3(diff[1], diff[2], diff[3]) * (diff[0] < 0.0f ? -2.0f : 2.0f);
  };
  constexpr float h = 1e-2f;
  auto turned = [&](const float q[4], const float3 &axis, float r[4]) {
    float step[4];
    axis_angle_to_quat(step, axis, h);
    mul_qt_qtqt(r, q, step);
    normalize_qt(r);
  };

  float keys[4], pose[4], now[4], probe[4], moved[4];
  normalize_qt_qt(keys, keys0);
  normalize_qt_qt(pose, pose0);
  if (!needed(pose, now)) {
    return false;
  }
  if (dot_qtqt(now, keys) < 0.0f) {
    mul_qt_fl(pose, -1.0f);
    if (!needed(pose, now)) {
      return false;
    }
  }
  if (dot_qtqt(now, keys) < 0.99999f) {
    return false;
  }

  /* Full influence turns the keys as much as the pose, in every direction. */
  bool full = true;
  for (const int i : IndexRange(3)) {
    float3 axis(0.0f);
    axis[i] = 1.0f;
    turned(pose, axis, probe);
    if (!needed(probe, moved)) {
      return false;
    }
    full &= std::abs(math::length(turn_between(now, moved)) / h - 1.0f) < 0.02f;
  }
  if (full) {
    if (!this->remap(frame, path, values)) {
      return false;
    }
    /* Both signs give the same pose: the one near the old key, or the curve turns the long way
     * round. */
    if (dot_qtqt(values.data(), keys0) < 0.0f) {
      mul_qt_fl(values.data(), -1.0f);
    }
    return true;
  }

  /* pose = below * keys ^ influence. Along the axis of the keys the turn tells the influence. */
  float3 axis(keys[1], keys[2], keys[3]);
  float length;
  axis = math::normalize_and_get_length(axis, length);
  if (length < 1e-4f) {
    axis = float3(1.0f, 0.0f, 0.0f);
  }
  turned(pose, axis, probe);
  if (!needed(probe, moved)) {
    return false;
  }
  const float influence = h / std::max(math::length(turn_between(now, moved)), 1e-6f);
  float back[4], below[4], identity[4];
  axis_angle_to_quat(back, axis, -2.0f * std::acos(std::clamp(keys[0], -1.0f, 1.0f)) * influence);
  mul_qt_qtqt(below, pose, back);
  /* Strips above can bend this. Then the pose below is not known, and the edit not safe. */
  if (influence > 1.0f || !needed(below, identity) || identity[0] < 0.9999f) {
    return false;
  }
  /* The sign that is the shorter way from the strips below, as far as the influence reaches. */
  float wanted[4], inverse[4], turn[4];
  normalize_qt_qt(wanted, values.data());
  invert_qt_qt_normalized(inverse, below);
  mul_qt_qtqt(turn, inverse, wanted);
  if (std::acos(std::min(std::abs(turn[0]), 1.0f)) > 0.99f * influence * float(M_PI)) {
    return false;
  }
  if (turn[0] < 0.0f) {
    mul_qt_fl(wanted, -1.0f);
  }
  copy_v4_v4(values.data(), wanted);
  return this->remap(frame, path, values);
}

/**
 * Blender only offers the way from a pose to the keys (#remap). The way back is solved with it, so
 * the blend rules stay Blender's own. Per channel every blend mode is a line (one step of the
 * secant method) or for Combine scale a power curve (a few steps). Combine mixes quaternions as
 * rotations, those are solved as a rotation.
 */
bool NlaValues::to_final(const float frame,
                         const char *path,
                         MutableSpan<float> values,
                         const Span<bool> solve)
{
  if (!mixes_) {
    return true;
  }
  const int n = int(values.size());
  const Vector<float, 4> wanted(values.as_span());

  if (n == 4 && StringRef(path).endswith("rotation_quaternion") &&
      nla_blend_mode(ob_) == NLASTRIP_MODE_COMBINE)
  {
    float goal[4];
    normalize_qt_qt(goal, wanted.data());
    /* The rotation that is left between the keys that \a q needs and the wanted ones. */
    auto error = [&](const float q[4], float3 &r_error) {
      float needed[4] = {q[0], q[1], q[2], q[3]};
      if (!this->remap(frame, path, {needed, 4})) {
        return false;
      }
      normalize_qt(needed);
      float inverse[4], diff[4];
      invert_qt_qt_normalized(inverse, goal);
      mul_qt_qtqt(diff, inverse, needed);
      const float sign = diff[0] < 0.0f ? -2.0f : 2.0f;
      r_error = float3(diff[1], diff[2], diff[3]) * sign;
      return true;
    };
    /* \a q turned by \a turn, a small rotation vector. */
    auto turned = [](const float q[4], const float3 &turn, float r[4]) {
      float step[4] = {1.0f, turn.x * 0.5f, turn.y * 0.5f, turn.z * 0.5f};
      normalize_qt(step);
      mul_qt_qtqt(r, q, step);
      normalize_qt(r);
    };
    float q[4] = {1.0f, 0.0f, 0.0f, 0.0f};
    for (int step = 0; step < 40; step++) {
      float3 e;
      if (!error(q, e)) {
        return false;
      }
      if (math::length(e) < 2e-5f) {
        copy_v4_v4(values.data(), q);
        return true;
      }
      /* Newton with a numeric derivative. */
      constexpr float h = 2e-3f;
      float3x3 jacobian;
      for (const int axis : IndexRange(3)) {
        float3 turn(0.0f), moved;
        turn[axis] = h;
        float probe[4];
        turned(q, turn, probe);
        if (!error(probe, moved)) {
          return false;
        }
        jacobian[axis] = (moved - e) / h;
      }
      bool invertible = false;
      const float3x3 inverse = math::invert(jacobian, invertible);
      if (!invertible) {
        return false;
      }
      float3 turn = inverse * -e;
      const float length = math::length(turn);
      if (length > 1.0f) {
        turn /= length;
      }
      float next[4];
      turned(q, turn, next);
      copy_qt_qt(q, next);
    }
    return false;
  }

  Vector<float, 4> a(n, 1.0f), b(n, 2.0f);
  for (const int i : IndexRange(n)) {
    if (!solve.is_empty() && !solve[i]) {
      a[i] = b[i] = wanted[i];
    }
  }
  Vector<float, 4> ra(a.as_span()), rb(b.as_span());
  if (!this->remap(frame, path, ra) || !this->remap(frame, path, rb)) {
    return false;
  }
  for (int step = 0; step < 30; step++) {
    bool done = true;
    for (const int i : IndexRange(n)) {
      if ((!solve.is_empty() && !solve[i]) ||
          std::abs(rb[i] - wanted[i]) <= 1e-5f * std::max(1.0f, std::abs(wanted[i])))
      {
        continue;
      }
      done = false;
      const float slope = (rb[i] - ra[i]) / (b[i] - a[i]);
      /* Keys that change nothing, for example Multiply over zero: there is no way back. */
      if (!std::isfinite(slope) || std::abs(slope) < 1e-6f) {
        return false;
      }
      const float next = b[i] - (rb[i] - wanted[i]) / slope;
      a[i] = b[i];
      ra[i] = rb[i];
      b[i] = next;
    }
    if (done) {
      values.copy_from(b);
      return true;
    }
    rb = Vector<float, 4>(b.as_span());
    if (!this->remap(frame, path, rb)) {
      return false;
    }
  }
  return false;
}

/** \} */

}  // namespace blender::ed::motion_view
