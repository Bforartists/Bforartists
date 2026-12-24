/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh, shoulders (#7373). The arm chain starts where the centre line of the
 * arm meets the centre line of the body. On arms that hang close to the body that is the armpit,
 * the belly or even the hip, and the shoulder cannot bend. So the arm is followed up from the
 * wrist as a tube, one cross section after the other, until the section runs into the body: that
 * is the armpit. The shoulder joint goes one arm radius further along the upper arm, inside the
 * mesh, and a clavicle bone joins it to the spine.
 *
 * Invariants:
 * - On a mirrored rig the `.L` arm is measured and the `.R` arm gets the mirror image; a rig
 *   without a mirror plane (a weapon in one hand) gets a shoulder on every arm with a hand.
 * - When the walk does not behave like an arm (it leaves the mesh, stops before the elbow, ends
 *   below the elbow) the arm is left as the chains made it.
 */

#include <algorithm>
#include <cmath>

#include "BLI_math_vector.hh"
#include "BLI_set.hh"

#include "from_mesh_parts.hh"
#include "from_mesh_section.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/** One step of the walk, in arm radii. */
constexpr float STEP = 0.5f;
/** A section this many times the median arm section has run into the body. */
constexpr float MERGE = 2.2f;
/** So has a section whose centre jumps sideways by this many arm radii. */
constexpr float JUMP = 0.9f;
/** A cuff or a bracelet: one step further the section is back under this many medians. */
constexpr float LOOK_PAST = 1.3f;
/** The joint lies this many upper arm radii beyond the armpit, on the upper arm's line ... */
constexpr float EXTEND = 1.0f;
/** ... but at least this many radii below the place where that line leaves the mesh. */
constexpr float BELOW_TOP = 0.8f;
constexpr int STEPS_MAX = 80;
/** A very small outline is a seam or a gap between two shells, not the arm: below this many
 * medians when it does not hold the point of the step ... */
constexpr float SLIVER = 0.5f;
/** An outline that does hold the point is a seam only when it is much smaller. */
constexpr float NECK_OF_ARM = 0.35f;
/** ... when the arm shows again within this many steps. */
constexpr int GAP_STEPS = 4;
/** The clavicle starts near the midline, a little below the joint (both as shares of the distance
 * of the joint from the midline; the median of the reference rigs). */
constexpr float CLAVICLE_START = 0.15f, CLAVICLE_DROP = 0.08f;
/** The upper arm is at least this many forearms long. */
constexpr float UPPER_PER_FORE_MIN = 0.6f;
/** An arm without a recognized hand is at least this long (share of the box diagonal), which keeps
 * ears and horns out. */
constexpr float BARE_ARM_MIN = 0.18f;

/** The surface the arm is measured on: the analysed mesh and the shells left out of it (a sleeve
 * that is a shell of its own is the outside of the arm). */
struct Surface {
  Vector<float3> positions;
  Vector<int3> tris;

  explicit Surface(const PartsContext &ctx)
  {
    positions.extend(ctx.positions);
    tris.extend(ctx.tris);
    const int offset = positions.size();
    positions.extend(ctx.left_out_positions);
    for (const int3 &t : ctx.left_out_tris) {
      tris.append(t + int3(offset));
    }
  }
};

struct Walk {
  /** Centres of the sections from the wrist to the armpit. */
  Vector<float3> path;
  Vector<float> area;
  /** The walk ended because the arm ran into the body. */
  bool merged = false;
};

float median_radius(Span<float> area, const int count)
{
  Vector<float> last(area.take_back(count));
  std::sort(last.begin(), last.end());
  const int m = last.size();
  const float median = m % 2 ? last[m / 2] : 0.5f * (last[m / 2 - 1] + last[m / 2]);
  return std::sqrt(median / float(M_PI));
}

Walk walk_up_arm(const Surface &surface, const float3 &start, float3 direction)
{
  Walk walk;
  /* Whether the last outline asked for holds the point it was asked at. */
  bool holds = false;
  auto section_at = [&](const float3 &p, const float3 &prefer) -> std::optional<SectionLoop> {
    Section s = section_mesh(surface.positions, surface.tris, p, direction);
    const std::optional<int> i = s.loop_at(p, prefer);
    if (!i) {
      return std::nullopt;
    }
    holds = s.contains(s.loops[*i], p);
    return std::move(s.loops[*i]);
  };
  const std::optional<SectionLoop> first = section_at(start, start);
  if (!first) {
    return walk;
  }
  walk.path.append(first->centroid);
  walk.area.append(first->area);
  auto sideways = [&](const float3 &from_plane) {
    return math::length(from_plane - direction * math::dot(from_plane, direction));
  };
  for (int i = 0; i < STEPS_MAX; i++) {
    const float radius = median_radius(walk.area, 6);
    const float median = float(M_PI) * radius * radius;
    const float3 here = walk.path.last();
    const float3 ahead = here + direction * (STEP * radius);
    std::optional<SectionLoop> loop = section_at(ahead, here);
    if (!loop) {
      return walk;
    }
    const bool gap = loop->area < (holds ? NECK_OF_ARM : SLIVER) * median;
    if (gap || loop->area > MERGE * median || sideways(loop->centroid - ahead) > JUMP * radius) {
      /* A short bump (cuff, bracelet, elbow pad) or a gap between two shells of one arm is
       * passed, the body is not. */
      std::optional<SectionLoop> beyond;
      for (int k = 2; k <= (gap ? GAP_STEPS : 2) && !beyond; k++) {
        const float3 past = here + direction * (float(k) * STEP * radius);
        std::optional<SectionLoop> other = section_at(past, past);
        if (other && other->area <= LOOK_PAST * median &&
            sideways(other->centroid - past) <= JUMP * radius &&
            (!gap || (holds && other->area >= SLIVER * median)))
        {
          beyond = std::move(other);
        }
      }
      if (!beyond) {
        walk.merged = true;
        return walk;
      }
      loop = std::move(beyond);
    }
    const float3 step = loop->centroid - here;
    if (math::length(step) > 1e-9f) {
      direction = math::normalize(direction * 0.6f + math::normalize(step) * 0.4f);
    }
    walk.path.append(loop->centroid);
    walk.area.append(loop->area);
  }
  return walk;
}

/** Direction of most spread of the points, turned to run from the first to the last. */
float3 line_fit(Span<float3> points)
{
  float3 mean(0.0f);
  for (const float3 &p : points) {
    mean += p;
  }
  mean /= float(points.size());
  float3 axis = math::normalize(points.last() - points.first());
  for (int it = 0; it < 24; it++) {
    float3 next(0.0f);
    for (const float3 &p : points) {
      next += (p - mean) * math::dot(p - mean, axis);
    }
    if (math::length(next) < 1e-20f) {
      break;
    }
    axis = math::normalize(next);
  }
  return math::dot(axis, points.last() - points.first()) < 0.0f ? -axis : axis;
}

/** One arm: the bones of its chain from the body to the wrist (or to the tip). */
struct Arm {
  int chain = -1;
  Vector<int> bones;
  /** The hand bone, -1 for an arm without a recognized hand. */
  int hand = -1;
};

/** The arm with the indices of its bones in the list as it is now. */
Arm arm_by_name(const PieceBones &pb, const Arm &arm, Span<std::string> names)
{
  Arm out = arm;
  for (const int k : pb.bones.index_range()) {
    const int i = names.first_index_try(pb.bones[k].name);
    if (i < 0) {
      continue;
    }
    if (i < arm.bones.size()) {
      out.bones[i] = k;
    }
    else {
      out.hand = k;
    }
  }
  return out;
}

/** The shoulder of one arm. */
struct Shoulder {
  float3 joint;
  float radius = 0.0f;
  /** Bones of the arm, counted from the body, that lie before the joint and go. */
  int drop = 0;
  bool found = false;
};

/** The point at the share `share` of the length of the polyline. */
float3 point_along(Span<float3> line, const float share)
{
  float length = 0.0f;
  for (const int i : line.index_range().drop_back(1)) {
    length += math::distance(line[i], line[i + 1]);
  }
  float left = share * length;
  for (const int i : line.index_range().drop_back(1)) {
    const float step = math::distance(line[i], line[i + 1]);
    if (left <= step && step > 0.0f) {
      return math::interpolate(line[i], line[i + 1], left / step);
    }
    left -= step;
  }
  return line.last();
}

std::optional<float3> elbow_of(const PieceBones &pb, const Arm &arm)
{
  /* #shape_limb_joints made two or four bones of an arm with a hand, the elbow in the middle. */
  if (arm.hand < 0 || arm.bones.size() < 2) {
    return std::nullopt;
  }
  return pb.bones[arm.bones[arm.bones.size() / 2]].head;
}

Shoulder find_shoulder(const PartsContext &ctx,
                       const Surface &surface,
                       const SurfaceBVH &bvh,
                       const PieceBones &pb,
                       const Arm &arm,
                       const float hips_z)
{
  Shoulder out;
  const BoneSpec &last = pb.bones[arm.bones.last()];
  /* The wrist, and the direction from the hand towards it. */
  float3 wrist, tip, end;
  if (arm.hand >= 0) {
    wrist = pb.bones[arm.hand].head;
    tip = pb.bones[arm.hand].tail;
    end = tip;
  }
  else {
    /* The end of a bare arm is a paw or a cap, and the last bones may curl back: start in the
     * middle of the arm. */
    Vector<float3> line = {pb.bones[arm.bones.first()].head};
    for (const int k : arm.bones) {
      line.append(pb.bones[k].tail);
    }
    wrist = point_along(line, 0.6f);
    tip = point_along(line, 0.8f);
    end = last.tail;
  }
  if (math::distance(wrist, tip) < 1e-6f) {
    return out;
  }
  const Walk walk = walk_up_arm(surface, wrist, math::normalize(wrist - tip));
  if (!walk.merged || walk.path.size() < 4) {
    return out;
  }
  const float3 armpit = walk.path.last();
  const std::optional<float3> elbow = elbow_of(pb, arm);
  int from = walk.path.size() / 2;
  if (elbow) {
    int nearest = 0;
    for (const int i : walk.path.index_range()) {
      if (math::distance(walk.path[i], *elbow) < math::distance(walk.path[nearest], *elbow)) {
        nearest = i;
      }
    }
    /* The walk has to go on beyond the elbow, else it stopped at the elbow pad or a weapon. */
    if (nearest >= walk.path.size() - 2 ||
        math::distance(walk.path[nearest], *elbow) > 2.5f * median_radius(walk.area, 6))
    {
      return out;
    }
    if (walk.path.size() - nearest >= 3) {
      from = nearest;
    }
  }
  const Span<float3> upper = walk.path.as_span().drop_front(from);
  const float3 axis = line_fit(upper);
  const float radius = median_radius(walk.area, upper.size());
  float reach = EXTEND * radius;
  const SurfaceBVH::Hit hit = bvh.ray_cast(armpit, axis);
  if (hit.tri >= 0) {
    reach = std::min(reach, std::max(hit.distance - BELOW_TOP * radius, 0.0f));
  }
  out.joint = armpit + axis * reach;
  out.radius = radius;

  const float3 toward_tip = end - out.joint;
  const float length = math::length(toward_tip);
  /* On a mirrored rig the joint stays on its own side of the plane. */
  if (ctx.symmetric && ((out.joint.x - ctx.x0) * (wrist.x - ctx.x0) <= 0.0f ||
                        std::abs(out.joint.x - ctx.x0) < 0.02f * ctx.diagonal))
  {
    return out;
  }
  /* An upper arm is not much shorter than a forearm: a walk that ended just past the elbow
   * stopped at a seam, not at the armpit. */
  if (elbow &&
      math::distance(out.joint, *elbow) < UPPER_PER_FORE_MIN * math::distance(*elbow, wrist))
  {
    return out;
  }
  if (elbow && out.joint.z < elbow->z - 0.3f * math::distance(out.joint, *elbow)) {
    return out;
  }
  if (arm.hand < 0) {
    /* Without a hand only a long limb that hangs or reaches out from above the hips is an arm. */
    if (length < BARE_ARM_MIN * ctx.diagonal || end.z > out.joint.z + 0.25f * length ||
        out.joint.z < hips_z || math::distance(out.joint, wrist) < 0.6f * length ||
        std::abs(out.joint.x - ctx.x0) >= std::abs(end.x - ctx.x0))
    {
      return out;
    }
    /* Bones that end before the joint belonged to the way through the body. */
    const float3 along = toward_tip / length;
    while (out.drop + 1 < arm.bones.size() &&
           math::dot(pb.bones[arm.bones[out.drop]].tail - out.joint, along) < 0.15f * length)
    {
      out.drop++;
    }
  }
  out.found = true;
  return out;
}

/** The point of the segment `a` to `b` nearest to `p`. */
float3 closest_on_segment(const float3 &p, const float3 &a, const float3 &b)
{
  const float3 ab = b - a;
  const float t = std::clamp(
      math::dot(p - a, ab) / std::max(math::dot(ab, ab), 1e-18f), 0.0f, 1.0f);
  return a + ab * t;
}

/** The spine bone that carries a clavicle starting at `point`: a middle bone of the main chain, or
 * one the arm hung on so far (`arm_parent` and what is above it: in a T pose the main chain can be
 * a stub in the hips and the back a chain of its own), that is not the head or the tail. -1 when
 * there is none. */
int spine_bone_near(const PartsContext &ctx,
                    const PieceBones &pb,
                    const int arm_parent,
                    const float3 &point)
{
  Vector<bool> trunk(pb.bones.size(), false);
  for (int k = arm_parent; k >= 0; k = pb.bones[k].parent) {
    trunk[k] = true;
  }
  int best = -1;
  float nearest = 0.0f;
  for (const int k : pb.bones.index_range()) {
    const BoneSpec &b = pb.bones[k];
    const std::string_view name = std::string_view(b.name).substr(
        std::min(ctx.prefix.size(), b.name.size()));
    if ((pb.chain[k] != 0 && !trunk[k]) || pb.side[k] != 0 || b.no_deform || name == "head" ||
        name.starts_with("tail"))
    {
      continue;
    }
    const float d = math::distance(point, closest_on_segment(point, b.head, b.tail));
    if (best < 0 || d < nearest) {
      best = k;
      nearest = d;
    }
  }
  return best;
}

}  // namespace

void place_shoulders(const PartsContext &ctx,
                     const SurfaceBVH &bvh,
                     const Vector<Chain> &chains,
                     PieceBones &pb,
                     JointIds &joints)
{
  if (pb.bones.is_empty()) {
    return;
  }
  auto part_of = [&](const int k) { return k < pb.part.size() && pb.part[k] == 1; };
  /* The height of the hips: the higher of the two leg tops, the ground when there is no leg. */
  float hips_z = ctx.ground.value_or(0.0f);
  int legs = 0;
  for (const Chain &c : chains) {
    if (c.role == "leg" && !c.pts.is_empty()) {
      legs++;
      hips_z = std::max(hips_z, c.pts.first().z);
    }
  }

  /* The arms: every bone chain that ends in a recognized hand, and on a mirrored body with two
   * legs the chains with the role "arm". A mirrored rig lists the `.L` arms only. */
  Vector<Arm> arms;
  auto add_arm = [&](const int chain, const int hand) {
    if (std::any_of(arms.begin(), arms.end(), [&](const Arm &a) { return a.chain == chain; })) {
      return;
    }
    Arm arm;
    arm.chain = chain;
    arm.hand = hand;
    for (const int k : pb.bones.index_range()) {
      /* A hand ends the arm: what follows the wrist bone in the chain is not arm. */
      if (pb.chain[k] == chain && !part_of(k) && (hand < 0 || k <= pb.bones[hand].parent)) {
        arm.bones.append(k);
      }
    }
    if (!arm.bones.is_empty()) {
      arms.append(std::move(arm));
    }
  };
  for (const int k : pb.bones.index_range()) {
    const int wrist = pb.bones[k].parent;
    if (part_of(k) && wrist >= 0 && !part_of(wrist) && pb.chain[wrist] > 0 &&
        (!ctx.symmetric || (pb.side[wrist] == 'L' && chains[pb.chain[wrist]].pairs >= 0)))
    {
      add_arm(pb.chain[wrist], k);
    }
  }
  if (ctx.symmetric && legs == 2) {
    for (const int ci : chains.index_range()) {
      const Chain &c = chains[ci];
      if (ci > 0 && c.side == 'L' && c.pairs >= 0 && c.role == "arm") {
        add_arm(ci, -1);
      }
    }
  }

  const Surface surface(ctx);
  /* The bone names of every arm: rebuilding the list moves the indices. */
  Vector<Vector<std::string>> left_names;
  for (const Arm &arm : arms) {
    Vector<std::string> names;
    for (const int k : arm.bones) {
      names.append(pb.bones[k].name);
    }
    names.append(arm.hand >= 0 ? pb.bones[arm.hand].name : std::string());
    left_names.append(std::move(names));
  }
  for (Arm &left : arms) {
    /* Rebuilding the list for an earlier arm moved the bones: find them again. */
    left = arm_by_name(pb, left, left_names[&left - arms.data()]);
    /* The twin, bone for bone. */
    Arm right = left;
    right.chain = ctx.symmetric ? chains[left.chain].pairs : -1;
    right.hand = -1;
    right.bones.clear();
    for (const int k : ctx.symmetric ? pb.bones.index_range() : IndexRange(0)) {
      if (pb.chain[k] == right.chain && !part_of(k) && right.bones.size() < left.bones.size()) {
        right.bones.append(k);
      }
      else if (left.hand >= 0 && part_of(k) && right.hand < 0 && pb.bones[k].parent >= 0 &&
               pb.chain[pb.bones[k].parent] == right.chain && !part_of(pb.bones[k].parent))
      {
        right.hand = k;
      }
    }
    if (ctx.symmetric &&
        (right.bones.size() != left.bones.size() || (left.hand >= 0) != (right.hand >= 0)))
    {
      continue;
    }
    const Shoulder shoulder = find_shoulder(ctx, surface, bvh, pb, left, hips_z);
    if (!shoulder.found) {
      continue;
    }

    for (const bool mirrored : {false, true}) {
      if (mirrored && !ctx.symmetric) {
        break;
      }
      Arm arm = mirrored ? right : left;
      float3 joint = shoulder.joint;
      if (mirrored) {
        joint.x = 2.0f * ctx.x0 - joint.x;
      }
      const char side = !ctx.symmetric ? 0 : (mirrored ? 'R' : 'L');
      const int first = arm.bones[shoulder.drop];
      /* The clavicle starts near the middle of the body: the mirror plane, else the spine. */
      const int arm_parent = pb.bones[arm.bones.first()].parent;
      int parent = spine_bone_near(ctx, pb, arm_parent, joint);
      float3 middle(ctx.x0, joint.y, joint.z);
      if (!ctx.symmetric && parent >= 0) {
        middle = closest_on_segment(joint, pb.bones[parent].head, pb.bones[parent].tail);
        middle.z = joint.z;
      }
      const float3 across = joint - middle;
      float3 start = middle + across * CLAVICLE_START;
      start.z = joint.z - CLAVICLE_DROP * math::length(across);
      if (ctx.symmetric) {
        parent = spine_bone_near(ctx, pb, arm_parent, start);
      }
      if (parent < 0) {
        parent = arm_parent;
      }
      if (parent < 0 || parent >= first) {
        continue;
      }

      BoneSpec clavicle;
      /* `arm.B` gets `shoulder.B`, `hand.B` of a rig without sides too. */
      Set<std::string> taken;
      for (const BoneSpec &b : pb.bones) {
        taken.add(b.name);
      }
      const std::string &source = ctx.symmetric ? chains[left.chain].name :
                                                  pb.bones[arm.hand].name;
      const std::string source_base = ctx.prefix + (ctx.symmetric ? "arm" : "hand");
      const std::string letter = source.starts_with(source_base) ?
                                     source.substr(source_base.size()) :
                                     std::string();
      const std::string suffix = side ? std::string(".") + side : std::string();
      clavicle.name = ctx.prefix + "shoulder" + letter + suffix;
      for (int number = 1; taken.contains(clavicle.name); number++) {
        clavicle.name = ctx.prefix + "shoulder." + letters(number) + suffix;
      }
      clavicle.head = start;
      clavicle.tail = joint;
      clavicle.radius_head = clavicle.radius_tail = clavicle.weight_radius_head = shoulder.radius;
      clavicle.group = pb.bones[first].group;
      const BoneSpec &spine = pb.bones[parent];
      clavicle.joint_head = math::distance(start, spine.head) < math::distance(start, spine.tail) ?
                                spine.joint_head :
                                spine.joint_tail;
      clavicle.joint_tail = joints
                                .emplace(std::array<int, 4>{ctx.piece_index, 9, arm.chain, 0},
                                         int(joints.size()))
                                .first->second;

      /* The arm starts at the joint. */
      BoneSpec &upper = pb.bones[first];
      upper.head = joint;
      upper.joint_head = clavicle.joint_tail;
      upper.connect = true;
      upper.radius_head = upper.weight_radius_head = shoulder.radius;
      if (arm.hand >= 0 && arm.bones.size() == 4) {
        /* Detail High: the upper arm is two bones, the middle joint goes half way. */
        BoneSpec &lower = pb.bones[arm.bones[1]];
        upper.tail = math::midpoint(joint, pb.bones[arm.bones[2]].head);
        lower.head = upper.tail;
      }

      /* Rebuild the list: the clavicle before the first arm bone, the dropped bones gone and what
       * hung on them on that bone. The names of the arm count from the start again. */
      Vector<std::string> names;
      for (const int k : arm.bones) {
        names.append(pb.bones[k].name);
      }
      PieceBones out;
      Vector<int> new_of(pb.bones.size(), -1);
      Vector<int> old_parent;
      int clavicle_at = -1;
      auto dropped = [&](const int k) {
        const int i = arm.bones.first_index_of_try(k);
        return i >= 0 && i < shoulder.drop;
      };
      for (const int k : pb.bones.index_range()) {
        if (dropped(k)) {
          continue;
        }
        if (k == first) {
          clavicle_at = out.bones.size();
          out.bones.append(clavicle);
          out.chain.append(arm.chain);
          out.side.append(side);
          out.part.append(0);
          old_parent.append(parent);
        }
        new_of[k] = out.bones.size();
        out.bones.append(pb.bones[k]);
        out.chain.append(pb.chain[k]);
        out.side.append(pb.side[k]);
        out.part.append(part_of(k) ? 1 : 0);
        old_parent.append(pb.bones[k].parent);
      }
      for (const int k : out.bones.index_range()) {
        int p = old_parent[k];
        if (p >= 0 && dropped(p)) {
          p = first;
          /* A connected bone is built from the tail of its parent: here it would move. */
          out.bones[k].connect &= k == new_of[first];
        }
        out.bones[k].parent = k == new_of[first] ? clavicle_at : (p >= 0 ? new_of[p] : -1);
      }
      for (int i = shoulder.drop; i < arm.bones.size(); i++) {
        out.bones[new_of[arm.bones[i]]].name = names[i - shoulder.drop];
      }
      /* The twin's indices are those of the old list. */
      if (!mirrored && ctx.symmetric) {
        for (int &k : right.bones) {
          k = new_of[k];
        }
        right.hand = right.hand >= 0 ? new_of[right.hand] : -1;
      }
      pb = std::move(out);
    }
  }
}

}  // namespace blender::ed::armature::from_mesh
