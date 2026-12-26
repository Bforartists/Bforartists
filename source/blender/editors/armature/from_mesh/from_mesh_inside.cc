/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373): joints that lie outside the mesh: those of the part templates,
 * and (polish round 13, #keep_blob_bones_inside) every joint of a Blob rig.
 *
 * An ankle or a finger root fitted from measurements of the sole or the palm can end up a little
 * outside the surface (a thin foot, a shoe). The joints of the hand, foot, knee and elbow bones
 * are checked and an outside joint is moved to the middle of the mesh behind the nearest surface
 * point.
 *
 * Invariants and limits:
 * - Only the joints of the recognized parts are touched: bones named hand, palm, thumb, f_*, foot,
 *   toe and the bone right above them (its head is the knee or the elbow). Joints shared by
 *   several bones (same joint id) move together.
 * - A joint is outside only when odd ray parity (two of three directions) and the surface nearest
 *   to it (its face points toward the joint) both say so. Parity alone counted a knee inside a leg
 *   inside trousers as outside (two shells crossed), which pulled the hips, shoulders and thumbs
 *   of dressed characters out of place and broke their mirrored rig; the nearest face alone is
 *   fooled by flipped faces (review 14).
 * - The joint goes to the middle of the first stretch of mesh behind the nearest surface point,
 *   and only when that is at most #MAX_MOVE_SHARE of the size away (the longest stretch along the
 *   ray put a toe tip into the chest).
 * - A joint stays where it is when no interior point is found (an open mesh).
 * - In a symmetric rig the .L joints are fitted and the .R twins get the mirror image; joints on
 *   the plane stay on it.
 */

#include <algorithm>
#include <cmath>
#include <cstring>

#include "BLI_map.hh"
#include "BLI_math_geom.hh"
#include "BLI_math_vector.hh"
#include "BLI_task.hh"

#include "from_mesh_parts.hh"
#include "from_mesh_section.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/** Hits along a ray that are looked at (a body with clothes and a shoe has a handful). */
constexpr int MAX_HITS = 12;
/** The ray starts again this far behind a hit (of the size). */
constexpr float STEP_SHARE = 1e-5f;
/** A joint is moved at most this share of the size: a joint that pops out of the mesh is a little
 * outside, a longer way leads into another part of the body. */
constexpr float MAX_MOVE_SHARE = 0.05f;

static const float3 PARITY_DIRECTIONS[3] = {float3(0.577f, 0.369f, 0.731f),
                                            float3(-0.411f, 0.835f, -0.364f),
                                            float3(0.152f, -0.489f, 0.859f)};

/* BFA - polish round 13 (#7373): the rules of a Blob rig. All are own values, checked on the 281
 * test units with forced Blob; shares of the box diagonal. */
/** A joint this close to the surface counts as inside (an open sheet has no inside). */
constexpr float BLOB_ON_SURFACE = 0.002f;
/** The last bone of a chain with both ends this far out in the air belongs to no part. Nearer ones
 * move in: with 0.02 a ray lost the outer half of its wings. */
constexpr float BLOB_FLOATING = 0.05f;
/** A joint goes to the middle of the part it is moved into, but at most this deep. The middle of a
 * long tail hit from its end is far away from the joint. */
constexpr float BLOB_DEPTH = 0.03f;
/** A joint without an inside place of its own looks for one along its bone, up to this share of
 * the bone, so that a wing keeps its last bone. */
constexpr float BLOB_ALONG_MAX = 0.7f;
constexpr float BLOB_ALONG_STEP = 0.1f;
/** A bone that the move made shorter than this is removed. */
constexpr float BLOB_EMPTY = 0.004f;
/** Where the search for a place on the left side starts, away from the mirror plane: just enough
 * to be no longer on it. */
constexpr float BLOB_ASIDE = 2.0f * TWIN_BONE_FLOOR;

static bool starts_like(const std::string &name, const char *prefix)
{
  return name.compare(0, strlen(prefix), prefix) == 0;
}

static bool is_part_name(const std::string &name)
{
  return starts_like(name, "hand") || starts_like(name, "palm") || starts_like(name, "thumb") ||
         starts_like(name, "f_") || starts_like(name, "foot") || starts_like(name, "toe");
}

/** Crossings of the ray with the surface: the distances along it. */
static Vector<float> crossings(const SurfaceBVH &bvh,
                               const float3 &from,
                               const float3 &direction,
                               const float step)
{
  Vector<float> out;
  float3 origin = from;
  float travelled = 0.0f;
  for (int i = 0; i < MAX_HITS; i++) {
    const SurfaceBVH::Hit hit = bvh.ray_cast(origin, direction);
    if (hit.tri < 0) {
      break;
    }
    travelled += hit.distance;
    out.append(travelled);
    origin = hit.point + direction * step;
    travelled += step;
  }
  return out;
}

/** Odd ray parity for at least two of three fixed directions. */
static bool inside_by_parity(const SurfaceBVH &bvh, const float3 &p, const float step)
{
  int votes = 0;
  for (const float3 &d : PARITY_DIRECTIONS) {
    votes += crossings(bvh, p, math::normalize(d), step).size() % 2 == 1;
  }
  return votes >= 2;
}

/** Behind the surface nearest to the point (its face points away from the point). */
static bool inside_by_nearest_face(const PartsContext &ctx, const SurfaceBVH &bvh, const float3 &p)
{
  const SurfaceBVH::Nearest near = bvh.nearest(p);
  if (near.tri < 0) {
    return true;
  }
  const int3 &t = ctx.tris[near.tri];
  const float3 normal = math::cross(ctx.positions[t[1]] - ctx.positions[t[0]],
                                    ctx.positions[t[2]] - ctx.positions[t[0]]);
  return math::dot(p - near.point, normal) < 0.0f;
}

/** The middle of the first stretch of mesh behind the nearest surface point; false when there is
 * none. */
static bool interior_point(const SurfaceBVH &bvh, const float3 &p, const float step, float3 &r_out)
{
  const SurfaceBVH::Nearest near = bvh.nearest(p);
  if (near.tri < 0 || near.distance <= 0.0f) {
    return false;
  }
  const float3 direction = math::normalize(near.point - p);
  const Vector<float> hits = crossings(bvh, p, direction, step);
  if (hits.size() < 2) {
    return false;
  }
  r_out = p + direction * (0.5f * (hits[0] + hits[1]));
  return true;
}

/** How often the mesh winds around the point: 1 inside, 0 outside, between for open meshes. */
static float winding_number(const PartsContext &ctx, const float3 &p)
{
  double sum = 0.0;
  for (const int3 &t : ctx.tris) {
    const float3 a = ctx.positions[t[0]] - p;
    const float3 b = ctx.positions[t[1]] - p;
    const float3 c = ctx.positions[t[2]] - p;
    const float la = math::length(a), lb = math::length(b), lc = math::length(c);
    const float det = math::dot(a, math::cross(b, c));
    const float den = la * lb * lc + math::dot(a, b) * lc + math::dot(b, c) * la +
                      math::dot(c, a) * lb;
    sum += std::atan2(det, den);
  }
  return float(std::abs(sum) / (2.0 * M_PI));
}

/** Where a joint of a Blob rig is and where it goes. */
struct BlobJoint {
  /** How far out of the mesh it was, 0 inside. */
  float out = 0.0f;
  float3 target;
  /** No inside place was found, also not along its bones: those bones go. */
  bool stuck = false;
};

/** A point is inside when it is near the surface or the mesh winds around it. */
static bool blob_inside(const PartsContext &ctx, const SurfaceBVH &bvh, const float3 &p)
{
  const SurfaceBVH::Nearest near = bvh.nearest(p);
  return (near.tri >= 0 && near.distance <= BLOB_ON_SURFACE * ctx.diagonal) ||
         winding_number(ctx, p) >= 0.5f;
}

/**
 * The place for the joint at `p`. On a symmetric rig the point and its mirror image must both be
 * inside (the mirrored half of a real mesh differs a little), a joint on the plane stays on it.
 */
static BlobJoint blob_joint(const PartsContext &ctx, const SurfaceBVH &bvh, const float3 &p)
{
  auto mirror = [&](const float3 &q) { return float3(2.0f * ctx.x0 - q.x, q.y, q.z); };
  const bool on_plane = ctx.symmetric && std::abs(p.x - ctx.x0) <= TWIN_BONE_FLOOR * ctx.diagonal;
  auto good = [&](const float3 &q) {
    if (!ctx.symmetric || on_plane) {
      return blob_inside(ctx, bvh, q);
    }
    /* A joint of the left side stays on the left side. */
    return (q.x - ctx.x0) * (p.x - ctx.x0) > 0.0f && blob_inside(ctx, bvh, q) &&
           blob_inside(ctx, bvh, mirror(q));
  };
  BlobJoint out;
  out.target = p;
  if (good(p)) {
    return out;
  }
  const SurfaceBVH::Nearest near = bvh.nearest(p);
  if (near.tri < 0) {
    return out;
  }
  out.out = std::max(near.distance, BLOB_ON_SURFACE * ctx.diagonal);
  /* The middles of the first stretch of mesh in a few directions, the nearest good one. The
   * surface point itself when no ray goes through the mesh (a sheet). */
  Vector<float3> directions = {math::normalize(near.point - p)};
  for (const int x : {-1, 0, 1}) {
    for (const int y : {-1, 0, 1}) {
      for (const int z : {-1, 0, 1}) {
        if (std::abs(x) + std::abs(y) + std::abs(z) == 1 || (x && y && z)) {
          directions.append(math::normalize(float3(float(x), float(y), float(z))));
        }
      }
    }
  }
  /* On the plane only rays in the plane help, every 15 degrees, and the middles of the outlines
   * the plane cuts. */
  if (on_plane) {
    for (int i = 0; i < 24; i++) {
      const float angle = float(i) * float(M_PI) / 12.0f;
      directions.append(float3(0.0f, std::cos(angle), std::sin(angle)));
    }
  }
  const float step = STEP_SHARE * ctx.diagonal;
  /* A place further away than this belongs to another part: the tip of a tail that no ray hits
   * went to the body. The surface point is the better place then. */
  const float reach = near.distance + BLOB_FLOATING * ctx.diagonal;
  float best = reach;
  for (float3 direction : directions) {
    if (on_plane) {
      direction.x = 0.0f;
      if (math::length(direction) < 0.1f) {
        continue;
      }
      direction = math::normalize(direction);
    }
    const Vector<float> hits = crossings(bvh, p, direction, step);
    if (hits.size() < 2) {
      continue;
    }
    const float along = std::min(0.5f * (hits[0] + hits[1]), hits[0] + BLOB_DEPTH * ctx.diagonal);
    const float3 q = p + direction * along;
    if (along < best && good(q)) {
      best = along;
      out.target = q;
    }
  }
  if (on_plane) {
    const Section section = section_mesh(
        ctx.positions, ctx.tris, float3(ctx.x0, p.y, p.z), float3(1.0f, 0.0f, 0.0f));
    for (const SectionLoop &loop : section.loops) {
      const float3 q(p.x, loop.centroid.y, loop.centroid.z);
      const float away = math::distance(p, q);
      if (away < best && good(q)) {
        best = away;
        out.target = q;
      }
    }
  }
  if (best == reach) {
    /* A sheet has no stretch to go through: the surface point itself, of this side or the mirrored
     * one. None on both sides: the two halves of the mesh differ here. */
    Vector<float3> surface = {near.point};
    if (ctx.symmetric) {
      const SurfaceBVH::Nearest other = bvh.nearest(mirror(p));
      surface.append(mirror(other.point));
      surface.append(math::midpoint(near.point, surface.last()));
    }
    out.stuck = true;
    for (float3 q : surface) {
      if (on_plane) {
        q.x = p.x;
      }
      if (good(q)) {
        out.target = q;
        out.stuck = false;
        break;
      }
    }
  }
  return out;
}

/**
 * A middle bone in the air between two mirrored parts (the legs of a loose skirt, two shoes): the
 * bone for the left one. The mirror image is the bone for the right one. False when there is no
 * part on the side, when the mesh goes through the plane there (the air beyond the tip of a tail),
 * or when the bone would jump from one part to another (from a hand to the thigh).
 */
static bool blob_side_bone(const PartsContext &ctx, const SurfaceBVH &bvh, BoneSpec &bone)
{
  for (float3 *p : {&bone.head, &bone.tail}) {
    const BlobJoint place = blob_joint(
        ctx, bvh, float3(ctx.x0 + BLOB_ASIDE * ctx.diagonal, p->y, p->z));
    if (place.stuck || blob_inside(ctx, bvh, float3(ctx.x0, place.target.y, place.target.z))) {
      return false;
    }
    *p = place.target;
  }
  for (const float t : {0.25f, 0.5f, 0.75f}) {
    if (!blob_inside(ctx, bvh, math::interpolate(bone.head, bone.tail, t))) {
      return false;
    }
  }
  bone.radius_head = bvh.nearest(bone.head).distance;
  bone.radius_tail = bvh.nearest(bone.tail).distance;
  bone.weight_radius_head = 0.0f;
  bone.joint_head = bone.joint_tail = -1;
  return math::distance(bone.head, bone.tail) >= BLOB_EMPTY * ctx.diagonal;
}

}  // namespace

bool keep_blob_bones_inside(const PartsContext &ctx,
                            const SurfaceBVH &bvh,
                            Vector<BoneSpec> &bones)
{
  if (ctx.tris.is_empty()) {
    return true;
  }
  const Vector<BoneSpec> before = bones;
  /* A `.R` bone follows its `.L` twin: only the middle and the `.L` bones are searched. */
  Vector<int> twin(bones.size(), -1);
  if (ctx.symmetric) {
    Map<std::string, int> by_name;
    for (const int i : bones.index_range()) {
      by_name.add(bones[i].name, i);
    }
    for (const int i : bones.index_range()) {
      if (bones[i].name.ends_with(".R")) {
        std::string name = bones[i].name;
        name.back() = 'L';
        twin[i] = by_name.lookup_default(name, -1);
      }
    }
  }
  auto mirror = [&](const float3 &p) { return float3(2.0f * ctx.x0 - p.x, p.y, p.z); };
  /* Every place a deforming bone starts or ends, once. Ends that meet move together. */
  Vector<float3> places;
  Map<float3, int> place_of;
  Vector<int2> ends(bones.size(), int2(-1));
  for (const int i : bones.index_range()) {
    if (bones[i].no_deform || twin[i] >= 0) {
      continue;
    }
    for (const int e : IndexRange(2)) {
      const float3 &p = e ? bones[i].tail : bones[i].head;
      ends[i][e] = place_of.lookup_or_add(p, int(places.size()));
      if (ends[i][e] == places.size()) {
        places.append(p);
      }
    }
  }
  Vector<BlobJoint> joints(places.size());
  threading::parallel_for(places.index_range(), 4, [&](const IndexRange range) {
    for (const int i : range) {
      joints[i] = blob_joint(ctx, bvh, places[i]);
    }
  });

  /* A joint without an inside place moves along its bone to the first place that has one. Two feet
   * without a body between them share a joint in the empty middle: each side bone gets its own. */
  auto on_plane = [&](const int place) {
    return ctx.symmetric && std::abs(places[place].x - ctx.x0) <= TWIN_BONE_FLOOR * ctx.diagonal;
  };
  Vector<BlobJoint> found = joints;
  for (const int i : bones.index_range()) {
    for (const int e : IndexRange(2)) {
      const int place = ends[i][e], other = ends[i][1 - e];
      if (place < 0 || !joints[place].stuck || !found[place].stuck) {
        continue;
      }
      const float3 from = places[place];
      const float3 to = joints[other].stuck ? places[other] : joints[other].target;
      for (float t = BLOB_ALONG_STEP; t <= BLOB_ALONG_MAX; t += BLOB_ALONG_STEP) {
        BlobJoint moved = blob_joint(ctx, bvh, math::interpolate(from, to, t));
        if (moved.stuck) {
          continue;
        }
        moved.out = joints[place].out;
        if (on_plane(place) && !on_plane(other)) {
          ends[i][e] = places.size();
          places.append(from);
          joints.append(moved);
          found.append(moved);
        }
        else {
          found[place] = moved;
        }
        break;
      }
    }
  }
  joints = std::move(found);
  Vector<bool> gone(bones.size(), false);
  Vector<int> children(bones.size(), 0);
  for (const BoneSpec &b : bones) {
    if (b.parent >= 0) {
      children[b.parent]++;
    }
  }
  for (const int i : bones.index_range()) {
    if (ends[i][0] >= 0 && (joints[ends[i][0]].stuck || joints[ends[i][1]].stuck)) {
      gone[i] = true;
      if (bones[i].parent >= 0) {
        children[bones[i].parent]--;
      }
    }
  }
  /* Bones at the end of a chain that float as a whole, from the tip inwards (a bone stands after
   * its parent). */
  for (int i = bones.size() - 1; i >= 0; i--) {
    if (ends[i][0] >= 0 && !gone[i] && children[i] == 0 &&
        std::min(joints[ends[i][0]].out, joints[ends[i][1]].out) > BLOB_FLOATING * ctx.diagonal)
    {
      gone[i] = true;
      if (bones[i].parent >= 0) {
        children[bones[i].parent]--;
      }
    }
  }
  for (const int i : bones.index_range()) {
    if (ends[i][0] >= 0) {
      /* Only an end that was outside moves. */
      if (joints[ends[i][0]].out > 0.0f) {
        bones[i].head = joints[ends[i][0]].target;
      }
      if (joints[ends[i][1]].out > 0.0f) {
        bones[i].tail = joints[ends[i][1]].target;
      }
    }
  }
  for (const int i : bones.index_range()) {
    if (const int k = twin[i]; k >= 0 && ends[k][0] >= 0) {
      if (joints[ends[k][0]].out > 0.0f) {
        bones[i].head = mirror(bones[k].head);
      }
      if (joints[ends[k][1]].out > 0.0f) {
        bones[i].tail = mirror(bones[k].tail);
      }
    }
  }
  /* Bones the move made empty: no length, a side bone that fell onto the plane, or a bone that now
   * lies on another one. */
  Vector<std::pair<float3, float3>> kept;
  for (const int i : bones.index_range()) {
    const BoneSpec &b = bones[i];
    if (gone[i] || ends[i][0] < 0) {
      continue;
    }
    const bool moved = joints[ends[i][0]].out > 0.0f || joints[ends[i][1]].out > 0.0f;
    const bool side = b.name.size() > 2 && (b.name.ends_with(".L") || b.name.ends_with(".R"));
    bool empty = math::distance(b.head, b.tail) < BLOB_EMPTY * ctx.diagonal;
    empty |= ctx.symmetric && side &&
             std::max(std::abs(b.head.x - ctx.x0), std::abs(b.tail.x - ctx.x0)) <=
                 SYMMETRY_PLANE_BAND * ctx.diagonal;
    /* The same measure as #symmetry_violations: a rig with a doubled bone would lose its mirror.
     */
    for (const auto &[head, tail] : kept) {
      const float limit = std::max(
          TWIN_BONE_FLOOR * ctx.diagonal,
          0.1f * std::min(math::distance(b.head, b.tail), math::distance(head, tail)));
      empty |= math::distance(b.head, head) <= limit && math::distance(b.tail, tail) <= limit;
    }
    if (moved && empty) {
      gone[i] = true;
    }
    else {
      kept.append({b.head, b.tail});
    }
  }
  /* Twins go together. */
  for (const int i : bones.index_range()) {
    if (const int k = twin[i]; k >= 0) {
      gone[i] = gone[k];
    }
  }
  /* A rig keeps at least one bone that deforms. */
  bool any = false;
  for (const int i : bones.index_range()) {
    any |= ends[i][0] >= 0 && !gone[i];
  }
  if (!any) {
    bones = before;
    return false;
  }
  /* The list without the removed bones: children hang on the next bone above. A removed middle
   * bone between two mirrored parts becomes one bone in each of them, a leg must not lose its
   * bones. Not where the part has a bone of its own (the ears of a rabbit got a second one). */
  auto has_bone = [&](const float3 &p) {
    const float limit = BLOB_FLOATING * ctx.diagonal;
    for (const auto &[head, tail] : kept) {
      if (dist_squared_to_line_segment_v3(p, head, tail) <= limit * limit) {
        return true;
      }
    }
    return false;
  };
  Vector<int> new_of(bones.size(), -1);
  Vector<int> left_of(bones.size(), -1);
  Vector<BoneSpec> out;
  for (const int i : bones.index_range()) {
    if (gone[i]) {
      BoneSpec left = before[i];
      if (ends[i][0] < 0 || !on_plane(ends[i][0]) || !on_plane(ends[i][1]) ||
          !blob_side_bone(ctx, bvh, left) || has_bone(math::midpoint(left.head, left.tail)))
      {
        continue;
      }
      int parent = left.parent;
      while (parent >= 0 && gone[parent] && left_of[parent] < 0) {
        parent = before[parent].parent;
      }
      const bool pair_above = parent >= 0 && gone[parent];
      left.parent = parent < 0 ? -1 : pair_above ? left_of[parent] : new_of[parent];
      left.connect = pair_above &&
                     math::distance(left.head, out[left.parent].tail) <= BLOB_EMPTY * ctx.diagonal;
      BoneSpec right = left;
      left.name += ".L";
      right.name += ".R";
      left.group = BoneGroup::Left;
      right.group = BoneGroup::Right;
      right.head = mirror(left.head);
      right.tail = mirror(left.tail);
      right.parent += pair_above;
      left_of[i] = out.size();
      out.append(std::move(left));
      out.append(std::move(right));
      continue;
    }
    BoneSpec b = bones[i];
    const bool side = b.name.ends_with(".L") || b.name.ends_with(".R");
    int parent = b.parent;
    while (parent >= 0 && gone[parent] && !(side && left_of[parent] >= 0)) {
      parent = bones[parent].parent;
    }
    b.parent = parent < 0   ? -1 :
               gone[parent] ? left_of[parent] + int(b.name.ends_with(".R")) :
                              new_of[parent];
    b.connect &= b.parent >= 0 &&
                 math::distance(b.head, out[b.parent].tail) <= BLOB_EMPTY * ctx.diagonal;
    new_of[i] = out.size();
    out.append(std::move(b));
  }
  bones = std::move(out);
  return true;
}

int pull_part_joints_inside(const PartsContext &ctx, const SurfaceBVH &bvh, PieceBones &pb)
{
  const int n = pb.bones.size();
  Vector<bool> part(n, false), watched(n, false);
  for (const int i : IndexRange(n)) {
    const std::string base = pb.bones[i].name.substr(
        std::min(ctx.prefix.size(), pb.bones[i].name.size()));
    part[i] = watched[i] = is_part_name(base);
  }
  /* The knee or the elbow: the bone right above a part (shin, forearm). The bones further up are
   * left alone: their heads are the hip and the shoulder. */
  for (const int i : IndexRange(n)) {
    const int up = pb.bones[i].parent;
    if (part[i] && up >= 0) {
      watched[up] = true;
    }
  }
  const float step = STEP_SHARE * ctx.diagonal;
  Map<int, float3> moved;
  Map<std::string, int> by_name;
  for (const int i : IndexRange(n)) {
    by_name.add(pb.bones[i].name, i);
  }
  auto twin_of = [&](const int i) {
    const std::string &name = pb.bones[i].name;
    if (name.size() < 2 || name[name.size() - 2] != '.' ||
        (name.back() != 'L' && name.back() != 'R'))
    {
      return -1;
    }
    std::string other = name;
    other.back() = name.back() == 'L' ? 'R' : 'L';
    const int *t = by_name.lookup_ptr(other);
    return t ? *t : -1;
  };
  auto mirror = [&](const float3 &p) { return float3(2.0f * ctx.x0 - p.x, p.y, p.z); };
  for (const int i : IndexRange(n)) {
    if (!watched[i] || (ctx.symmetric && pb.side[i] == 'R')) {
      continue;
    }
    for (const bool head : {true, false}) {
      BoneSpec &bone = pb.bones[i];
      const int joint = head ? bone.joint_head : bone.joint_tail;
      const float3 p = head ? bone.head : bone.tail;
      if (joint >= 0 && moved.contains(joint)) {
        continue;
      }
      /* Outside only when both tests say so: parity alone counts a knee inside a leg inside
       * trousers as outside (two shells), the nearest face alone is fooled by flipped faces. */
      if (inside_by_parity(bvh, p, step) || inside_by_nearest_face(ctx, bvh, p)) {
        continue;
      }
      float3 target;
      if (!interior_point(bvh, p, step, target) ||
          math::distance(target, p) > MAX_MOVE_SHARE * ctx.diagonal)
      {
        continue;
      }
      if (ctx.symmetric && pb.side[i] != 'L') {
        target.x = p.x;
      }
      moved.add(joint >= 0 ? joint : -1 - 2 * i - int(head), target);
      if (head) {
        bone.head = target;
      }
      else {
        bone.tail = target;
      }
      const int twin = ctx.symmetric && pb.side[i] == 'L' ? twin_of(i) : -1;
      if (twin >= 0) {
        (head ? pb.bones[twin].head : pb.bones[twin].tail) = mirror(target);
      }
    }
  }
  /* Bones that share a moved joint follow it (same joint id). */
  for (BoneSpec &bone : pb.bones) {
    if (const float3 *t = bone.joint_head >= 0 ? moved.lookup_ptr(bone.joint_head) : nullptr) {
      bone.head = *t;
    }
    if (const float3 *t = bone.joint_tail >= 0 ? moved.lookup_ptr(bone.joint_tail) : nullptr) {
      bone.tail = *t;
    }
  }
  /* The twins of shared joints: the mirror image of every moved joint of an L bone. */
  if (ctx.symmetric) {
    for (const int i : IndexRange(n)) {
      if (pb.side[i] != 'L') {
        continue;
      }
      const int twin = twin_of(i);
      if (twin < 0) {
        continue;
      }
      if (pb.bones[i].joint_head >= 0 && moved.contains(pb.bones[i].joint_head)) {
        pb.bones[twin].head = mirror(pb.bones[i].head);
      }
      if (pb.bones[i].joint_tail >= 0 && moved.contains(pb.bones[i].joint_tail)) {
        pb.bones[twin].tail = mirror(pb.bones[i].tail);
      }
    }
  }
  return int(moved.size());
}

}  // namespace blender::ed::armature::from_mesh
