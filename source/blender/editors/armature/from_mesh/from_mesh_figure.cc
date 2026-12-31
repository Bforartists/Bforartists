/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373), models made of many objects (see `from_mesh_figure.hh`).
 *
 * Artists name objects in any language or not at all, so what is a body part is read from the
 * shapes. A figure is
 * - a trunk: a mesh that is its own mirror image, with some depth, and not the whole figure;
 * - on it pairs of limbs, two alike meshes on either side of the mirror plane (or one mesh that
 *   holds both, a pair of feet), and middle parts, their own mirror image (a head, a tail);
 * - two pairs, or one pair and a middle part. Less is as much a pot with two handles.
 * From there it grows: what hangs on a middle part in the same way, and what continues a limb.
 *
 * What is NOT a part, and how it is told:
 * - Clothes, hair, hats: their surface faces the part under them (#worn_on).
 * - Held things: much larger than the hand is thick (#carrier_depth), long and thin, or they do
 *   not meet the arm end to end. One alone has no mirror twin.
 * - Wheels: the same after a turn about their axle, and flat along it. The model is a vehicle.
 * - A flat trunk is the plate of a table or the seat of a chair, one with many meshes like it is
 *   a brick in a wall.
 * Doubt means no figure: a limb left out still follows as a prop, a sword or a shirt taken for a
 * body part gets bones of its own.
 *
 * Known limits: a bird, an airplane with a thick body and a rocket with fins are the same shape,
 * so are an armchair with a thick seat and an animal. The names can rule those out (see
 * `from_mesh_join.cc`). Parts in a row (a worm, a lamp) are no figure.
 *
 * Invariants:
 * - Nothing depends on the world axes: all directions come from the meshes.
 * - Deterministic: the surface samples are a fixed sequence, no random numbers, no threads.
 */

#include <algorithm>
#include <cmath>

#include "BLI_bounds.hh"
#include "BLI_map.hh"
#include "BLI_math_matrix.hh"
#include "BLI_math_rotation.hh"
#include "BLI_math_solvers.hh"
#include "BLI_math_vector.hh"

#include "from_mesh_figure.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/* Measured on the 145 multi-object units of the CC0 and the smart parts test sets and on 38
 * generated figures and pieces of furniture. Lengths are shares of the size of all parts, or of
 * the part itself where the comment says so. */

/** Surface samples per part. */
constexpr int SAMPLES = 200;
/** More objects than this are a scene. */
constexpr int MAX_PARTS = 160;
/** Smaller meshes are details, they follow. */
constexpr float DETAIL_SIZE = 0.03f;
/** Parts that touch are at most this far apart. */
constexpr float TOUCH_GAP = 0.02f;

/** Two limbs are alike: difference of area and size. */
constexpr float ALIKE_AREA = 0.25f, ALIKE_SIZE = 0.15f;
/** Their distances from the mirror plane differ by at most this share, and one may be this far
 * ahead of the other (a stride). */
constexpr float PAIR_OFFSET = 0.25f, PAIR_STRIDE = 0.4f;
constexpr float PAIR_DISTANCE = 0.02f;
/** A mirrored sample is on the surface again within this share of the part ... */
constexpr float MIRROR_REACH = 0.05f;
/** ... for this share of the samples of a trunk, and of a middle part. */
constexpr float MIRROR_TRUNK = 0.85f, MIRROR_MIDDLE = 0.75f;
/** The middle of a middle part is this near the plane. */
constexpr float MIDDLE_DISTANCE = 0.03f;
/** With this many meshes like it no mesh is a trunk: bricks, tiles, the steps of a stair. */
constexpr int MANY_TWINS = 4;
/** At most this many pairs of a trunk are asked for the mirror plane. */
constexpr int MAX_PLANE_PAIRS = 24;

/** The two sides of a gap between a garment and the skin, as a share of the garment. */
constexpr float WORN_REACH = 0.12f;
/** Faces the other part with this share of its surface: a garment. A cap rests on a part of the
 * head only, so a middle part may do so less. A small one (a neck between two parts) more. */
constexpr float WORN_SHARE = 0.45f, WORN_SHARE_MIDDLE = 0.25f, SMALL_MIDDLE = 0.35f;
/** Lies on the other part with this share of its surface, within this share of its size. */
constexpr float FLAT_SHARE = 0.4f, FLAT_REACH = 0.03f;
/** A limb is no longer than this many times the depth of what carries it. A thing in a hand is. */
constexpr float MAX_LIMB_LENGTH = 5.0f;
/** A pair of panels as large as the model (the wings of a gate) is no pair of limbs. */
constexpr float LIMB_SIZE_MAX = 0.72f;
/** Smaller fittings (the handles of a chest), as a share of the surface of the trunk. */
constexpr float LIMB_AREA_MIN = 0.01f;
/** What continues a limb touches it this near to one end, or is at least this deep and no longer
 * than this against it (a foot under a leg); thinner is a blade or a stick. */
constexpr float END_SHARE = 0.16f;
constexpr float DEEP_LIMB = 0.25f, LONGER_LIMB = 1.3f, STICK = 0.15f;

/** A wheel: flat along its axle, and back on its surface after a turn. */
constexpr float WHEEL_DEPTH = 0.8f, WHEEL_REACH = 0.07f, WHEEL_SHARE = 0.9f;
/** The trunk is flatter than this: a plate. */
constexpr float PLATE = 0.2f;
/** The trunk alone is already the whole model, the others are details on it. */
constexpr float WHOLE_MODEL = 0.95f;

/** The middle of the points, the farthest one from there, the farthest one from that. */
float spread(const Span<float3> points)
{
  if (points.is_empty()) {
    return 0.0f;
  }
  double3 sum(0.0);
  for (const float3 &p : points) {
    sum += double3(p);
  }
  float3 from = float3(sum / double(points.size()));
  float distance = 0.0f;
  for ([[maybe_unused]] const int pass : IndexRange(3)) {
    float3 to = from;
    distance = 0.0f;
    for (const float3 &p : points) {
      const float d = math::distance(p, from);
      if (d > distance) {
        distance = d;
        to = p;
      }
    }
    from = to;
  }
  return distance;
}

float extent(const Span<float3> points, const float3 &axis)
{
  float low = FLT_MAX, high = -FLT_MAX;
  for (const float3 &p : points) {
    const float d = math::dot(p, axis);
    low = std::min(low, d);
    high = std::max(high, d);
  }
  return high - low;
}

/** Area, middle, principal axes and samples of \a s from its points and triangles. */
void measure_surface(PartSurface &s)
{
  Array<double> area_to(s.tris.size());
  double total = 0.0;
  double3 first(0.0);
  double second[3][3] = {};
  for (const int f : s.tris.index_range()) {
    const double3 a(s.points[s.tris[f].x]), b(s.points[s.tris[f].y]), c(s.points[s.tris[f].z]);
    const double area = 0.5 * math::length(math::cross(b - a, c - a));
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
    return;
  }
  s.area = float(total);
  const double3 mean = first / total;
  s.centre = float3(mean);
  float covariance[3][3], values[3], vectors[3][3];
  const double unit = std::max(double(s.size) * double(s.size), 1e-30);
  for (int i = 0; i < 3; i++) {
    for (int j = 0; j < 3; j++) {
      covariance[i][j] = float((second[i][j] / total - mean[i] * mean[j]) / unit);
    }
  }
  if (BLI_eigen_solve_selfadjoint_m3(covariance, values, vectors)) {
    for (const int i : IndexRange(3)) {
      s.axes[i] = math::normalize(float3(vectors[i]));
    }
  }
  /* One point per equal share of the area, inside its triangle by a fixed sequence. */
  for (const int k : IndexRange(SAMPLES)) {
    const double at = total * (k + 0.5) / SAMPLES;
    const int f = std::min<int>(std::lower_bound(area_to.begin(), area_to.end(), at) -
                                    area_to.begin(),
                                int(area_to.size()) - 1);
    const int3 &t = s.tris[f];
    const float3 a = s.points[t.x], ab = s.points[t.y] - a, ac = s.points[t.z] - a;
    float u = float(std::fmod(k * 0.7548776662, 1.0)), v = float(std::fmod(k * 0.5698402909, 1.0));
    if (u + v > 1.0f) {
      u = 1.0f - u;
      v = 1.0f - v;
    }
    s.samples.append(a + ab * u + ac * v);
    s.normals.append(math::normalize(math::cross(ab, ac)));
  }
  float depth = FLT_MAX;
  for (const float3 &axis : s.axes) {
    depth = std::min(depth, extent(s.samples, axis));
  }
  s.thinness = depth / std::max(s.size, 1e-20f);
  s.bvh = std::make_unique<SurfaceBVH>(s.points, s.tris);
}

/** The share of \a points within \a reach of the surface of \a on. */
float share_near(const Span<float3> points, const PartSurface &on, const float reach)
{
  int near = 0;
  for (const float3 &p : points) {
    near += on.bvh->nearest(p, reach).tri >= 0;
  }
  return points.is_empty() ? 0.0f : float(near) / points.size();
}

/**
 * The share of the surface of \a s that has \a under close under it, or that faces the middle of
 * \a under closely (the inner side of a garment that has a thickness). The skin under a garment
 * faces it too, but away from its middle.
 */
float worn_on(const PartSurface &s, const PartSurface &under)
{
  const float reach = WORN_REACH * s.size;
  int count = 0;
  for (const int i : s.samples.index_range()) {
    const float3 &n = s.normals[i];
    const float3 above = s.samples[i] + n * (1e-4f * s.size);
    const float3 below = s.samples[i] - n * (1e-4f * s.size);
    if (math::dot(s.samples[i] - under.centre, n) < 0.0f &&
        under.bvh->ray_cast(above, n, reach).tri >= 0)
    {
      count++;
      continue;
    }
    const SurfaceBVH::Hit skin = under.bvh->ray_cast(below, -n, reach);
    count += skin.tri >= 0 && s.bvh->ray_cast(below, -n, skin.distance).tri < 0;
  }
  return float(count) / s.samples.size();
}

struct Plane {
  float3 normal, point;
  float distance(const float3 &p) const
  {
    return math::dot(p - point, normal);
  }
  float3 mirror(const float3 &p) const
  {
    return p - normal * (2.0f * this->distance(p));
  }
};

/** Is \a s its own mirror image for \a share of its samples? */
bool is_mirrored(const PartSurface &s, const Plane &plane, const float share)
{
  Vector<float3> moved;
  for (const float3 &p : s.samples) {
    moved.append(plane.mirror(p));
  }
  return share_near(moved, s, MIRROR_REACH * s.size) >= share;
}

/** Is the half of \a s on one side of the plane, or all of it, a wheel with an axle along the
 * normal of the plane? */
bool is_wheel(const PartSurface &s, const Plane &plane, const bool half)
{
  Vector<float3> points;
  float3 centre(0.0f);
  for (const float3 &p : s.samples) {
    if (!half || plane.distance(p) > 0.0f) {
      points.append(p);
      centre += p;
    }
  }
  if (points.size() < SAMPLES / 10) {
    return false;
  }
  centre = half ? centre / float(points.size()) : s.centre;
  float radius = 0.0f;
  for (const float3 &p : points) {
    const float3 d = p - centre;
    radius = std::max(radius, math::length(d - plane.normal * math::dot(d, plane.normal)));
  }
  if (extent(points, plane.normal) > WHEEL_DEPTH * 2.0f * radius) {
    return false;
  }
  /* No turn is a multiple of another one or of a square's or a hexagon's. */
  for (const float degrees : {50.0f, 75.0f, 110.0f}) {
    const float3x3 turn = math::from_rotation<float3x3>(
        math::AxisAngle(plane.normal, math::AngleRadian::from_degree(degrees)));
    Vector<float3> moved;
    for (const float3 &p : points) {
      moved.append(centre + turn * (p - centre));
    }
    if (share_near(moved, s, WHEEL_REACH * 2.0f * radius) < WHEEL_SHARE) {
      return false;
    }
  }
  return true;
}

/** One trunk with one mirror plane and what hangs on it. */
struct Found {
  int trunk = -1;
  Plane plane;
  /** Both ends of a pair are the same index for a mesh that holds both. */
  Vector<int2> pairs;
  Vector<int> middle;
  bool wheels = false;
};

/** The parts with the relations between them, measured when they are asked for. */
class Finder {
 public:
  Finder(const Span<PartSurface> parts, const Span<int> candidates) : parts_(parts)
  {
    total_ = size_of_parts(parts, candidates);
    for (const int i : candidates) {
      if (parts[i].bvh && parts[i].size >= DETAIL_SIZE * total_) {
        large_.append(i);
      }
    }
    for (const int a : large_.index_range()) {
      for (const int b : IndexRange(a)) {
        if (alike(large_[b], large_[a])) {
          twins_.append(int2(large_[b], large_[a]));
        }
      }
    }
  }

  Figure find();

 private:
  bool alike(int a, int b) const;
  bool touch(int a, int b);
  float worn_share(int a, int b);
  bool is_garment(int a, int b);
  float carrier_depth(int a, int carrier) const;
  float end_distance(int a, int carrier) const;
  bool is_pair(const Plane &plane, int2 pair) const;
  bool is_middle(const Plane &plane, int a) const;
  bool rests(int a, int carrier);
  bool hangs_on_trunk(int a, int carrier);
  bool continues_limb(int a, int carrier);
  bool is_middle_of(int a, int carrier);
  Vector<int2> by_stride(Span<int2> pairs, const Plane &plane) const;
  Found look(int trunk, const Plane &plane, Span<int> around, Span<int2> pairs);
  Found best_trunk();
  Vector<int> grow(const Found &found);

  Span<PartSurface> parts_;
  float total_ = 0.0f;
  Vector<int> large_;
  /** Meshes that are alike, each two once. */
  Vector<int2> twins_;
  Map<int2, bool> touch_;
  Map<int2, float> worn_;
};

bool Finder::alike(const int a, const int b) const
{
  const PartSurface &s = parts_[a], &t = parts_[b];
  return std::abs(s.area - t.area) <= ALIKE_AREA * std::max(s.area, t.area) &&
         std::abs(s.size - t.size) <= ALIKE_SIZE * std::max(s.size, t.size);
}

bool Finder::touch(const int a, const int b)
{
  return touch_.lookup_or_add_cb(int2(std::min(a, b), std::max(a, b)), [&]() {
    return parts_touch(parts_[a], parts_[b], TOUCH_GAP * total_);
  });
}

float Finder::worn_share(const int a, const int b)
{
  return worn_.lookup_or_add_cb(int2(a, b), [&]() { return worn_on(parts_[a], parts_[b]); });
}

bool Finder::is_garment(const int a, const int b)
{
  return this->worn_share(a, b) >= WORN_SHARE;
}

/** How deep the carrier is under the place where \a a touches it, as a share of the size of \a a.
 */
float Finder::carrier_depth(const int a, const int carrier) const
{
  const PartSurface &s = parts_[a], &c = parts_[carrier];
  Vector<std::pair<float, int>> nearest;
  for (const int i : c.samples.index_range()) {
    nearest.append({s.bvh->nearest(c.samples[i]).distance, i});
  }
  /* The few nearest samples, and of them one of the deeper ones: a sleeve or an open neck has an
   * inner wall that a ray may meet first. */
  constexpr int COUNT = 9, DEEP = 7;
  std::sort(nearest.begin(), nearest.end());
  Vector<float> depth;
  for (const std::pair<float, int> &entry : nearest.as_span().take_front(COUNT)) {
    const int i = entry.second;
    const SurfaceBVH::Hit hit = c.bvh->ray_cast(c.samples[i] - c.normals[i] * (1e-4f * c.size),
                                                -c.normals[i]);
    depth.append(hit.tri >= 0 ? hit.distance : 0.0f);
  }
  std::sort(depth.begin(), depth.end());
  return depth[std::min<int>(DEEP, depth.size() - 1)] / s.size;
}

/** How far from its nearer end \a a touches the carrier, as a share of its length. */
float Finder::end_distance(const int a, const int carrier) const
{
  const PartSurface &s = parts_[a], &c = parts_[carrier];
  Vector<float> gap;
  float smallest = FLT_MAX, low = FLT_MAX, high = -FLT_MAX;
  for (const float3 &p : s.samples) {
    gap.append(c.bvh->nearest(p).distance);
    smallest = std::min(smallest, gap.last());
    low = std::min(low, math::dot(p, s.axes[2]));
    high = std::max(high, math::dot(p, s.axes[2]));
  }
  const float contact = std::max(FLAT_REACH * s.size, 1.3f * smallest);
  double sum = 0.0;
  int count = 0;
  for (const int i : s.samples.index_range()) {
    if (gap[i] <= contact) {
      sum += math::dot(s.samples[i], s.axes[2]);
      count++;
    }
  }
  const float at = (float(sum / std::max(count, 1)) - low) / std::max(high - low, 1e-20f);
  return std::min(at, 1.0f - at);
}

bool Finder::is_pair(const Plane &plane, const int2 pair) const
{
  const float3 between = parts_[pair.x].centre - parts_[pair.y].centre;
  const float a = plane.distance(parts_[pair.x].centre), b = plane.distance(parts_[pair.y].centre);
  const float farther = std::max(std::abs(a), std::abs(b));
  return a * b < 0.0f && std::abs(std::abs(a) - std::abs(b)) <= PAIR_OFFSET * farther &&
         std::min(std::abs(a), std::abs(b)) >= PAIR_DISTANCE * total_ &&
         math::length(between - plane.normal * math::dot(between, plane.normal)) <=
             PAIR_STRIDE * total_;
}

bool Finder::is_middle(const Plane &plane, const int a) const
{
  return std::abs(plane.distance(parts_[a].centre)) <= MIDDLE_DISTANCE * total_ &&
         is_mirrored(parts_[a], plane, MIRROR_MIDDLE);
}

/** Meets the carrier with a small part of its surface, and is no garment on it. */
bool Finder::rests(const int a, const int carrier)
{
  return !this->is_garment(a, carrier) &&
         share_near(parts_[a].samples, parts_[carrier], FLAT_REACH * parts_[a].size) < FLAT_SHARE;
}

bool Finder::hangs_on_trunk(const int a, const int carrier)
{
  return this->rests(a, carrier) && this->carrier_depth(a, carrier) >= 1.0f / MAX_LIMB_LENGTH;
}

bool Finder::continues_limb(const int a, const int carrier)
{
  const PartSurface &s = parts_[a];
  return s.thinness >= STICK && this->rests(a, carrier) &&
         (this->end_distance(a, carrier) <= END_SHARE ||
          (s.thinness >= DEEP_LIMB && s.size <= LONGER_LIMB * parts_[carrier].size));
}

bool Finder::is_middle_of(const int a, const int carrier)
{
  const bool small = parts_[a].size < SMALL_MIDDLE * parts_[carrier].size;
  return this->rests(a, carrier) && (small || this->worn_share(a, carrier) < WORN_SHARE_MIDDLE);
}

/** The \a pairs that \a plane mirrors, the ones least ahead of each other first. */
Vector<int2> Finder::by_stride(const Span<int2> pairs, const Plane &plane) const
{
  Vector<std::pair<float, int2>> sorted;
  for (const int2 &pair : pairs) {
    if (this->is_pair(plane, pair)) {
      const float3 between = parts_[pair.x].centre - parts_[pair.y].centre;
      sorted.append(
          {math::length(between - plane.normal * math::dot(between, plane.normal)), pair});
    }
  }
  std::stable_sort(sorted.begin(), sorted.end(), [](const auto &a, const auto &b) {
    return a.first < b.first;
  });
  Vector<int2> out;
  for (const std::pair<float, int2> &entry : sorted) {
    out.append(entry.second);
  }
  return out;
}

/** What hangs on \a trunk with this mirror plane. \a around are the meshes that touch it. */
Found Finder::look(const int trunk,
                   const Plane &plane,
                   const Span<int> around,
                   const Span<int2> pairs)
{
  Found out;
  out.trunk = trunk;
  out.plane = plane;
  const float smallest = LIMB_AREA_MIN * parts_[trunk].area;
  Vector<int> used;
  for (const int2 &pair : this->by_stride(pairs, plane)) {
    if (used.contains(pair.x) || used.contains(pair.y)) {
      continue;
    }
    used.extend({pair.x, pair.y});
    if (parts_[pair.x].size > LIMB_SIZE_MAX * total_ || parts_[pair.x].area < smallest) {
      continue;
    }
    out.wheels |= is_wheel(parts_[pair.x], plane, false) && is_wheel(parts_[pair.y], plane, false);
    if (this->hangs_on_trunk(pair.x, trunk) && this->hangs_on_trunk(pair.y, trunk)) {
      out.pairs.append(pair);
    }
  }
  for (const int i : around) {
    if (used.contains(i) || !this->is_middle(plane, i)) {
      continue;
    }
    float gap = FLT_MAX;
    for (const float3 &p : parts_[i].samples) {
      gap = std::min(gap, std::abs(plane.distance(p)));
    }
    /* Nothing of it near the plane: both limbs in one mesh. */
    if (gap >= PAIR_DISTANCE * total_) {
      if (parts_[i].area >= 2.0f * smallest) {
        out.wheels |= is_wheel(parts_[i], plane, true);
        if (this->hangs_on_trunk(i, trunk)) {
          out.pairs.append(int2(i));
        }
      }
    }
    else if (this->is_middle_of(i, trunk)) {
      out.middle.append(i);
    }
  }
  return out;
}

/** The trunk and the mirror plane with the most pairs on it, then the most middle parts. */
Found Finder::best_trunk()
{
  Found best;
  for (const int trunk : large_) {
    const PartSurface &t = parts_[trunk];
    if (std::count_if(twins_.begin(),
                      twins_.end(),
                      [&](const int2 &pair) { return pair.x == trunk || pair.y == trunk; }) >=
        MANY_TWINS)
    {
      continue;
    }
    Vector<int> around;
    for (const int i : large_) {
      if (i != trunk && this->touch(i, trunk)) {
        around.append(i);
      }
    }
    Vector<int2> pairs;
    for (const int2 &pair : twins_) {
      if (around.contains(pair.x) && around.contains(pair.y)) {
        pairs.append(pair);
      }
    }
    if (around.size() < 2) {
      continue;
    }
    /* The plane goes through the middle of the trunk. Its normal is an axis of the trunk, or
     * points from one limb to its twin; in a stride that is right only across the axes. */
    Vector<float3> normals(Span<float3>(t.axes, 3));
    for (const int2 &pair : pairs.as_span().take_front(MAX_PLANE_PAIRS)) {
      const float3 between = parts_[pair.x].centre - parts_[pair.y].centre;
      normals.append(between);
      for (const float3 &axis : t.axes) {
        normals.append(between - axis * math::dot(between, axis));
      }
    }
    for (const float3 &direction : normals) {
      if (math::length(direction) < 0.05f * total_) {
        continue;
      }
      const Plane plane = {math::normalize(direction), t.centre};
      if (!is_mirrored(t, plane, MIRROR_TRUNK)) {
        continue;
      }
      Found found = this->look(trunk, plane, around, pairs);
      if (best.trunk < 0 || found.pairs.size() > best.pairs.size() ||
          (found.pairs.size() == best.pairs.size() && found.middle.size() > best.middle.size()))
      {
        best = std::move(found);
      }
    }
  }
  return best;
}

/** All parts of the figure: from the trunk on, whatever hangs on them. */
Vector<int> Finder::grow(const Found &found)
{
  Vector<int> middle = {found.trunk}, limbs;
  middle.extend(found.middle);
  for (const int2 &pair : found.pairs) {
    limbs.append(pair.x);
    limbs.append_non_duplicates(pair.y);
  }
  auto holds = [&](const int a) {
    return std::any_of(middle.begin(),
                       middle.end(),
                       [&](const int m) { return this->touch(a, m) && hangs_on_trunk(a, m); }) ||
           std::any_of(limbs.begin(), limbs.end(), [&](const int m) {
             return this->touch(a, m) && continues_limb(a, m);
           });
  };
  const Vector<int2> pairs = this->by_stride(twins_, found.plane);
  for (bool grown = true; grown;) {
    grown = false;
    for (const int2 &pair : pairs) {
      const bool taken = limbs.contains(pair.x) || limbs.contains(pair.y) ||
                         middle.contains(pair.x) || middle.contains(pair.y);
      if (!taken && holds(pair.x) && holds(pair.y)) {
        limbs.extend({pair.x, pair.y});
        grown = true;
      }
    }
    for (const int i : large_) {
      if (middle.contains(i) || limbs.contains(i) || !this->is_middle(found.plane, i)) {
        continue;
      }
      int touched = 0, carried = 0;
      for (const int m : middle) {
        if (this->touch(i, m)) {
          touched++;
          carried += this->is_middle_of(i, m);
        }
      }
      if (touched > 0 && carried == touched) {
        middle.append(i);
        grown = true;
      }
    }
  }
  middle.extend(limbs);
  /* A shirt may hang on the hips as a limb does, and is worn by the chest. */
  Vector<int> members;
  for (const int i : middle) {
    if (!std::any_of(large_.begin(),
                     large_.end(),
                     [&](const int other) {
                       return other != i && this->touch(i, other) && this->is_garment(i, other);
                     }))
    {
      members.append(i);
    }
  }
  return members;
}

Figure Finder::find()
{
  constexpr int FEWEST_PARTS = 3;
  Figure out;
  if (large_.size() < FEWEST_PARTS || large_.size() > MAX_PARTS) {
    return out;
  }
  const Found found = this->best_trunk();
  if (found.pairs.size() < 2 && !(found.pairs.size() == 1 && !found.middle.is_empty())) {
    return out;
  }
  const PartSurface &trunk = parts_[found.trunk];
  if (found.wheels || trunk.thinness < PLATE) {
    out.made_thing = true;
    out.members = {found.trunk};
    out.members.extend(found.middle);
    for (const int2 &pair : found.pairs) {
      out.members.extend({pair.x, pair.y});
    }
    return out;
  }
  if (trunk.size > WHOLE_MODEL * total_) {
    return out;
  }
  Vector<int> members = this->grow(found);
  if (members.size() >= FEWEST_PARTS && members.contains(found.trunk)) {
    out.members = std::move(members);
  }
  return out;
}

}  // namespace

Vector<PartSurface> measure_parts(const Span<const FollowShape *> shapes)
{
  Bounds<float3> all = {float3(FLT_MAX), float3(-FLT_MAX)};
  for (const FollowShape *shape : shapes) {
    for (const float3 &p : shape->points) {
      all.min = math::min(all.min, p);
      all.max = math::max(all.max, p);
    }
  }
  /* A model far from the origin, tiny or huge is measured like any other. */
  const float3 middle = math::midpoint(all.min, all.max);
  const float size = math::distance(all.min, all.max);
  Vector<PartSurface> out;
  out.reserve(shapes.size());
  for (const FollowShape *shape : shapes) {
    PartSurface s;
    if (!shape->tris.is_empty() && size > 0.0f) {
      for (const float3 &p : shape->points) {
        s.points.append((p - middle) / size);
      }
      s.tris.extend(shape->tris);
      s.box = *bounds::min_max(s.points.as_span());
      s.size = spread(s.points);
      measure_surface(s);
    }
    out.append(std::move(s));
  }
  return out;
}

bool parts_touch(const PartSurface &a, const PartSurface &b, const float gap)
{
  if (!a.bvh || !b.bvh) {
    return false;
  }
  for (const int k : IndexRange(3)) {
    if (a.box.min[k] > b.box.max[k] + gap || b.box.min[k] > a.box.max[k] + gap) {
      return false;
    }
  }
  const auto reaches = [&](const PartSurface &from, const PartSurface &to) {
    return std::any_of(from.samples.begin(), from.samples.end(), [&](const float3 &p) {
      return to.bvh->nearest(p, gap).tri >= 0;
    });
  };
  return reaches(a, b) || reaches(b, a);
}

float worn_share(const PartSurface &a, const PartSurface &b)
{
  return a.bvh && b.bvh ? worn_on(a, b) : 0.0f;
}

float size_of_parts(const Span<PartSurface> parts, const Span<int> members)
{
  Vector<float3> points;
  for (const int i : members) {
    points.extend(parts[i].samples);
  }
  return spread(points);
}

Figure find_figure(const Span<PartSurface> parts, const Span<int> candidates)
{
  return Finder(parts, candidates).find();
}

}  // namespace blender::ed::armature::from_mesh
