/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7301): the first step, from the selected objects to plain arrays.
 */

#include <algorithm>
#include <cmath>
#include <limits>

#include "BLI_disjoint_set.hh"
#include "BLI_kdtree_new.hh"
#include "BLI_math_matrix.hh"
#include "BLI_math_vector.hh"

#include "DNA_mesh_types.h"
#include "DNA_object_types.h"

#include "BKE_mesh.hh"
#include "BKE_object.hh"

#include "DEG_depsgraph_query.hh"

#include "from_mesh.hh"

namespace blender::ed::armature::from_mesh {

/**
 * Smallest share of the horizontal spread (difference of the two principal values over their sum)
 * for which the shape has a long axis at all. Below it the shape is round seen from above, the
 * axis would follow noise, and the frame keeps the world axes instead.
 */
constexpr double FRAME_MIN_ANISOTROPY = 0.05;

float3 AnalysisFrame::point_to_frame(const float3 &world) const
{
  const double3 d = double3(world) - centre;
  return float3(float(math::dot(axis[0], d) / scale),
                float(math::dot(axis[1], d) / scale),
                float(math::dot(axis[2], d) / scale));
}

float3 AnalysisFrame::point_to_world(const float3 &frame) const
{
  const double3 p = (double(frame.x) * scale) * axis[0] + (double(frame.y) * scale) * axis[1] +
                    (double(frame.z) * scale) * axis[2];
  return float3(centre + p);
}

float3 AnalysisFrame::dir_to_frame(const float3 &world) const
{
  const double3 d = double3(world);
  return float3(
      float(math::dot(axis[0], d)), float(math::dot(axis[1], d)), float(math::dot(axis[2], d)));
}

float3 AnalysisFrame::dir_to_world(const float3 &frame) const
{
  return float3(double(frame.x) * axis[0] + double(frame.y) * axis[1] + double(frame.z) * axis[2]);
}

/** The rotation of an object matrix: orthonormal axes of its columns. */
static float3x3 object_turn(const float4x4 &object_to_world)
{
  const double3 c0 = double3(float3(object_to_world.x_axis()));
  const double3 c1 = double3(float3(object_to_world.y_axis()));
  const double3 c2 = double3(float3(object_to_world.z_axis()));
  /* Gram-Schmidt on the columns: scale and shear drop out, the turn stays. */
  if (math::length(c0) <= 0.0) {
    return float3x3::identity();
  }
  const double3 x = math::normalize(c0);
  double3 y = c1 - math::dot(c1, x) * x;
  if (math::length(y) <= 1e-12 * math::length(c1) || math::length(y) <= 0.0) {
    return float3x3::identity();
  }
  y = math::normalize(y);
  double3 z = c2 - math::dot(c2, x) * x - math::dot(c2, y) * y;
  if (math::length(z) <= 1e-12 * math::length(c2) || math::length(z) <= 0.0) {
    z = math::cross(x, y);
  }
  z = math::normalize(z);
  double3 q[3] = {x, y, z};
  if (math::dot(math::cross(x, y), z) < 0.0) {
    /* A mirrored matrix (negative scale): which axis is the negative one cannot be known, so the
     * proper turn closest to the identity is taken (a flipped axis, or all three). An object that
     * is only mirrored gives exactly the identity. */
    double best = -1e30;
    int best_mask = 0;
    for (const int mask : {1, 2, 4, 7}) {
      double trace = 0.0;
      for (int k = 0; k < 3; k++) {
        trace += ((mask >> k) & 1) ? -q[k][k] : q[k][k];
      }
      if (trace > best) {
        best = trace;
        best_mask = mask;
      }
    }
    for (int k = 0; k < 3; k++) {
      if ((best_mask >> k) & 1) {
        q[k] = -q[k];
      }
    }
  }
  float3x3 r;
  r.x_axis() = float3(q[0]);
  r.y_axis() = float3(q[1]);
  r.z_axis() = float3(q[2]);
  return r;
}

float3x3 analysis_axes(const float4x4 &object_to_world)
{
  const float3x3 turn = object_turn(object_to_world);
  /* The object's own axis (0 to 2) and its side that points up most. Its own Z wins a tie, so an
   * object that is not tilted by more than half a quarter turn is never turned here. */
  int up = 2;
  double best = std::abs(double(turn[2][2])) + 1e-4;
  for (const int k : IndexRange(2)) {
    if (std::abs(double(turn[k][2])) > best) {
      best = std::abs(double(turn[k][2]));
      up = k;
    }
  }
  const bool down = turn[up][2] < 0.0f;
  /* The shortest exact quarter or half turn that stands this axis upright, taken off again: column
   * `k` of the result is where the upright copy's axis `k` lies in the world. */
  float3x3 axes = turn;
  if (up == 0) {
    /* About Y: the object's X is up (or down), its Z lies along X. */
    axes.z_axis() = down ? -turn.x_axis() : turn.x_axis();
    axes.x_axis() = down ? turn.z_axis() : -turn.z_axis();
  }
  else if (up == 1) {
    /* About X, the turn of every "Y is up" import. */
    axes.z_axis() = down ? -turn.y_axis() : turn.y_axis();
    axes.y_axis() = down ? turn.z_axis() : -turn.z_axis();
  }
  else if (down) {
    /* Upside down: the half turn about X. */
    axes.y_axis() = -turn.y_axis();
    axes.z_axis() = -turn.z_axis();
  }
  /* The rounding noise of a quarter turn is not a turn. */
  float off = 0.0f;
  for (const int c : IndexRange(3)) {
    for (const int r : IndexRange(3)) {
      off = std::max(off, std::abs(axes[c][r] - (c == r ? 1.0f : 0.0f)));
    }
  }
  return off < 1e-5f ? float3x3::identity() : axes;
}

/**
 * Angle of the long horizontal axis of the surface: area weighted second moments of the triangle
 * centroids (the surface, not the vertices, so the tessellation does not matter much). The axis
 * points to the side where the surface is skewed to (third moment along it). A shape that is
 * mirror symmetric about the plane across its long axis has no skew: the direction then stays as
 * the principal axis came out (a half turn the rig does not depend on).
 */
static void long_axis(const Span<double3> pos, const Span<int3> tris, double &cos_a, double &sin_a)
{
  cos_a = 1.0;
  sin_a = 0.0;
  double w = 0, sx = 0, sy = 0;
  auto centroid_area = [&](const int3 &t, double3 &c) {
    const double3 &a = pos[t[0]], &b = pos[t[1]], &d = pos[t[2]];
    c = (a + b + d) / 3.0;
    return 0.5 * math::length(math::cross(b - a, d - a));
  };
  for (const int3 &t : tris) {
    double3 c;
    const double area = centroid_area(t, c);
    w += area;
    sx += area * c.x;
    sy += area * c.y;
  }
  if (w <= 0.0) {
    return;
  }
  sx /= w;
  sy /= w;
  double xx = 0, xy = 0, yy = 0;
  for (const int3 &t : tris) {
    double3 c;
    const double area = centroid_area(t, c);
    const double dx = c.x - sx, dy = c.y - sy;
    xx += area * dx * dx;
    xy += area * dx * dy;
    yy += area * dy * dy;
  }
  if (xx + yy <= 0.0 || std::abs(xx - yy) + 2.0 * std::abs(xy) <= 0.0) {
    return;
  }
  const double spread = std::sqrt((xx - yy) * (xx - yy) + 4.0 * xy * xy);
  if (spread < FRAME_MIN_ANISOTROPY * (xx + yy)) {
    return;
  }
  const double angle = 0.5 * std::atan2(2.0 * xy, xx - yy);
  double ca = std::cos(angle), sa = std::sin(angle);
  double skew = 0, skew_across = 0;
  for (const int3 &t : tris) {
    double3 c;
    const double area = centroid_area(t, c);
    const double u = ca * (c.x - sx) + sa * (c.y - sy);
    const double v = -sa * (c.x - sx) + ca * (c.y - sy);
    skew += area * u * u * u;
    skew_across += area * v * v * v;
  }
  /* BFA - position dependence (#7373): a shape that is mirror symmetric about the plane across its
   * long axis has a skew along it of exactly zero in theory and of rounding noise in practice. The
   * sign of that noise turned the frame by a half turn, and the rig depends on the half turn (the
   * default monkey got 12 bones at the world origin and 10 anywhere else, because the object's
   * position changes the rounding of the sums). Below the noise level the skew across the axis
   * decides instead: a half turn flips both, so the decision follows the shape, not the position.
   */
  const double scale3 = w * std::pow((xx + yy) / w, 1.5);
  constexpr double SKEW_NOISE = 1e-4;
  if (std::abs(skew) <= SKEW_NOISE * scale3) {
    skew = std::abs(skew_across) > SKEW_NOISE * scale3 ? skew_across : 0.0;
  }
  if (skew < 0.0) {
    ca = -ca;
    sa = -sa;
  }
  /* BFA - position dependence (#7373): the angle of a shape that is symmetric about X or Y is zero
   * (or a half turn) up to rounding noise, and the noise changed with the object's position: the
   * vertices on the mirror plane came out at x = +1e-18 in one place and -1e-18 in another, and a
   * test of their sign decided differently. A turn below a billionth of a radian is no turn. */
  constexpr double ANGLE_NOISE = 1e-9;
  if (std::abs(sa) < ANGLE_NOISE) {
    sa = 0.0;
    ca = ca < 0.0 ? -1.0 : 1.0;
  }
  cos_a = ca;
  sin_a = sa;
}

/** Number of shells (connected pieces) that have a triangle. */
static int count_shells(const int vertex_count, const Span<int3> tris)
{
  DisjointSet<int> set(vertex_count);
  Vector<bool> used(vertex_count, false);
  for (const int3 &t : tris) {
    set.join(t[0], t[1]);
    set.join(t[1], t[2]);
    used[t[0]] = used[t[1]] = used[t[2]] = true;
  }
  int count = 0;
  for (const int i : IndexRange(vertex_count)) {
    count += used[i] && set.find_root(i) == i;
  }
  return count;
}

/**
 * BFA - cleanup (#7373): merge vertices that lie on each other, per object, in the analysis copy.
 *
 * Why: models from game engines are split along their texture seams, so one body is thousands of
 * loose patches (one test character: 5,186). The contraction welds on its own, but the shell
 * count, the assembly check, the garment rule and the hands all looked at the unwelded copy and
 * took the patches for parts. Now every step sees the merged surface.
 *
 * How: a k-d tree over the vertices of one object; the vertices are visited in index order and
 * each claims the unclaimed ones within #CLEANUP_MERGE_DISTANCE (`kdtree::calc_duplicates`). The
 * result depends on the points only, not on the tree layout or the thread count, and a merged
 * vertex never points to another merged vertex. The vertex that claims stays, so no position is
 * changed (a mesh without coincident vertices comes out as it went in). Triangles that collapse
 * (two corners on one vertex) and exact copies of a triangle (the same three vertices, any order)
 * are dropped. Objects are merged one by one: parts of different objects that touch stay separate
 * parts of the assembly (a robot of separate objects keeps its parts).
 */
static void merge_coincident(GatheredMesh &gathered, const bool weld_objects)
{
  const int n = gathered.positions.size();
  CleanupStats &stats = gathered.cleanup;
  stats.shells_before = count_shells(n, gathered.tris);
  stats.shells_after = stats.shells_before;
  gathered.source_offsets = gathered.object_offsets;
  if (weld_objects) {
    /* BFA - parts of one model (#7373): from here on they are one object, merged as a model that
     * was joined by hand is, so that a surface split into objects has no seam. The ranges of the
     * objects in the evaluated meshes stay in `source_offsets`. */
    gathered.object_offsets = {0, n};
  }
  gathered.source_to_analysis.resize(n);
  for (const int i : IndexRange(n)) {
    gathered.source_to_analysis[i] = i;
  }
  if (n < 2) {
    return;
  }
  /* Claimed vertex -> the vertex that claimed it (itself otherwise). */
  Vector<int> rep(n);
  for (const int i : IndexRange(n)) {
    rep[i] = i;
  }
  int merged = 0;
  for (int o = 0; o + 1 < gathered.object_offsets.size(); o++) {
    const int first = gathered.object_offsets[o];
    const int count = gathered.object_offsets[o + 1] - first;
    if (count < 2) {
      continue;
    }
    const Span<float3> points = gathered.positions.as_span().slice(first, count);
    const KDTree<float3> tree(points);
    Vector<int> order(count);
    Vector<int> claimed(count, -1);
    for (const int i : IndexRange(count)) {
      order[i] = i;
    }
    merged += kdtree::calc_duplicates(tree, CLEANUP_MERGE_DISTANCE, order.as_span(), claimed);
    for (const int i : IndexRange(count)) {
      if (claimed[i] >= 0) {
        rep[first + i] = first + claimed[i];
      }
    }
  }
  /* Triangles on the representatives; collapsed ones and exact copies dropped. */
  Vector<int3> tris;
  tris.reserve(gathered.tris.size());
  for (const int3 &t : gathered.tris) {
    const int3 g(rep[t[0]], rep[t[1]], rep[t[2]]);
    if (g[0] == g[1] || g[1] == g[2] || g[0] == g[2]) {
      stats.degenerate_triangles++;
      continue;
    }
    tris.append(g);
  }
  /* Copies: sort the triangles by their sorted vertex triple, keep the first of each triple. */
  {
    Vector<int> order(tris.size());
    Vector<int3> key(tris.size());
    for (const int i : tris.index_range()) {
      order[i] = i;
      int3 k = tris[i];
      if (k[0] > k[1]) {
        std::swap(k[0], k[1]);
      }
      if (k[1] > k[2]) {
        std::swap(k[1], k[2]);
      }
      if (k[0] > k[1]) {
        std::swap(k[0], k[1]);
      }
      key[i] = k;
    }
    std::sort(order.begin(), order.end(), [&](const int a, const int b) {
      const int3 &ka = key[a], &kb = key[b];
      if (ka[0] != kb[0]) {
        return ka[0] < kb[0];
      }
      if (ka[1] != kb[1]) {
        return ka[1] < kb[1];
      }
      if (ka[2] != kb[2]) {
        return ka[2] < kb[2];
      }
      return a < b;
    });
    Vector<bool> drop(tris.size(), false);
    for (int k = 1; k < order.size(); k++) {
      if (key[order[k]] == key[order[k - 1]]) {
        drop[order[k]] = true;
        stats.duplicate_triangles++;
      }
    }
    if (stats.duplicate_triangles > 0) {
      Vector<int3> kept;
      kept.reserve(tris.size());
      for (const int i : tris.index_range()) {
        if (!drop[i]) {
          kept.append(tris[i]);
        }
      }
      tris = std::move(kept);
    }
  }
  if (merged == 0 && stats.degenerate_triangles == 0 && stats.duplicate_triangles == 0) {
    return;
  }
  stats.vertices_merged = merged;
  /* Compact: the claimed vertices go, the others keep their order. */
  Vector<int> new_index(n, -1);
  Vector<float3> positions;
  positions.reserve(n - merged);
  Vector<int> offsets;
  int object = 0;
  for (const int i : IndexRange(n)) {
    while (object < gathered.object_offsets.size() && gathered.object_offsets[object] <= i) {
      offsets.append(positions.size());
      object++;
    }
    if (rep[i] == i) {
      new_index[i] = positions.size();
      positions.append(gathered.positions[i]);
    }
  }
  while (offsets.size() < gathered.object_offsets.size()) {
    offsets.append(positions.size());
  }
  for (const int i : IndexRange(n)) {
    gathered.source_to_analysis[i] = new_index[rep[i]];
  }
  for (int3 &t : tris) {
    t = int3(new_index[t[0]], new_index[t[1]], new_index[t[2]]);
  }
  gathered.positions = std::move(positions);
  gathered.tris = std::move(tris);
  gathered.object_offsets = std::move(offsets);
  stats.shells_after = count_shells(gathered.positions.size(), gathered.tris);
}

/**
 * BFA - hardening (#7373): the numbers the analysis is given must be real and of a sane size. A
 * vertex position that is not a number (a broken import, a script) made the bounding box and the
 * frame scale not-a-number and the spatial tree of the cleanup step aborted Blender; coordinates
 * around 1e20 aborted in Blender's own normal code. The check is one pass over the positions, once
 * per mesh, before anything is analysed: the evaluated mesh (modifiers and shape keys applied, the
 * input of the analysis), the original mesh (the weights are written for its vertices) and the
 * evaluated object matrix. A not-a-number counts as an infinitely large coordinate.
 */
static float largest_coordinate(const Span<float3> positions)
{
  float largest = 0.0f;
  for (const float3 &p : positions) {
    for (int k = 0; k < 3; k++) {
      const float a = std::abs(p[k]);
      /* `!(a <= largest)` is also true for NaN, which counts as infinitely large. */
      if (!(a <= largest)) {
        largest = std::isnan(a) ? std::numeric_limits<float>::infinity() : a;
      }
    }
  }
  return largest;
}

const Object *find_invalid_input(const Depsgraph &depsgraph, const Span<Object *> objects)
{
  for (const Object *ob : objects) {
    const Object *ob_eval = DEG_get_evaluated(&depsgraph, ob);
    const float4x4 &m = ob_eval->object_to_world();
    bool valid = true;
    float linear_max = 0.0f;
    float offset_max = 0.0f;
    for (int c = 0; c < 4; c++) {
      for (int r = 0; r < 4; r++) {
        const float a = std::abs(m[c][r]);
        valid &= a <= INPUT_COORDINATE_LIMIT;
        if (r < 3) {
          /* Columns 0 to 2 turn and scale, column 3 is the offset. */
          float &bound = c < 3 ? linear_max : offset_max;
          bound = std::max(bound, a);
        }
      }
    }
    float positions_max = 0.0f;
    if (const Mesh *mesh = BKE_object_get_evaluated_mesh(ob_eval)) {
      positions_max = largest_coordinate(mesh->vert_positions());
    }
    if (ob->type == OB_MESH && ob->data != nullptr) {
      positions_max = std::max(
          positions_max, largest_coordinate(id_cast<const Mesh *>(ob->data)->vert_positions()));
    }
    valid &= positions_max <= INPUT_COORDINATE_LIMIT;
    /* BFA - review 12: a world coordinate is at most the offset plus three matrix entries times
     * the largest coordinate. The product used to take only the X coordinates, so a huge scale
     * times large Y or Z values passed (5e19 in world ran), and it counted the offset as a scale,
     * so a modest mesh far away could be refused. */
    valid &= double(offset_max) + 3.0 * double(linear_max) * double(positions_max) <=
             double(INPUT_COORDINATE_LIMIT);
    if (!valid) {
      return ob;
    }
  }
  return nullptr;
}

/**
 * Round to 6 significant digits, then to the nearest float. The float entries of a turned object
 * matrix carry noise of 1e-7 (the turn of 37 degrees is not exact in float); this gives back the
 * float the unturned object has when its scale is a plain number (1, 1.7, 0.01), so a turned and
 * an unturned object hand the analysis the same input.
 */
static double round_significant(const double x)
{
  if (x == 0.0 || !std::isfinite(x)) {
    return x;
  }
  const double step = std::pow(10.0, std::floor(std::log10(std::abs(x))) - 5.0);
  return double(float(std::round(x / step) * step));
}

GatheredMesh gather_meshes(const Depsgraph &depsgraph,
                           const Span<Object *> objects,
                           const Object *reference,
                           const bool weld_objects)
{
  GatheredMesh result;
  /* The vertices in the axes and the unit of the reference object, from `base`. */
  Vector<double3> world;

  /* BFA - same mesh, same rig (#7373): the mesh is analyzed in its own stored coordinates, only
   * stood upright by an exact quarter or half turn (see #analysis_axes) and without the uniform
   * scale of the object. Several steps (contraction, edge collapse order, shape choice) flip on a
   * change of one float step, so turning, scaling and importing must not touch the numbers. */
  const Object *ref = (reference != nullptr && objects.contains(const_cast<Object *>(reference))) ?
                          reference :
                          (objects.is_empty() ? nullptr : objects.first());
  float3x3 axes = float3x3::identity();
  double unit = 1.0;
  double3 base = double3(0.0);
  if (ref != nullptr) {
    const float4x4 &m = DEG_get_evaluated(&depsgraph, ref)->object_to_world();
    axes = analysis_axes(m);
    /* The object's largest scale. A scale of one up to rounding noise is one. */
    const double size = std::sqrt(std::max({math::length_squared(double3(float3(m.x_axis()))),
                                            math::length_squared(double3(float3(m.y_axis()))),
                                            math::length_squared(double3(float3(m.z_axis())))}));
    if (size > 0.0 && std::abs(size - 1.0) > 1e-5) {
      unit = size;
    }
    if (unit != 1.0 || !(axes == float3x3::identity())) {
      base = double3(float3(m.location()));
    }
  }
  const bool moved = unit != 1.0 || !(axes == float3x3::identity());
  const double3 ax[3] = {double3(axes.x_axis()), double3(axes.y_axis()), double3(axes.z_axis())};

  for (const Object *ob : objects) {
    const int offset = world.size();
    result.object_offsets.append(offset);

    const Object *ob_eval = DEG_get_evaluated(&depsgraph, ob);
    const Mesh *mesh = BKE_object_get_evaluated_mesh(ob_eval);
    if (mesh == nullptr) {
      continue;
    }
    const float4x4 &object_to_world = ob_eval->object_to_world();
    /* In double: the matrix has float entries, the product and the sums keep full precision.
     * m[c] is the image of the local axis c (c = 3: the location) in the axes and the unit above.
     * Only when there is a turn or a scale the entries carry its rounding noise: they are rounded
     * to 6 digits, and those below 1e-5 of the largest are set to zero (shear that small cannot
     * be told from noise), so a quarter turn and a uniform scale come out as exact zeros and ones.
     * An object without turn and scale keeps its matrix, and so its rig, exactly. */
    double m[4][3];
    for (int c = 0; c < 4; c++) {
      const double3 column = double3(float3(object_to_world[c])) - (c == 3 ? base : double3(0.0));
      for (int k = 0; k < 3; k++) {
        m[c][k] = math::dot(ax[k], column) / unit;
      }
    }
    bool round = moved;
    double largest = 0.0;
    for (int c = 0; c < 3; c++) {
      for (int k = 0; k < 3; k++) {
        round |= m[c][k] != (c == k ? 1.0 : 0.0);
        largest = std::max(largest, std::abs(m[c][k]));
      }
    }
    if (round) {
      for (int c = 0; c < 4; c++) {
        for (int k = 0; k < 3; k++) {
          m[c][k] = c < 3 && std::abs(m[c][k]) < 1e-5 * largest ? 0.0 : round_significant(m[c][k]);
        }
      }
    }
    for (const float3 &p : mesh->vert_positions()) {
      double3 q;
      for (int r = 0; r < 3; r++) {
        q[r] = m[0][r] * double(p.x) + m[1][r] * double(p.y) + m[2][r] * double(p.z) + m[3][r];
      }
      world.append(q);
    }
    /* A mirrored object (negative scale) would turn its triangles inside out. The centre line
     * search shoots rays to the inside, so the winding has to stay correct. */
    const bool flip = math::is_negative(object_to_world);
    const Span<int> corner_verts = mesh->corner_verts();
    for (const int3 &tri : mesh->corner_tris()) {
      int3 verts(corner_verts[tri[0]], corner_verts[tri[1]], corner_verts[tri[2]]);
      if (flip) {
        std::swap(verts[1], verts[2]);
      }
      result.tris.append(verts + int3(offset));
    }
  }
  result.object_offsets.append(world.size());

  AnalysisFrame &frame = result.frame;
  if (!world.is_empty()) {
    double3 lo = world[0], hi = world[0];
    for (const double3 &p : world) {
      lo = math::min(lo, p);
      hi = math::max(hi, p);
    }
    const double3 centre_own = 0.5 * (lo + hi);
    const double size = std::max(math::length(hi - lo), 1e-30);
    frame.scale = std::max(size * unit, 1e-30);
    double cos_a = 1.0, sin_a = 0.0;
    long_axis(world, result.tris, cos_a, sin_a);
    /* The frame's axes in world space: the axes above, turned about Z by the long axis. Written
     * as sums of those axes on purpose: it keeps the sign of a zero component (`-0.0` in
     * axis[1].z after a half turn), and the analysis is sensitive even to that sign. A mesh
     * without turn and scale must get the rig it always got. */
    frame.axis[0] = cos_a * ax[0] + sin_a * ax[1];
    frame.axis[1] = -sin_a * ax[0] + cos_a * ax[1];
    frame.axis[2] = ax[2];
    frame.centre = unit * (centre_own.x * ax[0] + centre_own.y * ax[1] + centre_own.z * ax[2]) +
                   base;
    result.positions.reserve(world.size());
    for (const double3 &p : world) {
      const double x = p.x - centre_own.x, y = p.y - centre_own.y;
      result.positions.append(float3(float((cos_a * x + sin_a * y) / size),
                                     float((-sin_a * x + cos_a * y) / size),
                                     float((p.z - centre_own.z) / size)));
    }
  }
  merge_coincident(result, weld_objects);
  return result;
}

}  // namespace blender::ed::armature::from_mesh
