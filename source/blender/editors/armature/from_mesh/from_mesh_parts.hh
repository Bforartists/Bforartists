/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh, smart parts (#7373), stage 1: hands (`from_mesh_parts.cc`), stage 2:
 * feet (`from_mesh_feet.cc`), then shoulders and heads. See the .cc files for the idea. Plain data
 * in and out, like every other file of this folder.
 */

#pragma once

#include <optional>
#include <string>

#include "from_mesh_rig.hh"

namespace blender::ed::armature::from_mesh {

/** What the analysis knows about the piece whose bones are looked at. */
struct PartsContext {
  /** The mesh in the frame of the bones (the mirror frame of a symmetric rig). */
  Span<float3> positions;
  Span<int3> tris;
  /** BFA - pieces and presets (#7373): shells left out of the analysis (a shoe), same frame. */
  Span<float3> left_out_positions;
  Span<int3> left_out_tris;
  /** Box diagonal of the whole mesh. */
  float diagonal = 1.0f;
  /** Height of the lowest point of the shape: a limb that reaches it is a leg. */
  std::optional<float> ground;
  /** Symmetric rig: the mirror plane is `x = x0` in this frame, `.L` and `.R` chains are twins. */
  bool symmetric = false;
  float x0 = 0.0f;
  /** Detail of the operator (the template depth follows it, see #hand_depth). */
  float detail = 0.6f;
  int piece_index = 0;
  /** The rig has several pieces: a lone hand mesh is only looked for in a single piece. */
  bool multi = false;
  /** The prefix of the bone names of this piece ("" for a single piece). */
  std::string prefix;
};

/** How many bones a finger gets: Low = mitten (no fingers), Medium = 3, High = 3 plus palm bones.
 */
enum class HandDepth : int { Mitten = 0, Medium = 1, High = 2 };

/** Detail thresholds between the presets Low 0.3, Medium 0.6 and High 0.9. */
constexpr float HAND_DEPTH_MEDIUM_FROM = 0.45f;
constexpr float HAND_DEPTH_HIGH_FROM = 0.75f;

HandDepth hand_depth(float detail);

/**
 * BFA - how far the knee of a straight limb (\a hip, \a knee, \a ankle) moves so that it bends
 * toward \a forward (horizontal), at most half of \a radius. Zero when it already bends that way or
 * clearly the other way. Also the knees and elbows of the Blocks shape (from_mesh_blocks_rig.cc),
 * which passes the opposite direction for an elbow.
 */
float3 knee_forward_move(const float3 &hip,
                         const float3 &ankle,
                         const float3 &knee,
                         float radius,
                         const float2 &forward);

/**
 * Look for hands in the bones of one piece and replace the bones beyond the wrist by a hand
 * template. `chains` are the chains the bones were made from (roles are set on a symmetric rig).
 * Bones of the arm chain beyond the wrist and every chain hanging on it are taken away; the arm
 * ends at the wrist. Nothing changes when no hand is recognized. Appends one entry to `report`
 * per recognized group of hands.
 */
void recognize_hands(const PartsContext &ctx,
                     const Vector<Chain> &chains,
                     PieceBones &pb,
                     JointIds &joints,
                     Vector<RecognizedHand> &report);

/**
 * Look for feet at the end of the legs of a biped and replace the bones beyond the ankle by a foot
 * template (see `from_mesh_feet.cc`). The leg ends at the ankle. Nothing changes when no foot is
 * recognized. Appends one entry to `report` per recognized group of feet. Call after
 * #recognize_hands.
 */
void recognize_feet(const PartsContext &ctx,
                    const Vector<Chain> &chains,
                    PieceBones &pb,
                    JointIds &joints,
                    Vector<RecognizedFoot> &report);

/**
 * The chains of the legs of a biped: coming down to the ground, upright, long enough, at most two.
 * Empty for a rig with more legs on the ground (an animal, a chair) or none. Legs shorter than
 * `length_min` x the size do not count. Used by the feet and by #shape_limb_joints.
 */
Vector<int> find_biped_legs(const PartsContext &ctx,
                            const Vector<Chain> &chains,
                            const PieceBones &pb,
                            float length_min);

/** The feet look at legs of this share of the size and longer (birds, small characters). */
constexpr float FOOT_LEG_MIN = 0.12f;

/**
 * BFA - knees and elbows (#7373): re-joint the leg of a biped with a recognized hand or foot and
 * the arm of a recognized hand as an upper and a lower bone with the joint at the knee or the
 * elbow (four bones at Detail High, the knee stays a joint). Call after #recognize_hands and
 * #recognize_feet.
 */
void shape_limb_joints(const PartsContext &ctx,
                       const Vector<Chain> &chains,
                       PieceBones &pb,
                       JointIds &joints);

/** BFA - heads round 2 (#7373): the two shoulders of a standing body without sides. */
struct PlainShoulders {
  /** The middle of the body left to right, above the shoulders. */
  float x0 = 0.0f;
  /** The clavicles, in the order of falling x. */
  std::string names[2];
};

/**
 * BFA - shoulders (#7373): the shoulder joint of every arm of a mirrored rig (see
 * from_mesh_shoulders.cc): the arm starts at the joint and hangs on a new clavicle bone on the
 * spine. Call after #shape_limb_joints.
 */
void place_shoulders(const PartsContext &ctx,
                     const SurfaceBVH &bvh,
                     const Vector<Chain> &chains,
                     PieceBones &pb,
                     JointIds &joints);

/**
 * BFA - heads round 2 (#7373): on a standing body without sides, shoulders for arms without a hand
 * and the mirror image of a lone shoulder. `ctx` and everything in `pb` and `chains` must be in the
 * axes of the object (x left to right). Returns the pair of shoulders for #place_heads; without
 * one `pb` may have gained a shoulder and the caller drops it. Call after #place_shoulders.
 */
std::optional<PlainShoulders> place_plain_shoulders(const PartsContext &ctx,
                                                    const SurfaceBVH &bvh,
                                                    const Vector<Chain> &chains,
                                                    PieceBones &pb,
                                                    JointIds &joints);

/**
 * BFA - heads (#7373): `neck`, `head`, `jaw` and ears on a standing body with two legs and both
 * shoulders found (see from_mesh_head.cc), they replace the bones above the base of the neck.
 * `plain`: the pair of a body without sides. Appends one entry to `report` per head. Call after
 * #place_shoulders.
 */
void place_heads(const PartsContext &ctx,
                 const Vector<Chain> &chains,
                 const std::optional<PlainShoulders> &plain,
                 PieceBones &pb,
                 JointIds &joints,
                 Vector<RecognizedHead> &report);

/**
 * BFA - heads round 2 (#7373): `neck`, `head`, `snout`, `jaw` and ears on a mirrored body with two
 * pairs of legs and a snout (see from_mesh_animal.cc). False and nothing changed for every other
 * shape. Appends one entry to `report`. Call after #place_heads, when that found no head.
 */
bool place_animal_head(const PartsContext &ctx,
                       const Vector<Chain> &chains,
                       PieceBones &pb,
                       JointIds &joints,
                       Vector<RecognizedHead> &report);

/**
 * BFA - pieces and presets (#7373): after the part templates are fitted, every joint of a
 * recognized hand, foot, knee or elbow must lie inside the mesh. A joint that ray parity and the
 * nearest face both find outside is pulled to the middle of the first stretch of mesh behind the
 * surface point nearest to it, when that is near (see from_mesh_inside.cc). Mirrored twins stay
 * mirrored.
 * Returns the number of joints that were moved.
 */
int pull_part_joints_inside(const PartsContext &ctx, const SurfaceBVH &bvh, PieceBones &pb);

/**
 * BFA - polish round 13 (#7373): divide the bones that are much longer than the others of the rig
 * (from_mesh_split.cc). Never goes over `max_bones`.
 */
void split_long_bones(const PartsContext &ctx,
                      const SurfaceBVH &bvh,
                      Vector<BoneSpec> &bones,
                      JointIds &joints,
                      int max_bones);

/**
 * BFA - polish round 13 (#7373): the last step of a Blob rig. Every joint of a deforming bone ends
 * up inside the mesh or on its surface. A joint in the air moves to the middle of the nearest part
 * of the mesh, a bone at the end of a chain that floats as a whole, or that the move makes empty,
 * is removed. With `symmetric` a joint and its mirror image across `x = x0` are treated as one, and
 * a removed middle bone between two legs becomes one bone in each leg.
 * Returns false, and changes nothing, when no bone has a place inside the mesh.
 */
bool keep_blob_bones_inside(const PartsContext &ctx,
                            const SurfaceBVH &bvh,
                            Vector<BoneSpec> &bones);

}  // namespace blender::ed::armature::from_mesh
