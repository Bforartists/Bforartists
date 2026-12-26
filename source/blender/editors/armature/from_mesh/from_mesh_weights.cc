/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7301): vertex weights from the bones. C++ port of `weights.py`
 * (round 3 of the Python prototype).
 *
 * - #smooth_weights: every vertex finds the bone whose capsule (segment with the inside radius at
 *   its ends) it is closest to; it follows that bone and, with exponentially falling weights, the
 *   bones that share a joint with it (weight exp(-gap difference / tau), tau = blend x the thinner
 *   radius of the two bones at the vertex). The weights come from distances to bones only, not
 *   from mesh connectivity, so they work on loose shells, overlapping tubes and open meshes
 *   (where bone heat fails).
 *   BFA - review 20 (#7373): the tip bone of a small toe could lose every vertex to the thicker
 *   bone beside it. A finger or toe bone without any vertex then gets those whose nearest bone
 *   axis (without the radius) is its own. Rigs without such a bone keep the same weights.
 * - #rigid_weights: a shell that belongs to one bone follows it as a whole (the bone most of its
 *   vertices are nearest to, when that is at least #PIECE_SHARE of them); a shell that spans
 *   several bones (a body with its limbs in one piece) gives every vertex to the bone it is
 *   nearest to, so each bone holds a region. BFA - pieces and presets (#7373): the whole shell
 * went to one bone before and left the rest of a body's bones without influence.
 *
 * Invariants and limits:
 * - "Nearest capsule" uses d - r (distance to the bone axis minus the inside radius at that
 *   point), so a thin twig beside a thick trunk is not taken by the trunk.
 * - A vertex far from every bone simply follows its nearest bone.
 * - At most #MAX_INFLUENCES (4, the game engine limit) per vertex; the largest are kept and the
 *   rest renormalised.
 * - Cost is vertices x bones, parallel over vertices; every vertex is computed alone, so the
 *   result does not depend on the thread count.
 *
 * Difference to Python: a bone that shares BOTH of its joints with another bone (a double
 * connection) is listed once among the candidates, Python listed it twice and gave it two slots.
 */

#include <algorithm>
#include <cmath>
#include <limits>
#include <utility>

#include "BLI_math_vector.hh"

#include "from_mesh.hh"
#include "from_mesh_intern.hh"

namespace blender::ed::armature::from_mesh {

namespace {

constexpr int MAX_JOINT_NEIGHBOURS = 8;
/**
 * A shell follows one bone as a whole when that bone is the nearest one for at least this share of
 * its vertices: a part that sits on one bone moves whole, a body that spans many bones does not
 * collapse onto one of them.
 */
constexpr float PIECE_SHARE = 0.8f;

struct BoneArrays {
  Vector<float3> head;
  Vector<float3> dir;
  Vector<float> len_sq;
  Vector<float> rh;
  Vector<float> rt;
};

static BoneArrays bone_arrays(Span<WeightBone> bones)
{
  BoneArrays a;
  for (const WeightBone &b : bones) {
    a.head.append(b.head);
    const float3 d = b.tail - b.head;
    a.dir.append(d);
    a.len_sq.append(std::max(math::dot(d, d), 1e-18f));
    a.rh.append(b.radius_head);
    a.rt.append(b.radius_tail);
  }
  return a;
}

/** Gap of the vertex to the capsule of bone `b` (negative = inside) and the radius there. */
static inline float capsule_gap(const BoneArrays &a, const int b, const float3 &x, float &r_radius)
{
  const float3 rel = x - a.head[b];
  const float t = std::clamp(math::dot(rel, a.dir[b]) / a.len_sq[b], 0.0f, 1.0f);
  const float3 diff = rel - a.dir[b] * t;
  r_radius = a.rh[b] + (a.rt[b] - a.rh[b]) * t;
  return math::length(diff) - r_radius;
}

}  // namespace

Array<int> nearest_bones(Span<float3> vertices, Span<WeightBone> bones)
{
  Array<int> out(vertices.size(), 0);
  const BoneArrays a = bone_arrays(bones);
  threading::parallel_for(vertices.index_range(), 64, [&](const IndexRange range) {
    for (const int i : range) {
      float best = std::numeric_limits<float>::max();
      int best_bone = 0;
      for (const int b : bones.index_range()) {
        float r;
        const float gap = capsule_gap(a, b, vertices[i], r);
        if (gap < best) {
          best = gap;
          best_bone = b;
        }
      }
      out[i] = best_bone;
    }
  });
  return out;
}

/** Give every digit bone without vertices the ones that lie nearest to its axis. */
static void fill_empty_digits(const Span<float3> vertices,
                              const Span<WeightBone> bones,
                              const BoneArrays &a,
                              const Span<Vector<int>> neighbours,
                              const float blend,
                              VertexWeights &weights)
{
  Vector<int> used(bones.size(), 0);
  auto count = [&](const int4 &slots, const int step) {
    for (const int k : IndexRange(MAX_INFLUENCES)) {
      if (slots[k] >= 0) {
        used[slots[k]] += step;
      }
    }
  };
  for (const int4 &slots : weights.bone) {
    count(slots, 1);
  }
  for (const int e : bones.index_range()) {
    if (!bones[e].digit || used[e] > 0) {
      continue;
    }
    for (const int i : vertices.index_range()) {
      auto axis_distance = [&](const int b) {
        float radius;
        const float gap = capsule_gap(a, b, vertices[i], radius);
        return gap + radius;
      };
      const float own = axis_distance(e);
      /* Cheap test first: only the vertices on the digit itself are close to its axis. */
      if (own > axis_distance(weights.bone[i][0])) {
        continue;
      }
      bool nearest = true;
      for (const int b : bones.index_range()) {
        nearest &= b == e || own < axis_distance(b);
      }
      /* The vertex must not be the last one of another digit bone. */
      for (const int k : IndexRange(MAX_INFLUENCES)) {
        const int b = weights.bone[i][k];
        nearest &= b < 0 || !bones[b].digit || used[b] > 1;
      }
      if (!nearest) {
        continue;
      }
      /* The same blend over the joints as everywhere else, from the distances to the axes. */
      count(weights.bone[i], -1);
      Vector<std::pair<float, int>> cand = {{1.0f, e}};
      for (const int c : neighbours[e]) {
        const float tau = blend * std::max(std::min(a.rh[e], a.rh[c]), 1e-9f);
        cand.append({std::exp(-(axis_distance(c) - own) / tau), c});
      }
      std::stable_sort(cand.begin(), cand.end(), [](const auto &p, const auto &q) {
        return p.first > q.first;
      });
      const int keep = std::min<int>(MAX_INFLUENCES, cand.size());
      float sum = 0.0f;
      for (const int k : IndexRange(keep)) {
        sum += cand[k].first > 1e-3f ? cand[k].first : 0.0f;
      }
      weights.bone[i] = int4(-1);
      weights.weight[i] = float4(0.0f);
      int slot = 0;
      for (const int k : IndexRange(keep)) {
        if (cand[k].first > 1e-3f) {
          weights.bone[i][slot] = cand[k].second;
          weights.weight[i][slot] = cand[k].first / sum;
          slot++;
        }
      }
      count(weights.bone[i], 1);
    }
  }
}

VertexWeights smooth_weights(Span<float3> vertices, Span<WeightBone> bones, const float blend)
{
  VertexWeights out;
  out.bone = Array<int4>(vertices.size(), int4(-1));
  out.weight = Array<float4>(vertices.size(), float4(0.0f));
  if (bones.is_empty()) {
    return out;
  }
  const BoneArrays a = bone_arrays(bones);
  /* Per bone: the other bones that share its head joint or its tail joint. */
  Vector<Vector<int>> neighbours(bones.size());
  for (const int i : bones.index_range()) {
    Vector<int> &list = neighbours[i];
    for (const int joint : {bones[i].joint_head, bones[i].joint_tail}) {
      if (joint < 0) {
        continue;
      }
      int taken = 0;
      for (const int j : bones.index_range()) {
        if (j != i && (bones[j].joint_head == joint || bones[j].joint_tail == joint) &&
            taken < MAX_JOINT_NEIGHBOURS)
        {
          taken++;
          if (std::find(list.begin(), list.end(), j) == list.end()) {
            list.append(j);
          }
        }
      }
    }
  }
  threading::parallel_for(vertices.index_range(), 64, [&](const IndexRange range) {
    Vector<float> gap(bones.size());
    Vector<float> radius(bones.size());
    for (const int i : range) {
      const float3 &x = vertices[i];
      int b0 = 0;
      for (const int b : bones.index_range()) {
        gap[b] = capsule_gap(a, b, x, radius[b]);
        if (gap[b] < gap[b0]) {
          b0 = b;
        }
      }
      const float r0 = std::max(radius[b0], 1e-9f);
      struct Candidate {
        int bone;
        float weight;
      };
      Vector<Candidate> cand;
      cand.append({b0, 1.0f});
      for (const int c : neighbours[b0]) {
        /* tau of a pair = blend x the THINNER of the two radii: a thin limb on a fat body (a
         * duck wing) must not leak into the body. */
        const float tau = blend * std::min(r0, std::max(radius[c], 1e-9f));
        cand.append({c, std::exp(-(gap[c] - gap[b0]) / tau)});
      }
      /* Largest first, ties keep the candidate order. */
      std::stable_sort(cand.begin(), cand.end(), [](const Candidate &p, const Candidate &q) {
        return p.weight > q.weight;
      });
      const int keep = std::min<int>(MAX_INFLUENCES, cand.size());
      float sum = 0.0f;
      for (int k = 0; k < keep; k++) {
        if (cand[k].weight > 1e-3f * cand[0].weight) {
          sum += cand[k].weight;
        }
      }
      int slot = 0;
      for (int k = 0; k < keep; k++) {
        if (cand[k].weight > 1e-3f * cand[0].weight) {
          out.bone[i][slot] = cand[k].bone;
          out.weight[i][slot] = cand[k].weight / std::max(sum, 1e-30f);
          slot++;
        }
      }
    }
  });
  fill_empty_digits(vertices, bones, a, neighbours, blend, out);
  return out;
}

VertexWeights rigid_weights(Span<float3> vertices, Span<WeightBone> bones, Span<int> vertex_label)
{
  VertexWeights out;
  out.bone = Array<int4>(vertices.size(), int4(-1));
  out.weight = Array<float4>(vertices.size(), float4(0.0f));
  if (bones.is_empty()) {
    return out;
  }
  const Array<int> nearest = nearest_bones(vertices, bones);
  /* Per shell: the bone most of its vertices are nearest to (the lowest bone index on a tie). */
  Vector<int> order(vertices.size());
  for (const int i : order.index_range()) {
    order[i] = i;
  }
  std::stable_sort(order.begin(), order.end(), [&](const int p, const int q) {
    return vertex_label[p] < vertex_label[q];
  });
  for (int s = 0; s < order.size();) {
    int e = s;
    while (e < order.size() && vertex_label[order[e]] == vertex_label[order[s]]) {
      e++;
    }
    Vector<int> count(bones.size(), 0);
    for (int k = s; k < e; k++) {
      count[nearest[order[k]]]++;
    }
    const int bone = int(std::max_element(count.begin(), count.end()) - count.begin());
    const bool one_piece = float(count[bone]) >= PIECE_SHARE * float(e - s);
    for (int k = s; k < e; k++) {
      out.bone[order[k]][0] = one_piece ? bone : nearest[order[k]];
      out.weight[order[k]][0] = 1.0f;
    }
    s = e;
  }
  return out;
}

}  // namespace blender::ed::armature::from_mesh
