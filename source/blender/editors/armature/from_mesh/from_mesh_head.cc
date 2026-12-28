/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh, heads (#7373). The tool knows legs, arms, hands and feet, but the
 * centre line of a head is a short piece of spine with stubs on it. This puts a small template
 * on the head of a standing body instead: `neck`, `head` (the skull volume), at Detail Medium and
 * up a `jaw` for the lower face, and the ears that stick out as `ear.L/R`.
 *
 * - The head is what stands above the shoulder joints: a mirrored body with two legs and both
 *   shoulders found. Nothing else gets a head (props, hands, feet and animals keep their bones).
 * - The neck is the narrowest cross section above the shoulders, when there is one.
 * - The head joint lies about one head radius below the widest cross section.
 * - The front is where the toes point; without feet it is the -Y side.
 * - The chin is read from the profile of the face: going up from the neck, it is where the outline
 *   steps forward from the throat. The jaw runs from under the ears to just behind the
 *   chin. No step to a throat, or a line that leaves the head: no jaw.
 */

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <limits>
#include <optional>
#include <utility>

#include "BLI_array.hh"
#include "BLI_convexhull_2d.hh"
#include "BLI_math_base.hh"
#include "BLI_math_geom.hh"
#include "BLI_math_vector.hh"
#include "BLI_set.hh"

#include "from_mesh_parts.hh"
#include "from_mesh_section.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/** The head stands at least this high above the shoulder joints (share of the box diagonal). */
constexpr float HEAD_HEIGHT_MIN = 0.07f;
/** Cross sections between the shoulders and the top. */
constexpr int LEVELS = 40;
/** The neck is looked for in this lower share of the height above the shoulders ... */
constexpr float NECK_RANGE = 0.6f;
/** ... and is one when it is narrower than this share of the widest section above it. */
constexpr float NECK_NARROWING = 0.75f;
/** The head joint lies this many head radii below the widest section. */
constexpr float BALL_DROP = 1.1f;
/** The skull ends where the sections get smaller than this share of the widest one: what stands
 * higher (tall ears, hair spikes, an antenna) is not part of the head's volume. */
constexpr float SKULL_AREA = 0.1f;
/** At least this share of the way from the neck to the top is head bone. */
constexpr float HEAD_SHARE_MIN = 0.35f;
/** The throat reaches at most this share of the depth of the face in front of the middle of the
 * head. The chin is where the outline is half way from the throat to the face. */
constexpr float THROAT_DEPTH = 0.75f;
/** BFA - jaw and brows that came and went (#7373): the narrowest section of a short neck can be
 * the one right above the edge of the chin. The throat is then the section below it, when the
 * outline steps back by this share of the depth of the face between the two. */
constexpr float CHIN_STEP = 0.25f;
/** Hinge and tip of the jaw: height above the chin (share of the height from chin to top), and the
 * tip as a share of the way from the middle of the head to the outline of the chin. */
constexpr float HINGE_HEIGHT = 0.35f, TIP_HEIGHT = 0.06f, TIP_DEPTH = 0.8f;
/** The head joint is at most this many head radii behind or before the middle of the head (a
 * hunched body carries its head in front of the neck). */
constexpr float JOINT_OFF_MIDDLE = 0.5f;
/** BFA - heads round 2 (#7373): the mouth line of the weight split (study 10): a notch of the
 * profile in this range of the height from the chin to the top, at least this deep (share of that
 * height), below the nose tip which is looked for above #MOUTH_NOSE_MIN. Without one: this high.
 */
constexpr float MOUTH_LOW = 0.1f, MOUTH_HIGH = 0.32f, MOUTH_NOTCH = 0.006f, MOUTH_DEFAULT = 0.2f;
constexpr float MOUTH_NOSE_MIN = 0.18f;
/** The lips meet between these shares of the way from the chin to the tip of the nose. Below is
 * the fold over the chin, above the hollow under the nose, which is often the deeper one: with it
 * the upper lip went down with the jaw. */
constexpr float MOUTH_NOSE_LOW = 0.38f, MOUTH_NOSE_HIGH = 0.72f;
/** BFA - heads round 2 (#7373): the neck starts at most this many head half widths further forward
 * than the head joint. Upright and leaning bodies of the test set stay below it, a hunched zombie
 * whose center line ran into the tongue is far above. */
constexpr float NECK_AHEAD = 0.5f;
/** BFA - heads round 2 (#7373): on a body without sides a bone this many head half widths from the
 * head joint (seen from above) is something held, not a part of the head. */
constexpr float HEAD_REACH = 1.8f;
/** Weight radii as shares of the head's half width: with a skull as thick as the head the chin was
 * as near to the skull bone as to the jaw, and the Smooth weights gave the jaw nothing. */
constexpr float SKULL_RADIUS = 0.7f, JAW_RADIUS = 0.25f, NECK_RADIUS = 0.4f;

struct Level {
  float z = 0.0f;
  float area = 0.0f;
  /** Area of the outline without its hollows: an open mouth cuts deep into the area of the face.
   */
  float hull_area = 0.0f;
  float3 centre = float3(0.0f);
  /** The back and front most y of the outline. */
  float y_min = 0.0f, y_max = 0.0f;
  float x_half = 0.0f;
};

float hull_area(Span<float2> corners)
{
  Array<int> hull(corners.size());
  const int size = BLI_convexhull_2d(corners, hull.data());
  Vector<float2> points;
  for (const int i : IndexRange(size)) {
    points.append(corners[hull[i]]);
  }
  return size < 3 ? 0.0f : math::area_poly(points);
}

/** The outline of the body near the mirror plane at height `z`: the largest one and those that
 * overlap it (a face and hair that are shells of their own make one head). */
Level level_at(const PartsContext &ctx, const float z, const float half_width)
{
  Level out;
  out.z = z;
  const Section section = section_mesh(
      ctx.positions, ctx.tris, float3(ctx.x0, 0.0f, z), float3(0.0f, 0.0f, 1.0f));
  struct Outline {
    float area, centre_y, y_min, y_max, x_half;
  };
  Vector<Outline> outlines;
  int largest = -1;
  Span<float2> largest_corners;
  for (const SectionLoop &loop : section.loops) {
    if (std::abs(loop.centroid.x - ctx.x0) > half_width) {
      continue;
    }
    Outline o = {loop.area,
                 loop.centroid.y,
                 std::numeric_limits<float>::max(),
                 std::numeric_limits<float>::lowest(),
                 0.0f};
    for (const float2 &c : loop.corners) {
      const float3 p = section.point + section.axis_u * c.x + section.axis_v * c.y;
      o.y_min = std::min(o.y_min, p.y);
      o.y_max = std::max(o.y_max, p.y);
      o.x_half = std::max(o.x_half, std::abs(p.x - ctx.x0));
    }
    if (largest < 0 || o.area > outlines[largest].area) {
      largest = outlines.size();
      largest_corners = loop.corners;
    }
    outlines.append(o);
  }
  if (largest < 0) {
    return out;
  }
  const Outline base = outlines[largest];
  out.hull_area = hull_area(largest_corners);
  out.area = base.area;
  out.x_half = base.x_half;
  out.y_min = base.y_min;
  out.y_max = base.y_max;
  float weight = 0.0f, sum = 0.0f;
  for (const Outline &o : outlines) {
    if (o.y_max < base.y_min || o.y_min > base.y_max) {
      continue;
    }
    weight += o.area;
    sum += o.area * o.centre_y;
    out.y_min = std::min(out.y_min, o.y_min);
    out.y_max = std::max(out.y_max, o.y_max);
  }
  out.centre = float3(ctx.x0, sum / weight, z);
  return out;
}

bool is_inside(const PartsContext &ctx, const float3 &p)
{
  const Section section = section_mesh(ctx.positions, ctx.tris, p, float3(0.0f, 0.0f, 1.0f));
  return std::any_of(section.loops.begin(), section.loops.end(), [&](const SectionLoop &loop) {
    return section.contains(loop, p);
  });
}

/** The jaw bone and the mouth line, see #mouth_corner. */
struct JawLine {
  float3 hinge, tip, mouth;
};

/** Where the head of a body is. */
struct HeadShape {
  /** The base of the neck and the head joint (equal heights: no neck). */
  float3 neck_base, joint;
  float top = 0.0f;
  /** The jaw, when the face has a chin. */
  std::optional<JawLine> jaw;
  float half_width = 0.0f;
  bool neck = false;
};

/** BFA - heads round 2 (#7373): how far the face reaches in front of `middle_y` at height `z`,
 * right beside the mirror plane. The corners of an open mouth and the cheeks do not count. */
float profile_depth(const PartsContext &ctx,
                    const float z,
                    const float half_width,
                    const float middle_y,
                    const float front)
{
  /* A hair beside the plane, where many meshes have their vertices. */
  const float x = ctx.x0 + 0.01f * half_width;
  const Section section = section_mesh(
      ctx.positions, ctx.tris, float3(ctx.x0, 0.0f, z), float3(0.0f, 0.0f, 1.0f));
  float depth = std::numeric_limits<float>::lowest();
  for (const SectionLoop &loop : section.loops) {
    auto corner = [&](const int i) {
      const float2 c = loop.corners[i];
      return section.point + section.axis_u * c.x + section.axis_v * c.y;
    };
    for (const int i : loop.corners.index_range()) {
      const float3 a = corner(i), b = corner((i + 1) % loop.corners.size());
      if ((a.x < x) != (b.x < x)) {
        const float y = math::interpolate(a.y, b.y, (x - a.x) / (b.x - a.x));
        depth = std::max(depth, front * (y - middle_y));
      }
    }
  }
  return depth;
}

/**
 * BFA - heads round 2 (#7373): where the mouth line ends in front, for the weight split: the
 * deepest notch of the profile between #MOUTH_LOW and #MOUTH_HIGH of the height from the chin to
 * the top, when it is at least #MOUTH_NOTCH of that height deep, else #MOUTH_DEFAULT (study 10).
 * The notch is a hollow with the face reaching further both below it and above it, up to the tip
 * of the nose, where lips can be (#MOUTH_NOSE_LOW, #MOUTH_NOSE_HIGH). No value without a notch.
 */
std::optional<float> mouth_notch(const PartsContext &ctx,
                                 const float half_width,
                                 const float middle_y,
                                 const float chin_z,
                                 const float height,
                                 const float front)
{
  constexpr int STEPS = 81;
  Array<float> depth(STEPS);
  Array<float> at(STEPS);
  for (const int i : IndexRange(STEPS)) {
    at[i] = 0.5f * i / (STEPS - 1);
    depth[i] = profile_depth(ctx, chin_z + at[i] * height, half_width, middle_y, front);
  }
  int nose = 0;
  for (const int i : IndexRange(STEPS)) {
    if (at[i] > MOUTH_NOSE_MIN && (at[nose] <= MOUTH_NOSE_MIN || depth[i] > depth[nose])) {
      nose = i;
    }
  }
  std::optional<float> mouth;
  float deepest = MOUTH_NOTCH * height;
  for (int i = 1; i < nose; i++) {
    if (at[i] < std::max(MOUTH_LOW, MOUTH_NOSE_LOW * at[nose]) ||
        at[i] > std::min(MOUTH_HIGH, MOUTH_NOSE_HIGH * at[nose]) ||
        depth[i] == std::numeric_limits<float>::lowest())
    {
      continue;
    }
    if (depth[i] > depth[i - 1] || depth[i] > depth[i + 1]) {
      continue; /* On the slope of the hollow under the nose, not the bottom of a notch. */
    }
    const float below = *std::max_element(depth.begin(), depth.begin() + i);
    const float above = *std::max_element(depth.begin() + i + 1, depth.begin() + nose + 1);
    const float notch = std::min(below, above) - depth[i];
    if (notch > deepest) {
      deepest = notch;
      /* An open mouth is a wide notch: the line runs through the middle of it. */
      int low = i, high = i;
      while (depth[low - 1] < depth[i] + 0.5f * notch) {
        low--;
      }
      while (depth[high + 1] < depth[i] + 0.5f * notch) {
        high++;
      }
      mouth = chin_z + 0.5f * (at[low] + at[high]) * height;
    }
  }
  return mouth;
}

/**
 * The hinge and the tip of the jaw, see the top of this file. `levels` are the sections from low
 * to high, `first` is the neck (or the shoulders), `widest` the one the skull is measured at,
 * `middle_y` the middle of the head there, `front` the sign of the face side in Y.
 */
std::optional<JawLine> jaw_line(const PartsContext &ctx,
                                Span<Level> levels,
                                const int first,
                                const int widest,
                                const float middle_y,
                                const float top,
                                const float front,
                                const float half_width)
{
  auto depth = [&](const Level &level) {
    return level.area > 0.0f ? front * ((front < 0.0f ? level.y_min : level.y_max) - middle_y) :
                               0.0f;
  };
  /* The depth of the face: three quarters of the sections below the widest one reach at most this
   * far. A peak or a quiff of hair on a few of them is not the face. */
  Vector<float> depths;
  for (const int i : IndexRange(first, widest - first + 1)) {
    depths.append(depth(levels[i]));
  }
  std::sort(depths.begin(), depths.end());
  const float face = depths[depths.size() * 3 / 4];
  int throat = first;
  for (const int i : IndexRange(first, widest - first + 1)) {
    if (levels[i].area > 0.0f && depth(levels[i]) < depth(levels[throat])) {
      throat = i;
    }
  }
  /* BFA - jaw and brows that came and went (#7373): the sections start at the shoulder joints, so
   * they lie a little higher or lower on the head whenever the arms are read differently (a mitten
   * that is recognized). On a body with a short neck the narrowest one then was the one below or
   * the one above the edge of the chin, and in the second case there was no throat and no jaw. */
  if (throat == first && first > 0 && levels[first - 1].area > 0.0f &&
      depth(levels[first]) - depth(levels[first - 1]) > CHIN_STEP * face)
  {
    throat = first - 1;
  }
  const float back = depth(levels[throat]);
  if (face <= 0.0f || back > THROAT_DEPTH * face) {
    return std::nullopt; /* No throat below the face. */
  }
  int chin = throat;
  while (chin < widest && depth(levels[chin]) < 0.5f * (back + face)) {
    chin++;
  }
  const float chin_z = levels[chin].z;
  const float height = top - chin_z;
  const float3 hinge(ctx.x0, middle_y, chin_z + HINGE_HEIGHT * height);
  /* The depth a little above the edge of the chin, where the outline has its full reach. */
  const float reach = depth(levels[std::min(chin + 1, widest)]);
  if (!is_inside(ctx, hinge)) {
    return std::nullopt;
  }
  /* Down from an open mouth into the lower jaw, else back toward the hinge until it is inside. */
  for (const float share : {1.0f, 0.9f, 0.8f, 0.7f, 0.6f}) {
    for (const float down : {0.0f, 0.04f, 0.08f}) {
      const float3 tip(ctx.x0,
                       middle_y + front * TIP_DEPTH * share * reach,
                       chin_z +
                           (math::interpolate(HINGE_HEIGHT, TIP_HEIGHT, share) - down) * height);
      if (is_inside(ctx, tip)) {
        /* BFA - heads round 2 (#7373): the mouth line runs from the hinge to the face. */
        std::optional<float> mouth_z = mouth_notch(
            ctx, half_width, middle_y, chin_z, height, front);
        if (!mouth_z && chin > throat) {
          /* BFA - jaw and brows that came and went (#7373): the edge of the chin lies up to one
           * section lower than `chin_z`. That is enough to push the lips out of the range where
           * they are looked for, and the mouth jumped up by a tenth of the head (the brows went
           * with it, a face is measured from the mouth). So the edge is measured closely. */
          float below = levels[chin - 1].z, edge = chin_z;
          for ([[maybe_unused]] const int step : IndexRange(6)) {
            const float z = 0.5f * (below + edge);
            (depth(level_at(ctx, z, half_width)) < 0.5f * (back + face) ? below : edge) = z;
          }
          mouth_z = mouth_notch(ctx, half_width, middle_y, edge, top - edge, front);
        }
        const float3 mouth(
            ctx.x0, middle_y + front * reach, mouth_z.value_or(chin_z + MOUTH_DEFAULT * height));
        return JawLine{hinge, tip, mouth};
      }
    }
  }
  return std::nullopt;
}

std::optional<HeadShape> find_head(const PartsContext &ctx,
                                   const float shoulder_z,
                                   const float shoulder_half,
                                   const float front)
{
  float top = shoulder_z;
  for (const float3 &p : ctx.positions) {
    if (std::abs(p.x - ctx.x0) < shoulder_half) {
      top = std::max(top, p.z);
    }
  }
  if (top - shoulder_z < HEAD_HEIGHT_MIN * ctx.diagonal) {
    return std::nullopt;
  }
  Vector<Level> levels;
  for (const int i : IndexRange(LEVELS)) {
    const float z = math::interpolate(shoulder_z, top, (i + 0.5f) / LEVELS);
    levels.append(level_at(ctx, z, shoulder_half));
  }
  float largest = 0.0f;
  for (const Level &level : levels) {
    largest = std::max(largest, level.area);
  }
  int count = 0;
  for (const int i : IndexRange(LEVELS)) {
    if (levels[i].area >= SKULL_AREA * largest && largest > 0.0f) {
      count = i + 1;
    }
  }
  if (count == 0) {
    return std::nullopt;
  }
  if (count < LEVELS) {
    top = math::interpolate(shoulder_z, top, float(count) / LEVELS);
    levels.resize(count);
  }
  /* The neck: the narrowest section low down with a clearly wider one above. */
  int neck = -1;
  for (const int i : IndexRange(int(count * NECK_RANGE))) {
    if (levels[i].area <= 0.0f || (neck >= 0 && levels[i].hull_area >= levels[neck].hull_area)) {
      continue;
    }
    float above = 0.0f;
    for (int k = i + 1; k < count; k++) {
      above = std::max(above, levels[k].hull_area);
    }
    if (levels[i].hull_area <= NECK_NARROWING * above) {
      neck = i;
    }
  }
  const int first = std::max(neck, 0);
  int widest = first;
  for (int i = first; i < count; i++) {
    if (levels[i].area > levels[widest].area) {
      widest = i;
    }
  }
  if (levels[widest].area <= 0.0f) {
    return std::nullopt;
  }

  HeadShape head;
  head.neck = neck >= 0;
  head.top = top;
  const float base_z = shoulder_z;
  const float low = head.neck ? levels[neck].z : shoulder_z;
  const float radius = std::sqrt(levels[widest].area / float(M_PI));
  const float joint_z = std::clamp(levels[widest].z - BALL_DROP * radius,
                                   low,
                                   std::max(top - HEAD_SHARE_MIN * (top - low), low));
  /* The middle of the head: the median of the sections about as large as the widest one, so that a
   * ponytail or a cap on some of them does not count. */
  Vector<float> middles;
  for (const int i : IndexRange(first, count - first)) {
    if (levels[i].area >= 0.5f * levels[widest].area) {
      middles.append(levels[i].centre.y);
    }
  }
  std::sort(middles.begin(), middles.end());
  const float middle_y = middles[middles.size() / 2];
  float joint_y = middle_y;
  float nearest = std::numeric_limits<float>::max();
  for (const Level &level : levels) {
    if (level.area <= 0.0f || level.z < joint_z - 0.5f * radius) {
      continue;
    }
    head.half_width = std::max(head.half_width, level.x_half);
    if (std::abs(level.z - joint_z) < nearest) {
      nearest = std::abs(level.z - joint_z);
      joint_y = level.centre.y;
    }
  }
  if (head.half_width <= 0.0f) {
    return std::nullopt;
  }
  joint_y = std::clamp(
      joint_y, middle_y - JOINT_OFF_MIDDLE * radius, middle_y + JOINT_OFF_MIDDLE * radius);
  head.joint = float3(ctx.x0, joint_y, joint_z);
  head.jaw = jaw_line(ctx, levels, first, widest, middle_y, top, front, shoulder_half);
  const Level base = level_at(ctx, levels[0].z, shoulder_half);
  head.neck_base = float3(ctx.x0,
                          head.neck ? levels[neck].centre.y :
                                      (base.area > 0.0f ? base.centre.y : joint_y),
                          std::min(base_z, joint_z));
  return head;
}

}  // namespace

void place_heads(const PartsContext &piece,
                 const Vector<Chain> &chains,
                 const std::optional<PlainShoulders> &plain,
                 PieceBones &pb,
                 JointIds &joints,
                 Vector<RecognizedHead> &report)
{
  if ((!piece.symmetric && !plain) || pb.bones.is_empty()) {
    return;
  }
  /* BFA - heads round 2 (#7373): a body without sides has the middle of its head where the
   * shoulders say. */
  PartsContext ctx = piece;
  if (plain) {
    ctx.x0 = plain->x0;
  }
  int role_legs = 0;
  for (const Chain &c : chains) {
    role_legs += c.role == "leg";
  }
  /* Legs: by the role of the chains, else (a T pose with no roles for them) by their shape. */
  const bool biped = role_legs == 2 ||
                     (role_legs == 0 &&
                      find_biped_legs(ctx, chains, pb, FOOT_LEG_MIN).size() == 2);
  const std::string &prefix = ctx.prefix;
  auto base_name = [&](const BoneSpec &b) {
    return std::string_view(b.name).substr(std::min(prefix.size(), b.name.size()));
  };
  /* BFA - heads round 2 (#7373): clothes or a backpack add a second pair of side limbs, which can
   * take the plain name (`shoulder`, the real one is then `shoulder.B`). The arms are on the
   * pair whose joint is highest. */
  int shoulders[2] = {-1, -1};
  Vector<int> all_shoulders;
  float front_sum = 0.0f;
  for (const int k : pb.bones.index_range()) {
    const BoneSpec &b = pb.bones[k];
    const std::string_view name = base_name(b);
    if (name.starts_with("shoulder")) {
      all_shoulders.append(k);
      if (plain) {
        for (const int side : IndexRange(2)) {
          if (b.name == plain->names[side]) {
            shoulders[side] = k;
          }
        }
      }
      else if (name.ends_with(".L") &&
               (shoulders[0] < 0 || b.tail.z > pb.bones[shoulders[0]].tail.z))
      {
        std::string twin = b.name;
        twin.back() = 'R';
        for (const int other : pb.bones.index_range()) {
          if (pb.bones[other].name == twin) {
            shoulders[0] = k;
            shoulders[1] = other;
          }
        }
      }
    }
    else if (name.starts_with("foot")) {
      front_sum += b.tail.y - b.head.y;
    }
  }
  if (shoulders[0] < 0 || shoulders[1] < 0) {
    return;
  }
  /* BFA - heads round 2 (#7373): a body whose feet do not reach the ground (something lies lower,
   * it sits or floats) is still a body when both arms end in a recognized hand. */
  auto has_hand = [&](const int shoulder_bone) {
    for (const int k : pb.bones.index_range()) {
      if (k < pb.part.size() && pb.part[k] == 1) {
        for (int up = k; up >= 0; up = pb.bones[up].parent) {
          if (up == shoulder_bone) {
            return true;
          }
        }
      }
    }
    return false;
  };
  if (!plain && !biped && !(role_legs == 0 && has_hand(shoulders[0]) && has_hand(shoulders[1]))) {
    return;
  }
  const float front = front_sum > 0.0f ? 1.0f : -1.0f;
  const float3 shoulder = pb.bones[shoulders[0]].tail;
  const std::optional<HeadShape> found = find_head(
      ctx, shoulder.z, std::abs(shoulder.x - ctx.x0), front);
  if (!found) {
    return;
  }
  const HeadShape &head = *found;
  const float slack = 0.02f * ctx.diagonal;

  /* What the head replaces: every bone that lies wholly above the base of the neck, except the
   * arms, the shoulders and recognized parts. */
  const int count = pb.bones.size();
  auto role_of = [&](const int k) {
    return pb.chain[k] >= 0 ? std::string_view(chains[pb.chain[k]].role) : std::string_view();
  };
  auto above = [&](const int k, const float z) {
    return pb.bones[k].head.z > z - slack && pb.bones[k].tail.z > z - slack;
  };
  /* BFA - heads round 2 (#7373): without sides a weapon can be held high; only what stands where
   * the head is belongs to it. */
  auto on_head = [&](const float3 &p) {
    return math::distance(float2(p.x, p.y), float2(head.joint.x, head.joint.y)) <
           HEAD_REACH * head.half_width;
  };
  /* The spine: the main chain and what the shoulders hang on (the back can be a chain of its own,
   * see #place_shoulders). */
  Vector<bool> trunk(count, false);
  for (const int s : all_shoulders) {
    for (int k = pb.bones[s].parent; k >= 0; k = pb.bones[k].parent) {
      trunk[k] = !pb.bones[k].no_deform;
    }
  }
  for (const int k : IndexRange(count)) {
    trunk[k] = (trunk[k] || pb.chain[k] == 0) && pb.side[k] == 0;
  }
  /* BFA - shoulders of tapered arms (#7373): the highest end of the spine below the neck. A branch
   * that starts right there and runs into the head is the old neck, also when the spine ends well
   * below the shoulders: kept, it lay on top of the new neck and the whole rig lost its mirror. */
  float3 spine_top(0.0f, 0.0f, std::numeric_limits<float>::lowest());
  for (const int k : IndexRange(count)) {
    if (trunk[k] && !above(k, head.neck_base.z) && pb.bones[k].tail.z > spine_top.z) {
      spine_top = pb.bones[k].tail;
    }
  }
  Vector<bool> drop(count, false), ear(count, false);
  int spine_end = -1;
  float spine_end_z = std::numeric_limits<float>::lowest();
  for (const int k : IndexRange(count)) {
    const BoneSpec &b = pb.bones[k];
    const bool part = k < pb.part.size() && pb.part[k] == 1;
    /* The arms are what hangs on a shoulder bone; in a T pose they are as high as the neck. */
    bool arm = role_of(k) == "leg";
    for (int up = k; up >= 0 && !arm; up = pb.bones[up].parent) {
      arm = all_shoulders.contains(up);
    }
    if (part || pb.chain[k] < 0 || arm) {
      continue;
    }
    if (base_name(b).starts_with("tail")) {
      /* BFA - heads round 2 (#7373): a tail stays, also a raised one. But with clothes in the mesh
       * the piece of center line in the neck and face can be called `tail`: that one goes, it took
       * the mouth away from the jaw. */
      drop[k] = pb.side[k] == 0 && on_head(b.head) && on_head(b.tail) &&
                std::max(b.head.z, b.tail.z) > head.joint.z &&
                std::min(b.head.z, b.tail.z) > shoulder.z;
      continue;
    }
    /* BFA - heads round 2 (#7373): what goes on from a bone of the head (the tip of a mohawk) goes
     * with it, and so does the side branch of the back that runs up into the head: the neck and
     * the head bone lie there now. */
    const bool goes_on = b.parent >= 0 && drop[b.parent] && above(k, head.joint.z);
    const bool into_head = !trunk[k] && pb.side[k] == 0 && b.parent >= 0 && trunk[b.parent] &&
                           on_head(b.head) && on_head(b.tail) && b.tail.z > head.joint.z &&
                           (b.head.z > shoulder.z - 2.0f * slack ||
                            math::distance(b.head, spine_top) < 1e-5f);
    if (goes_on || into_head ||
        (above(k, head.neck_base.z) && (!plain || (on_head(b.head) && on_head(b.tail)))))
    {
      /* A mirrored chain on the head that sticks out to the side is an ear. */
      const bool outward = std::abs(b.tail.x - ctx.x0) > 0.5f * head.half_width &&
                           b.tail.z > head.joint.z;
      if (pb.side[k] != 0 && outward && ctx.detail >= HAND_DEPTH_MEDIUM_FROM) {
        ear[k] = true;
      }
      else {
        drop[k] = true;
      }
    }
    else if (trunk[k] && std::max(b.head.z, b.tail.z) > spine_end_z) {
      spine_end = k;
      spine_end_z = std::max(b.head.z, b.tail.z);
    }
  }
  if (spine_end < 0) {
    return;
  }
  /* BFA - heads round 2 (#7373): on a hunched body the center line can run on through the head
   * into an open mouth or a tongue, and the neck would start in front of the face and point back.
   * Such spine bones go, the neck starts at the last one that stays behind. */
  auto ahead = [&](const int k) { return front * (pb.bones[k].tail.y - head.joint.y); };
  const bool hunched = ahead(spine_end) > NECK_AHEAD * head.half_width;
  if (hunched) {
    while (ahead(spine_end) > 0.0f) {
      const int up = pb.bones[spine_end].parent;
      if (up < 0 || !trunk[up] || pb.bones[up].no_deform) {
        break;
      }
      drop[spine_end] = true;
      spine_end = up;
    }
    drop[spine_end] = false;
  }
  /* A mirrored pair is one or none. */
  Set<std::string> ear_names;
  for (const int k : IndexRange(count)) {
    if (ear[k]) {
      ear_names.add(pb.bones[k].name);
    }
  }
  for (const int k : IndexRange(count)) {
    if (!ear[k]) {
      continue;
    }
    std::string twin = pb.bones[k].name;
    twin.back() = twin.back() == 'L' ? 'R' : 'L';
    if (!ear_names.contains(twin)) {
      ear[k] = false;
      drop[k] = true;
    }
  }

  /* The centre line ended below the head (arms raised beside it, a head that hangs low): the
   * bone it named `head` there is a spine bone. */
  for (const int k : IndexRange(count)) {
    if (!drop[k] && !ear[k] && base_name(pb.bones[k]) == "head") {
      Set<std::string> taken;
      for (const BoneSpec &b : pb.bones) {
        taken.add(b.name);
      }
      char name[64];
      int number = 1;
      do {
        std::snprintf(name, sizeof(name), "spine.%03d", number++);
      } while (taken.contains(prefix + name));
      pb.bones[k].name = prefix + name;
    }
  }

  /* The last spine bone ends where the neck begins. */
  const float3 old_end = pb.bones[spine_end].tail;
  const int end_joint = pb.bones[spine_end].joint_tail;
  float3 neck_base = old_end;
  if (!hunched && old_end.z > head.neck_base.z &&
      pb.bones[spine_end].head.z < head.neck_base.z - slack)
  {
    neck_base = head.neck_base;
    for (BoneSpec &b : pb.bones) {
      /* The clavicles name that joint too but start beside it: only what sits on it moves. */
      if (b.joint_head == end_joint && math::distance(b.head, old_end) < 1e-5f) {
        b.head = neck_base;
      }
      if (b.joint_tail == end_joint && math::distance(b.tail, old_end) < 1e-5f) {
        b.tail = neck_base;
      }
    }
  }
  int joint_number = 0;
  auto new_joint = [&]() {
    return joints
        .emplace(std::array<int, 4>{ctx.piece_index, 10, joint_number++, 0}, int(joints.size()))
        .first->second;
  };
  const float radius = NECK_RADIUS * head.half_width;
  auto bone = [&](const char *name, const float3 &from, const float3 &to, const float r) {
    BoneSpec b;
    b.name = prefix + name;
    b.head = from;
    b.tail = to;
    b.radius_head = b.radius_tail = b.weight_radius_head = r;
    b.group = pb.bones[spine_end].group;
    return b;
  };

  /* Rebuild the list: what stays (its parents before it), then the head. */
  PieceBones out;
  Vector<int> new_of(count, -1);
  auto keep = [&](const int k, const int parent) {
    new_of[k] = out.bones.size();
    out.bones.append(pb.bones[k]);
    BoneSpec &b = out.bones.last();
    b.parent = parent;
    /* A connected bone is built from the tail of its parent: with another parent it would move. */
    b.connect = b.connect && parent >= 0 && math::distance(b.head, out.bones[parent].tail) < 1e-5f;
    out.chain.append(pb.chain[k]);
    out.side.append(pb.side[k]);
    out.part.append(k < pb.part.size() ? pb.part[k] : 0);
  };
  auto append = [&](BoneSpec b, const char side) {
    out.bones.append(std::move(b));
    out.chain.append(0);
    out.side.append(side);
    out.part.append(0);
    return int(out.bones.size()) - 1;
  };
  for (const int k : IndexRange(count)) {
    if (!drop[k] && !ear[k]) {
      const int up = pb.bones[k].parent;
      int p = up;
      while (p >= 0 && (drop[p] || ear[p])) {
        p = pb.bones[p].parent;
      }
      keep(k, p >= 0 ? new_of[p] : -1);
    }
  }
  int top_of_spine = new_of[spine_end];
  if (top_of_spine < 0) {
    return;
  }
  /* A hunched neck reaches forward more than up. */
  const bool has_neck = hunched ? math::distance(neck_base, head.joint) > slack :
                                  head.joint.z - neck_base.z > slack;
  int last = top_of_spine;
  int last_joint = end_joint;
  if (has_neck) {
    BoneSpec neck = bone("neck", neck_base, head.joint, radius);
    neck.parent = last;
    neck.connect = math::distance(neck_base, out.bones[last].tail) < 1e-5f;
    neck.joint_head = neck.connect ? last_joint : new_joint();
    last_joint = neck.joint_tail = new_joint();
    last = append(std::move(neck), 0);
  }
  BoneSpec skull = bone(
      "head", head.joint, float3(ctx.x0, head.joint.y, head.top), SKULL_RADIUS * head.half_width);
  /* Thin at its lower end, where the jaw and the neck are close. */
  skull.weight_radius_head = JAW_RADIUS * head.half_width;
  skull.parent = last;
  skull.connect = math::distance(skull.head, out.bones[last].tail) < 1e-5f;
  skull.joint_head = skull.connect ? last_joint : new_joint();
  skull.joint_tail = new_joint();
  const int skull_at = append(std::move(skull), 0);

  RecognizedHead recognized = {prefix};
  if (ctx.detail >= HAND_DEPTH_MEDIUM_FROM && head.jaw) {
    const auto [hinge, chin, mouth] = *head.jaw;
    recognized.has_mouth = true;
    recognized.mouth_hinge = hinge;
    recognized.mouth_corner = mouth;
    recognized.mouth_above = hinge + float3(0.0f, 0.0f, math::distance(hinge, mouth));
    BoneSpec jaw = bone("jaw", hinge, chin, JAW_RADIUS * head.half_width);
    jaw.parent = skull_at;
    jaw.joint_head = new_joint();
    jaw.joint_tail = new_joint();
    append(std::move(jaw), 0);
  }
  /* The ears: from the root of the chain to its tip, one bone on each side. */
  for (const char side : {'L', 'R'}) {
    int first = -1, tip = -1;
    for (const int k : IndexRange(count)) {
      if (!ear[k] || pb.side[k] != side) {
        continue;
      }
      if (first < 0 || pb.bones[k].head.z < pb.bones[first].head.z) {
        first = k;
      }
      if (tip < 0 || std::abs(pb.bones[k].tail.x - ctx.x0) + pb.bones[k].tail.z >
                         std::abs(pb.bones[tip].tail.x - ctx.x0) + pb.bones[tip].tail.z)
      {
        tip = k;
      }
    }
    if (first < 0) {
      continue;
    }
    const char *name = side == 'L' ? "ear.L" : "ear.R";
    BoneSpec b = bone(name, pb.bones[first].head, pb.bones[tip].tail, pb.bones[first].radius_head);
    b.parent = skull_at;
    b.joint_head = new_joint();
    b.joint_tail = new_joint();
    append(std::move(b), side);
  }
  report.append(std::move(recognized));
  pb = std::move(out);
}

}  // namespace blender::ed::armature::from_mesh
