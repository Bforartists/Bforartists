/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373), "Squash and Stretch" for props: a lattice around the thing,
 * posed with two bones. See `from_mesh_squash.cc`.
 */

#pragma once

#include <string>

#include "BLI_math_matrix_types.hh"
#include "BLI_span.hh"
#include "BLI_string_ref.hh"
#include "BLI_vector.hh"

namespace blender {

struct bContext;
struct Main;
struct Object;
struct ReportList;
struct Scene;

namespace ed::armature::from_mesh {

struct SquashRig {
  Object *armature = nullptr;
  /** The bone that is an ancestor of every part, the lattice hangs on it. Empty: on the object. */
  std::string anchor;
  /** The objects the rig moves. */
  Span<Object *> objects;
  /** The axes of the thing in world space, unit: its own, stood upright (Z up). */
  float3x3 axes = float3x3::identity();
  bool bone_colors = true;
};

/**
 * Add the bones, the lattice and the Lattice modifiers. The rig must be at rest and everything
 * bound. Returns the number of bones added, zero when nothing was made; \a r_lines says why
 * something was left out.
 */
int add_squash_stretch(bContext *C,
                       ReportList *reports,
                       const SquashRig &rig,
                       Vector<std::string> &r_lines);

/** A lattice made by #add_squash_stretch. */
bool is_squash_lattice(const Object &ob);

/**
 * Take the Lattice modifiers of the tool off \a ob: those that use a squash lattice of \a armature
 * or one whose rig is gone, and the one named \a remembered when its lattice was deleted or is of
 * another rig.
 * Lattices to delete are added to \a r_lattices.
 */
void remove_squash_modifiers(Main *bmain,
                             Scene *scene,
                             ReportList *reports,
                             Object &ob,
                             const Object *armature,
                             StringRef remembered,
                             Vector<Object *> &r_lattices);

/** Delete the squash lattices that hang on \a armature. */
void delete_squash_lattices(Main *bmain, Scene *scene, const Object *armature);

/**
 * Delete those of \a lattices no modifier uses any more and whose rig is gone, and the lattice
 * data that was left without users when the object was deleted by hand.
 */
void delete_unused_squash_lattices(Main *bmain, Scene *scene, Span<Object *> lattices);

/** The custom property on a mesh object that holds the name of its squash modifier. */
extern const char *const PROP_SQUASH_MODIFIER;

}  // namespace ed::armature::from_mesh
}  // namespace blender
