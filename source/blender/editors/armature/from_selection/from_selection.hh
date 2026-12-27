/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Selection (#7381): one armature with one bone per selected object, the
 * sister tool of Armature from Mesh. Bforartists only, so it lives in its own folder.
 *
 * - `from_selection_plan.cc`  pure geometry: which bone hangs on which, where head and tail go.
 *                             No scene access.
 * - `from_selection_scene.cc` the custom properties on the objects and everything Remove does.
 * - `armature_from_selection.cc` the operator: reads the scene, builds, binds, reports.
 *
 * It shares with `from_mesh/`: the oriented box of a part and the placement of a bone in it,
 * the tree over touching parts, the armature build function and the handling of old parents.
 *
 * Rules that must stay true:
 * - No object moves in world space, not by the run and not by Remove.
 * - No mesh geometry is changed. The only data written is one vertex group per object (Bind
 *   Rigid), which Remove takes away again.
 * - No DNA of its own: ordinary bones, parenting, vertex groups, modifiers and custom
 *   properties (`bfa_sel_*`), so the file opens the same in Blender.
 */

#pragma once

#include <memory>
#include <string>

#include "BLI_map.hh"
#include "BLI_math_matrix_types.hh"
#include "BLI_math_vector_types.hh"
#include "BLI_set.hh"
#include "BLI_span.hh"
#include "BLI_vector.hh"

#include "BKE_report.hh"

#include "../from_mesh/from_mesh.hh"
#include "../from_mesh/from_mesh_obb.hh"
#include "../from_mesh/from_mesh_parent.hh"

namespace blender {

struct bContext;
struct Main;
struct Object;
struct ReportList;

namespace ed::armature::from_selection {

/* -------------------------------------------------------------------- */
/** \name Plan (from_selection_plan.cc)
 * \{ */

enum class Hierarchy : int { Auto = 0, Objects = 1, Parts = 2 };
enum class Joints : int { Origins = 0, Centers = 1 };
enum class Bind : int { Parented = 0, Rigid = 1, None = 2 };

/**
 * The shape of one object. All coordinates are in the planning frame: world space moved to the
 * center of the selection and divided by its size, so that every threshold of the plan is a share
 * of the size and tiny, huge and far away selections plan the same way.
 */
struct Part {
  /** Object name (without the ID prefix). */
  std::string name;
  float3 pivot = float3(0.0f);
  /** Rotation and scale of the object, for the bone roll. */
  float3x3 axes = float3x3::identity();
  /** Surface or bounds; empty for objects without a shape (empties, lights, cameras). */
  Vector<float3> points;
  Vector<int3> tris;
  /** A plain empty (no instanced collection): may be merged into the bone of its child. */
  bool plain_empty = false;
  /** Nearest selected ancestor in the object hierarchy, -1 when none. */
  int ancestor = -1;

  /* Filled by #prepare_parts. */
  from_mesh::OrientedBox box;
  /** BFA - diagonal bones (#7381): the box the bone lies in: `box`, or the bounding box. */
  from_mesh::OrientedBox bone_box;
  float3 lo = float3(0.0f), hi = float3(0.0f);
  float volume = 0.0f;
  std::unique_ptr<from_mesh::SurfaceBVH> bvh;

  bool has_shape() const
  {
    return !points.is_empty();
  }
};

/** Fit the box of every part. Call once, after all parts are filled; they must not move after. */
void prepare_parts(MutableSpan<Part> parts);

/** One bone of the plan, in the planning frame. Parents come before their children. */
struct PlanBone {
  std::string name;
  float3 head, tail;
  /** Direction for the bone's Z axis. */
  float3 roll = float3(0.0f);
  float radius = 0.01f;
  /** Index into the bone list, -1: hangs on the root. */
  int parent = -1;
};

struct Plan {
  Vector<PlanBone> bones;
  /** For every part the index of its bone (a merged empty shares the bone of its child). */
  Vector<int> bone_of_part;
  /* Facts for the reports. */
  Hierarchy used = Hierarchy::Objects;
  bool has_hierarchy = false;
  int merged_empties = 0;
  int loose_attached = 0;
  /** Parts whose origin cannot be the joint (Joints At: Object Origins only). */
  Vector<int> bad_origins;
};

/** \a parts must be sorted by name: ties are decided by this order. */
Plan plan_rig(Span<Part> parts, Hierarchy hierarchy, Joints joints);

/** \} */

/* -------------------------------------------------------------------- */
/** \name Shared with Armature from Mesh (from_selection_scene.cc)
 *
 * BFA - its clothes and props (#7373) skip the same objects, for the same reasons and with the
 * same report lines.
 * \{ */

/** Object names listed for one reason before the rest is only counted. */
constexpr int MAX_NAMED = 3;

/** The report lines of a run, in order. */
struct Lines {
  Vector<std::pair<eReportType, std::string>> lines;
  bool warned = false;
  /** Lines with the same format so far. */
  Map<std::string, int> same;

  void info(const char *text)
  {
    lines.append({RPT_INFO, text});
  }
  void warning(const char *text)
  {
    lines.append({RPT_WARNING, text});
    warned = true;
  }
};

/** The object name, cut so that it fits a report line. */
std::string short_name(const Object &ob);
/** \a format with its `%d` or `%s` filled. */
std::string format_count(const char *format, int count);
std::string format_name(const char *format, const std::string &name);
/** A warning about one object. After #MAX_NAMED with the same reason they are only counted. */
void warn_object(Lines &lines, const char *format, const Object &ob);
/** The counts of #warn_object. */
void warn_rest(Lines &lines);
/** A matrix scaled to zero along some direction, whatever the size of the object. */
bool is_flat(const float4x4 &matrix);
/** Why \a ob must keep its old parent: something visible comes from that parent. Else null. */
const char *parent_is_needed(const Object &ob);
/** World space surface of an evaluated object: its mesh, else the box of its data, else nothing.
 */
void read_shape(const Object &ob_eval, Vector<float3> &r_points, Vector<int3> &r_tris);

/** \} */

/* -------------------------------------------------------------------- */
/** \name Scene (from_selection_scene.cc)
 * \{ */

/** Custom properties on the objects. Everything Remove needs lives on the object itself. */
constexpr const char *PROP_RIG = "bfa_sel_rig";           /* The armature object (ID pointer). */
constexpr const char *PROP_GROUP = "bfa_sel_group";       /* Vertex group made by the run. */
constexpr const char *PROP_MODIFIER = "bfa_sel_modifier"; /* Modifier made by the run. */
constexpr const char *PROP_ACTIVE_GROUP = "bfa_sel_active_group";
/** What the old parent added to the object's matrix at the run (16 floats): Remove sees from it
 * whether the user moved anything since. */
constexpr const char *PROP_PLACED = "bfa_sel_placed";
constexpr const char *PROP_ACTIVE = "bfa_sel_active"; /* Was the active object before. */
constexpr const char *PROP_MADE = "bfa_sel_made";     /* On the armature object. */

/** The old parent of an object, in the same layout as Armature from Mesh stores it. */
constexpr from_mesh::ParentKeys PARENT_KEYS = {"bfa_sel_parented",
                                               "bfa_sel_parent",
                                               "bfa_sel_parent_ints",
                                               "bfa_sel_parent_bone",
                                               "bfa_sel_parent_matrix"};

/** The object carries the marker of a run (its armature may be gone). */
bool has_marker(const Object &ob);

/** The object has an action, NLA tracks or drivers. */
bool is_animated(const Object &ob);

/** The armature of this tool the object belongs to, when it still is in a scene. */
Object *live_rig(const Main &bmain, const Object &ob);

/**
 * Take the leftovers of a run whose armature was deleted off the objects, before a new run. No
 * object moves. Returns the number of objects cleaned.
 */
int clean_leftovers(bContext *C, ReportList *reports, Span<Object *> objects);

/**
 * Objects whose matrix relative to the parent object is read by something: a constraint of their
 * own in Local Space, or a constraint or driver elsewhere that has them as a Local Space target.
 * A new parent changes what is read, so binding them would make something move.
 */
Set<const Object *> local_space_objects(Main &bmain);

/**
 * BFA - polish round 13 (#7373): the object of the modifier panel whose Remove Armature button was
 * pressed (it need not be selected). Null when the operator is called from elsewhere.
 */
Object *remove_context_object(const bContext *C);

/** Is there anything of this tool that Remove could take away from the selection? */
bool can_remove(bContext *C);

/**
 * BFA - one Remove for both tools: called by the Remove operator of Armature from Mesh. Removes
 * every rig of this tool that the selected objects (or the selected armature) belong to.
 * Returns the number of objects that were given back.
 */
int remove_selected(bContext *C, ReportList *reports);

/** \} */

}  // namespace ed::armature::from_selection
}  // namespace blender
