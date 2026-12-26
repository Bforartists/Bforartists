/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edanimation
 *
 * BFA - Motion View: internal header of the motion cache. Shared by anim_motion_cache.cc,
 * anim_motion_cache_inputs.cc and anim_motion_cache_exclude.cc. Nothing outside the motion cache
 * includes it (the test operator is declared here for its registration in anim_ops.cc).
 */

#pragma once

#include <cstdint>
#include <string>

#include "BLI_map.hh"
#include "BLI_set.hh"
#include "BLI_span.hh"
#include "BLI_vector.hh"

#include "ED_anim_motion_cache.hh"

namespace blender {

struct Depsgraph;
struct ID;
struct Object;
struct RigidBodyWorld;
struct Scene;
struct wmOperatorType;

namespace ed::motion_cache {

/* -------------------------------------------------------------------- */
/** \name Test switches
 *
 * Environment switches that turn one safety off, so a test can show what that safety prevents.
 * They only exist in builds with WITH_BFA_MOTION_VIEW_TESTS.
 * \{ */

/** True when the test build has the environment variable set to "1". Always false otherwise. */
bool test_switch(const char *name);

/** \} */

/* -------------------------------------------------------------------- */
/** \name Evaluation inputs (anim_motion_cache_inputs.cc)
 * \{ */

/** Keyed channels of one owner (the object itself or one pose bone). */
struct OwnerKeyed {
  /** One bit per known transform channel (see the table in anim_motion_cache_inputs.cc). */
  uint64_t bits = 0;
  /** Custom property elements (`["name"]#index`) and constraint influences
   * (`constraints["C"].influence`). */
  Set<std::string> other;
};

/**
 * The evaluation inputs of the subject that are NOT animation data.
 * `keyed` holds the channels the assigned action (or a driver) writes at every evaluation: their
 * value in the original data is overwritten, so it is left out of the hash.
 */
struct EvalInputs {
  /** Owner name ("" is the object, otherwise a pose bone name) to its keyed channels. */
  Map<std::string, OwnerKeyed> keyed;
  /** False when the object has NLA tracks: then every channel is hashed. */
  bool use_keyed = true;
  /**
   * RNA paths that driver variables read from the subject object (first) or its armature data
   * (second). A driver can read any property (object color, a custom shape scale), not only the
   * channels hashed by name, so their current values are hashed too. Filled by take_baseline()
   * from the drivers of every ID in the graphs; a changed variable path rebuilds the graph.
   */
  Set<std::string> driver_reads[2];
  /** `path#index` of the properties of those two IDs that animation or drivers write: their
   * original value is not an input. Filled by eval_inputs_refresh_keyed(). */
  Set<std::string> animated[2];
  uint64_t hash = 0;
  bool valid = false;
};

/** Rebuild the keyed channel set from the action, slot and drivers the object really has. */
void eval_inputs_refresh_keyed(const Object &ob, EvalInputs &inputs);

/**
 * Hash everything the evaluation of an armature (or animated) object reads that animation does not
 * overwrite. Channels in \a inputs.keyed are skipped.
 */
uint64_t eval_inputs_hash(const Object &ob, const EvalInputs &inputs);

/** Word wise hash (change detection, not security). */
uint64_t hash_bytes(uint64_t h, const void *data, size_t size);

template<typename T> inline uint64_t hash_value(uint64_t h, const T &v)
{
  return hash_bytes(h, &v, sizeof(T));
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Exclusion (anim_motion_cache_exclude.cc)
 * \{ */

/** Does this object, on its own, have data a private graph must not evaluate? */
bool object_exclusion_reason(const Scene &scene, Object &ob, ExclusionReason &r_reason);

struct Offender {
  const ID *id = nullptr;
  std::string name;
  ExclusionReason reason = ExclusionReason::PointCache;
};

/** Every object a built depsgraph holds that must not be evaluated. */
Vector<Offender> graph_offenders(const Depsgraph *graph, const Scene &scene);

/**
 * While alive, the scene (and its background scenes) appear to have no rigid body world, so that a
 * depsgraph built meanwhile gets no rigid body simulation operations. Main thread only, for the
 * duration of one graph build.
 */
class RigidBodyWorldHidden {
 public:
  explicit RigidBodyWorldHidden(Scene &scene);
  ~RigidBodyWorldHidden();
  RigidBodyWorldHidden(const RigidBodyWorldHidden &) = delete;
  RigidBodyWorldHidden &operator=(const RigidBodyWorldHidden &) = delete;

 private:
  Vector<std::pair<Scene *, RigidBodyWorld *>> hidden_;
};

/**
 * The camera pointers of the scene and its background scenes (scene camera and marker cameras)
 * whose camera is not in \a needed. These are what pulls objects into a graph that nothing the
 * cache evaluates depends on.
 */
Vector<Object **> scene_cameras_not_in(Scene &scene, const Set<const ID *> &needed);

/**
 * While alive, the given camera pointers are null, so that a depsgraph built meanwhile does not
 * get those cameras from the scene. Same rules as #RigidBodyWorldHidden: main thread, one graph
 * build, and no job of the scene running (the caller checks).
 */
class SceneCamerasHidden {
 public:
  explicit SceneCamerasHidden(Span<Object **> cameras);
  ~SceneCamerasHidden();
  SceneCamerasHidden(const SceneCamerasHidden &) = delete;
  SceneCamerasHidden &operator=(const SceneCamerasHidden &) = delete;

 private:
  Vector<std::pair<Object **, Object *>> hidden_;
};

/** True when the scene or a background scene has a rigid body world. */
bool scene_has_rigid_body_world(const Scene &scene);

/** \} */

}  // namespace ed::motion_cache

#ifdef WITH_BFA_MOTION_VIEW_TESTS
/** Test and measurement operator (`bpy.ops.anim.bfa_motion_cache_test`). */
void ANIM_OT_bfa_motion_cache_test(wmOperatorType *ot);
#endif

}  // namespace blender
