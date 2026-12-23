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
 * - A long snout gets a jaw along the lower half of the snout, other faces the jaw shares
 *   measured on human heads.
 */

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <limits>

#include "BLI_math_base.hh"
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
/** A head this many times deeper than high has a snout. */
constexpr float SNOUT_DEPTH = 1.6f;
/** Hinge and chin of the jaw: depth from the back of the head (share of the depth), height from
 * the head joint (share of the height above it); measured on human heads. */
constexpr float HINGE_DEPTH = 0.51f, HINGE_HEIGHT = 0.05f;
constexpr float CHIN_DEPTH = 0.75f, CHIN_HEIGHT = -0.48f;
/** Weight radii as shares of the head's half width: with a skull as thick as the head the chin was
 * as near to the skull bone as to the jaw, and the Smooth weights gave the jaw nothing. */
constexpr float SKULL_RADIUS = 0.7f, JAW_RADIUS = 0.25f, NECK_RADIUS = 0.4f;

struct Level {
  float z = 0.0f;
  float area = 0.0f;
  float3 centre = float3(0.0f);
  /** The back and front most y of the outline. */
  float y_min = 0.0f, y_max = 0.0f;
  float x_half = 0.0f;
};

/** The largest outline near the mirror plane at height `z`. */
Level level_at(const PartsContext &ctx, const float z, const float half_width)
{
  Level out;
  out.z = z;
  const Section section = section_mesh(
      ctx.positions, ctx.tris, float3(ctx.x0, 0.0f, z), float3(0.0f, 0.0f, 1.0f));
  for (const SectionLoop &loop : section.loops) {
    if (std::abs(loop.centroid.x - ctx.x0) > half_width || loop.area <= out.area) {
      continue;
    }
    out.area = loop.area;
    out.centre = float3(ctx.x0, loop.centroid.y, z);
    out.y_min = std::numeric_limits<float>::max();
    out.y_max = std::numeric_limits<float>::lowest();
    out.x_half = 0.0f;
    for (const float2 &c : loop.corners) {
      const float3 p = section.point + section.axis_u * c.x + section.axis_v * c.y;
      out.y_min = std::min(out.y_min, p.y);
      out.y_max = std::max(out.y_max, p.y);
      out.x_half = std::max(out.x_half, std::abs(p.x - ctx.x0));
    }
  }
  return out;
}

bool is_inside(const PartsContext &ctx, const float3 &p)
{
  const Section section = section_mesh(ctx.positions, ctx.tris, p, float3(0.0f, 0.0f, 1.0f));
  return std::any_of(section.loops.begin(), section.loops.end(), [&](const SectionLoop &loop) {
    return section.contains(loop, p);
  });
}

/** Where the head of a body is. */
struct HeadShape {
  /** The base of the neck and the head joint (equal heights: no neck). */
  float3 neck_base, joint;
  float top = 0.0f;
  float y_back = 0.0f, y_front = 0.0f;
  /** -1: the face looks toward -Y. */
  float front = -1.0f;
  float half_width = 0.0f;
  bool neck = false;
};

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
    if (levels[i].area <= 0.0f || (neck >= 0 && levels[i].area >= levels[neck].area)) {
      continue;
    }
    float above = 0.0f;
    for (int k = i + 1; k < count; k++) {
      above = std::max(above, levels[k].area);
    }
    if (levels[i].area <= NECK_NARROWING * above) {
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
  head.front = front;
  const float base_z = shoulder_z;
  const float low = head.neck ? levels[neck].z : shoulder_z;
  const float radius = std::sqrt(levels[widest].area / float(M_PI));
  const float joint_z = std::clamp(levels[widest].z - BALL_DROP * radius,
                                   low,
                                   std::max(top - HEAD_SHARE_MIN * (top - low), low));
  head.y_back = std::numeric_limits<float>::lowest() * -front;
  head.y_front = std::numeric_limits<float>::lowest() * front;
  float y_min = std::numeric_limits<float>::max(), y_max = std::numeric_limits<float>::lowest();
  float joint_y = levels[widest].centre.y;
  float nearest = std::numeric_limits<float>::max();
  for (const Level &level : levels) {
    if (level.area <= 0.0f || level.z < joint_z - 0.5f * radius) {
      continue;
    }
    y_min = std::min(y_min, level.y_min);
    y_max = std::max(y_max, level.y_max);
    head.half_width = std::max(head.half_width, level.x_half);
    if (std::abs(level.z - joint_z) < nearest) {
      nearest = std::abs(level.z - joint_z);
      joint_y = level.centre.y;
    }
  }
  if (!(y_max > y_min)) {
    return std::nullopt;
  }
  head.y_back = front < 0.0f ? y_max : y_min;
  head.y_front = front < 0.0f ? y_min : y_max;
  head.joint = float3(ctx.x0, joint_y, joint_z);
  const Level base = level_at(ctx, levels[0].z, shoulder_half);
  head.neck_base = float3(ctx.x0,
                          head.neck ? levels[neck].centre.y :
                                      (base.area > 0.0f ? base.centre.y : joint_y),
                          std::min(base_z, joint_z));
  return head;
}

/** The hinge and the chin of the jaw. */
std::pair<float3, float3> jaw_line(const PartsContext &ctx, const HeadShape &head)
{
  const float height = head.top - head.joint.z;
  const float depth = std::abs(head.y_front - head.y_back);
  auto at = [&](const float from_back, const float up) {
    return float3(
        ctx.x0, head.y_back + head.front * from_back * depth, head.joint.z + up * height);
  };
  float3 hinge = at(HINGE_DEPTH, HINGE_HEIGHT);
  float3 chin = at(CHIN_DEPTH, CHIN_HEIGHT);
  if (depth >= SNOUT_DEPTH * height) {
    hinge = at(0.5f, 0.0f);
    chin = at(0.9f, -0.1f);
  }
  /* The chin of a face with a high or a small mouth: back toward the hinge until it is inside. */
  for (float share = 1.0f; share > 0.45f; share -= 0.1f) {
    const float3 p = math::interpolate(hinge, chin, share);
    if (is_inside(ctx, p)) {
      return {hinge, p};
    }
  }
  return {hinge, math::interpolate(hinge, chin, 0.75f)};
}

}  // namespace

void place_heads(const PartsContext &ctx,
                 const Vector<Chain> &chains,
                 PieceBones &pb,
                 JointIds &joints,
                 Vector<RecognizedHead> &report)
{
  if (!ctx.symmetric || pb.bones.is_empty()) {
    return;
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
  int shoulders[2] = {-1, -1};
  float front_sum = 0.0f;
  for (const int k : pb.bones.index_range()) {
    const BoneSpec &b = pb.bones[k];
    const std::string_view name = base_name(b);
    if (name == "shoulder.L") {
      shoulders[0] = k;
    }
    else if (name == "shoulder.R") {
      shoulders[1] = k;
    }
    else if (name.starts_with("foot")) {
      front_sum += b.tail.y - b.head.y;
    }
  }
  if (!biped || shoulders[0] < 0 || shoulders[1] < 0) {
    return;
  }
  const float3 shoulder = pb.bones[shoulders[0]].tail;
  const std::optional<HeadShape> found = find_head(
      ctx, shoulder.z, std::abs(shoulder.x - ctx.x0), front_sum > 0.0f ? 1.0f : -1.0f);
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
  Vector<bool> drop(count, false), ear(count, false);
  int spine_end = -1;
  float spine_end_z = std::numeric_limits<float>::lowest();
  for (const int k : IndexRange(count)) {
    const BoneSpec &b = pb.bones[k];
    const bool part = k < pb.part.size() && pb.part[k] == 1;
    /* The arms are what hangs on a shoulder bone; in a T pose they are as high as the neck. */
    bool arm = role_of(k) == "leg";
    for (int up = k; up >= 0 && !arm; up = pb.bones[up].parent) {
      arm = up == shoulders[0] || up == shoulders[1];
    }
    if (part || pb.chain[k] < 0 || arm || base_name(b).starts_with("tail")) {
      continue;
    }
    if (above(k, head.neck_base.z)) {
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
    else if (pb.chain[k] == 0 && pb.side[k] == 0 && std::max(b.head.z, b.tail.z) > spine_end_z) {
      spine_end = k;
      spine_end_z = std::max(b.head.z, b.tail.z);
    }
  }
  if (spine_end < 0) {
    return;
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
  if (old_end.z > head.neck_base.z && pb.bones[spine_end].head.z < head.neck_base.z - slack) {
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
    out.bones.last().parent = parent;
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
  /* The spine first: the neck hangs on its last bone. */
  Vector<int> pending;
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
  const bool has_neck = head.joint.z - neck_base.z > slack;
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

  RecognizedHead seen;
  if (ctx.detail >= HAND_DEPTH_MEDIUM_FROM) {
    const auto [hinge, chin] = jaw_line(ctx, head);
    BoneSpec jaw = bone("jaw", hinge, chin, JAW_RADIUS * head.half_width);
    jaw.parent = skull_at;
    jaw.joint_head = new_joint();
    jaw.joint_tail = new_joint();
    append(std::move(jaw), 0);
    seen.jaw = true;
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
    seen.ears++;
  }
  seen.piece = ctx.piece_index;
  report.append(seen);
  pb = std::move(out);
}

}  // namespace blender::ed::armature::from_mesh
