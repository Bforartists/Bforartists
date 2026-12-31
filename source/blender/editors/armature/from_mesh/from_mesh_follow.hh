/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373), "Selected Objects": the rig is built from the active mesh,
 * or from all parts of the model it belongs to (`from_mesh_join.cc`), every other selected object
 * follows it as clothes or as a prop. This is the geometry of that step (`from_mesh_follow.cc`):
 * no scene access, the operator reads the objects and binds them.
 *
 * All lengths inside #FollowBody are shares of the size of the body (the diagonal of its box in
 * the axes of the body object, see #analysis_axes), so that position, turn and scale of the scene
 * change nothing.
 */

#pragma once

#include <memory>

#include "BLI_array.hh"
#include "BLI_math_matrix_types.hh"
#include "BLI_math_vector_types.hh"
#include "BLI_span.hh"
#include "BLI_vector.hh"

#include "from_mesh.hh"

namespace blender::ed::armature::from_mesh {

/** The items of the operator option "Selected Objects". */
enum class FollowMode : int { Auto = 0, Clothes = 1, Props = 2, Parts = 3 };

/** Where an object is, for what the automatic choices leave alone (an accidental selection). */
enum class FollowPlace : int {
  /** On the body or near it. */
  Near = 0,
  /** A gap to the skin wider than anything worn or held has. */
  Far,
  /** A wide thing under the feet. */
  Floor,
  /** Much larger than the body: a room, a landscape. */
  Huge,
};

/** The surface of one following object in world space. Objects without a surface have no points.
 */
struct FollowShape {
  Vector<float3> points;
  /** Triangles with outward winding (the caller flips them for a mirrored object). */
  Vector<int3> tris;
};

/** The rigged mesh in its rest pose: what clothes copy and props are hung on. */
class FollowBody {
 public:
  /**
   * \a positions and \a tris are the evaluated body in world space, \a weights (indices into
   * \a bones) one entry per position, every one with at least one bone. \a axes are the
   * #analysis_axes of the body object.
   */
  FollowBody(Span<float3> positions,
             Span<int3> tris,
             VertexWeights weights,
             Span<BoneSpec> bones,
             const float3x3 &axes);
  ~FollowBody();

  /**
   * Auto: does the object bend with the body (clothes) or stay stiff on one bone (prop)? It is
   * clothes when it covers skin that several bones move and is no solid block lying on it.
   */
  bool is_clothes(const FollowShape &shape) const;

  /** Where the object is. \a origin is used for an object without points. */
  FollowPlace place(const FollowShape &shape, const float3 &origin) const;

  /**
   * BFA - Prop (#7373): what lies under the body, touches it or nearly does, and is smaller than
   * it: the foot of a lamp or a base, not the floor.
   */
  bool is_foot(const FollowShape &shape) const;

  /** Is any point near enough to the skin to take weights from it? */
  bool touches(Span<float3> points) const;

  /**
   * The bone a prop follows: the one that moves most of the skin under it. \a origin is used for
   * an object without points.
   */
  int prop_bone(const FollowShape &shape, const float3 &origin) const;

  /**
   * Weights of a garment: copied from the body where it is near and faces the same way, the rest
   * filled in over the garment's own edges. \a rigid: every vertex takes the one strongest bone of
   * the closest skin.
   */
  VertexWeights clothes_weights(const FollowShape &shape, Span<int2> edges, bool rigid) const;

 private:
  struct Closest {
    float distance = 0.0f;
    float3 point;
    float3 normal;
    /** Weights interpolated at the point, up to 12 bones. */
    int bone[12];
    float weight[12];
    int count = 0;
  };

  /** Is the gap to an object no wider than what is worn or held has? In #local space. */
  bool is_near(Span<float3> points, Span<int3> tris) const;
  float3 local(const float3 &world) const;
  Vector<float3> local_points(Span<float3> world) const;
  Closest closest(const float3 &co) const;

  float3 center_;
  float scale_ = 1.0f;
  /** The height of the lowest point. */
  float lowest_ = 0.0f;
  Vector<float3> positions_;
  Vector<int3> tris_;
  Vector<float3> vert_normals_;
  VertexWeights weights_;
  std::unique_ptr<SurfaceBVH> bvh_;
  /** Head and tail of every bone, and whether it deforms. */
  Vector<std::pair<float3, float3>> segments_;
  Vector<bool> deforms_;
  /** A head or a hand: what rests on the bones below it follows it. */
  Vector<bool> holds_;
  /** Which bones count as one when asking "one bone or several?" (short end chains, a head). */
  Array<int> one_bone_;
  /** The same for choosing a prop's bone, where the fingers belong to the hand. */
  Array<int> prop_group_;
};

}  // namespace blender::ed::armature::from_mesh
