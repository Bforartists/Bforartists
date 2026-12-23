/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh, shoulders (#7373): cross sections of a mesh. Every triangle that
 * crosses the plane gives one segment between two of its edges; segments that share a mesh edge
 * are chained into outlines. An outline that does not close (an open mesh) is closed by a straight
 * line, so it still has an area and a centroid.
 */

#include <algorithm>
#include <cmath>

#include "BLI_map.hh"
#include "BLI_math_vector.hh"
#include "BLI_ordered_edge.hh"

#include "from_mesh_section.hh"

namespace blender::ed::armature::from_mesh {

namespace {

struct Segment {
  float3 p[2];
  OrderedEdge edge[2] = {{0, 0}, {0, 0}};
};

/** Area (signed) and centroid of the polygon `corners`. */
float polygon_area(Span<float2> corners, float2 &r_centroid)
{
  double area = 0.0, cx = 0.0, cy = 0.0;
  for (const int i : corners.index_range()) {
    const float2 a = corners[i];
    const float2 b = corners[(i + 1) % corners.size()];
    const double cross = double(a.x) * b.y - double(b.x) * a.y;
    area += cross;
    cx += (double(a.x) + b.x) * cross;
    cy += (double(a.y) + b.y) * cross;
  }
  area *= 0.5;
  if (std::abs(area) < 1e-20) {
    return 0.0f;
  }
  r_centroid = float2(float(cx / (6.0 * area)), float(cy / (6.0 * area)));
  return float(std::abs(area));
}

}  // namespace

bool Section::contains(const SectionLoop &loop, const float3 &p) const
{
  const float3 rel = p - point;
  const float2 q(math::dot(rel, axis_u), math::dot(rel, axis_v));
  bool inside = false;
  for (const int i : loop.corners.index_range()) {
    const float2 a = loop.corners[i];
    const float2 b = loop.corners[(i + 1) % loop.corners.size()];
    if ((a.y > q.y) != (b.y > q.y) && q.x < a.x + (q.y - a.y) * (b.x - a.x) / (b.y - a.y)) {
      inside = !inside;
    }
  }
  return inside;
}

std::optional<int> Section::loop_at(const float3 &p, const float3 &prefer) const
{
  int best = -1;
  float best_area = 0.0f;
  for (const int i : loops.index_range()) {
    if (contains(loops[i], p) && loops[i].area > best_area) {
      best = i;
      best_area = loops[i].area;
    }
  }
  if (best >= 0) {
    return best;
  }
  float nearest = 0.0f;
  for (const int i : loops.index_range()) {
    const float d = math::distance(loops[i].centroid, prefer);
    if (best < 0 || d < nearest) {
      best = i;
      nearest = d;
    }
  }
  return best < 0 ? std::nullopt : std::optional<int>(best);
}

Section section_mesh(Span<float3> positions,
                     Span<int3> tris,
                     const float3 &point,
                     const float3 &normal)
{
  Section out;
  out.point = point;
  const float3 helper = std::abs(normal.x) < 0.9f ? float3(1, 0, 0) : float3(0, 1, 0);
  out.axis_u = math::normalize(math::cross(normal, helper));
  out.axis_v = math::cross(normal, out.axis_u);

  Vector<Segment> segments;
  for (const int3 &t : tris) {
    const float side[3] = {math::dot(positions[t.x] - point, normal),
                           math::dot(positions[t.y] - point, normal),
                           math::dot(positions[t.z] - point, normal)};
    if ((side[0] > 0.0f) == (side[1] > 0.0f) && (side[1] > 0.0f) == (side[2] > 0.0f)) {
      continue;
    }
    Segment s;
    int found = 0;
    for (int k = 0; k < 3; k++) {
      const int l = (k + 1) % 3;
      if ((side[k] > 0.0f) == (side[l] > 0.0f) || found == 2) {
        continue;
      }
      const float u = side[k] / (side[k] - side[l]);
      s.p[found] = positions[t[k]] + (positions[t[l]] - positions[t[k]]) * u;
      s.edge[found] = OrderedEdge(t[k], t[l]);
      found++;
    }
    if (found == 2) {
      segments.append(s);
    }
  }

  Map<OrderedEdge, Vector<int, 2>> by_edge;
  for (const int i : segments.index_range()) {
    by_edge.lookup_or_add_default(segments[i].edge[0]).append(i);
    by_edge.lookup_or_add_default(segments[i].edge[1]).append(i);
  }
  Vector<bool> used(segments.size(), false);
  for (const int start : segments.index_range()) {
    if (used[start]) {
      continue;
    }
    used[start] = true;
    Vector<float3> line = {segments[start].p[0], segments[start].p[1]};
    OrderedEdge edge = segments[start].edge[1];
    const OrderedEdge first = segments[start].edge[0];
    while (edge != first) {
      int next = -1;
      for (const int j : by_edge.lookup(edge)) {
        if (!used[j]) {
          next = j;
          break;
        }
      }
      if (next < 0) {
        break;
      }
      used[next] = true;
      const int other = segments[next].edge[0] == edge ? 1 : 0;
      line.append(segments[next].p[other]);
      edge = segments[next].edge[other];
    }
    if (line.size() < 3) {
      continue;
    }
    SectionLoop loop;
    for (const float3 &p : line) {
      loop.corners.append(
          float2(math::dot(p - point, out.axis_u), math::dot(p - point, out.axis_v)));
    }
    float2 centre(0.0f);
    loop.area = polygon_area(loop.corners, centre);
    if (loop.area <= 0.0f) {
      continue;
    }
    loop.centroid = point + out.axis_u * centre.x + out.axis_v * centre.y;
    out.loops.append(std::move(loop));
  }
  return out;
}

}  // namespace blender::ed::armature::from_mesh
