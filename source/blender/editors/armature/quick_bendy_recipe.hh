/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Quick Bendy Bone (#7292), Bforartists only: the recipe.
 *
 * Everything the tool DECIDES lives here: which selected bones form a chain, where the unit
 * borders lie, how long and in which direction the controls are, how many segments a unit gets,
 * how old vertex group weights are shared between the new units, and how the new bones are named.
 * Nothing here touches any data: plain vectors in, a plan out. `armature_quick_bendy.cc` writes
 * the plan.
 *
 * The recipe: one unit is a head control, a bendy bone and a tail control. Neighbouring units
 * share the control on their common border, so N units have N+1 controls. The bendy bone runs from
 * the head control to the tail control, uses both as TANGENT handles and a Stretch To on the tail
 * control. Controls are parented as a chain, every bendy bone is a child of its head control. A
 * bendy bone must never be the parent of its tail control, else Stretch To depends on itself.
 */

#pragma once

#include <string>

#include "BLI_math_vector_types.hh"
#include "BLI_set.hh"
#include "BLI_string_ref.hh"
#include "BLI_vector.hh"

namespace blender::ed::quick_bendy {

constexpr int MIN_SEGMENTS = 2;
constexpr int MAX_SEGMENTS = 32;
/* The segment count used when neither a thickness nor a segment length is known. */
constexpr int DEFAULT_SEGMENTS = 8;

enum class Units : int { One = 0, PerBone = 1, Number = 2 };
enum class SegmentsMode : int { Auto = 0, Length = 1, Number = 2 };
/* Blender's Automatic handles are left out: they ignore the controls, the bone would never bend.
 */
enum class HandleType : int { Tangent = 0, Absolute = 1 };

struct Params {
  Units units = Units::One;
  int unit_count = 3;
  SegmentsMode segments_mode = SegmentsMode::Auto;
  int segments = DEFAULT_SEGMENTS;
  float segment_length = 0.1f;
  float ease_in = 1.0f;
  float ease_out = 1.0f;
  HandleType handle_type = HandleType::Tangent;
  bool controls = true;
  float control_length = 0.15f;
  bool stretch = true;
  bool keep_volume = false;
  bool keep_weights = true;
  bool fit_curve = true;
};

/** One existing bone, armature space. */
struct BoneSnap {
  std::string name;
  float3 head;
  float3 tail;
  float3 zaxis;
  /** Index in the snapshot, -1 for a root. */
  int parent = -1;
  /** Connected, or its head sits on the parent's tail. */
  bool connected = false;
};

struct Chain {
  /** Indices into the snapshot, root first. */
  Vector<int> bones;
  /** Parent of the first bone, -1 for none. */
  int attach = -1;
};

struct Boundary {
  float s = 0.0f;
  float3 pos;
  float3 tangent;
  float3 zref;
  float control_length = 0.0f;
  /** Name of the control bone here (empty without controls). */
  std::string name;
};

struct Unit {
  int b0 = 0;
  int b1 = 0;
  int segments = DEFAULT_SEGMENTS;
  float length = 0.0f;
  float ease_in = 1.0f;
  float ease_out = 1.0f;
  std::string name;
};

struct WeightShare {
  int unit = 0;
  float fraction = 0.0f;
};

struct ChainPlan {
  /** Snapshot indices of the replaced bones, root first. */
  Vector<int> old_bones;
  int attach = -1;
  Vector<Boundary> bounds;
  Vector<Unit> units;
  /** For each old bone: how its weights are split over the units. */
  Vector<Vector<WeightShare>> weights;
  /** True when unit i is exactly old bone i, so keys can follow. */
  bool one_to_one = false;
  float length = 0.0f;
  /** Where each old bone starts along the chain, plus the end of the last one. */
  Vector<float> old_starts;
};

/**
 * Names in use; `alloc` returns a free `<base><kind>[.NNN]<side>` and takes it. Only the base is
 * shortened when the name gets too long.
 */
struct Namer {
  Set<std::string> taken;
  std::string alloc(StringRef base, StringRef kind, StringRef side, bool first_bare);
};

/** `arm.001.L` -> base `arm`, side `.L`. The side stays at the END of every new name. */
void split_side(StringRef name, std::string &r_base, std::string &r_side);

/**
 * Split the selected bones into chains. A chain is a path: at a branch the straightest child goes
 * on, the other children start chains of their own. A chain always comes after the chain it hangs
 * from.
 */
Vector<Chain> find_chains(Span<BoneSnap> snaps, Span<bool> selected);

/** Plan for one chain. `radius` is the measured thickness, 0 when unknown. */
ChainPlan plan_chain(
    Span<BoneSnap> snaps, const Chain &chain, const Params &params, float radius, Namer &namer);

/** Plan ONE unit growing from `origin` along `direction`, `reuse_control` empty for a new head. */
ChainPlan plan_grow(const float3 &origin,
                    const float3 &direction,
                    const float3 &zref,
                    float length,
                    const Params &params,
                    StringRef base,
                    StringRef side,
                    StringRef reuse_control,
                    Namer &namer);

/** Ease In / Ease Out that put the unit's tangent handle curve closest to the old chain. */
float2 fit_ease(
    Span<float3> samples, const float3 &p0, const float3 &t0, const float3 &p1, const float3 &t1);

}  // namespace blender::ed::quick_bendy
