/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373): making a mesh the child of one bone, and the other scene
 * helpers of `armature_from_mesh.cc` that Armature from Selection (#7381, `../from_selection/`)
 * uses too. All of them are defined in `armature_from_mesh.cc`.
 */

#pragma once

#include "BLI_math_matrix.hh"
#include "BLI_math_matrix_c.hh"

#include "DNA_object_types.h"

#include "BLI_span.hh"

#include "RNA_types.hh"

namespace blender {

struct bContext;
struct Collection;
struct Depsgraph;
struct Main;
struct ReportList;
struct Scene;
struct ViewLayer;

namespace ed::armature::from_mesh {

/** The parent of a mesh object before the run: everything Remove needs to give it back. */
struct ParentRecord {
  Object *parent = nullptr;
  int partype = PAROBJECT;
  int par[3] = {0, 0, 0};
  char bone[64] = "";
  float parentinv[4][4];
  float tail_factor = 1.0f;
  /** What the old parent contributes to the mesh's matrix (identity without a parent). */
  float4x4 parent_matrix = float4x4::identity();

  ParentRecord()
  {
    unit_m4(parentinv);
  }

  /** The inverse as it counts in the matrix of the mesh (ignored without a parent). */
  float4x4 inverse_matrix() const
  {
    return parent ? float4x4(parentinv) : float4x4::identity();
  }
};

/**
 * BFA - pieces and presets (#7373): Weights Parented. The object becomes the child of one bone of
 * the rig (bone parent, no Armature modifier, no vertex groups) and keeps its place in the world:
 * the parent inverse is computed from the matrices like in #set_mesh_parent, with the matrix of
 * the bone (as the evaluated rig has it) in place of the rig's. The old parent is remembered by
 * the caller (#write_parent_props), so Remove gives it back exactly.
 */
void parent_to_bone(Main *bmain,
                    Depsgraph *depsgraph,
                    Scene *scene,
                    Object &mesh_ob,
                    Object &armature,
                    const char *bone_name,
                    const ParentRecord &old);

/* BFA - shared with Armature from Selection (#7381). */

/** The custom property names one tool stores an old parent under. */
struct ParentKeys {
  const char *parented;
  const char *parent;
  const char *ints;
  const char *bone;
  const char *matrix;
};

/** The parent of \a ob now, with its matrix. */
ParentRecord record_parent(Depsgraph *depsgraph, Scene *scene, Object *ob);
/** Set the parent fields of \a ob from a record (no matrix is computed). */
void apply_parent_fields(Object &ob, const ParentRecord &rec);
/** Same parent, type, bone and vertex indices. */
bool same_parent_record(const ParentRecord &a, const ParentRecord &b);
void write_parent_record(Object &ob, const ParentRecord &rec, const ParentKeys &keys);
/** False when nothing is stored under \a keys. */
bool read_parent_record(const Object &ob, ParentRecord &r_rec, const ParentKeys &keys);
void remove_parent_record(Object &ob, const ParentKeys &keys);
/** \a parent when it still can be the parent of \a ob (in the scene, no loop), else null. */
Object *usable_parent(Scene *scene, const Object *ob, Object *parent);
/** A new armature takes over the parent of a record; returns the world matrix it then has. */
float4x4 adopt_rig_parent(Object &armature, const float4x4 &world, const ParentRecord &ref);
/** Object parent to \a armature, the object keeps its place. */
void set_object_parent(Object &ob,
                       Object &armature,
                       const float4x4 &armature_world,
                       const ParentRecord &old);
/** The collection a new armature goes into, with \a ob as the object it belongs to. */
Collection *rig_collection(Main *bmain, Scene *scene, ViewLayer *view_layer, const Object *ob);
/** \a ob has a live rig made by Armature from Mesh. */
bool has_mesh_rig(const Object &ob);
/**
 * Take what a deleted rig of Armature from Mesh left behind off the objects, before the other tool
 * runs. Objects with a live rig are not touched, nothing moves. Returns the number cleaned.
 */
int clean_mesh_leftovers(bContext *C, ReportList *reports, Span<Object *> objects);
/** Delete generated armatures nothing uses any more; other children keep their place. */
void delete_rigs_if_unused(Main *bmain,
                           Scene *scene,
                           ReportList *reports,
                           Span<Object *> armatures);
/** The items of the armature's Display As, for the operators' option of that name. */
extern const EnumPropertyItem rig_display_items[5];

}  // namespace ed::armature::from_mesh
}  // namespace blender
