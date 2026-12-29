/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373), "Selected Objects": clothes and props on the rig of the active
 * mesh (see `from_mesh_follow.hh`). Three questions are answered from the surface of the rigged
 * body and its weights:
 *
 * - Is an object clothes or a prop (#FollowBody::is_clothes)? Clothes cover skin that several
 *   bones move; what one bone moves can stay stiff.
 * - Which bone does a prop follow (#FollowBody::prop_bone)? The one that owns most of the skin
 *   under it: the nearest bone picks the neck for a hat.
 * - Which weights does a garment get (#FollowBody::clothes_weights)? Those of the closest skin
 *   where that is near and faces the same way. Elsewhere (a skirt, a wide sleeve) the plain
 *   closest point jumps from one leg to the other and tears the cloth, so those vertices are
 *   filled from their neighbors, but only over a short reach: smoothed to the end, the legs poke
 *   through a skirt.
 *
 * Invariants:
 * - Deterministic whatever the thread count: parallel loops write one slot per index.
 * - Every length is a share of the size of the body (see #FollowBody::local).
 */

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <limits>

#include "BLI_bounds.hh"
#include "BLI_map.hh"
#include "BLI_math_geom_c.hh"
#include "BLI_math_matrix.hh"
#include "BLI_math_vector.hh"
#include "BLI_string.hh"
#include "BLI_task.hh"

#include "from_mesh_follow.hh"
#include "from_mesh_obb.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/** A vertex this far from the skin does not take weights from it, it is filled from neighbors. */
constexpr float COPY_DISTANCE = 0.04f;
/** ... nor one whose normal is more than 60 degrees from the skin's (either side of a wall). */
constexpr float COPY_NORMAL_COS = 0.5f;
/** The filled weights reach about this far over the garment. */
constexpr float FILL_REACH = 0.04f;
constexpr int FILL_PASSES_MIN = 4, FILL_PASSES_MAX = 400;
/** Light passes over the whole garment at the end. */
constexpr int FINAL_PASSES = 2;
/** Split seams of a garment: vertices this close are one point for the filling. */
constexpr double WELD_DISTANCE = 1e-5;

/** An object at most this large (diagonal) is a prop. */
constexpr float TINY = 0.10f;
/** Small, and this share of it is inside the body (eyes, teeth): a prop. */
constexpr float INSIDE_SIZE = 0.15f;
constexpr float INSIDE_SHARE = 0.3f;
constexpr float INSIDE_DEPTH = 0.002f;
/** Clothes cover at least this share of the skin ... */
constexpr float COVER_SHARE = 0.03f;
/** ... or less of it while lying on it: this share of the object within #NEAR_DISTANCE. */
constexpr float COVER_SHARE_NEAR = 0.01f;
constexpr float NEAR_SHARE = 0.35f;
constexpr float NEAR_DISTANCE = 0.02f;
/** How far above the skin something still covers it. */
constexpr float COVER_REACH = 0.08f;
/** One bone moves this share of the skin under the object: it can stay stiff. */
constexpr float ONE_BONE_SHARE = 0.5f;
/** ... but a garment that covers this much of the skin still bends with this share on one bone: a
 * shirt with sleeves has up to 0.52 on the spine, a belt has as much and covers far less. */
constexpr float ONE_BONE_SHARE_WIDE = 0.6f;
constexpr float COVER_SHARE_WIDE = 0.1f;
/** A prop's vertices this near the skin touch it. */
constexpr float CONTACT_DISTANCE = 0.01f;
/** An unbranched chain at the end of the skeleton this short counts as one bone. */
constexpr float END_CHAIN_LENGTH = 0.2f;
/** A stiff block (a shield, a backpack): a closed piece that fills this share of its box ... */
constexpr float BLOCK_FILL = 0.4f;
/** ... and is this thick for its size, unlike a hanging sheet with a little thickness. */
constexpr float BLOCK_THICKNESS = 0.025f;
/** Left alone by the automatic choices: a gap to the skin larger than this ... */
constexpr float FAR_DISTANCE = 0.10f;
/** ... an object this large (diagonal) ... */
constexpr float HUGE_SIZE = 2.0f;
/** ... or one whose top is not above the lowest point of the body by more than this, and that is
 * this wide in both directions (a floor or a base, not a ski or a skateboard). */
constexpr float FLOOR_TOP = 0.02f;
constexpr float FLOOR_WIDTH = 0.15f;
/** At most this many vertices of an object, and of the body, are measured. */
constexpr int OBJECT_SAMPLES = 1500;
constexpr int BODY_SAMPLES = 3000;
/** Loose pieces of one object are looked at one by one up to this many. */
constexpr int MAX_PIECES = 64;

/** The area weighted vertex normals of a triangle mesh. */
static Vector<float3> normals_of(Span<float3> positions, Span<int3> tris)
{
  Vector<float3> normals(positions.size(), float3(0.0f));
  for (const int3 &t : tris) {
    const float3 n = math::cross(positions[t.y] - positions[t.x], positions[t.z] - positions[t.x]);
    normals[t.x] += n;
    normals[t.y] += n;
    normals[t.z] += n;
  }
  for (float3 &n : normals) {
    n = math::normalize(n);
  }
  return normals;
}

/** A bone of the head or of a hand, by the name the rig gives it (`head`, `hand.L`, `A.head`). */
static bool is_named(const std::string &name, const char *part)
{
  const size_t at = name.find(part);
  if (at == std::string::npos || (at != 0 && name[at - 1] != '.')) {
    return false;
  }
  const size_t end = at + strlen(part);
  return end == name.size() || name[end] == '.';
}

/**
 * Is most of the surface that of closed, thick, box-like pieces? \a r_outward gets +1 for a
 * triangle whose winding points out of its closed piece, -1 for one that points in.
 */
static bool is_block(const Span<float3> points, const Span<int3> tris, Array<float> &r_outward)
{
  const Vector<int> label = vertex_shells({points, tris});
  Map<int, Vector<int>> pieces;
  for (const int t : tris.index_range()) {
    pieces.lookup_or_add_default(label[tris[t].x]).append(t);
  }
  if (pieces.size() > MAX_PIECES) {
    return false;
  }
  double block_area = 0.0, total_area = 0.0;
  for (const Span<int> piece : pieces.values()) {
    /* Closed: every edge has as many triangles in one direction as in the other. */
    Map<std::pair<int, int>, int> balance;
    double volume = 0.0, area = 0.0;
    const double3 base(points[tris[piece[0]].x]);
    float3 lo = points[tris[piece[0]].x], hi = lo;
    for (const int t : piece) {
      const int3 &tri = tris[t];
      const double3 a = double3(points[tri.x]) - base, b = double3(points[tri.y]) - base,
                    c = double3(points[tri.z]) - base;
      volume += math::dot(a, math::cross(b, c)) / 6.0;
      area += 0.5 * math::length(math::cross(b - a, c - a));
      for (int k = 0; k < 3; k++) {
        const int from = tri[k], to = tri[(k + 1) % 3];
        balance.lookup_or_add({std::min(from, to), std::max(from, to)}, 0) += from < to ? 1 : -1;
        lo = math::min(lo, points[from]);
        hi = math::max(hi, points[from]);
      }
    }
    total_area += area;
    bool closed = true;
    for (const int value : balance.values()) {
      closed &= value == 0;
    }
    for (const int t : piece) {
      r_outward[t] = volume < 0.0 ? -1.0f : 1.0f;
    }
    volume = std::abs(volume);
    if (closed && 2.0 * volume >= BLOCK_THICKNESS * math::distance(lo, hi) * area &&
        volume >= BLOCK_FILL * fit_oriented_box({points, tris}, piece).volume())
    {
      block_area += area;
    }
  }
  return block_area > 0.5 * total_area;
}

}  // namespace

FollowBody::FollowBody(const Span<float3> positions,
                       const Span<int3> tris,
                       VertexWeights weights,
                       const Span<BoneSpec> bones,
                       const float3x3 &axes)
    : tris_(tris), weights_(std::move(weights))
{
  const float3x3 to_axes = math::transpose(axes);
  float3 lo(std::numeric_limits<float>::max()), hi(-std::numeric_limits<float>::max());
  float3 world_lo = lo, world_hi = hi;
  for (const float3 &p : positions) {
    const float3 q = to_axes * p;
    lo = math::min(lo, q);
    hi = math::max(hi, q);
    world_lo = math::min(world_lo, p);
    world_hi = math::max(world_hi, p);
  }
  scale_ = std::max(math::distance(lo, hi), 1e-9f);
  center_ = math::midpoint(world_lo, world_hi);
  positions_ = local_points(positions);
  lowest_ = (world_lo.z - center_.z) / scale_;
  vert_normals_ = normals_of(positions_, tris_);
  bvh_ = std::make_unique<SurfaceBVH>(positions_, tris_);

  const int n = bones.size();
  Vector<int> children(n, 0);
  for (const BoneSpec &b : bones) {
    segments_.append({local(b.head), local(b.tail)});
    /* BFA - face extras (#7373): nothing hangs on a face bone by itself. */
    deforms_.append(!b.no_deform && !b.face);
    holds_.append(is_named(b.name, "head") || is_named(b.name, "hand"));
    if (b.parent >= 0) {
      children[b.parent]++;
    }
  }
  /* Short unbranched chains at the ends of the skeleton count as their top bone. */
  one_bone_.reinitialize(n);
  for (const int i : IndexRange(n)) {
    one_bone_[i] = i;
  }
  for (const int leaf : IndexRange(n)) {
    if (children[leaf] != 0) {
      continue;
    }
    Vector<int> chain;
    float length = 0.0f;
    for (int b = leaf; b >= 0 && deforms_[b] && children[b] <= 1; b = bones[b].parent) {
      length += math::distance(segments_[b].first, segments_[b].second);
      if (length > END_CHAIN_LENGTH) {
        break;
      }
      chain.append(b);
    }
    for (const int b : chain) {
      one_bone_[b] = chain.last();
    }
  }
  /* A head with jaw, eyes and ears is one. Parents come before children in the bone list. */
  prop_group_.reinitialize(n);
  for (const int i : IndexRange(n)) {
    const int p = bones[i].parent;
    if (p >= 0 && is_named(bones[one_bone_[p]].name, "head")) {
      one_bone_[i] = one_bone_[p];
    }
    prop_group_[i] = one_bone_[i];
    if (p >= 0 && is_named(bones[prop_group_[p]].name, "hand")) {
      prop_group_[i] = prop_group_[p];
    }
  }
}

FollowBody::~FollowBody() = default;

float3 FollowBody::local(const float3 &world) const
{
  return (world - center_) / scale_;
}

Vector<float3> FollowBody::local_points(const Span<float3> world) const
{
  Vector<float3> out(world.size());
  for (const int i : world.index_range()) {
    out[i] = local(world[i]);
  }
  return out;
}

FollowBody::Closest FollowBody::closest(const float3 &co) const
{
  Closest out;
  const SurfaceBVH::Nearest hit = bvh_->nearest(co);
  if (hit.tri < 0) {
    out.distance = std::numeric_limits<float>::max();
    return out;
  }
  const int3 &t = tris_[hit.tri];
  out.distance = hit.distance;
  out.point = hit.point;
  out.normal = math::normalize(
      math::cross(positions_[t.y] - positions_[t.x], positions_[t.z] - positions_[t.x]));
  float3 bary;
  interp_weights_tri_v3(bary, positions_[t.x], positions_[t.y], positions_[t.z], hit.point);
  for (int c = 0; c < 3; c++) {
    const float share = math::clamp(bary[c], 0.0f, 1.0f);
    for (int k = 0; k < MAX_INFLUENCES; k++) {
      const int bone = weights_.bone[t[c]][k];
      const float weight = weights_.weight[t[c]][k] * share;
      if (bone < 0 || !(weight > 0.0f)) {
        continue;
      }
      int slot = 0;
      while (slot < out.count && out.bone[slot] != bone) {
        slot++;
      }
      if (slot == out.count) {
        out.bone[slot] = bone;
        out.weight[slot] = 0.0f;
        out.count++;
      }
      out.weight[slot] += weight;
    }
  }
  return out;
}

FollowPlace FollowBody::place(const FollowShape &shape, const float3 &origin) const
{
  Vector<float3> points = local_points(shape.points);
  if (points.is_empty()) {
    points.append(local(origin));
  }
  float3 lo = points[0], hi = points[0];
  for (const float3 &p : points) {
    lo = math::min(lo, p);
    hi = math::max(hi, p);
  }
  if (math::distance(lo, hi) > HUGE_SIZE) {
    return FollowPlace::Huge;
  }
  if (hi.z <= lowest_ + FLOOR_TOP && math::min(hi.x - lo.x, hi.y - lo.y) >= FLOOR_WIDTH) {
    return FollowPlace::Floor;
  }
  return is_near(points, shape.tris) ? FollowPlace::Near : FollowPlace::Far;
}

bool FollowBody::is_near(const Span<float3> points, const Span<int3> tris) const
{
  for (const float3 &p : points) {
    if (bvh_->nearest(p, FAR_DISTANCE).tri >= 0) {
      return true;
    }
  }
  /* Large faces can pass near the body with every corner far away. */
  if (!tris.is_empty()) {
    const SurfaceBVH object_bvh(points, tris);
    const int stride = std::max(1, int(positions_.size()) / BODY_SAMPLES);
    for (int i = 0; i < positions_.size(); i += stride) {
      if (object_bvh.nearest(positions_[i], FAR_DISTANCE).tri >= 0) {
        return true;
      }
    }
  }
  return false;
}

bool FollowBody::is_foot(const FollowShape &shape) const
{
  const Vector<float3> points = local_points(shape.points);
  if (points.is_empty() || place(shape, float3(0.0f)) != FollowPlace::Floor) {
    return false;
  }
  const Bounds<float3> box = *bounds::min_max(points.as_span());
  return math::distance(box.min, box.max) < 1.0f && is_near(points, shape.tris);
}

bool FollowBody::touches(const Span<float3> points) const
{
  for (const float3 &p : points) {
    if (bvh_->nearest(local(p), COPY_DISTANCE).tri >= 0) {
      return true;
    }
  }
  return false;
}

bool FollowBody::is_clothes(const FollowShape &shape) const
{
  if (shape.tris.is_empty()) {
    return false;
  }
  const Vector<float3> points = local_points(shape.points);
  float3 lo = points[0], hi = points[0];
  for (const float3 &p : points) {
    lo = math::min(lo, p);
    hi = math::max(hi, p);
  }
  const float size = math::distance(lo, hi);
  if (size <= TINY) {
    return false;
  }

  const int stride = std::max(1, int(points.size()) / OBJECT_SAMPLES);
  const int samples = (points.size() + stride - 1) / stride;
  Array<Closest> hits(samples);
  threading::parallel_for(IndexRange(samples), 64, [&](const IndexRange range) {
    for (const int i : range) {
      hits[i] = closest(points[i * stride]);
    }
  });
  int near = 0, inside = 0;
  Vector<float> owner(segments_.size(), 0.0f);
  for (const int i : IndexRange(samples)) {
    const Closest &hit = hits[i];
    near += hit.distance <= NEAR_DISTANCE;
    inside += hit.distance > INSIDE_DEPTH &&
              math::dot(points[i * stride] - hit.point, hit.normal) < 0.0f;
    for (int k = 0; k < hit.count; k++) {
      owner[one_bone_[hit.bone[k]]] += hit.weight[k];
    }
  }
  if (size <= INSIDE_SIZE && float(inside) >= INSIDE_SHARE * float(samples)) {
    return false;
  }
  float total = 0.0f, largest = 0.0f;
  for (const float value : owner) {
    total += value;
    largest = std::max(largest, value);
  }
  bool several = total > 0.0f && largest < ONE_BONE_SHARE * total;

  /* BFA - a pair of shoes or gloves in one object: each loose piece rests on a bone of its own,
   * the whole cannot follow one bone, whichever side has a vertex more. */
  if (!several) {
    const Vector<int> label = vertex_shells({points, shape.tris});
    Vector<int> pieces(label);
    std::sort(pieces.begin(), pieces.end());
    pieces.resize(std::unique(pieces.begin(), pieces.end()) - pieces.begin());
    if (pieces.size() > 1 && pieces.size() <= MAX_PIECES) {
      int first_bone = -1;
      for (const int piece : pieces) {
        Vector<float> votes(segments_.size(), 0.0f);
        for (const int i : IndexRange(samples)) {
          if (label[i * stride] == piece && hits[i].distance <= CONTACT_DISTANCE) {
            for (int k = 0; k < hits[i].count; k++) {
              votes[prop_group_[hits[i].bone[k]]] += hits[i].weight[k];
            }
          }
        }
        const int best = std::max_element(votes.begin(), votes.end()) - votes.begin();
        if (!(votes[best] > 0.0f)) {
          continue;
        }
        several |= first_bone >= 0 && best != first_bone;
        first_bone = best;
      }
    }
  }
  const bool nearly_several = !several && total > 0.0f && largest < ONE_BONE_SHARE_WIDE * total;
  if (!several && !nearly_several) {
    return false;
  }

  /* The share of the skin the object covers: rays along the skin's normals that meet it. */
  const SurfaceBVH object_bvh(points, shape.tris);
  const int body_stride = std::max(1, int(positions_.size()) / BODY_SAMPLES);
  const int body_samples = (positions_.size() + body_stride - 1) / body_stride;
  /* +1 where the ray leaves the object, -1 where it enters it, 0 for no hit. */
  Array<int> covered(body_samples, 0);
  Array<float> outward(shape.tris.size(), 1.0f);
  const bool block = is_block(points, shape.tris, outward);
  threading::parallel_for(IndexRange(body_samples), 64, [&](const IndexRange range) {
    for (const int i : range) {
      const float3 &p = positions_[i * body_stride];
      if (math::reduce_min(p - lo) < -COVER_REACH || math::reduce_min(hi - p) < -COVER_REACH) {
        continue;
      }
      const float3 &n = vert_normals_[i * body_stride];
      const int tri = object_bvh.ray_cast(p - n * 0.003f, n, COVER_REACH).tri;
      if (tri >= 0) {
        const int3 &t = shape.tris[tri];
        const float3 normal = math::cross(points[t.y] - points[t.x], points[t.z] - points[t.x]);
        covered[i] = math::dot(normal, n) * outward[tri] < 0.0f ? -1 : 1;
      }
    }
  });
  int count = 0, entering = 0;
  for (const int value : covered) {
    count += value != 0;
    entering += value < 0;
  }
  /* A block that lies on the skin is stiff (a shield on the back bent with the spine). Solid low
   * poly clothes have the body inside: there the rays leave them. */
  if (block && 2 * entering > count) {
    return false;
  }
  const float cover = float(count) / float(body_samples);
  if (nearly_several) {
    return cover >= COVER_SHARE_WIDE;
  }
  return cover >= COVER_SHARE ||
         (float(near) >= NEAR_SHARE * float(samples) && cover >= COVER_SHARE_NEAR);
}

int FollowBody::prop_bone(const FollowShape &shape, const float3 &origin) const
{
  auto nearest_segment = [&](const float3 &p) {
    int best = 0;
    float best_distance = std::numeric_limits<float>::max();
    for (const int i : segments_.index_range()) {
      if (deforms_[i]) {
        const float d = dist_squared_to_line_segment_v3(
            p, segments_[i].first, segments_[i].second);
        if (d < best_distance) {
          best_distance = d;
          best = i;
        }
      }
    }
    return best;
  };
  if (shape.points.is_empty()) {
    return nearest_segment(local(origin));
  }
  const Vector<float3> points = local_points(shape.points);
  const int stride = std::max(1, int(points.size()) / OBJECT_SAMPLES);
  const int samples = (points.size() + stride - 1) / stride;
  Array<Closest> hits(samples);
  threading::parallel_for(IndexRange(samples), 64, [&](const IndexRange range) {
    for (const int i : range) {
      hits[i] = closest(points[i * stride]);
    }
  });
  Vector<float> distances(samples);
  int touching = 0;
  for (const int i : IndexRange(samples)) {
    distances[i] = hits[i].distance;
    touching += hits[i].distance <= CONTACT_DISTANCE;
  }
  float limit = CONTACT_DISTANCE;
  if (touching < 3) {
    /* Nothing touches: the closest tenth of the object decides. */
    std::sort(distances.begin(), distances.end());
    limit = std::max(distances[samples / 10], distances[0] * 1.25f + 1e-6f);
  }
  Vector<float> bone_votes(segments_.size(), 0.0f), group_votes(segments_.size(), 0.0f);
  for (const Closest &hit : hits) {
    if (hit.distance <= limit) {
      for (int k = 0; k < hit.count; k++) {
        bone_votes[hit.bone[k]] += hit.weight[k];
        group_votes[prop_group_[hit.bone[k]]] += hit.weight[k];
      }
    }
  }
  const int group = std::max_element(group_votes.begin(), group_votes.end()) - group_votes.begin();
  if (!(group_votes[group] > 0.0f)) {
    return nearest_segment(math::midpoint(points.first(), points.last()));
  }
  /* The head carries what sits on the jaw or an ear, the hand what the fingers hold. Elsewhere the
   * strongest bone of the winning group (a short chain). */
  if (holds_[group] && deforms_[group]) {
    return group;
  }
  int best = -1;
  for (const int i : segments_.index_range()) {
    if (prop_group_[i] == group && (best < 0 || bone_votes[i] > bone_votes[best])) {
      best = i;
    }
  }
  return best;
}

VertexWeights FollowBody::clothes_weights(const FollowShape &shape,
                                          const Span<int2> edges,
                                          const bool rigid) const
{
  const Vector<float3> points = local_points(shape.points);
  const int n = points.size();
  VertexWeights out;
  out.bone = Array<int4>(n, int4(-1));
  out.weight = Array<float4>(n, float4(0.0f));
  Array<Closest> hits(n);
  threading::parallel_for(IndexRange(n), 256, [&](const IndexRange range) {
    for (const int i : range) {
      hits[i] = closest(points[i]);
    }
  });
  if (rigid) {
    for (const int i : IndexRange(n)) {
      int best = -1;
      for (int k = 0; k < hits[i].count; k++) {
        best = (best < 0 || hits[i].weight[k] > hits[i].weight[best]) ? k : best;
      }
      if (best >= 0) {
        out.bone[i][0] = hits[i].bone[best];
        out.weight[i][0] = 1.0f;
      }
    }
    return out;
  }

  /* One column per bone that occurs: a garment meets a few of them, not the whole rig. */
  Vector<int> column_of(segments_.size(), -1);
  Vector<int> columns;
  for (const Closest &hit : hits) {
    for (int k = 0; k < hit.count; k++) {
      if (column_of[hit.bone[k]] < 0) {
        column_of[hit.bone[k]] = columns.size();
        columns.append(hit.bone[k]);
      }
    }
  }
  const int bones = columns.size();
  if (bones == 0) {
    return out;
  }
  Array<float> values(int64_t(n) * bones, 0.0f);
  for (const int i : IndexRange(n)) {
    float sum = 0.0f;
    for (int k = 0; k < hits[i].count; k++) {
      sum += hits[i].weight[k];
    }
    for (int k = 0; k < hits[i].count; k++) {
      values[int64_t(i) * bones + column_of[hits[i].bone[k]]] = hits[i].weight[k] / sum;
    }
  }

  /* Neighbors: the edges, plus links between vertices at the same place (split seams). */
  Vector<std::pair<std::array<int64_t, 3>, int>> keys(n);
  for (const int i : IndexRange(n)) {
    keys[i] = {{int64_t(std::floor(points[i].x / WELD_DISTANCE + 0.5)),
                int64_t(std::floor(points[i].y / WELD_DISTANCE + 0.5)),
                int64_t(std::floor(points[i].z / WELD_DISTANCE + 0.5))},
               i};
  }
  std::sort(keys.begin(), keys.end());
  Vector<int2> links(edges);
  for (int i = 1, first = 0; i < n; i++) {
    if (keys[i].first == keys[first].first) {
      links.append({keys[first].second, keys[i].second});
    }
    else {
      first = i;
    }
  }
  Array<int> offsets(n + 1, 0);
  for (const int2 &e : links) {
    offsets[e.x + 1]++;
    offsets[e.y + 1]++;
  }
  for (const int i : IndexRange(n)) {
    offsets[i + 1] += offsets[i];
  }
  Array<int> neighbors(offsets[n]);
  Array<int> used(n, 0);
  for (const int2 &e : links) {
    neighbors[offsets[e.x] + used[e.x]++] = e.y;
    neighbors[offsets[e.y] + used[e.y]++] = e.x;
  }

  /* The vertices whose closest skin is theirs. A loose piece without any keeps the plain copy. */
  const Vector<float3> normals = normals_of(points, shape.tris);
  Array<bool> fixed(n, false);
  for (const int i : IndexRange(n)) {
    fixed[i] = hits[i].distance <= COPY_DISTANCE &&
               std::abs(math::dot(hits[i].normal, normals[i])) >= COPY_NORMAL_COS;
  }
  {
    Array<bool> seen(n, false);
    Vector<int> piece;
    for (const int start : IndexRange(n)) {
      if (seen[start]) {
        continue;
      }
      seen[start] = true;
      piece = {start};
      bool any = false;
      for (int at = 0; at < piece.size(); at++) {
        const int v = piece[at];
        any |= fixed[v];
        for (const int other : neighbors.as_span().slice(offsets[v], offsets[v + 1] - offsets[v]))
        {
          if (!seen[other]) {
            seen[other] = true;
            piece.append(other);
          }
        }
      }
      if (!any) {
        for (const int v : piece) {
          fixed[v] = true;
        }
      }
    }
  }

  /* Jacobi passes: every vertex of `list` moves by `factor` to the mean of its neighbors. */
  auto smooth = [&](const Span<int> list, const int passes, const float factor) {
    Array<float> next(int64_t(list.size()) * bones);
    for (int pass = 0; pass < passes; pass++) {
      threading::parallel_for(list.index_range(), 256, [&](const IndexRange range) {
        for (const int at : range) {
          const int v = list[at];
          const int degree = offsets[v + 1] - offsets[v];
          MutableSpan<float> row = next.as_mutable_span().slice(int64_t(at) * bones, bones);
          row.fill(0.0f);
          for (const int other : neighbors.as_span().slice(offsets[v], degree)) {
            for (const int c : IndexRange(bones)) {
              row[c] += values[int64_t(other) * bones + c];
            }
          }
          for (const int c : IndexRange(bones)) {
            row[c] = (1.0f - factor) * values[int64_t(v) * bones + c] +
                     factor * row[c] / float(degree);
          }
        }
      });
      threading::parallel_for(list.index_range(), 1024, [&](const IndexRange range) {
        for (const int at : range) {
          for (const int c : IndexRange(bones)) {
            values[int64_t(list[at]) * bones + c] = next[int64_t(at) * bones + c];
          }
        }
      });
    }
  };
  Vector<int> free_vertices, all_vertices;
  for (const int i : IndexRange(n)) {
    if (offsets[i + 1] > offsets[i]) {
      all_vertices.append(i);
      if (!fixed[i]) {
        free_vertices.append(i);
      }
    }
  }
  if (!free_vertices.is_empty()) {
    /* The number of passes follows from the edge length, so that the reach is a length and a
     * dense garment fills as far as a coarse one. */
    double sum = 0.0;
    int64_t count = 0;
    for (const int2 &e : links) {
      const float length = math::distance(points[e.x], points[e.y]);
      if (length > 0.0f) {
        sum += length;
        count++;
      }
    }
    const double step = count > 0 ? std::max(sum / count, 1e-9) : 1.0;
    const int passes = int(std::clamp(
        math::square(FILL_REACH / step), double(FILL_PASSES_MIN), double(FILL_PASSES_MAX)));
    smooth(free_vertices, passes, 1.0f);
  }
  smooth(all_vertices, FINAL_PASSES, 0.5f);

  threading::parallel_for(IndexRange(n), 512, [&](const IndexRange range) {
    Vector<std::pair<float, int>> row;
    for (const int i : range) {
      row.clear();
      for (const int c : IndexRange(bones)) {
        const float value = values[int64_t(i) * bones + c];
        if (value > 1e-4f) {
          row.append({value, columns[c]});
        }
      }
      /* Strongest first; equal ones by bone, for the same result on every run. */
      std::sort(row.begin(), row.end(), [](const auto &a, const auto &b) {
        return a.first != b.first ? a.first > b.first : a.second < b.second;
      });
      const int keep = std::min<int>(row.size(), MAX_INFLUENCES);
      float sum = 0.0f;
      for (const int k : IndexRange(keep)) {
        sum += row[k].first;
      }
      for (const int k : IndexRange(keep)) {
        out.bone[i][k] = row[k].second;
        out.weight[i][k] = row[k].first / sum;
      }
    }
  });
  return out;
}

}  // namespace blender::ed::armature::from_mesh
