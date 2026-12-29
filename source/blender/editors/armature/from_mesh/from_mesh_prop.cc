/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373), few bones for props. A chandelier needs a bone to move it and
 * one to swing it, not a skeleton of its arms, chains and candles.
 *
 * Telling a thing from a body is only safe one way: a body treated as a thing loses its rig, a
 * thing treated as a body only keeps too many bones. So a mesh is a thing only with evidence that
 * bodies do not give, and everything else keeps the rig it had.
 *
 * What is NOT evidence, each was tried and took living shapes for things:
 * - A second mirror plane: a mannequin or a boxy robot has one.
 * - The same shape after a turn, also with hard corners: starfish, octopus, jellyfish, palm,
 * flower and radial robot have it, and with few polygons all their edges are hard.
 * - The same shape after any turn (turned on a lathe): snowman, ghost, slime, mushroom,
 * caterpillar.
 *
 * What is: open loops, closed rings of their own with nothing in the hole. They are chain links,
 * eyelets and rims, made to hang something in or to turn about. The rings a body can have are
 * filled: a collar, a joint and a sucker sit on a limb or around it. The loops only count together
 * with a use for them:
 *
 * - It hangs: the shape comes back onto itself after a third of a turn or less, its top is a
 * chain, or thin with no flat base to stand on, and its loops hang too: their holes are sideways
 * (a halo's is not).
 * - It is a wheel: a loop inside a loop on the axis it comes back about (hub and rim), and flat.
 *
 * With Shape Prop the user has said that it is a thing, so nothing has to prove it. What Auto
 * finds is found the same way. Besides that, without any loop:
 *
 * - It hangs: from the top, thin there with no flat base, and it is the same after a third of a
 * turn or less or it has a chain. The thin part is a rod, a cord or a hook of its own: a bottle, a
 * vase on a narrow foot, a dome or a spinning top is one piece up to its thin end and stands. A
 * sword or a person with a thin head is not round.
 * - It is a wheel: flat, its axle level, and the same after a fifth of a turn or less.
 */

#include <algorithm>
#include <cmath>

#include "BLI_array.hh"
#include "BLI_disjoint_set.hh"
#include "BLI_function_ref.hh"
#include "BLI_map.hh"
#include "BLI_math_matrix.hh"
#include "BLI_math_rotation.hh"
#include "BLI_math_solvers.hh"
#include "BLI_math_vector.hh"
#include "BLI_set.hh"

#include "from_mesh.hh"
#include "from_mesh_prop.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/** Vertices closer than this share of the box diagonal are one: a loop may be split at its seams.
 */
constexpr float WELD = 1e-5f;
/** A chain link, an eyelet or a rim alone may be a curled up body. */
constexpr int LOOPS_MIN = 2;
/** How far from the middle of the hole the lines go that must pass it (share of the hole). */
constexpr float LINE_SPREAD = 0.15f;
/** Points spread over the surface that the symmetry test moves. */
constexpr int SAMPLES = 4000;
/** A moved point is back on the surface within this share of the box diagonal. */
constexpr float ON_SURFACE = 0.01f;
/** Share of the points that must come back: all but a detail (a switch, a label). */
constexpr float SYMMETRIC_SHARE = 0.98f;
/** Longest side of the shape against the next one: below this it is long and thin. */
constexpr float LONG_THIN = 0.2f;
/** The floor of a thing: the lowest part of its height. */
constexpr float FLOOR_BAND = 0.02f;
/** Hanging: thinner than this share of the widest radius, over at least this share of the
 * height, and no flat base that would carry it (share of the widest disc). */
constexpr float NECK_THIN = 0.2f, NECK_LENGTH = 0.2f, BASE_AREA = 0.1f;
/** A wheel is flat: its depth against the radius of its rim. Legs stand off that plane. */
constexpr float WHEEL_DEPTH = 0.5f;

/** A shell of its own with one handle: a closed ring. */
struct Loop {
  float3 centre = float3(0.0f);
  /** Through the hole, unit. */
  float3 normal = float3(0.0f, 0.0f, 1.0f);
  /** From the centre to the edge of the hole, and to the farthest point. */
  float hole = 0.0f, radius = 0.0f;
  /** The number of the ring in #Surface::ring. */
  int ring = 0;
};

struct Surface {
  const TriMeshRef &mesh;
  float3 centre = float3(0.0f);
  float diagonal = 0.0f;
  /** Principal axes of the surface, unit. */
  float3 axes[3];
  Vector<float3> samples;
  Vector<Loop> loops;
  /** The loop every triangle is part of, -1 for none. Links of a chain are turned against each
   * other, so they are not asked whether the shape comes back. */
  Array<int> ring;
  /** The shell of every vertex. */
  Array<int> shell;
};

/**
 * The shells that are closed rings, with an empty hole or not: a closed surface has as many
 * handles as `1 - (V - E + F) / 2`, and `E = 3F / 2`, so one handle means `F = 2V`.
 */
static void find_rings(Surface &s)
{
  const Span<float3> V = s.mesh.positions;
  const Span<int3> F = s.mesh.tris;
  s.ring.reinitialize(F.size());
  s.ring.fill(-1);
  float3 lo = V[0], hi = V[0];
  for (const float3 &p : V) {
    lo = math::min(lo, p);
    hi = math::max(hi, p);
  }
  s.diagonal = math::distance(lo, hi);
  if (!(s.diagonal > 0.0f)) {
    return;
  }

  Map<int3, int> places;
  Array<int> welded(V.size());
  Vector<float3> at;
  for (const int i : V.index_range()) {
    const float3 q = (V[i] - lo) / (s.diagonal * WELD);
    const int3 key(int(std::lround(q.x)), int(std::lround(q.y)), int(std::lround(q.z)));
    welded[i] = places.lookup_or_add(key, int(at.size()));
    if (welded[i] == at.size()) {
      at.append(V[i]);
    }
  }
  DisjointSet<int> sets(at.size());
  const auto corners = [&](const int f) {
    return int3(welded[F[f].x], welded[F[f].y], welded[F[f].z]);
  };
  const auto is_face = [](const int3 &t) { return t.x != t.y && t.y != t.z && t.x != t.z; };
  Array<bool> used(at.size(), false);
  for (const int f : F.index_range()) {
    const int3 t = corners(f);
    if (is_face(t)) {
      sets.join(t.x, t.y);
      sets.join(t.x, t.z);
      used[t.x] = used[t.y] = used[t.z] = true;
    }
  }
  s.shell.reinitialize(V.size());
  for (const int i : V.index_range()) {
    s.shell[i] = sets.find_root(welded[i]);
  }
  Array<int> vertices(at.size(), 0), faces(at.size(), 0);
  for (const int i : at.index_range()) {
    vertices[sets.find_root(i)] += used[i];
  }
  for (const int f : F.index_range()) {
    const int3 t = corners(f);
    faces[sets.find_root(t.x)] += is_face(t);
  }

  /* Shells with the count of a ring, in the order of their first triangle. */
  Map<int, Vector<int>> candidates;
  Vector<int> order;
  for (const int f : F.index_range()) {
    const int3 t = corners(f);
    const int shell = sets.find_root(t.x);
    if (is_face(t) && faces[shell] == 2 * vertices[shell]) {
      candidates
          .lookup_or_add_cb(shell,
                            [&]() {
                              order.append(shell);
                              return Vector<int>();
                            })
          .append(f);
    }
  }
  for (const int shell : order) {
    const Span<int> ring = candidates.lookup(shell);
    /* Closed: every edge has two faces. */
    Vector<int2> edges;
    edges.reserve(ring.size() * 3);
    for (const int f : ring) {
      const int3 t = corners(f);
      for (const int k : IndexRange(3)) {
        const int a = t[k], b = t[(k + 1) % 3];
        edges.append(int2(std::min(a, b), std::max(a, b)));
      }
    }
    std::sort(edges.begin(), edges.end(), [](const int2 &x, const int2 &y) {
      return x.x != y.x ? x.x < y.x : x.y < y.y;
    });
    bool closed = edges.size() % 2 == 0;
    for (int i = 0; closed && i < edges.size(); i += 2) {
      closed = edges[i] == edges[i + 1] && (i == 0 || edges[i] != edges[i - 1]);
    }
    if (!closed) {
      continue;
    }

    double area = 0.0;
    double3 first(0.0);
    for (const int f : ring) {
      const double3 a(V[F[f].x]), b(V[F[f].y]), c(V[F[f].z]);
      const double part = 0.5 * math::length(math::cross(b - a, c - a));
      area += part;
      first += (a + b + c) * (part / 3.0);
    }
    if (!(area > 0.0)) {
      continue;
    }
    Loop loop;
    loop.centre = float3(first / area);
    float covariance[3][3] = {};
    for (const int f : ring) {
      for (const int k : IndexRange(3)) {
        const float3 d = (V[F[f][k]] - loop.centre) / s.diagonal;
        loop.radius = std::max(loop.radius, math::length(d) * s.diagonal);
        for (int i = 0; i < 3; i++) {
          for (int j = 0; j < 3; j++) {
            covariance[i][j] += d[i] * d[j] / float(ring.size());
          }
        }
      }
    }
    float values[3], vectors[3][3];
    if (!BLI_eigen_solve_selfadjoint_m3(covariance, values, vectors)) {
      continue;
    }
    /* A ring is flattest through its hole. */
    loop.normal = math::normalize(float3(vectors[std::min_element(values, values + 3) - values]));
    loop.hole = loop.radius;
    loop.ring = int(s.loops.size());
    for (const int f : ring) {
      s.ring[f] = loop.ring;
      for (const int k : IndexRange(3)) {
        const float3 d = V[F[f][k]] - loop.centre;
        loop.hole = std::min(loop.hole, math::length(d - loop.normal * math::dot(d, loop.normal)));
      }
    }
    s.loops.append(loop);
  }
}

/** What the hole of a ring is asked to be free of. */
enum class Filling { Itself, Body };

/** Does the line meet the ring itself, or a surface that is no ring? Another link of the chain or
 * the hub of a wheel does not fill a loop. */
static bool line_meets(const Surface &s,
                       const SurfaceBVH &bvh,
                       const Loop &loop,
                       const float3 &offset,
                       const Filling filling)
{
  const float step = WELD * s.diagonal;
  float3 start = loop.centre + offset - loop.normal * loop.radius;
  float length = 2.0f * loop.radius;
  while (length > 0.0f) {
    const SurfaceBVH::Hit hit = bvh.ray_cast(start, loop.normal, length);
    if (hit.tri < 0) {
      return false;
    }
    if (s.ring[hit.tri] == (filling == Filling::Itself ? loop.ring : -1)) {
      return true;
    }
    start += loop.normal * (hit.distance + step);
    length -= hit.distance + step;
  }
  return false;
}

/**
 * Only the loops with nothing in the hole stay, the others are part of the body again. A shell
 * with a handle (a mug, a figure with a hand on its hip) meets itself and goes first, so that it
 * can fill the rings it wears. Four lines through the middle of the hole, one alone may slip
 * through the edge between two faces of a limb in a collar.
 */
static void keep_open_loops(Surface &s, const SurfaceBVH &bvh)
{
  for (const Filling filling : {Filling::Itself, Filling::Body}) {
    Vector<Loop> open;
    Set<int> filled;
    for (const Loop &loop : s.loops) {
      const float3 side = math::normalize(math::orthogonal(loop.normal));
      const float3 other = math::cross(loop.normal, side);
      const float step = LINE_SPREAD * loop.hole;
      const float3 offsets[4] = {float3(0.0f),
                                 side * step,
                                 (other * 0.8f - side * 0.6f) * step,
                                 (other * -0.7f - side * 0.7f) * step};
      if (std::any_of(
              offsets,
              offsets + 4,
              [&](const float3 &offset) { return line_meets(s, bvh, loop, offset, filling); }))
      {
        filled.add(loop.ring);
      }
      else {
        open.append(loop);
      }
    }
    for (int &ring : s.ring) {
      ring = filled.contains(ring) ? -1 : ring;
    }
    s.loops = std::move(open);
  }
}

/** The middle, the principal axes and evenly spread points of the surface without its loops. */
static bool sample_surface(Surface &s)
{
  const Span<float3> V = s.mesh.positions;
  const double3 middle(V[0]);
  Array<double> area_to(s.mesh.tris.size());
  double total = 0.0;
  double3 first(0.0);
  double second[3][3] = {};
  for (const int f : s.mesh.tris.index_range()) {
    const int3 &t = s.mesh.tris[f];
    const double3 a = double3(V[t.x]) - middle, b = double3(V[t.y]) - middle,
                  c = double3(V[t.z]) - middle;
    const double area = s.ring[f] >= 0 ? 0.0 : 0.5 * math::length(math::cross(b - a, c - a));
    const double3 sum = a + b + c;
    total += area;
    area_to[f] = total;
    first += sum * (area / 3.0);
    /* The exact second moments of a triangle. */
    for (int i = 0; i < 3; i++) {
      for (int j = 0; j < 3; j++) {
        second[i][j] += area / 12.0 * (a[i] * a[j] + b[i] * b[j] + c[i] * c[j] + sum[i] * sum[j]);
      }
    }
  }
  if (!(total > 0.0)) {
    return false;
  }
  const double3 mean = first / total;
  s.centre = float3(middle + mean);
  float covariance[3][3];
  const double unit = total * double(s.diagonal) * double(s.diagonal);
  for (int i = 0; i < 3; i++) {
    for (int j = i; j < 3; j++) {
      covariance[i][j] = covariance[j][i] = float((second[i][j] - total * mean[i] * mean[j]) /
                                                  unit);
    }
  }
  float values[3], vectors[3][3];
  if (!BLI_eigen_solve_selfadjoint_m3(covariance, values, vectors)) {
    return false;
  }
  for (int i = 0; i < 3; i++) {
    s.axes[i] = math::normalize(float3(vectors[i]));
  }

  /* One point per equal share of the area, inside its triangle by a fixed low discrepancy
   * sequence: nothing random, the same mesh gives the same points. */
  s.samples.reserve(SAMPLES);
  int f = 0;
  for (const int i : IndexRange(SAMPLES)) {
    const double wanted = (i + 0.5) * total / SAMPLES;
    while (area_to[f] < wanted && f + 1 < area_to.size()) {
      f++;
    }
    const int3 &t = s.mesh.tris[f];
    float u = std::fmod(0.5f + i * 0.7548777f, 1.0f), v = std::fmod(0.5f + i * 0.5698403f, 1.0f);
    if (u + v > 1.0f) {
      u = 1.0f - u;
      v = 1.0f - v;
    }
    s.samples.append(V[t.x] + (V[t.y] - V[t.x]) * u + (V[t.z] - V[t.x]) * v);
  }
  return true;
}

/** Do `share` of the points lie on the surface again after `move` (about the middle)? */
static bool comes_back(const Surface &s,
                       const SurfaceBVH &bvh,
                       const float3x3 &move,
                       const float share)
{
  const float reach = ON_SURFACE * s.diagonal;
  int misses = int((1.0f - share) * s.samples.size());
  /* Spread steps through the samples, so that a shape that fails does so early. */
  const int n = s.samples.size();
  for (const int i : IndexRange(n)) {
    const float3 &p = s.samples[int((int64_t(i) * 1531) % n)];
    if (bvh.nearest(s.centre + move * (p - s.centre), reach).tri < 0 && --misses < 0) {
      return false;
    }
  }
  return true;
}

static float3x3 turn_about(const float3 &axis, const float degrees)
{
  return math::from_rotation<float3x3>(
      math::AxisAngle(axis, math::AngleRadian(degrees * float(M_PI / 180.0))));
}

/** How far the shape reaches along and around `prop.axis`. */
static void measure_along(const TriMeshRef &mesh, PropShape &prop)
{
  prop.low = prop.high = prop.radius = 0.0f;
  for (const float3 &p : mesh.positions) {
    const float3 q = p - prop.centre;
    const float along = math::dot(q, prop.axis);
    prop.low = std::min(prop.low, along);
    prop.high = std::max(prop.high, along);
    prop.radius = std::max(prop.radius, math::length(q - prop.axis * along));
  }
}

/** How far a loop is from the axis. */
static float off_axis(const Loop &loop, const PropShape &prop)
{
  const float3 d = loop.centre - prop.centre;
  return math::length(d - prop.axis * math::dot(d, prop.axis));
}

/** Does the thing hang from the upper end of its axis? Then `prop.neck` is where the thin part
 * ends. `loops_needed`: its loops must hang too, else it is not a thing (Shape Auto). `on_chain`
 * says whether the thin part is a chain. */
static bool hangs(const Surface &s,
                  PropShape &prop,
                  const bool loops_needed = true,
                  bool *on_chain = nullptr)
{
  const TriMeshRef &mesh = s.mesh;
  /* The links of a chain on the axis are thin whatever they measure. */
  Set<int> links;
  int sideways = 0;
  for (const Loop &loop : s.loops) {
    if (std::abs(math::dot(loop.normal, prop.axis)) < 0.5f) {
      sideways++;
      if (off_axis(loop, prop) < ON_SURFACE * s.diagonal) {
        links.add(loop.ring);
      }
    }
  }
  if (loops_needed && sideways < LOOPS_MIN) {
    return false;
  }
  const float height = prop.high - prop.low;
  const float thin = NECK_THIN * prop.radius;
  const auto along = [&](const float3 &p) { return math::dot(p - prop.centre, prop.axis); };
  const auto around = [&](const float3 &p) {
    return math::length(p - prop.centre - prop.axis * along(p));
  };
  prop.neck = prop.low;
  for (const int f : mesh.tris.index_range()) {
    if (links.contains(s.ring[f])) {
      continue;
    }
    for (const int k : IndexRange(3)) {
      const float3 &p = mesh.positions[mesh.tris[f][k]];
      const float a = along(p), wide = around(p) - thin;
      if (wide <= 0.0f) {
        continue;
      }
      prop.neck = std::max(prop.neck, a);
      /* A cone gets wide on the way between its vertices. */
      for (const int j : {(k + 1) % 3, (k + 2) % 3}) {
        const float3 &q = mesh.positions[mesh.tris[f][j]];
        const float narrow = thin - around(q);
        if (narrow > 0.0f) {
          prop.neck = std::max(prop.neck, a + (along(q) - a) * wide / (wide + narrow));
        }
      }
    }
  }
  if (prop.high - prop.neck < NECK_LENGTH * height) {
    return false;
  }
  /* On a chain it hangs, flat below or not. */
  const int chain = std::count_if(s.loops.begin(), s.loops.end(), [&](const Loop &loop) {
    return links.contains(loop.ring) && along(loop.centre) > prop.neck;
  });
  if (chain >= LOOPS_MIN) {
    if (on_chain) {
      *on_chain = true;
    }
    return true;
  }
  double base = 0.0;
  const float floor = prop.low + FLOOR_BAND * height;
  for (const int3 &t : mesh.tris) {
    const float3 &a = mesh.positions[t.x], &b = mesh.positions[t.y], &c = mesh.positions[t.z];
    if (along(a) <= floor && along(b) <= floor && along(c) <= floor) {
      base += 0.5 * double(math::length(math::cross(b - a, c - a)));
    }
  }
  return base <= double(BASE_AREA) * M_PI * double(prop.radius) * double(prop.radius);
}

/**
 * What moves with the lower bone of a thing that hangs. Shells are rigid and go whole: with the
 * thin part when they are nowhere wide and their middle is above its end. The joint moves up to
 * where the last of them ends, there the rod or chain enters the body. A thing that is one piece
 * is cut at the end of the thin part, then this returns false.
 */
static bool split_at_neck(const Surface &s, PropShape &prop)
{
  const Span<float3> V = s.mesh.positions;
  const auto along = [&](const float3 &p) { return math::dot(p - prop.centre, prop.axis); };
  struct Shell {
    double sum = 0.0;
    int count = 0;
    float around = 0.0f;
  };
  Map<int, Shell> shells;
  for (const int i : V.index_range()) {
    Shell &shell = shells.lookup_or_add(s.shell[i], {});
    shell.sum += double(along(V[i]));
    shell.count++;
    shell.around = std::max(shell.around,
                            math::length(V[i] - prop.centre - prop.axis * along(V[i])));
  }
  Set<int> thin;
  for (const Loop &loop : s.loops) {
    if (off_axis(loop, prop) < ON_SURFACE * s.diagonal) {
      for (const int f : s.ring.index_range()) {
        if (s.ring[f] == loop.ring) {
          thin.add(s.shell[s.mesh.tris[f].x]);
          break;
        }
      }
    }
  }
  prop.body.reinitialize(V.size());
  bool any = false;
  float lowest = prop.high;
  for (const int i : V.index_range()) {
    const Shell &shell = shells.lookup(s.shell[i]);
    const bool upper = shell.sum / shell.count > double(prop.neck) &&
                       (shell.around <= NECK_THIN * prop.radius || thin.contains(s.shell[i]));
    prop.body[i] = !upper;
    any |= upper;
    lowest = upper ? std::min(lowest, along(V[i])) : lowest;
  }
  if (!any) {
    for (const int i : V.index_range()) {
      prop.body[i] = along(V[i]) <= prop.neck;
    }
    return false;
  }
  prop.neck = std::max(prop.neck, lowest);
  return true;
}

/** A hub in a rim, both about the axis, and nothing that stands off the plane of the rim. */
static bool is_wheel(const Surface &s, const PropShape &prop)
{
  const auto on_axis = [&](const Loop &loop) {
    return std::abs(math::dot(loop.normal, prop.axis)) > 0.99f &&
           off_axis(loop, prop) < ON_SURFACE * s.diagonal;
  };
  for (const Loop &rim : s.loops) {
    if (!on_axis(rim) || prop.high - prop.low > WHEEL_DEPTH * rim.radius) {
      continue;
    }
    for (const Loop &hub : s.loops) {
      if (hub.radius < rim.hole && on_axis(hub)) {
        return true;
      }
    }
  }
  return false;
}

/** Is the shape the same after one of these turns about `axis`? */
static bool is_round(const Surface &s,
                     const SurfaceBVH &bvh,
                     const float3 &axis,
                     const Span<int> orders)
{
  for (const int order : orders) {
    if (comes_back(s, bvh, turn_about(axis, 360.0f / order), SYMMETRIC_SHARE)) {
      return true;
    }
  }
  return false;
}

/** Shape Prop only: what the shape alone shows, with no loop to prove that it is a thing. */
static std::optional<PropShape> find_chosen_shape(const Surface &s,
                                                  const FunctionRef<const SurfaceBVH &()> bvh)
{
  const float3 up(0.0f, 0.0f, 1.0f);
  PropShape prop;
  prop.axis = up;
  prop.centre = s.centre;
  measure_along(s.mesh, prop);
  if (!(prop.radius > 0.0f) || !(prop.high > prop.low)) {
    return std::nullopt;
  }
  bool on_chain = false;
  if (hangs(s, prop, false, &on_chain) && (split_at_neck(s, prop) || on_chain) &&
      (on_chain || is_round(s, bvh(), up, {3, 4, 5, 6, 7, 8, 9, 10, 12})))
  {
    return prop;
  }
  /* A wheel stands: its axle is level. */
  for (const float3 &axis : s.axes) {
    if (std::abs(axis.z) > 0.1f) {
      continue;
    }
    prop.axis = math::normalize(float3(axis.x, axis.y, 0.0f));
    measure_along(s.mesh, prop);
    if (prop.high - prop.low <= WHEEL_DEPTH * prop.radius &&
        is_round(s, bvh(), prop.axis, {5, 6, 7, 8, 9, 10, 12}))
    {
      prop.wheel = true;
      return prop;
    }
  }
  return std::nullopt;
}

}  // namespace

std::optional<PropShape> find_prop(const TriMeshRef &mesh, const bool chosen)
{
  if (mesh.positions.is_empty() || mesh.tris.is_empty()) {
    return std::nullopt;
  }
  Surface s{mesh};
  /* First what nearly every mesh fails: it is fast, the turns are not. */
  find_rings(s);
  if (!(s.diagonal > 0.0f) || (!chosen && s.loops.size() < LOOPS_MIN)) {
    return std::nullopt;
  }
  /* Made when it is asked for: most things chosen as Prop show by their size alone that they
   * neither hang nor are a wheel, and it takes long for a dense mesh. */
  std::optional<SurfaceBVH> surface;
  const auto bvh = [&]() -> const SurfaceBVH & {
    if (!surface) {
      surface.emplace(mesh.positions, mesh.tris);
    }
    return *surface;
  };
  if (!s.loops.is_empty()) {
    keep_open_loops(s, bvh());
  }
  if ((!chosen && s.loops.size() < LOOPS_MIN) || !sample_surface(s)) {
    return std::nullopt;
  }

  /* Long and thin: a rope, a tail, a tentacle, a pole. */
  float sides[3];
  for (int i = 0; i < 3; i++) {
    float lo = 0.0f, hi = 0.0f;
    for (const float3 &p : mesh.positions) {
      const float d = math::dot(p - s.centre, s.axes[i]);
      lo = std::min(lo, d);
      hi = std::max(hi, d);
    }
    sides[i] = hi - lo;
  }
  std::sort(sides, sides + 3);
  if (sides[1] < LONG_THIN * sides[2]) {
    return std::nullopt;
  }

  const float3 up(0.0f, 0.0f, 1.0f);
  /* The principal axes are the axes of every symmetry the shape has. Up is tried too: where two
   * or three of them are equal, their directions are any. */
  const float3 candidates[4] = {up, s.axes[0], s.axes[1], s.axes[2]};
  for (const float3 &axis : candidates) {
    if (s.loops.size() < LOOPS_MIN) {
      break;
    }
    PropShape prop;
    /* Upright when it is nearly so: the axis of a symmetric mesh is exact up to rounding. */
    prop.axis = std::abs(axis.z) > 0.99f ? up : axis;
    prop.centre = s.centre;
    measure_along(mesh, prop);
    if (!(prop.radius > 0.0f) || !(prop.high > prop.low)) {
      continue;
    }
    prop.wheel = is_wheel(s, prop);
    if (!prop.wheel && !hangs(s, prop)) {
      /* Either end may be the one it hangs from: the mesh may lie or be upside down, an object
       * that is turned over is looked at in its own axes. What stands on a thin foot instead gets
       * the same two bones, from the foot up. */
      prop.axis = -prop.axis;
      measure_along(mesh, prop);
      if (!hangs(s, prop)) {
        continue;
      }
    }
    /* Three or more equal sides. */
    if (is_round(s, bvh(), prop.axis, {3, 4, 5, 6, 7, 8, 9, 10, 12})) {
      if (!prop.wheel) {
        split_at_neck(s, prop);
      }
      return prop;
    }
  }
  return chosen ? find_chosen_shape(s, bvh) : std::nullopt;
}

RigResult build_prop_rig(const AnalysisInput &input, const PropShape &prop, const bool split)
{
  RigResult R;
  R.method = "PIECES";
  R.symmetry_status = SymmetryStatus::Pieces;
  const auto at = [&](const float along) { return prop.centre + prop.axis * along; };
  const std::string name = input.object_names.is_empty() ? std::string("main") :
                                                           input.object_names.first();
  const auto bone =
      [&](const std::string &bone_name, const float3 &head, const float3 &tail, const int parent) {
        const float3 direction = math::normalize(tail - head);
        BoneSpec b;
        b.name = bone_name;
        b.head = head;
        b.tail = tail;
        b.radius_head = b.radius_tail = b.weight_radius_head = 0.5f * prop.radius;
        b.parent = parent;
        b.roll_axis = std::abs(direction.z) > 0.9f ? float3(0.0f, -1.0f, 0.0f) :
                                                     float3(0.0f, 0.0f, 1.0f);
        b.connect = parent >= 0;
        b.joint_head = parent >= 0 ? 1 : 0;
        b.joint_tail = parent >= 0 ? 2 : 1;
        b.group = parent >= 0 ? BoneGroup::Limbs : BoneGroup::Main;
        R.bones.append(std::move(b));
      };

  R.hangs = !prop.wheel;
  R.vertex_bone.resize(input.mesh.positions.size(), 0);
  if (prop.wheel) {
    /* The joint in the middle, so that it spins about its axle. The bone lies in the wheel and
     * points up, or to the front when the wheel lies flat. */
    const float3 up = std::abs(prop.axis.z) < 0.7f ? float3(0.0f, 0.0f, 1.0f) :
                                                     float3(0.0f, -1.0f, 0.0f);
    const float3 along = math::normalize(up - prop.axis * math::dot(up, prop.axis));
    bone(name, prop.centre, prop.centre + along * prop.radius, -1);
  }
  else if (split && prop.neck - prop.low > FLOOR_BAND * (prop.high - prop.low)) {
    /* From where it hangs down to the end of the thin part, and what hangs there. */
    bone(name, at(prop.high), at(prop.neck), -1);
    bone(name + ".001", at(prop.neck), at(prop.low), 0);
    for (const int i : input.mesh.positions.index_range()) {
      R.vertex_bone[i] = prop.body[i] ? 1 : 0;
    }
  }
  else {
    /* The joint it swings about is at the top. */
    bone(name, at(prop.high), at(prop.low), -1);
  }
  R.chains = R.bones.size();
  return R;
}

}  // namespace blender::ed::armature::from_mesh
