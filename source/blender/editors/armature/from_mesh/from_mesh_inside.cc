/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373): joints of the part templates that lie outside the mesh.
 *
 * An ankle or a finger root fitted from measurements of the sole or the palm can end up a little
 * outside the surface (a thin foot, a shoe). The joints of the hand, foot, knee and elbow bones
 * are checked with ray parity and an outside joint is moved to the middle of the mesh behind the
 * nearest surface point.
 *
 * Invariants and limits:
 * - Only the joints of the recognized parts are touched: bones named hand, palm, thumb, f_*, foot,
 *   toe and the two bones above them (knee, elbow). Joints shared by several bones (same joint
 *   id) move together.
 * - Inside means odd ray parity for at least two of three fixed directions. The merged analysis
 *   mesh is used, so a shoe shell around a foot counts as inside.
 * - A joint stays where it is when no interior point is found (an open mesh).
 * - In a symmetric rig the .L joints are fitted and the .R twins get the mirror image; joints on
 *   the plane stay on it.
 */

#include <algorithm>
#include <cmath>
#include <cstring>

#include "BLI_map.hh"
#include "BLI_math_vector.hh"

#include "from_mesh_parts.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/** Hits along a ray that are looked at (a body with clothes and a shoe has a handful). */
constexpr int MAX_HITS = 12;
/** The ray starts again this far behind a hit (of the size). */
constexpr float STEP_SHARE = 1e-5f;

static const float3 PARITY_DIRECTIONS[3] = {float3(0.577f, 0.369f, 0.731f),
                                            float3(-0.411f, 0.835f, -0.364f),
                                            float3(0.152f, -0.489f, 0.859f)};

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

static bool is_inside(const SurfaceBVH &bvh, const float3 &p, const float step)
{
  int votes = 0;
  for (const float3 &d : PARITY_DIRECTIONS) {
    votes += crossings(bvh, p, math::normalize(d), step).size() % 2 == 1;
  }
  return votes >= 2;
}

/** The middle of the longest stretch inside the mesh behind the nearest surface point; false when
 * there is none. */
static bool interior_point(const SurfaceBVH &bvh, const float3 &p, const float step, float3 &r_out)
{
  const SurfaceBVH::Nearest near = bvh.nearest(p);
  if (near.tri < 0 || near.distance <= 0.0f) {
    return false;
  }
  const float3 direction = math::normalize(near.point - p);
  const Vector<float> hits = crossings(bvh, p, direction, step);
  float best = 0.0f, middle = 0.0f;
  for (int i = 0; i + 1 < hits.size(); i += 2) {
    if (hits[i + 1] - hits[i] > best) {
      best = hits[i + 1] - hits[i];
      middle = 0.5f * (hits[i] + hits[i + 1]);
    }
  }
  if (best <= 0.0f) {
    return false;
  }
  r_out = p + direction * middle;
  return true;
}

}  // namespace

int pull_part_joints_inside(const PartsContext &ctx, const SurfaceBVH &bvh, PieceBones &pb)
{
  const int n = pb.bones.size();
  Vector<bool> watched(n, false);
  for (const int i : IndexRange(n)) {
    const std::string base = pb.bones[i].name.substr(
        std::min(ctx.prefix.size(), pb.bones[i].name.size()));
    if (!is_part_name(base)) {
      continue;
    }
    watched[i] = true;
    /* The knee or the elbow: the joints of the two bones above. */
    int up = pb.bones[i].parent;
    for (int k = 0; k < 2 && up >= 0; k++) {
      watched[up] = true;
      up = pb.bones[up].parent;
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
      if (is_inside(bvh, p, step)) {
        continue;
      }
      float3 target;
      if (!interior_point(bvh, p, step, target)) {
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
