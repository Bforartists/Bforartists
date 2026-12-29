/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373), few bones for props. A chandelier, a barrel or a table needs a
 * bone to move and swing it and one per part that really moves, not a skeleton.
 *
 * Telling a thing from a body is only safe one way: a body treated as a thing loses its rig, a
 * thing treated as a body only keeps too many bones. So a mesh is a thing only with evidence that
 * bodies do not give, and everything else keeps the rig it had:
 *
 * - Bodies have at most one mirror plane (left and right). Head and tail, belly and back differ.
 * - So a shape that comes back onto itself after a third of a turn or less (three or more equal
 *   sides) is made, or it is a radial animal or a flower. Those are smooth, made things have hard
 *   corners: both are asked for.
 * - A shape with two upright mirror planes can be a flat or simple figure (a mannequin, a
 *   snowman). It is a thing only when it also has hard corners and stands on three or more
 *   separate feet, which no upright figure does.
 * - A shape that comes back onto itself after any turn at all is turned on a lathe: it has no
 *   limbs.
 * - A long thin shape may be a rope, a tail or a tentacle and is never taken.
 *
 * The caller also leaves every rig with a recognized hand, foot, head, mouth or figure of blocks.
 */

#include <algorithm>
#include <cmath>
#include <numeric>

#include "BLI_array.hh"
#include "BLI_disjoint_set.hh"
#include "BLI_math_matrix.hh"
#include "BLI_math_rotation.hh"
#include "BLI_math_solvers.hh"
#include "BLI_math_vector.hh"

#include "from_mesh.hh"
#include "from_mesh_prop.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/** Points spread over the surface that the symmetry tests move. */
constexpr int SAMPLES = 4000;
/** A moved point is back on the surface within this share of the box diagonal. */
constexpr float ON_SURFACE = 0.01f;
/** Share of the points that must come back: all but a detail (a handle knob, a label). */
constexpr float SYMMETRIC_SHARE = 0.98f;
/** For any turn at all, where small eyes of a round character must be enough to say no. */
constexpr float LATHE_SHARE = 0.99f;
/** Turns that no small number of equal sides explains (degrees): a shape that survives both is
 * the same all around. */
constexpr float LATHE_TURNS[2] = {37.0f, 101.0f};
/** A hard corner: faces that meet at more than this (degrees between their planes). */
constexpr float HARD_CORNER = 50.0f;
/** Faces that meet at less than this are one surface, not an edge of the shape (degrees). */
constexpr float BEND_MIN = 2.0f;
/** A made thing: this share of the length of its bending edges are hard corners. Smooth animals
 * have only the few at the ends of claws, teeth or capped tubes. */
constexpr float MADE_CORNER_SHARE = 0.1f;
/** Longest side of the shape against the next one: below this it is long and thin. */
constexpr float LONG_THIN = 0.2f;
/** Feet: the lowest part of the height that counts as touching the floor. */
constexpr float FLOOR_BAND = 0.02f;
/** Hanging: thinner than this share of the widest radius, over at least this share of the
 * height, and no flat base that would carry it (share of the widest disc). */
constexpr float NECK_THIN = 0.2f, NECK_LENGTH = 0.2f, BASE_AREA = 0.1f;

struct Surface {
  const TriMeshRef &mesh;
  float3 centre = float3(0.0f);
  float diagonal = 0.0f;
  /** Principal axes of the surface, unit. */
  float3 axes[3];
  Vector<float3> samples;
};

/** The middle, the principal axes and evenly spread points of the surface. */
static bool sample_surface(Surface &s)
{
  const Span<float3> V = s.mesh.positions;
  float3 lo = V[0], hi = V[0];
  for (const float3 &p : V) {
    lo = math::min(lo, p);
    hi = math::max(hi, p);
  }
  s.diagonal = math::distance(lo, hi);
  const double3 middle = double3(lo + hi) * 0.5;
  Array<double> area_to(s.mesh.tris.size());
  double total = 0.0;
  double3 first(0.0);
  double second[3][3] = {};
  for (const int f : s.mesh.tris.index_range()) {
    const int3 &t = s.mesh.tris[f];
    const double3 a = double3(V[t.x]) - middle, b = double3(V[t.y]) - middle,
                  c = double3(V[t.z]) - middle;
    const double area = 0.5 * math::length(math::cross(b - a, c - a));
    const double3 sum = a + b + c;
    total += area;
    area_to[f] = total;
    first += sum * (area / 3.0);
    /* The exact second moments of a triangle. */
    for (int i = 0; i < 3; i++) {
      for (int j = 0; j < 3; j++) {
        second[i][j] += area / 12.0 *
                        (a[i] * a[j] + b[i] * b[j] + c[i] * c[j] + sum[i] * sum[j]);
      }
    }
  }
  if (!(total > 0.0) || !(s.diagonal > 0.0f)) {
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

/** Share of the length of the bending edges that are hard corners. */
static float hard_corner_share(const TriMeshRef &mesh)
{
  struct Side {
    int a, b, face;
  };
  Vector<Side> sides;
  sides.reserve(mesh.tris.size() * 3);
  Array<float3> normals(mesh.tris.size());
  for (const int f : mesh.tris.index_range()) {
    const int3 &t = mesh.tris[f];
    normals[f] = math::normalize(math::cross(mesh.positions[t.y] - mesh.positions[t.x],
                                             mesh.positions[t.z] - mesh.positions[t.x]));
    for (const int k : IndexRange(3)) {
      const int a = t[k], b = t[(k + 1) % 3];
      sides.append({std::min(a, b), std::max(a, b), f});
    }
  }
  std::stable_sort(sides.begin(), sides.end(), [](const Side &x, const Side &y) {
    return x.a != y.a ? x.a < y.a : x.b < y.b;
  });
  double bent = 0.0, hard = 0.0;
  for (const int i : IndexRange(std::max<int64_t>(sides.size() - 1, 0))) {
    if (sides[i].a != sides[i + 1].a || sides[i].b != sides[i + 1].b) {
      continue;
    }
    /* The absolute value: a face whose winding is turned around is not a corner. */
    const float cosine = std::min(
        std::abs(math::dot(normals[sides[i].face], normals[sides[i + 1].face])), 1.0f);
    const float angle = std::acos(cosine) * float(180.0 / M_PI);
    if (angle <= BEND_MIN) {
      continue;
    }
    const double length = math::distance(mesh.positions[sides[i].a],
                                         mesh.positions[sides[i].b]);
    bent += length;
    hard += angle > HARD_CORNER ? length : 0.0;
  }
  return bent > 0.0 ? float(hard / bent) : 0.0f;
}

/** Separate places where the shape touches the floor. */
static int feet_on_floor(const TriMeshRef &mesh)
{
  float bottom = mesh.positions[0].z, top = bottom;
  for (const float3 &p : mesh.positions) {
    bottom = std::min(bottom, p.z);
    top = std::max(top, p.z);
  }
  const float floor = bottom + FLOOR_BAND * (top - bottom);
  DisjointSet<int> sets(mesh.positions.size());
  Array<bool> on_floor(mesh.positions.size(), false);
  for (const int3 &t : mesh.tris) {
    for (const int k : IndexRange(3)) {
      const int a = t[k], b = t[(k + 1) % 3];
      if (mesh.positions[a].z <= floor) {
        on_floor[a] = true;
        if (mesh.positions[b].z <= floor) {
          sets.join(a, b);
        }
      }
    }
  }
  Vector<int> feet;
  for (const int i : mesh.positions.index_range()) {
    if (on_floor[i]) {
      feet.append_non_duplicates(sets.find_root(i));
      if (feet.size() >= 3) {
        break;
      }
    }
  }
  return int(feet.size());
}

/** The height the thin part at the top of an upright thing ends at, if it hangs. */
static std::optional<float> hanging_neck(const TriMeshRef &mesh, const PropShape &prop)
{
  const float height = prop.high - prop.low;
  const float thin = NECK_THIN * prop.radius;
  float neck = prop.low;
  for (const float3 &p : mesh.positions) {
    const float3 q = p - prop.centre;
    if (math::length(float2(q.x, q.y)) > thin) {
      neck = std::max(neck, q.z);
    }
  }
  /* Vertices alone miss a wide face between two thin rings; good enough for a chain or cord. */
  if (prop.high - neck < NECK_LENGTH * height) {
    return std::nullopt;
  }
  double base = 0.0;
  const float floor = prop.low + FLOOR_BAND * height + prop.centre.z;
  for (const int3 &t : mesh.tris) {
    const float3 &a = mesh.positions[t.x], &b = mesh.positions[t.y], &c = mesh.positions[t.z];
    if (a.z <= floor && b.z <= floor && c.z <= floor) {
      base += 0.5 * double(math::length(math::cross(b - a, c - a)));
    }
  }
  if (base > double(BASE_AREA) * M_PI * double(prop.radius) * double(prop.radius)) {
    return std::nullopt;
  }
  return neck;
}

}  // namespace

std::optional<PropShape> find_prop(const TriMeshRef &mesh)
{
  if (mesh.positions.is_empty() || mesh.tris.is_empty()) {
    return std::nullopt;
  }
  Surface s{mesh};
  if (!sample_surface(s)) {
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

  const SurfaceBVH bvh(mesh.positions, mesh.tris);
  const float3 up(0.0f, 0.0f, 1.0f);
  /* The principal axes are the axes of every symmetry the shape has. Up is tried too: where two
   * or three of them are equal, their directions are any. */
  const float3 candidates[4] = {s.axes[0], s.axes[1], s.axes[2], up};
  std::optional<float3> axis;

  /* Turned on a lathe. */
  for (const float3 &a : candidates) {
    if (comes_back(s, bvh, turn_about(a, LATHE_TURNS[0]), LATHE_SHARE) &&
        comes_back(s, bvh, turn_about(a, LATHE_TURNS[1]), LATHE_SHARE))
    {
      axis = a;
      break;
    }
  }

  if (!axis && hard_corner_share(mesh) >= MADE_CORNER_SHARE) {
    /* Three or more equal sides. */
    for (const float3 &a : candidates) {
      for (const int order : {3, 4, 5, 6, 7, 8, 10, 12}) {
        if (comes_back(s, bvh, turn_about(a, 360.0f / order), SYMMETRIC_SHARE)) {
          axis = a;
          break;
        }
      }
      if (axis) {
        break;
      }
    }
    /* Two upright mirror planes and three or more feet. */
    if (!axis && feet_on_floor(mesh) >= 3) {
      int upright_mirrors = 0;
      for (int i = 0; i < 3; i++) {
        const float3 &n = s.axes[i];
        if (std::abs(n.z) > 0.1f) {
          continue;
        }
        float3x3 mirror = float3x3::identity();
        for (int c = 0; c < 3; c++) {
          mirror[c] -= n * (2.0f * n[c]);
        }
        upright_mirrors += comes_back(s, bvh, mirror, SYMMETRIC_SHARE);
      }
      if (upright_mirrors >= 2) {
        axis = up;
      }
    }
  }
  if (!axis) {
    return std::nullopt;
  }

  PropShape prop;
  /* Upright when it is nearly so: the axis of a symmetric mesh is exact up to rounding. */
  prop.axis = std::abs(axis->z) > 0.99f ? up : (axis->z < 0.0f ? -*axis : *axis);
  prop.centre = s.centre;
  for (const float3 &p : mesh.positions) {
    const float3 q = p - s.centre;
    const float along = math::dot(q, prop.axis);
    prop.low = std::min(prop.low, along);
    prop.high = std::max(prop.high, along);
    prop.radius = std::max(prop.radius, math::length(q - prop.axis * along));
  }
  if (!(prop.radius > 0.0f) || !(prop.high > prop.low)) {
    return std::nullopt;
  }
  if (prop.axis == up) {
    prop.neck = hanging_neck(mesh, prop);
  }
  return prop;
}

RigResult build_prop_rig(const AnalysisInput &input, const PropShape &prop, const bool split)
{
  RigResult R;
  R.method = "PIECES";
  R.symmetry_status = SymmetryStatus::Pieces;
  const auto at = [&](const float along) { return prop.centre + prop.axis * along; };
  const std::string name = input.object_names.is_empty() ? std::string("main") :
                                                           input.object_names.first();
  const auto bone = [&](const std::string &bone_name,
                        const float3 &head,
                        const float3 &tail,
                        const int parent) {
    BoneSpec b;
    b.name = bone_name;
    b.head = head;
    b.tail = tail;
    b.radius_head = b.radius_tail = b.weight_radius_head = 0.5f * prop.radius;
    b.parent = parent;
    b.roll_axis = std::abs(prop.axis.z) > 0.9f ? float3(0.0f, -1.0f, 0.0f) :
                                                 float3(0.0f, 0.0f, 1.0f);
    b.connect = parent >= 0;
    b.joint_head = parent >= 0 ? 1 : 0;
    b.joint_tail = parent >= 0 ? 2 : 1;
    b.group = parent >= 0 ? BoneGroup::Limbs : BoneGroup::Main;
    R.bones.append(std::move(b));
  };

  R.vertex_bone.resize(input.mesh.positions.size(), 0);
  if (prop.neck && split) {
    /* From where it hangs down to the neck, and what hangs there. */
    bone(name, at(prop.high), at(*prop.neck), -1);
    bone(name + ".001", at(*prop.neck), at(prop.low), 0);
    for (const int i : input.mesh.positions.index_range()) {
      R.vertex_bone[i] = input.mesh.positions[i].z - prop.centre.z > *prop.neck ? 0 : 1;
    }
  }
  else if (prop.neck) {
    /* Hanging: the joint it swings about is at the top. */
    bone(name, at(prop.high), at(prop.low), -1);
  }
  else if (std::abs(prop.axis.z) < 0.7f && prop.high - prop.low < prop.radius) {
    /* A wheel or disc on a level axle: the joint in its middle, so that it spins about it. */
    bone(name, prop.centre, at(prop.radius), -1);
  }
  else {
    bone(name, at(prop.low), at(prop.high), -1);
  }
  R.chains = R.bones.size();
  return R;
}

}  // namespace blender::ed::armature::from_mesh
