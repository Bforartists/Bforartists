/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh, heads round 2 (#7373): the head of a four-legged animal. `neck`,
 * `head`, `snout` (the upper snout, so that the face has a bone of its own), at Detail Medium and
 * up a `jaw` for the lower snout and the ears as short chains (`ear.L/R`, a second pair `ear.B`,
 * two bones each at Detail High). Antlers can pass as ears, the user can rename them.
 *
 * How it works, all from the geometry (study 10, `port/study10` of the development tree):
 * - Which end is the head? Votes, each limited to +-1: the higher end of the body, the end with
 *   the denser mesh, the end without a thin tail, mirrored round eyes (counted twice), small raised
 *   shells.
 * - Walk from the nose tip back through the head, one cross section after the other. The head
 *   joint is where the section has peaked and then shrunk to a neck.
 * - A snout head has its tip below the joint and reaches well forward of it. With an open mouth
 *   (two outlines on several sections) jaw and snout run through the lower and upper outline.
 * - The ears are followed from their tips inward until the outline runs into the head.
 *
 * The gate is strict on purpose: a mirrored body on at least two pairs of legs, no shoulders, a
 * neck found behind the head, a snout, and votes of at least #SCORE_MIN. On the test set it takes
 * 11 of 17 four-legged animals, a frog and a giraffe and none of the shapes that have no animal
 * head. A shape that does not pass keeps the rig it had. Animals whose tail is at the head end of the votes, birds,
 * fish and insects stay as they are.
 *
 * Invariants: every joint placed here lies inside the mesh (the joint of a thin ear can lie up to
 * #EAR_MISS beside the wall of its twin when the two ears are not exact mirror images), the jaw
 * points forward and down, the result is the same for both facings and does not depend on the
 * thread count.
 */

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <limits>
#include <optional>

#include "BLI_array.hh"
#include "BLI_convexhull_2d.hh"
#include "BLI_map.hh"
#include "BLI_math_base.hh"
#include "BLI_math_geom.hh"
#include "BLI_math_vector.hh"
#include "BLI_set.hh"

#include "from_mesh_parts.hh"
#include "from_mesh_section.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/* The thresholds of study 10, tuned on its test set. Radii and lengths without a unit are shares
 * of the radius of the head at the joint, unless said otherwise. */
/** A leg of the gate ends this near the ground and starts this high (shares of the height). */
constexpr float GATE_LEG_LOW = 0.06f, GATE_LEG_HIGH = 0.2f;
/** The votes for the head end have to be this clear. */
constexpr float SCORE_MIN = 0.9f;
/** The neck: the section radius fell to this share of its peak. */
constexpr float NECK_DIP = 0.9f;
/** The tip of the nose is at most this far above the joint and the snout at least this long. */
constexpr float TIP_HIGH = 0.6f, SNOUT_MIN = 0.33f;
/** The mouth, as a share of the section height. */
constexpr float MOUTH = 0.36f;
/** Ears: at least this long, this long against their width and pointing out by this cosine. */
constexpr float EAR_LEN = 0.35f, EAR_SLIM = 0.7f, EAR_OUT = 0.35f;
/** ... or up by this one: the ears of a horse stand straight up. */
constexpr float EAR_UP = 0.8f;
/** The two ears of a mesh are rarely mirror images to the last digit. In a thin ear the mirrored
 * joint can lie this far beside the wall of the other ear. */
constexpr float EAR_MISS = 0.1f;
/** Surface points for the nose tip, the votes and the ears. */
constexpr int SAMPLES = 40000;

/** The whole shape with the mirror plane at x = 0: the analyzed mesh and the shells left out of it
 * (eyes, teeth), welded where their corners meet. */
struct Body {
  Vector<float3> positions;
  Vector<int3> tris;
  /** Points spread evenly over the surface, the same for the same mesh. */
  Vector<float3> samples;
  /** For every triangle the number of its shell, and how many shells there are. */
  Vector<int> shell_of_tri;
  int shells_num = 0;
  float3 lo = float3(0.0f), hi = float3(0.0f);

  explicit Body(const PartsContext &ctx)
  {
    const float3 shift(ctx.x0, 0.0f, 0.0f);
    for (const float3 &p : ctx.positions) {
      positions.append(p - shift);
    }
    tris.extend(ctx.tris);
    Map<float3, int> index_of;
    auto add = [&](const float3 &p) {
      return index_of.lookup_or_add_cb(p, [&]() {
        positions.append(p - shift);
        return int(positions.size()) - 1;
      });
    };
    for (const int3 &t : ctx.left_out_tris) {
      tris.append(int3(add(ctx.left_out_positions[t.x]),
                       add(ctx.left_out_positions[t.y]),
                       add(ctx.left_out_positions[t.z])));
    }
    const Array<int> root = shell_roots();
    Map<int, int> number_of;
    for (const int3 &t : tris) {
      shell_of_tri.append(
          number_of.lookup_or_add_cb(root[t.x], [&]() { return int(number_of.size()); }));
    }
    shells_num = number_of.size();
    lo = float3(std::numeric_limits<float>::max());
    hi = float3(std::numeric_limits<float>::lowest());
    Vector<double> area_up_to;
    double total = 0.0;
    for (const int3 &t : tris) {
      for (const int k : IndexRange(3)) {
        lo = math::min(lo, positions[t[k]]);
        hi = math::max(hi, positions[t[k]]);
      }
      total += area_tri_v3(positions[t.x], positions[t.y], positions[t.z]);
      area_up_to.append(total);
    }
    if (!(total > 0.0)) {
      return;
    }
    for (const int i : IndexRange(SAMPLES)) {
      const double at = (i + 0.5) / SAMPLES * total;
      const int t = std::min<int>(std::lower_bound(area_up_to.begin(), area_up_to.end(), at) -
                                      area_up_to.begin(),
                                  tris.size() - 1);
      /* A low discrepancy sequence (the plastic number) for the place in the triangle. */
      double u = 0.5 + i * 0.7548776662466927, v = 0.5 + i * 0.5698402909980532;
      u -= std::floor(u);
      v -= std::floor(v);
      if (u + v > 1.0) {
        u = 1.0 - u;
        v = 1.0 - v;
      }
      const int3 &tri = tris[t];
      samples.append(positions[tri.x] + (positions[tri.y] - positions[tri.x]) * float(u) +
                     (positions[tri.z] - positions[tri.x]) * float(v));
    }
  }

  /** For every vertex one vertex that stands for its connected piece. */
  Array<int> shell_roots() const
  {
    Array<int> root(positions.size());
    for (const int i : root.index_range()) {
      root[i] = i;
    }
    auto find = [&](int i) {
      while (root[i] != i) {
        root[i] = root[root[i]];
        i = root[i];
      }
      return i;
    };
    for (const int3 &t : tris) {
      root[find(t.x)] = find(t.z);
      root[find(t.y)] = find(t.z);
    }
    for (const int i : root.index_range()) {
      root[i] = find(i);
    }
    return root;
  }

  float diagonal() const
  {
    return math::distance(lo, hi);
  }
};

/** The corners of an outline in space. */
Vector<float3> outline_points(const Section &section, const SectionLoop &loop)
{
  Vector<float3> out;
  for (const float2 &c : loop.corners) {
    out.append(section.point + section.axis_u * c.x + section.axis_v * c.y);
  }
  return out;
}

float clip(const float x)
{
  return std::clamp(x, -1.0f, 1.0f);
}

/* -------------------------------------------------------------------- */
/** \name Which end is the head
 * \{ */

/** A connected piece of the body. */
struct Shell {
  float3 lo, hi;
  Vector<int> vertices;
};

Vector<Shell> shells_of(const Body &body)
{
  const Array<int> root = body.shell_roots();
  Map<int, int> index_of;
  Vector<Shell> out;
  for (const int i : body.positions.index_range()) {
    const int shell = index_of.lookup_or_add_cb(root[i], [&]() {
      out.append({body.positions[i], body.positions[i], {}});
      return int(out.size()) - 1;
    });
    out[shell].lo = math::min(out[shell].lo, body.positions[i]);
    out[shell].hi = math::max(out[shell].hi, body.positions[i]);
    out[shell].vertices.append(i);
  }
  return out;
}

/** The centers of small round shells that are mirror twins: eyes. */
Vector<float3> eye_pairs(const Body &body, Span<Shell> shells)
{
  struct Ball {
    float3 center;
    float radius;
  };
  Vector<Ball> balls;
  for (const Shell &shell : shells) {
    if (shell.vertices.size() < 12) {
      continue;
    }
    const float3 size = shell.hi - shell.lo;
    const float largest = math::reduce_max(size);
    const float3 center = math::midpoint(shell.lo, shell.hi);
    float x = 0.0f, mean = 0.0f, square = 0.0f;
    for (const int v : shell.vertices) {
      x += body.positions[v].x;
      const float r = math::distance(body.positions[v], center);
      mean += r;
      square += r * r;
    }
    const float count = shell.vertices.size();
    mean /= count;
    if (largest > 0.25f * body.diagonal() || math::reduce_min(size) < 0.55f * largest ||
        std::abs(x / count) < 0.3f * largest ||
        std::sqrt(std::max(square / count - mean * mean, 0.0f)) >= 0.16f * mean)
    {
      continue;
    }
    balls.append({center, 0.5f * largest});
  }
  Vector<float3> out;
  for (const Ball &a : balls) {
    for (const Ball &b : balls) {
      if (a.center.x > 0.0f && b.center.x < 0.0f &&
          math::distance(a.center, b.center * float3(-1.0f, 1.0f, 1.0f)) < 0.5f * a.radius &&
          std::abs(a.radius - b.radius) < 0.2f * a.radius)
      {
        out.append(a.center);
      }
    }
  }
  return out;
}

/** Positive: the head is at the -Y end of the body, negative: at the +Y end. */
float head_end_score(const Body &body)
{
  const float length = body.hi.y - body.lo.y;
  const float middle = 0.5f * (body.lo.y + body.hi.y);
  const float half_width = 0.5f * (body.hi.x - body.lo.x);
  if (length <= 0.0f || body.samples.is_empty()) {
    return 0.0f;
  }
  /* Width and height of the sections along the body. */
  struct Slice {
    float width, z_low, z_high;
  };
  Vector<Slice> slices;
  constexpr int SLICES = 40;
  for (const int i : IndexRange(SLICES)) {
    const float y = body.lo.y + (i + 0.5f) / SLICES * length;
    const Section section = section_mesh(
        body.positions, body.tris, float3(0.0f, y, 0.0f), float3(0.0f, 1.0f, 0.0f));
    float3 lo(std::numeric_limits<float>::max()), hi(std::numeric_limits<float>::lowest());
    for (const SectionLoop &loop : section.loops) {
      float x_low = std::numeric_limits<float>::max(), x_high = -x_low;
      const Vector<float3> points = outline_points(section, loop);
      for (const float3 &p : points) {
        x_low = std::min(x_low, p.x);
        x_high = std::max(x_high, p.x);
      }
      if (x_low > 0.02f * half_width || x_high < -0.02f * half_width) {
        continue; /* Beside the middle: a leg. */
      }
      for (const float3 &p : points) {
        lo = math::min(lo, p);
        hi = math::max(hi, p);
      }
    }
    if (hi.x >= lo.x) {
      slices.append({hi.x - lo.x, lo.z, hi.z});
    }
  }
  if (slices.size() < 4) {
    return 0.0f;
  }
  const int ends = std::max<int>(slices.size() * 15 / 100, 2);
  float width[2] = {0.0f, 0.0f}, height[2] = {0.0f, 0.0f};
  for (const int i : IndexRange(ends)) {
    for (const int side : IndexRange(2)) {
      const Slice &s = slices[side ? slices.size() - 1 - i : i];
      width[side] += s.width / ends;
      height[side] += 0.5f * (s.z_low + s.z_high) / ends;
    }
  }
  float score = clip((height[0] - height[1]) / length / 0.1f);
  /* The mesh is denser in the face. */
  auto share_at_end = [&](Span<float3> points, const bool low) {
    int count = 0;
    for (const float3 &p : points) {
      count += (low ? p.y - body.lo.y : body.hi.y - p.y) < 0.25f * length;
    }
    return std::max(float(count) / float(std::max<int>(points.size(), 1)), 2e-3f);
  };
  score += clip(
      std::log((share_at_end(body.positions, true) / share_at_end(body.samples, true)) /
               (share_at_end(body.positions, false) / share_at_end(body.samples, false))) /
      0.5f);
  /* A thin end is the tail. The same limit for both ends: with a higher one for a head at +Y, an
   * animal lost its head when its data was turned by half a turn. */
  const float thinner = (width[0] - width[1]) / std::max(std::max(width[0], width[1]), 1e-9f);
  if (std::abs(thinner) > 0.5f) {
    score += clip(thinner / 0.6f);
  }
  const Vector<Shell> shells = shells_of(body);
  const Vector<float3> eyes = eye_pairs(body, shells);
  if (!eyes.is_empty()) {
    float y = 0.0f;
    for (const float3 &eye : eyes) {
      y += eye.y / eyes.size();
    }
    score += 2.0f * clip((middle - y) / (0.1f * length));
  }
  /* Horns, ears and teeth that are shells of their own, up high. */
  float small_y = 0.0f;
  int small = 0;
  const float height_of_body = body.hi.z - body.lo.z;
  for (const Shell &shell : shells) {
    if (math::reduce_max(shell.hi - shell.lo) < 0.2f * body.diagonal() &&
        shell.lo.z - body.lo.z > 0.3f * height_of_body)
    {
      float y = 0.0f;
      for (const int v : shell.vertices) {
        y += body.positions[v].y / shell.vertices.size();
      }
      small_y += y;
      small++;
    }
  }
  if (small >= 2) {
    score += clip((middle - small_y / small) / (0.2f * length));
  }
  return score;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name The walk from the nose
 * \{ */

struct Step {
  /** Way from the nose tip, the center of the section and its radius (from the hull). */
  float s = 0.0f;
  float3 center, origin, up;
  float radius = 0.0f, width = 0.0f;
  /** The lowest and highest point of the section along `up`, from `origin`. */
  float low = 0.0f, high = 0.0f;
  /** Low and high of the outlines that make the section, from low to high: two for an open
   * mouth, the third number is the area. */
  Vector<float3> parts;

  float3 at(const float share) const
  {
    return origin + up * (low + share * (high - low));
  }
};

float hull_area_of(Span<float2> corners)
{
  Array<int> hull(corners.size());
  const int size = BLI_convexhull_2d(corners, hull.data());
  Vector<float2> points;
  for (const int i : IndexRange(size)) {
    points.append(corners[hull[i]]);
  }
  return size < 3 ? 0.0f : math::area_poly(points);
}

/**
 * Sections of the head from `start` on, `step` apart, along `direction` and turning with the
 * centers. The planes stay upright on the mirror plane. Ends where the mesh ends, after `count`
 * sections or `limit` of way.
 */
Vector<Step> walk_back(const Body &body,
                       const float3 &start,
                       float3 direction,
                       const float step,
                       const int count,
                       const float limit)
{
  Vector<Step> out;
  float3 p = start + direction * (0.5f * step);
  float s = 0.5f * step;
  const float tolerance = 0.01f * body.diagonal();
  for ([[maybe_unused]] const int i : IndexRange(count)) {
    float3 up(0.0f, -direction.z, direction.y);
    if (up.z < 0.0f || (std::abs(up.z) < 1e-9f && up.y < 0.0f)) {
      up = -up;
    }
    const Section section = section_mesh(body.positions, body.tris, p, direction);
    struct Outline {
      float area, low, high, width;
      float3 center;
      Vector<float2> corners;
    };
    Vector<Outline> outlines;
    for (const SectionLoop &loop : section.loops) {
      Outline o = {loop.area,
                   std::numeric_limits<float>::max(),
                   std::numeric_limits<float>::lowest(),
                   0.0f,
                   loop.centroid,
                   {}};
      float x_low = std::numeric_limits<float>::max(), x_high = -x_low;
      for (const float3 &q : outline_points(section, loop)) {
        const float h = math::dot(q - p, up);
        x_low = std::min(x_low, q.x);
        x_high = std::max(x_high, q.x);
        o.low = std::min(o.low, h);
        o.high = std::max(o.high, h);
        o.width = std::max(o.width, std::abs(q.x));
        o.corners.append(float2(q.x, h));
      }
      /* Only what the mirror plane cuts through: not the legs or ears beside the head. */
      if (x_low > tolerance || x_high < -tolerance ||
          std::abs(loop.centroid.x) > 0.5f * (x_high - x_low))
      {
        continue;
      }
      outlines.append(std::move(o));
    }
    if (outlines.is_empty()) {
      if (!out.is_empty()) {
        break;
      }
      p += direction * step;
    }
    else {
      /* The outline that holds the last center, else the largest one, and the other jaw above or
       * below it when the two overlap in width. */
      const float held = out.is_empty() ? 0.0f : math::dot(out.last().center - p, up);
      int main = -1;
      for (const bool holding : {true, false}) {
        for (const int k : outlines.index_range()) {
          const Outline &o = outlines[k];
          if (holding && !out.is_empty() &&
              !(o.low - 0.3f * step <= held && held <= o.high + 0.3f * step))
          {
            continue;
          }
          if (main < 0 || o.area > outlines[main].area) {
            main = k;
          }
        }
        if (main >= 0) {
          break;
        }
      }
      const Outline &base = outlines[main];
      Step n;
      n.s = s;
      n.origin = p;
      n.up = up;
      n.low = std::numeric_limits<float>::max();
      n.high = std::numeric_limits<float>::lowest();
      float area = 0.0f;
      float3 center(0.0f);
      Vector<float2> corners;
      for (const int k : outlines.index_range()) {
        const Outline &o = outlines[k];
        if (k != main && !(o.area > 0.08f * base.area &&
                           std::min(std::abs(o.low - base.high), std::abs(base.low - o.high)) <
                               1.2f * std::sqrt(base.area / float(M_PI)) &&
                           o.width > 0.3f * base.width))
        {
          continue;
        }
        area += o.area;
        center += o.center * o.area;
        n.width = std::max(n.width, o.width);
        n.low = std::min(n.low, o.low);
        n.high = std::max(n.high, o.high);
        n.parts.append(float3(o.low, o.high, o.area));
        corners.extend(o.corners);
      }
      std::sort(n.parts.begin(), n.parts.end(), [](const float3 &a, const float3 &b) {
        return a.x < b.x;
      });
      center /= area;
      center.x = 0.0f;
      n.radius = std::sqrt(hull_area_of(corners) / float(M_PI));
      if (!out.is_empty()) {
        /* The center moves sideways by at most 0.6 steps: a neck in the same outline does not pull
         * it down. The lower edge drops by at most 0.9 steps: the throat, not the neck. */
        const float3 off = center - p;
        const float3 side = off - direction * math::dot(off, direction);
        const float far = math::length(side);
        if (far > 0.6f * step) {
          center = p + side * (0.6f * step / far);
          center.x = 0.0f;
        }
        const Step &last = out.last();
        n.low = std::max(n.low, math::dot(last.origin + last.up * last.low - p, up) - 0.9f * step);
        n.high = std::max(n.high, n.low + 0.2f * n.radius);
        const float3 moved = center - last.center;
        const float length = math::length(moved);
        if (length > 1e-9f) {
          float3 turned = direction * 0.75f + moved * (0.25f / length);
          turned.x = 0.0f;
          turned = math::normalize(turned);
          if (math::dot(turned, direction) > 0.0f) {
            direction = turned;
          }
        }
      }
      n.center = center;
      out.append(std::move(n));
      p = center + direction * step;
    }
    s += step;
    if (s > limit) {
      break;
    }
  }
  return out;
}

/** The radius of every step, the median of it and its two neighbors. */
Vector<float> smooth_radius(Span<Step> steps)
{
  Vector<float> out;
  for (const int i : steps.index_range()) {
    float r[3] = {steps[std::max(i - 1, 0)].radius,
                  steps[i].radius,
                  steps[std::min<int>(i + 1, steps.size() - 1)].radius};
    std::sort(r, r + 3);
    out.append(r[1]);
  }
  return out;
}

bool is_inside(const Body &body, const float3 &p)
{
  /* Ray parity, upward. The point is moved by a hair so that the ray misses the edges on the
   * mirror plane. Counted for every shell alone: where the shell of an ear stands in the shell of
   * the head the crossings of both are even, but the point is inside. */
  const float x = p.x + 1.3e-6f, y = p.y + 0.7e-6f;
  Array<bool> odd(body.shells_num, false);
  for (const int i : body.tris.index_range()) {
    const int3 &t = body.tris[i];
    const float3 &a = body.positions[t.x], &b = body.positions[t.y], &c = body.positions[t.z];
    const float wa = (b.x - x) * (c.y - y) - (b.y - y) * (c.x - x);
    const float wb = (c.x - x) * (a.y - y) - (c.y - y) * (a.x - x);
    const float wc = (a.x - x) * (b.y - y) - (a.y - y) * (b.x - x);
    if ((wa > 0.0f && wb > 0.0f && wc > 0.0f) || (wa < 0.0f && wb < 0.0f && wc < 0.0f)) {
      odd[body.shell_of_tri[i]] ^= (wa * a.z + wb * b.z + wc * c.z) / (wa + wb + wc) > p.z;
    }
  }
  return odd.as_span().contains(true);
}

float distance_to_surface(const Body &body, const float3 &p)
{
  float best = std::numeric_limits<float>::max();
  for (const int3 &t : body.tris) {
    float3 q;
    closest_on_tri_to_point_v3(
        q, p, body.positions[t.x], body.positions[t.y], body.positions[t.z]);
    best = std::min(best, math::distance_squared(p, q));
  }
  return std::sqrt(best);
}

/**
 * `p` when it is inside the mesh, else the middle of the wall behind the outline point nearest to
 * it, in the plane across `axis`: an ear is often a thin cup whose middle is outside of it. Empty
 * when there is no wall within `reach`.
 */
std::optional<float3> into_wall(const Body &body,
                                const float3 &p,
                                const float3 &axis,
                                const float reach)
{
  const Section section = section_mesh(body.positions, body.tris, p, math::normalize(axis));
  float3 nearest = p;
  float distance = reach;
  int loop_at = -1;
  for (const int k : section.loops.index_range()) {
    const Span<float2> corners = section.loops[k].corners;
    for (const int i : corners.index_range()) {
      /* Also the middles of the edges: a coarse mesh has few corners. */
      const float2 next = corners[(i + 1) % corners.size()];
      for (const float2 &c : {corners[i], math::midpoint(corners[i], next)}) {
        const float3 q = section.point + section.axis_u * c.x + section.axis_v * c.y;
        if (math::distance(q, p) < distance) {
          distance = math::distance(q, p);
          nearest = q;
          loop_at = k;
        }
      }
    }
  }
  for (const SectionLoop &loop : section.loops) {
    if (section.contains(loop, p)) {
      return p;
    }
  }
  if (loop_at < 0 || distance <= 0.0f) {
    return std::nullopt;
  }
  const SectionLoop &loop = section.loops[loop_at];
  const float3 way = (nearest - p) / distance;
  const float step = reach / 200.0f;
  float from = -1.0f, to = -1.0f;
  for (const int i : IndexRange(1, 200)) {
    const bool in = section.contains(loop, nearest + way * (i * step));
    if (in && from < 0.0f) {
      from = i * step;
    }
    if (in) {
      to = i * step;
    }
    else if (from >= 0.0f) {
      break;
    }
  }
  if (from < 0.0f) {
    return std::nullopt;
  }
  return nearest + way * (0.5f * (from + to));
}

/** A bone on the mirror plane: from `head` to `tip`. */
struct Segment {
  float3 head, tip;
  float radius = 0.0f;
};

/** `tip` when it is inside the mesh, else the first place toward `head` that is, a little up or
 * down. Empty when there is none past half the way. */
std::optional<float3> tip_inside(const Body &body,
                                 const float3 &head,
                                 const float3 &tip,
                                 const float nudge)
{
  for (const float share : {1.0f, 0.9f, 0.8f, 0.7f, 0.6f, 0.5f}) {
    for (const float up : {0.0f, -nudge, nudge}) {
      const float3 p = math::interpolate(head, tip, share) + float3(0.0f, 0.0f, up);
      if (is_inside(body, p)) {
        return p;
      }
    }
  }
  return std::nullopt;
}

/** The head of a snouted animal. */
struct AnimalHead {
  float3 joint = float3(0.0f), brow = float3(0.0f);
  /** Radius at the joint and the way from the nose tip to it. */
  float radius = 0.0f, length = 0.0f;
  float3 up = float3(0.0f, 0.0f, 1.0f);
  std::optional<Segment> snout, jaw;
  float3 mouth_corner = float3(0.0f);
  bool open = false;
};

/** `front`: -1 or +1, the Y end of the head. */
std::optional<AnimalHead> find_snout_head(const Body &body, const float front)
{
  const float diagonal = body.diagonal();
  /* The front most points near the mirror plane: the tip of the nose. */
  const float half_width = std::max(std::abs(body.lo.x), std::abs(body.hi.x));
  Vector<float3> near_plane;
  for (const float3 &p : body.samples) {
    if (std::abs(p.x) < 0.12f * half_width) {
      near_plane.append(p);
    }
  }
  if (near_plane.size() < 8) {
    return std::nullopt;
  }
  std::stable_sort(near_plane.begin(), near_plane.end(), [&](const float3 &a, const float3 &b) {
    return front * a.y < front * b.y;
  });
  const int tip_count = std::max<int>(8, near_plane.size() / 400);
  float3 nose(0.0f);
  for (const float3 &p : near_plane.as_span().take_back(tip_count)) {
    nose += p / float(tip_count);
  }
  nose.x = 0.0f;
  const float3 back(0.0f, -front, 0.0f);

  /* A first, coarse walk finds the neck. */
  const Vector<Step> probe = walk_back(body, nose, back, 0.005f * diagonal, 110, 0.7f * diagonal);
  if (probe.size() < 6) {
    return std::nullopt;
  }
  const Vector<float> coarse = smooth_radius(probe);
  int neck = -1, peak = 0;
  for (const int i : probe.index_range().drop_front(1)) {
    if (coarse[i] > coarse[peak]) {
      peak = i;
    }
    else if (peak > 1 && coarse[i] < NECK_DIP * coarse[peak] &&
             probe[peak].s > 0.8f * coarse[peak])
    {
      neck = peak;
      break;
    }
  }
  if (neck < 0 || probe[neck].s > 3.2f * coarse[neck]) {
    return std::nullopt; /* No neck behind the head: a fish, a frog with no throat. */
  }
  const float way = probe[neck].s;

  /* The fine walk up to the joint. */
  const Vector<Step> walk = walk_back(body, nose, back, way / 24.0f, 60, 1.02f * way);
  if (walk.size() < 8) {
    return std::nullopt;
  }
  const Vector<float> radius = smooth_radius(walk);
  float largest = 0.0f, last = radius.last();
  for (const int i : walk.index_range()) {
    largest = std::max(largest, radius[i]);
    if (i >= walk.size() - 4) {
      last = std::min(last, radius[i]);
    }
  }
  AnimalHead head;
  head.radius = std::max(last, 0.8f * largest);
  head.length = walk.last().s;
  if (!(head.radius > 0.0f)) {
    return std::nullopt;
  }
  int muzzle = 0;
  while (muzzle < walk.size() - 1 && radius[muzzle] < 0.55f * head.radius) {
    muzzle++;
  }
  for (const Step &s : walk.as_span().take_back(3)) {
    head.joint += s.center / 3.0f;
  }
  /* A snout head: the nose is not far above the joint and reaches well forward. */
  const float snout_length = walk[muzzle].s / head.radius;
  if ((nose.z - head.joint.z) / head.radius > TIP_HIGH ||
      !(snout_length >= SNOUT_MIN || head.length >= 2.0f * head.radius))
  {
    return std::nullopt;
  }

  auto step_at = [&](const float share) {
    int best = 0;
    for (const int i : walk.index_range()) {
      if (std::abs(walk[i].s - share * head.length) < std::abs(walk[best].s - share * head.length))
      {
        best = i;
      }
    }
    return best;
  };
  Vector<int> open;
  for (const int i : walk.index_range()) {
    const Step &s = walk[i];
    if (s.parts.size() == 2 && s.s < 0.85f * head.length &&
        std::min(s.parts[0].z, s.parts[1].z) > 0.12f * std::max(s.parts[0].z, s.parts[1].z))
    {
      open.append(i);
    }
  }
  head.open = open.size() >= 4;
  int hinge_at = step_at(0.78f), tip_at = step_at(0.1f);
  float3 jaw_tip, snout_tip, hinge;
  if (head.open) {
    hinge_at = open.last();
    const int first = open.first();
    const int wanted = first + std::max(1, (hinge_at - first) / 10);
    tip_at = open[0];
    for (const int i : open) {
      if (std::abs(i - wanted) < std::abs(tip_at - wanted)) {
        tip_at = i;
      }
    }
    const Step &tip = walk[tip_at];
    jaw_tip = tip.origin + tip.up * (0.5f * (tip.parts[0].x + tip.parts[0].y));
    snout_tip = tip.origin + tip.up * (0.5f * (tip.parts[1].x + tip.parts[1].y));
    const Step &h = walk[hinge_at];
    const float3 gap = h.origin + h.up * (0.5f * (h.parts[0].y + h.parts[1].x));
    const Step &behind = walk[std::min<int>(hinge_at + 2, walk.size() - 1)];
    hinge = gap * 0.6f + behind.at(0.4f) * 0.4f;
    head.mouth_corner = tip.origin + tip.up * (0.5f * (tip.parts[0].y + tip.parts[1].x));
  }
  else {
    jaw_tip = walk[tip_at].at(0.5f * MOUTH);
    snout_tip = walk[tip_at].at(1.5f * MOUTH + 0.06f);
    hinge = walk[hinge_at].at(MOUTH);
    head.mouth_corner = walk[tip_at].at(MOUTH);
  }
  float3 brow = walk[std::max(muzzle, step_at(0.45f))].at(0.72f);
  float3 base = walk[hinge_at].at(0.62f);
  head.up = walk.last().up;
  head.joint.x = brow.x = base.x = hinge.x = jaw_tip.x = snout_tip.x = 0.0f;
  /* A jaw never rises toward its tip. */
  jaw_tip.z = std::min(jaw_tip.z, hinge.z);
  head.mouth_corner.x = 0.0f;

  if (!is_inside(body, head.joint)) {
    return std::nullopt;
  }
  const float nudge = 0.05f * head.radius;
  const std::optional<float3> skull = tip_inside(body, head.joint, brow, nudge);
  if (!skull) {
    return std::nullopt;
  }
  head.brow = *skull;
  const float thick = 0.5f * radius[tip_at];
  if (is_inside(body, base)) {
    if (const std::optional<float3> tip = tip_inside(body, base, snout_tip, nudge)) {
      head.snout = Segment{base, *tip, thick};
    }
  }
  if (!head.snout) {
    return std::nullopt; /* Without a snout bone it is no snout head. */
  }
  if (is_inside(body, hinge)) {
    if (const std::optional<float3> tip = tip_inside(body, hinge, jaw_tip, nudge)) {
      /* A jaw points forward and down, never down the throat. */
      if (front * (tip->y - hinge.y) > 0.0f && tip->z <= hinge.z + nudge) {
        head.jaw = Segment{hinge, *tip, thick};
      }
    }
  }
  return head;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Ears
 * \{ */

struct PlacedEar {
  float3 root, tip;
  /** The joint between the two bones of an ear at Detail High, when it is inside the mesh. */
  std::optional<float3> bend;
  float radius = 0.0f;
};

struct Ear {
  float3 tip, root, middle;
  float length = 0.0f, width = 0.0f;
};

/** Follow a part of the head from its tip inward, toward `target`, until the outline runs into the
 * head. `side` is the side of the head, 1 at +X or -1. */
std::optional<Ear> ear_from(const Body &body,
                            const float3 &tip,
                            const float3 &target,
                            const float head_radius,
                            const float side)
{
  float3 direction = math::normalize(target - tip);
  const float step = 0.05f * head_radius;
  float3 p = tip + direction * step;
  Vector<float3> path = {tip};
  Vector<float> widths;
  bool reached = false;
  int missed = 0;
  for ([[maybe_unused]] const int i : IndexRange(90)) {
    const Section section = section_mesh(body.positions, body.tris, p, direction);
    const float last_width = widths.is_empty() ? 0.0f : widths.last();
    const float near = std::max(2.5f * step, 0.5f * last_width);
    int best = -1;
    float width = 0.0f, x_low = 0.0f;
    float3 center(0.0f);
    for (const int k : section.loops.index_range()) {
      const SectionLoop &loop = section.loops[k];
      if (loop.area <= 1e-6f * head_radius * head_radius) {
        continue;
      }
      float2 lo(std::numeric_limits<float>::max()), hi(std::numeric_limits<float>::lowest());
      float closest = std::numeric_limits<float>::max(), low = closest;
      for (const float2 &c : loop.corners) {
        lo = math::min(lo, c);
        hi = math::max(hi, c);
        const float3 q = section.point + section.axis_u * c.x + section.axis_v * c.y;
        closest = std::min(closest, math::distance(q, p));
        low = std::min(low, side * q.x);
      }
      if (closest < near && (best < 0 || math::distance(lo, hi) > width)) {
        best = k;
        width = math::distance(lo, hi);
        center = loop.centroid;
        x_low = low;
      }
    }
    if (best < 0) {
      if (++missed > 3) {
        return std::nullopt;
      }
      p += direction * step;
      continue;
    }
    const float way = math::distance(center, tip);
    const bool wider = widths.size() > 4 && width - widths.last(2) > 2.4f * 3 * step &&
                       width > 1.3f * widths.last(2);
    if (x_low < 0.02f * head_radius || wider || width > 1.9f * head_radius ||
        (widths.size() > 4 && width > 2.6f * std::max(way, 3 * step)))
    {
      reached = true;
      break;
    }
    path.append(center);
    widths.append(width);
    const float3 moved = center - path.last(1);
    const float length = math::length(moved);
    if (length > 1e-9f && path.size() > 3) {
      direction = math::normalize(direction * 0.8f + moved * (0.2f / length));
    }
    p = center + direction * step;
  }
  if (path.size() < 4 || !reached) {
    return std::nullopt;
  }
  Ear ear;
  ear.tip = tip;
  ear.root = path.last();
  ear.middle = path[path.size() / 2];
  ear.length = math::distance(ear.root, tip);
  std::sort(widths.begin(), widths.end());
  const int m = widths.size();
  ear.width = m % 2 ? widths[m / 2] : 0.5f * (widths[m / 2 - 1] + widths[m / 2]);
  return ear;
}

/** The parts of the head that stick out up or sideways, on the +X side (`sign` 1) or on the other
 * one (-1), longest first. They are given back as ears of the +X side. */
Vector<Ear> find_ears(const Body &body, const AnimalHead &head, const float front, const float sign)
{
  const float R = head.radius;
  float3 ahead(0.0f, head.up.z, -head.up.y);
  if (ahead.y * front < 0.0f) {
    ahead = -ahead;
  }
  Vector<float3> around;
  for (const float3 &p : body.samples) {
    const float3 off = p - head.joint;
    const float along = math::dot(off, ahead);
    if (sign * p.x > 0.25f * R && along > -1.1f * R && along < 1.1f * R && math::length(off) < 6.0f * R &&
        math::dot(off, head.up) > -0.5f * R)
    {
      around.append(p);
    }
  }
  Vector<Ear> out;
  if (around.size() < 30) {
    return out;
  }
  Vector<float3> tips;
  const float3 side(sign, 0.0f, 0.0f);
  for (const float3 &way :
       {head.up + side * 0.25f, side + head.up * 0.15f, head.up * 0.7f + side * 0.7f})
  {
    const float3 *tip = &around.first();
    for (const float3 &p : around) {
      if (math::dot(p - head.joint, way) > math::dot(*tip - head.joint, way)) {
        tip = &p;
      }
    }
    if (std::any_of(tips.begin(),
                    tips.end(),
                    [&](const float3 &other) { return math::distance(*tip, other) < 0.25f * R; }))
    {
      continue;
    }
    const std::optional<Ear> ear = ear_from(
        body, *tip, head.joint + side * (0.35f * R) + head.up * (0.3f * R), R, sign);
    if (!ear) {
      continue;
    }
    tips.append(*tip);
    const float3 outward = math::normalize(ear->root - (head.joint + head.up * (0.5f * R)));
    /* Not hanging: what runs down from the head is a leg or a fold of skin. */
    if (ear->tip.z > ear->root.z && ear->length >= EAR_LEN * R &&
        ear->length >= EAR_SLIM * ear->width &&
        (math::dot(ear->tip - ear->root, outward) >= EAR_OUT * ear->length ||
         ear->tip.z - ear->root.z >= EAR_UP * ear->length) &&
        ear->length < 4 * R)
    {
      out.append(*ear);
    }
  }
  std::stable_sort(
      out.begin(), out.end(), [](const Ear &a, const Ear &b) { return a.length > b.length; });
  Vector<Ear> kept;
  for (const Ear &ear : out) {
    if (std::none_of(
            kept.begin(),
            kept.end(),
            [&](const Ear &other) { return math::distance(ear.root, other.root) <= 0.3f * R; }))
    {
      kept.append(ear);
    }
  }
  const float3 mirror(sign, 1.0f, 1.0f);
  for (Ear &ear : kept) {
    ear.tip *= mirror;
    ear.root *= mirror;
    ear.middle *= mirror;
  }
  return kept;
}

/** \} */

}  // namespace

bool place_animal_head(const PartsContext &ctx,
                       const Vector<Chain> &chains,
                       PieceBones &pb,
                       JointIds &joints,
                       Vector<RecognizedHead> &report)
{
  if (!ctx.symmetric || ctx.multi || pb.bones.is_empty() || !ctx.ground) {
    return false;
  }
  auto base_name = [&](const BoneSpec &b) {
    return std::string_view(b.name).substr(std::min(ctx.prefix.size(), b.name.size()));
  };
  float top = *ctx.ground;
  for (const float3 &p : ctx.positions) {
    top = std::max(top, p.z);
  }
  const float height = top - *ctx.ground;
  /* Two pairs of legs on the ground, no shoulders: cheap, checked before the mesh is read. */
  Map<std::string, float2> mirrored; /* Lowest and highest point of every `.L` chain. */
  Set<std::string> leg_chains;
  for (const BoneSpec &b : pb.bones) {
    const std::string_view name = base_name(b);
    if (name.starts_with("shoulder")) {
      return false;
    }
    if (name.size() < 2 || !name.ends_with(".L") || name.starts_with("hand") ||
        name.starts_with("finger") || name.starts_with("thumb"))
    {
      continue;
    }
    /* `leg.002.L` belongs to the chain `leg`. */
    std::string chain(name.substr(0, name.size() - 2));
    const size_t dot = chain.find_last_of('.');
    if (dot != std::string::npos && dot + 1 < chain.size() &&
        chain.find_first_not_of("0123456789", dot + 1) == std::string::npos)
    {
      chain.resize(dot);
    }
    if (name.starts_with("leg")) {
      leg_chains.add(chain);
    }
    float2 &range = mirrored.lookup_or_add(
        chain, float2(std::numeric_limits<float>::max(), std::numeric_limits<float>::lowest()));
    range.x = std::min({range.x, b.head.z, b.tail.z});
    range.y = std::max({range.y, b.head.z, b.tail.z});
  }
  int legs = 0;
  for (const auto item : mirrored.items()) {
    legs += !item.key.starts_with("foot") && item.value.x - *ctx.ground < GATE_LEG_LOW * height &&
            item.value.y - *ctx.ground > GATE_LEG_HIGH * height;
  }
  if (std::max<int>(legs, leg_chains.size()) < 2) {
    return false;
  }

  const Body body(ctx);
  const float score = head_end_score(body);
  if (std::abs(score) < SCORE_MIN) {
    return false;
  }
  const float front = score > 0.0f ? -1.0f : 1.0f;
  const std::optional<AnimalHead> found = find_snout_head(body, front);
  if (!found) {
    return false;
  }
  const AnimalHead &head = *found;
  const float3 shift(ctx.x0, 0.0f, 0.0f);
  const float R = head.radius;
  const float3 joint = head.joint + shift;
  const float slack = 0.02f * ctx.diagonal;

  /* A bone of the back or neck that runs past the joint, into the snout or up to the top of the
   * skull: the neck would start at its end and point back. */
  auto runs_past = [&](const BoneSpec &b) {
    return math::dot(joint - b.tail, b.tail - b.head) < 0.0f && b.tail.z > joint.z - R &&
           std::abs(b.tail.y - joint.y) < 2.5f * R;
  };
  /* What the head replaces: everything around and in front of the joint but the legs. A bone
   * that carries something that stays, stays. */
  const int count = pb.bones.size();
  Vector<bool> drop(count, false);
  auto role_of = [&](const int k) {
    return pb.chain[k] >= 0 ? std::string_view(chains[pb.chain[k]].role) : std::string_view();
  };
  for (const int k : IndexRange(count)) {
    const BoneSpec &b = pb.bones[k];
    const float3 middle = math::midpoint(b.head, b.tail);
    drop[k] = pb.chain[k] >= 0 && !(k < pb.part.size() && pb.part[k] == 1) &&
              role_of(k) != "leg" && !base_name(b).starts_with("leg") &&
              (((middle.y - joint.y) * front > -0.2f * R && middle.z > joint.z - 2.5f * R &&
                std::abs(middle.y - joint.y) < 3.5f * R + head.length) ||
               (pb.side[k] == 0 && runs_past(b)));
  }
  /* BFA - a bone that was given back because something on it stays is never dropped again. Without
   * this memory an ear bone with a kept bone on it, on a dropped bone, was dropped and given back
   * for ever: the program stopped responding, and Esc is not read in here. Now every step drops a
   * bone or marks one that stays, each at most once, so it ends. */
  Vector<bool> stays(count, false);
  for (bool changed = true; changed;) {
    changed = false;
    for (const int k : IndexRange(count)) {
      const int up = pb.bones[k].parent;
      if (!drop[k] && up >= 0 && drop[up]) {
        /* A side chain of the head (an ear, a horn) goes with it, the body does not. */
        bool on_head = pb.side[k] != 0;
        const float3 tip = pb.bones[k].tail;
        on_head &= tip.z > joint.z - R && std::abs(tip.y - joint.y) < 3.0f * R + head.length &&
                   role_of(k) != "leg" && !base_name(pb.bones[k]).starts_with("leg");
        if (on_head && !stays[k]) {
          drop[k] = true;
        }
        else {
          drop[up] = false;
          stays[up] = true;
        }
        changed = true;
      }
    }
  }
  auto ears_from_limbs = [&]() {
    Map<int, Ear> limbs;
    for (const int k : IndexRange(count)) {
      if (!drop[k] || pb.side[k] != 'L' || pb.chain[k] < 0) {
        continue;
      }
      const BoneSpec &b = pb.bones[k];
      Ear &limb = limbs.lookup_or_add_cb(pb.chain[k], [&]() {
        Ear first;
        first.root = b.head - shift;
        first.width = 2.0f * b.radius_head;
        return first;
      });
      limb.tip = b.tail - shift;
    }
    Vector<Ear> out;
    for (Ear &limb : limbs.values()) {
      limb.middle = math::midpoint(limb.root, limb.tip);
      limb.length = math::distance(limb.root, limb.tip);
      if (limb.length >= EAR_LEN * R && limb.length < 4.0f * R &&
          limb.root.z > head.joint.z + 0.3f * R &&
          limb.tip.z - limb.root.z >= EAR_OUT * limb.length)
      {
        out.append(limb);
      }
    }
    std::sort(out.begin(), out.end(), [](const Ear &a, const Ear &b) {
      return a.length > b.length;
    });
    return out;
  };
  /* The ears, found before the bones they replace are chosen. */
  Vector<PlacedEar> placed;
  if (ctx.detail >= HAND_DEPTH_MEDIUM_FROM) {
    /* The two ears of a mesh are never the same to the last digit: when the one at +X gives nothing
     * the other one is tried, so that a mirrored mesh gets its ears too. */
    Vector<Ear> ears = find_ears(body, head, front, 1.0f);
    const int first_side = std::min<int>(ears.size(), 2);
    ears.resize(first_side);
    ears.extend(find_ears(body, head, front, -1.0f).as_span().take_front(2));
    if (ears.is_empty()) {
      /* A pair of side limbs that stands up on the head is a pair of ears too. */
      ears = ears_from_limbs();
      ears.resize(std::min<int>(ears.size(), 2));
    }
    for (const int e : ears.index_range()) {
      if (e == first_side && !placed.is_empty()) {
        break;
      }
      const Ear &ear = ears[e];
      /* The ear is only placed when it lies in the mesh on both sides. Its tip is on the surface
       * and is pulled toward the middle first. */
      const float3 mirror(-1.0f, 1.0f, 1.0f);
      /* A point in the wall of this ear or of its twin whose mirror image is in the mesh too:
       * the two sides of a thin ear are rarely the same to the last digit. */
      auto inside_both = [&](const float3 &p, float miss) -> std::optional<float3> {
        const float reach = 0.35f * R;
        const std::optional<float3> here = into_wall(body, p, ear.tip - ear.root, reach);
        const std::optional<float3> there = into_wall(
            body, p * mirror, (ear.tip - ear.root) * mirror, reach);
        Vector<float3> candidates;
        if (here) {
          candidates.append(*here);
        }
        if (there) {
          candidates.append(*there * mirror);
        }
        if (here && there) {
          candidates.append(math::midpoint(*here, *there * mirror));
        }
        /* And a hair beside them. */
        const float hair = 0.002f * body.diagonal();
        for (const float off : {0.0f, hair, -hair, 2.0f * hair, -2.0f * hair}) {
          for (const int axis : IndexRange(3)) {
            for (float3 c : candidates) {
              c[axis] += off;
              if (is_inside(body, c) && is_inside(body, c * mirror)) {
                return c;
              }
            }
            if (off == 0.0f) {
              break;
            }
          }
        }
        /* Inside one ear and less than `miss` beside the wall of the other one. */
        std::optional<float3> best;
        for (const float3 &c : candidates) {
          const bool left = is_inside(body, c), right = is_inside(body, c * mirror);
          const float d = std::max(left ? 0.0f : distance_to_surface(body, c),
                                   right ? 0.0f : distance_to_surface(body, c * mirror));
          if ((left || right) && d < miss) {
            miss = d;
            best = c;
          }
        }
        return best;
      };
      /* First with both joints inside both ears, then with a small miss in one of them. */
      for (const float miss : {0.0f, EAR_MISS * R}) {
        const std::optional<float3> root = inside_both(ear.root, miss);
        if (!root) {
          continue;
        }
        /* The farthest point from the root that is in both ears, on the way to the tip. A bone
         * shorter than half the ear is not placed. */
        std::optional<float3> pulled;
        for (const float share : {0.12f, 0.2f, 0.3f, 0.4f, 0.5f, 0.65f, 0.8f, 1.0f, 1.2f, 1.4f}) {
          pulled = inside_both(share <= 1.0f ?
                                   math::interpolate(ear.tip, ear.middle, share) :
                                   math::interpolate(ear.middle, ear.root, share - 1.0f),
                               miss);
          if (pulled && math::distance(*pulled, *root) >= 0.5f * ear.length) {
            break;
          }
          pulled.reset();
        }
        if (pulled) {
          placed.append({*root, *pulled, inside_both(ear.middle, miss), 0.3f * ear.width});
          break;
        }
      }
    }
  }
  /* A side chain of the body that lies in an ear is that ear: it goes. */
  Vector<bool> in_ear(count, false);
  for (const int k : IndexRange(count)) {
    const BoneSpec &b = pb.bones[k];
    if (drop[k] || pb.side[k] == 0 || role_of(k) == "leg" || base_name(b).starts_with("leg")) {
      continue;
    }
    float3 middle = math::midpoint(b.head, b.tail) - shift;
    middle.x = std::abs(middle.x);
    for (const PlacedEar &ear : placed) {
      float3 root = ear.root, tip = ear.tip;
      root.x = std::abs(root.x);
      tip.x = std::abs(tip.x);
      float3 closest;
      closest_to_line_segment_v3(closest, middle, root, tip);
      in_ear[k] |= math::distance(middle, closest) <
                   std::max(0.6f * R, 0.35f * math::distance(root, tip));
    }
  }
  for (bool changed = true; changed;) {
    changed = false;
    for (const int k : IndexRange(count)) {
      const int up = pb.bones[k].parent;
      if (!drop[k] && !in_ear[k] && up >= 0 && in_ear[up]) {
        in_ear[up] = false;
        changed = true;
      }
    }
  }
  for (const int k : IndexRange(count)) {
    drop[k] |= in_ear[k];
  }
  /* The spine bone the neck starts from: the one that ends nearest to the joint. */
  int spine_end = -1;
  float nearest = std::numeric_limits<float>::max();
  for (const int k : IndexRange(count)) {
    const BoneSpec &b = pb.bones[k];
    if (drop[k] || pb.side[k] != 0 || b.no_deform || pb.chain[k] < 0) {
      continue;
    }
    const float d = math::distance(b.tail, joint);
    if (d < nearest) {
      nearest = d;
      spine_end = k;
    }
  }
  if (spine_end < 0) {
    return false;
  }

  int joint_number = 0;
  auto new_joint = [&]() {
    return joints
        .emplace(std::array<int, 4>{ctx.piece_index, 11, joint_number++, 0}, int(joints.size()))
        .first->second;
  };
  /* The last bone of the back that ends less than a head radius away from the joint is made to end
   * there, one that starts that near goes: a stub of a neck inside the skull would turn the head
   * only. Not when something else hangs on it. */
  auto carries_nothing = [&](const int bone) {
    for (const int k : IndexRange(count)) {
      if (!drop[k] && k != bone &&
          (pb.bones[k].parent == bone || pb.bones[k].joint_head == pb.bones[bone].joint_tail))
      {
        return false;
      }
    }
    return true;
  };
  auto is_back = [&](const int k) {
    return k >= 0 && !drop[k] && pb.side[k] == 0 && pb.chain[k] >= 0 && !pb.bones[k].no_deform;
  };
  while (math::distance(pb.bones[spine_end].head, joint) < R && carries_nothing(spine_end) &&
         is_back(pb.bones[spine_end].parent))
  {
    drop[spine_end] = true;
    spine_end = pb.bones[spine_end].parent;
  }
  const bool stretched = math::distance(pb.bones[spine_end].tail, joint) < R &&
                         carries_nothing(spine_end) && is_back(pb.bones[spine_end].parent);
  if (stretched) {
    pb.bones[spine_end].tail = joint;
    pb.bones[spine_end].joint_tail = new_joint();
  }
  const bool neck_needed = math::distance(pb.bones[spine_end].tail, joint) > slack;

  /* Names that the head takes are freed: a chain of the body called `head` is a spine bone. So is
   * a neck or a part of the back that was taken for the tail. */
  Set<std::string> taken;
  for (const int k : IndexRange(count)) {
    if (!drop[k]) {
      taken.add(pb.bones[k].name);
    }
  }
  Vector<bool> to_spine(count, false);
  for (const int k : IndexRange(count)) {
    const std::string_view name = base_name(pb.bones[k]);
    to_spine[k] = !drop[k] && pb.side[k] == 0 &&
                  (name.starts_with("head") || name.starts_with("neck") ||
                   name.starts_with("jaw") || name.starts_with("snout"));
  }
  for (int k = spine_end; k >= 0; k = pb.bones[k].parent) {
    to_spine[k] |= base_name(pb.bones[k]).starts_with("tail");
  }
  /* Without a neck of its own the bone that ends at the joint is the neck. */
  if (!neck_needed && (stretched || base_name(pb.bones[spine_end]).starts_with("tail"))) {
    pb.bones[spine_end].name = ctx.prefix + "neck";
    taken.add(pb.bones[spine_end].name);
    to_spine[spine_end] = false;
  }
  int number = 1;
  for (const int k : IndexRange(count)) {
    if (to_spine[k]) {
      char spine[64];
      do {
        std::snprintf(spine, sizeof(spine), "spine.%03d", number++);
      } while (taken.contains(ctx.prefix + spine));
      pb.bones[k].name = ctx.prefix + spine;
      taken.add(pb.bones[k].name);
    }
  }

  auto bone =
      [&](const std::string &name, const float3 &from, const float3 &to, const float radius) {
        BoneSpec b;
        b.name = ctx.prefix + name;
        b.head = from;
        b.tail = to;
        b.radius_head = b.radius_tail = b.weight_radius_head = radius;
        b.group = pb.bones[spine_end].group;
        return b;
      };

  PieceBones out;
  Vector<int> new_of(count, -1);
  auto append = [&](BoneSpec b, const char side, const int chain) {
    out.bones.append(std::move(b));
    out.chain.append(chain);
    out.side.append(side);
    out.part.append(0);
    return int(out.bones.size()) - 1;
  };
  for (const int k : IndexRange(count)) {
    if (drop[k]) {
      continue;
    }
    int p = pb.bones[k].parent;
    while (p >= 0 && drop[p]) {
      p = pb.bones[p].parent;
    }
    BoneSpec b = pb.bones[k];
    b.parent = p >= 0 ? new_of[p] : -1;
    /* A connected bone is built from the tail of its parent: with another parent it would move. */
    b.connect = b.connect && b.parent >= 0 &&
                math::distance(b.head, out.bones[b.parent].tail) < 1e-5f;
    new_of[k] = append(std::move(b), pb.side[k], pb.chain[k]);
    out.part.last() = k < pb.part.size() ? pb.part[k] : 0;
  }

  const float3 neck_start = pb.bones[spine_end].tail;
  int last = new_of[spine_end];
  int last_joint = pb.bones[spine_end].joint_tail;
  if (neck_needed) {
    BoneSpec neck = bone("neck", neck_start, joint, 0.6f * R);
    neck.parent = last;
    neck.connect = math::distance(neck_start, out.bones[last].tail) < 1e-5f;
    neck.joint_head = neck.connect ? last_joint : new_joint();
    last_joint = neck.joint_tail = new_joint();
    last = append(std::move(neck), 0, 0);
  }
  BoneSpec skull = bone("head", joint, head.brow + shift, 0.7f * R);
  /* Thin at its lower end, where the jaw and the neck are close. */
  skull.weight_radius_head = 0.35f * R;
  skull.parent = last;
  skull.connect = math::distance(skull.head, out.bones[last].tail) < 1e-5f;
  skull.joint_head = skull.connect ? last_joint : new_joint();
  skull.joint_tail = new_joint();
  const int skull_at = append(std::move(skull), 0, 0);

  auto child = [&](const std::string &name, const Segment &s, const char side) {
    BoneSpec b = bone(name, s.head + shift, s.tip + shift, s.radius);
    b.parent = skull_at;
    b.joint_head = new_joint();
    b.joint_tail = new_joint();
    return append(std::move(b), side, 0);
  };
  RecognizedHead recognized;
  recognized.prefix = ctx.prefix;
  recognized.animal = true;
  child("snout", *head.snout, 0);
  if (ctx.detail >= HAND_DEPTH_MEDIUM_FROM) {
    if (head.jaw) {
      child("jaw", *head.jaw, 0);
      recognized.has_mouth = true;
      recognized.open_mouth = head.open;
      recognized.mouth_hinge = head.jaw->head + shift;
      recognized.mouth_corner = head.mouth_corner + shift;
      recognized.mouth_above = recognized.mouth_hinge +
                               float3(
                                   0.0f, 0.0f, math::distance(head.jaw->head, head.mouth_corner));
    }
    for (const int i : placed.index_range()) {
      const PlacedEar &ear = placed[i];
      const std::string name = i == 0 ? "ear" : "ear.B";
      const bool two = ctx.detail >= HAND_DEPTH_HIGH_FROM && ear.bend.has_value();
      for (const char side : {'L', 'R'}) {
        const float3 flip = side == 'L' ? float3(1.0f) : float3(-1.0f, 1.0f, 1.0f);
        const Segment whole = {ear.root * flip, ear.tip * flip, ear.radius};
        const std::string suffix = std::string(".") + side;
        if (!two) {
          child(name + suffix, whole, side);
          continue;
        }
        const float3 bend = *ear.bend * flip;
        const int lower = child(name + ".01" + suffix, {whole.head, bend, whole.radius}, side);
        BoneSpec upper = bone(name + ".02" + suffix, bend + shift, whole.tip + shift, whole.radius);
        upper.parent = lower;
        upper.connect = true;
        upper.joint_head = out.bones[lower].joint_tail;
        upper.joint_tail = new_joint();
        append(std::move(upper), side, 0);
      }
    }
  }
  report.append(std::move(recognized));
  pb = std::move(out);
  return true;
}

}  // namespace blender::ed::armature::from_mesh
