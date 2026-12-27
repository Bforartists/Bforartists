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
 * BFA - polish round 13 (#7373): on a mirrored body whose hands were not read (curled or joined
 * fingers, fingers that the center lines hung on the trunk) and whose limbs got no roles, the arms
 * kept the line from the middle of the chest, so the joint lay far out on the upper arm. Such a
 * body now gets the shoulder rule on its one pair of arms, see #add_unread_arms.
 *
 * BFA - heads round 2 (#7373): a standing body in a pose or with a weapon has no mirror plane and
 * often no recognized hand on one side. There the arm walk also runs on arms without a hand, and a
 * body with one shoulder found gets the other one as the mirror image about the middle of the head
 * (the reference rigs of such characters are mirror images about it to within 0.001 of the height;
 * the legs are not the middle of a posed body). A body that leans or twists gets no mirrored
 * shoulder, see #mirror_of_torso. Only for a body on exactly two legs with the
 * shoulders well above them: tentacles and other limbs are left alone.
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
/* BFA - polish round 13 (#7373): on a lowered arm (its line rises more steeply than 25 degrees,
 * the sine) the joint goes further, in steps, up to twice the distance, until the mesh above it is
 * no thicker than this many upper arm radii or the upper arm is this many forearms long. Fitted on
 * 187 posed realistic bodies with known joints: the joints stand under 1.0 to 1.5 radii of mesh,
 * and the upper arm is 0.94 to 1.2 forearms long. */
constexpr float LOWERED_ARM = 0.42f;
constexpr float EXTEND_MAX = 2.0f, EXTEND_STEP = 0.1f;
constexpr float SHOULDER_COVER = 1.25f;
/** Under more than this many radii of mesh it is no shoulder (a blocky head on the chest; the
 * posed bodies have at most 2.0 at one radius). */
constexpr float SHOULDER_COVER_MAX = 2.5f;
constexpr float UPPER_PER_FORE_MAX = 1.15f;
constexpr int STEPS_MAX = 80;
/** A very small outline is a seam or a gap between two shells, not the arm: below this many
 * medians when it does not hold the point of the step ... */
constexpr float SLIVER = 0.5f;
/** An outline that does hold the point is a seam only when it is much smaller. */
constexpr float NECK_OF_ARM = 0.35f;
/** ... when the arm shows again within this many steps. */
constexpr int GAP_STEPS = 4;
/** BFA - shoulders of tapered arms (#7373): an arm that gets thicker all the way up to a slim body
 * (a T pose, low poly) is never #MERGE times its median, so the walk goes on into the chest. There
 * the armpit is where the section is this much thicker than the taper of the arm explains ... */
constexpr float ARMPIT_FLARE = 1.06f;
/** ... which is measured over this many sections. */
constexpr int TAPER_STEPS = 6;
/** The clavicle starts near the midline, a little below the joint (both as shares of the distance
 * of the joint from the midline; the median of the reference rigs). */
constexpr float CLAVICLE_START = 0.15f, CLAVICLE_DROP = 0.08f;
/** The upper arm is at least this many forearms long. */
constexpr float UPPER_PER_FORE_MIN = 0.6f;
/* BFA - polish round 13 (#7373): the chain's elbow is the middle of its whole line, the way through
 * the body included, so on a long way it lies on the upper arm and the checks against it refuse a
 * good armpit. Then the joint is still taken when it stands where only a shoulder stands: at least
 * this share of the body height up (MakeHuman reference bodies 0.77 to 0.82, a hanging elbow 0.64 to 0.69) ... */
constexpr float SURE_HEIGHT = 0.7f;
/** ... and at most this share of the height beside the middle (shoulders 0.10 to 0.11, the elbows
 * of an A or T pose from 0.15). */
constexpr float SURE_WIDTH = 0.15f;
/** The elbow is then this share of the way from the shoulder to the wrist (upper arm against
 * forearm on the MakeHuman reference bodies: 0.94 to 1.10). */
constexpr float ELBOW_ALONG = 0.5f;
/** An arm without a recognized hand is at least this long (share of the box diagonal), which keeps
 * ears and horns out. */
constexpr float BARE_ARM_MIN = 0.18f;

/* BFA - heads round 2 (#7373): rigs without sides, thresholds of study 10. */
/** A leg comes down to the ground (share of the box diagonal) ... */
constexpr float LEG_ON_GROUND = 0.06f;
/** ... is this long, and starts this high above its lowest point. */
constexpr float LEG_LENGTH_MIN = 0.15f, LEG_RISE_MIN = 0.1f;
/** A shoulder stands above this share of the height, near the middle of the body front to back
 * (share of the box diagonal) ... */
constexpr float SHOULDER_HEIGHT_MIN = 0.45f, SHOULDER_OFF_MIDDLE = 0.1f;
/** ... and well above the tops of the legs (share of the height): the arms of a squid start where
 * its legs do. */
constexpr float SPINE_MIN = 0.15f;
/** On a mirrored rig the middle of a bare arm (60 % along it) is at least 0.6 arm lengths from the
 * joint. A posed arm is bent more: the winged demon of the test set is at 0.57. */
constexpr float PLAIN_UPPER_SHARE = 0.55f;
/** BFA - polish round 13 (#7373): the same for the arms of #add_unread_arms. Their chain starts in
 * the middle of the chest, so the point 60 % along it lies closer to the joint: 0.49 on the
 * realistic male body in an A pose. */
constexpr float UNREAD_UPPER_SHARE = 0.45f;
/** A chain without a shoulder belongs to the mirrored one when it passes this many arm radii near
 * it. */
constexpr float MIRROR_REACH = 2.5f;
/** A shoulder that gets mirrored is at least this share of the body height beside the middle.
 * People have 0.08 to 0.16; the thumb of an upside down hand that stands on two fingers has
 * 0.063. */
constexpr float SHOULDER_WIDTH_MIN = 0.07f;
/** The chest and the head (or the mirror plane) agree within this share of the body height. Upright
 * characters are off by 0.001, heads tilted by 25 degrees and bodies that lean by 0.015 to 0.12. */
constexpr float MIRROR_OFF_MIDDLE = 0.01f;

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

/** BFA - shoulders of tapered arms (#7373), see #ARMPIT_FLARE: how many sections of the walk are
 * arm and not body. All of them when the arm does not flare. */
int sections_before_flare(const Walk &walk)
{
  for (int i = TAPER_STEPS + 1; i < walk.area.size(); i++) {
    const float last = std::sqrt(walk.area[i - 1]);
    const float before = std::sqrt(walk.area[i - 1 - TAPER_STEPS]);
    const float along = math::distance(walk.path[i - 1], walk.path[i - 1 - TAPER_STEPS]);
    const float taper = along > 0.0f ? std::max(last - before, 0.0f) / along : 0.0f;
    const float expected = last + taper * math::distance(walk.path[i], walk.path[i - 1]);
    if (std::sqrt(walk.area[i]) > ARMPIT_FLARE * expected) {
      return i;
    }
  }
  return walk.area.size();
}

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
  /** BFA - polish round 13 (#7373): where the elbow belongs, when the chain has it too high. */
  std::optional<float3> elbow;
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

/** `stop_at_flare`: the second try for a tapered arm, see #ARMPIT_FLARE. */
Shoulder find_shoulder(const PartsContext &ctx,
                       const Surface &surface,
                       const SurfaceBVH &bvh,
                       const PieceBones &pb,
                       const Arm &arm,
                       const float hips_z,
                       const float upper_share,
                       const bool stop_at_flare = false)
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
  Walk walk = walk_up_arm(surface, wrist, math::normalize(wrist - tip));
  if (stop_at_flare) {
    const int arm_sections = sections_before_flare(walk);
    if (arm_sections == walk.path.size()) {
      return out;
    }
    walk.path.resize(arm_sections);
    walk.area.resize(arm_sections);
  }
  if (!walk.merged || walk.path.size() < 4) {
    return out;
  }
  const float3 armpit = walk.path.last();
  const std::optional<float3> elbow = elbow_of(pb, arm);
  /* The walk does not fit the chain's elbow, see #SURE_HEIGHT. */
  bool elbow_odd = false;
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
      elbow_odd = true;
    }
    else if (walk.path.size() - nearest >= 3) {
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
  if (axis.z > LOWERED_ARM && reach >= EXTEND * radius) {
    /* BFA - polish round 13 (#7373): hands-on test, on some A poses the joint stood halfway down
     * the upper arm. A broad chest runs into the arm far below the shoulder, one radius does not
     * get there. So the joint goes on up while there is a lot of mesh above it. */
    const float reach_max = std::min(hit.tri >= 0 ? hit.distance - BELOW_TOP * radius : reach,
                                     EXTEND_MAX * radius);
    const float fore = elbow ? math::distance(*elbow, wrist) : 0.0f;
    for (float more = reach + EXTEND_STEP * radius; more <= reach_max;
         more += EXTEND_STEP * radius)
    {
      const float3 joint = armpit + axis * reach;
      const SurfaceBVH::Hit above = bvh.ray_cast(joint, float3(0.0f, 0.0f, 1.0f));
      if (above.tri < 0 || above.distance <= SHOULDER_COVER * radius ||
          above.distance > SHOULDER_COVER_MAX * radius ||
          (elbow && math::distance(joint, *elbow) >= UPPER_PER_FORE_MAX * fore))
      {
        break;
      }
      reach = more;
    }
  }
  out.joint = armpit + axis * reach;
  out.radius = radius;

  const float3 toward_tip = end - out.joint;
  const float length = math::length(toward_tip);
  /* On a mirrored rig the joint stays on its own side of the plane. */
  if ((ctx.symmetric || arm.hand < 0) && ((out.joint.x - ctx.x0) * (wrist.x - ctx.x0) <= 0.0f ||
                                          std::abs(out.joint.x - ctx.x0) < 0.02f * ctx.diagonal))
  {
    /* BFA - shoulders of tapered arms (#7373): a recognized hand makes it an arm for certain, so
     * the walk only went too far. It depends on where it starts: with the hand read as a mitten
     * the wrist is nearer to the body and some arms lost the shoulder they had. */
    if (ctx.symmetric && arm.hand >= 0 && !stop_at_flare) {
      return find_shoulder(ctx, surface, bvh, pb, arm, hips_z, upper_share, true);
    }
    return out;
  }
  /* An upper arm is not much shorter than a forearm: a walk that ended just past the elbow
   * stopped at a seam, not at the armpit. */
  if (elbow &&
      math::distance(out.joint, *elbow) < UPPER_PER_FORE_MIN * math::distance(*elbow, wrist))
  {
    elbow_odd = true;
  }
  if (elbow && out.joint.z < elbow->z - 0.3f * math::distance(out.joint, *elbow)) {
    elbow_odd = true;
  }
  if (elbow_odd) {
    const float ground = ctx.ground.value_or(0.0f);
    float top = ground;
    for (const float3 &p : ctx.positions) {
      top = std::max(top, p.z);
    }
    const float height = top - ground;
    if (!ctx.symmetric || out.joint.z - ground < SURE_HEIGHT * height ||
        out.joint.z - hips_z < SPINE_MIN * height ||
        std::abs(out.joint.x - ctx.x0) > SURE_WIDTH * height)
    {
      return out;
    }
    /* The arm's own line from the new joint to the wrist: the section centers, turned around. */
    Vector<float3> line = {out.joint};
    for (int i = walk.path.size() - 2; i > 0; i--) {
      if (math::dot(walk.path[i] - out.joint, wrist - out.joint) > 0.0f) {
        line.append(walk.path[i]);
      }
    }
    line.append(wrist);
    out.elbow = point_along(line, ELBOW_ALONG);
  }
  if (arm.hand < 0) {
    /* Without a hand only a long limb that hangs or reaches out from above the hips is an arm. */
    if (length < BARE_ARM_MIN * ctx.diagonal || end.z > out.joint.z + 0.25f * length ||
        out.joint.z < hips_z ||
        math::distance(out.joint, wrist) < upper_share * length ||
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

/** BFA - heads round 2 (#7373): the middle of the body above the height `z`, in the two axes of the
 * floor: the median center of the widest outline at 8 heights up to the top, the middle of the
 * head. */
float3 middle_above(const PartsContext &ctx, const float z, const float top)
{
  Vector<float> x, y;
  for (const int i : IndexRange(8)) {
    const float height = z + math::interpolate(0.15f, 0.85f, i / 7.0f) * (top - z);
    const Section section = section_mesh(
        ctx.positions, ctx.tris, float3(0.0f, 0.0f, height), float3(0.0f, 0.0f, 1.0f));
    const SectionLoop *widest = nullptr;
    for (const SectionLoop &loop : section.loops) {
      if (widest == nullptr || loop.area > widest->area) {
        widest = &loop;
      }
    }
    if (widest) {
      x.append(widest->centroid.x);
      y.append(widest->centroid.y);
    }
  }
  if (x.is_empty()) {
    return float3(0.0f, 0.0f, z);
  }
  auto median = [](Vector<float> &v) {
    std::sort(v.begin(), v.end());
    const int m = v.size();
    return m % 2 ? v[m / 2] : 0.5f * (v[m / 2 - 1] + v[m / 2]);
  };
  return float3(median(x), median(y), z);
}

/** True when the mesh has material around the point, in its horizontal section. */
bool is_in_mesh(const PartsContext &ctx, const float3 &point)
{
  const Section section = section_mesh(
      ctx.positions, ctx.tris, point, float3(0.0f, 0.0f, 1.0f));
  return std::any_of(section.loops.begin(), section.loops.end(), [&](const SectionLoop &loop) {
    return section.contains(loop, point);
  });
}

/**
 * The X about which one shoulder is the mirror image of the other. That is the middle of the head
 * when the chest stands below it, else the middle of the chest when the chest is upright and
 * stands over the mirror plane of the body (the head is only tilted). No value when neither holds:
 * the body leans or bends sideways, a mirrored shoulder would land in the neck or in the air.
 */
std::optional<float> mirror_of_torso(const PartsContext &ctx,
                                     const float shoulder_z,
                                     const float head_x,
                                     const float height)
{
  Vector<float, 3> chest;
  for (const float up : {0.0f, 0.02f, 0.04f}) {
    const Section section = section_mesh(ctx.positions,
                                         ctx.tris,
                                         float3(0.0f, 0.0f, shoulder_z + up * height),
                                         float3(0.0f, 0.0f, 1.0f));
    const SectionLoop *widest = nullptr;
    for (const SectionLoop &loop : section.loops) {
      if (widest == nullptr || loop.area > widest->area) {
        widest = &loop;
      }
    }
    if (widest == nullptr) {
      return std::nullopt;
    }
    chest.append(widest->centroid.x);
  }
  std::sort(chest.begin(), chest.end());
  const float limit = MIRROR_OFF_MIDDLE * height;
  if (std::abs(chest[1] - head_x) <= limit) {
    return head_x;
  }
  if (chest[2] - chest[0] <= limit && std::abs(chest[1] - ctx.x0) <= limit) {
    return chest[1];
  }
  return std::nullopt;
}

/** The bones of the chain `chain` that are no recognized part, from the body outwards. */
Vector<int> chain_bones(const PieceBones &pb, const int chain)
{
  Vector<int> out;
  for (const int k : pb.bones.index_range()) {
    if (pb.chain[k] == chain && !(k < pb.part.size() && pb.part[k] == 1)) {
      out.append(k);
    }
  }
  return out;
}

/** A name for a clavicle: `base`, else `base.B`, `.C` and so on. */
std::string free_name(const PieceBones &pb, const std::string &base, const std::string &suffix)
{
  Set<std::string> taken;
  for (const BoneSpec &b : pb.bones) {
    taken.add(b.name);
  }
  std::string name = base + suffix;
  for (int number = 1; taken.contains(name); number++) {
    name = base + "." + letters(number) + suffix;
  }
  return name;
}

/**
 * Put a clavicle from near the middle of the body to `joint`. `first` is the bone of the arm that
 * starts at the joint from now on (-1: none, the clavicle is the end), `drop` how many bones of
 * `arm` before it go. `middle_x` is the middle of the body left to right, only used on a rig
 * without sides.
 */
void add_clavicle(const PartsContext &ctx,
                  PieceBones &pb,
                  JointIds &joints,
                  const Arm &arm,
                  const float3 &joint,
                  const float radius,
                  const int drop,
                  const char side,
                  const std::string &name,
                  const std::optional<float> middle_x,
                  const int joint_key,
                  const std::optional<float3> elbow,
                  Arm *twin);

/** The hands-free arm candidates and the legs of a rig without sides. */
struct Stance {
  Vector<int> legs;
  float x0 = 0.0f;
  float hips_z = 0.0f;
  float top = 0.0f;
};

/** Two limbs that stand on the ground, and no more: see study 10. */
std::optional<Stance> two_legs(const PartsContext &ctx, const Vector<Chain> &chains)
{
  if (!ctx.ground) {
    return std::nullopt;
  }
  Stance out;
  for (const int ci : chains.index_range()) {
    const Chain &c = chains[ci];
    if (ci == 0 || c.pts.size() < 2) {
      continue;
    }
    float length = 0.0f, low = c.pts.first().z;
    for (const int i : c.pts.index_range().drop_front(1)) {
      length += math::distance(c.pts[i - 1], c.pts[i]);
      low = std::min(low, c.pts[i].z);
    }
    if (low - *ctx.ground < LEG_ON_GROUND * ctx.diagonal &&
        length > LEG_LENGTH_MIN * ctx.diagonal &&
        c.pts.first().z > low + LEG_RISE_MIN * ctx.diagonal)
    {
      out.legs.append(ci);
    }
  }
  if (out.legs.size() != 2) {
    return std::nullopt;
  }
  const float3 a = chains[out.legs[0]].pts.first(), b = chains[out.legs[1]].pts.first();
  out.x0 = 0.5f * (a.x + b.x);
  out.hips_z = std::max(a.z, b.z);
  out.top = out.hips_z;
  for (const float3 &p : ctx.positions) {
    out.top = std::max(out.top, p.z);
  }
  return out;
}

/** A shoulder joint of a standing body is near the middle front to back, high up and well above
 * the legs. `ground` is the lowest point, `middle_y` the middle of the body front to back. */
bool stands_as_shoulder(const PartsContext &ctx,
                        const Stance &stance,
                        const float3 &joint,
                        const float middle_y)
{
  const float height = stance.top - *ctx.ground;
  return std::abs(joint.y - middle_y) < SHOULDER_OFF_MIDDLE * ctx.diagonal &&
         joint.z - *ctx.ground > SHOULDER_HEIGHT_MIN * height &&
         joint.z - stance.hips_z > SPINE_MIN * height;
}

/**
 * BFA - polish round 13 (#7373): the arms of a mirrored body with two legs on which neither a hand
 * was recognized nor a limb has the role "arm". Of the `.L` chains only the longest one that passes
 * the checks of a bare arm and whose joint stands as a shoulder is taken: one pair of arms.
 */
void add_unread_arms(const PartsContext &ctx,
                     const Surface &surface,
                     const SurfaceBVH &bvh,
                     const Vector<Chain> &chains,
                     const PieceBones &pb,
                     Vector<Arm> &arms)
{
  const std::optional<Stance> stance = two_legs(ctx, chains);
  if (!stance) {
    return;
  }
  std::optional<Arm> best;
  float longest = 0.0f;
  for (const int ci : chains.index_range()) {
    const Chain &c = chains[ci];
    if (ci == 0 || c.side != 'L' || c.pairs < 0 || stance->legs.contains(ci)) {
      continue;
    }
    Arm arm;
    arm.chain = ci;
    arm.bones = chain_bones(pb, ci);
    if (arm.bones.is_empty()) {
      continue;
    }
    const Shoulder shoulder = find_shoulder(
        ctx, surface, bvh, pb, arm, stance->hips_z, UNREAD_UPPER_SHARE);
    if (!shoulder.found) {
      continue;
    }
    const float3 middle = middle_above(ctx, shoulder.joint.z, stance->top);
    const float length = math::distance(pb.bones[arm.bones.last()].tail, shoulder.joint);
    /* A walk that ran to the middle of the chest found no shoulder. */
    const bool beside = std::abs(shoulder.joint.x - ctx.x0) >
                        SHOULDER_WIDTH_MIN * (stance->top - *ctx.ground);
    if (beside && stands_as_shoulder(ctx, *stance, shoulder.joint, middle.y) && length > longest) {
      longest = length;
      best = std::move(arm);
    }
  }
  if (best) {
    arms.append(std::move(*best));
  }
}

/** The shoulder and the clavicle of every arm of the list (`.L` arms on a mirrored rig, the twin
 * gets the mirror image). `upper_share` is for arms without a hand, see #find_shoulder. True when
 * at least one was placed. */
bool place_on_arms(const PartsContext &ctx,
                   const Surface &surface,
                   const SurfaceBVH &bvh,
                   const Vector<Chain> &chains,
                   const float hips_z,
                   const float upper_share,
                   Vector<Arm> &arms,
                   PieceBones &pb,
                   JointIds &joints)
{
  auto part_of = [&](const int k) { return k < pb.part.size() && pb.part[k] == 1; };
  bool placed = false;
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
    const Shoulder shoulder = find_shoulder(ctx, surface, bvh, pb, left, hips_z, upper_share);
    if (!shoulder.found) {
      continue;
    }

    placed = true;
    for (const bool mirrored : {false, true}) {
      if (mirrored && !ctx.symmetric) {
        break;
      }
      const Arm &arm = mirrored ? right : left;
      float3 joint = shoulder.joint;
      std::optional<float3> elbow = shoulder.elbow;
      if (mirrored) {
        joint.x = 2.0f * ctx.x0 - joint.x;
        if (elbow) {
          elbow->x = 2.0f * ctx.x0 - elbow->x;
        }
      }
      const char side = !ctx.symmetric ? 0 : (mirrored ? 'R' : 'L');
      /* `arm.B` gets `shoulder.B`, `hand.B` of a rig without sides too. */
      const std::string source = ctx.symmetric ? chains[left.chain].name :
                                                 pb.bones[arm.hand].name;
      const std::string source_base = ctx.prefix + (ctx.symmetric ? "arm" : "hand");
      const std::string letter = source.starts_with(source_base) ?
                                     source.substr(source_base.size()) :
                                     std::string();
      const std::string suffix = side ? std::string(".") + side : std::string();
      add_clavicle(ctx,
                   pb,
                   joints,
                   arm,
                   joint,
                   shoulder.radius,
                   shoulder.drop,
                   side,
                   free_name(pb, ctx.prefix + "shoulder" + letter, suffix),
                   std::nullopt,
                   arm.chain,
                   elbow,
                   !mirrored && ctx.symmetric ? &right : nullptr);
    }
  }
  return placed;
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
  if (place_on_arms(ctx, surface, bvh, chains, hips_z, 0.6f, arms, pb, joints) || !ctx.symmetric) {
    return;
  }
  /* BFA - polish round 13 (#7373): no arm was read, or what was called an arm is not one (the
   * cheek of a head, a chain that starts in the chest). */
  arms.clear();
  add_unread_arms(ctx, surface, bvh, chains, pb, arms);
  place_on_arms(ctx, surface, bvh, chains, hips_z, UNREAD_UPPER_SHARE, arms, pb, joints);
}

std::optional<PlainShoulders> place_plain_shoulders(const PartsContext &ctx,
                                                    const SurfaceBVH &bvh,
                                                    const Vector<Chain> &chains,
                                                    PieceBones &pb,
                                                    JointIds &joints)
{
  /* BFA - heads round 2 (#7373): a standing body without sides, see the top of this file. */
  const std::optional<Stance> stance = pb.bones.is_empty() ? std::nullopt : two_legs(ctx, chains);
  if (!stance) {
    return std::nullopt;
  }
  const Surface surface(ctx);
  PartsContext plain_ctx = ctx;
  plain_ctx.x0 = stance->x0;
  auto base_of = [&](const BoneSpec &b) {
    return std::string_view(b.name).substr(std::min(ctx.prefix.size(), b.name.size()));
  };
  /* The shoulders the hands gave, by side: index 0 is at larger x. Arms that have one, or a hand,
   * are done. */
  int found[2] = {-1, -1};
  Set<int> taken_chains, hand_chains;
  for (const int k : pb.bones.index_range()) {
    if (base_of(pb.bones[k]).starts_with("shoulder")) {
      found[pb.bones[k].tail.x > stance->x0 ? 0 : 1] = k;
      taken_chains.add(pb.chain[k]);
    }
  }
  for (const int k : pb.bones.index_range()) {
    const int wrist = pb.bones[k].parent;
    if (k < pb.part.size() && pb.part[k] == 1 && wrist >= 0 && pb.part[wrist] != 1) {
      hand_chains.add(pb.chain[wrist]);
    }
  }
  auto is_free = [&](const int ci) {
    return ci > 0 && !taken_chains.contains(ci) && !stance->legs.contains(ci);
  };
  /* Arms without a recognized hand: the longest one of each side without a shoulder. */
  struct Bare {
    Arm arm;
    Shoulder shoulder;
    float length = 0.0f;
  };
  std::optional<Bare> bare[2];
  for (const int ci : chains.index_range()) {
    Arm arm;
    arm.chain = ci;
    arm.bones = chain_bones(pb, ci);
    if (!is_free(ci) || hand_chains.contains(ci) || arm.bones.is_empty()) {
      continue;
    }
    const Shoulder shoulder = find_shoulder(
        plain_ctx, surface, bvh, pb, arm, stance->hips_z, PLAIN_UPPER_SHARE);
    if (!shoulder.found) {
      continue;
    }
    const float3 middle = middle_above(ctx, shoulder.joint.z, stance->top);
    const int side = shoulder.joint.x > middle.x ? 0 : 1;
    const float length = math::distance(pb.bones[arm.bones.last()].tail, shoulder.joint);
    if (found[side] < 0 && stands_as_shoulder(ctx, *stance, shoulder.joint, middle.y) &&
        (!bare[side] || length > bare[side]->length))
    {
      bare[side] = {std::move(arm), shoulder, length};
    }
  }
  std::string names[2];
  float radius = 0.0f;
  for (const int side : IndexRange(2)) {
    if (found[side] >= 0) {
      names[side] = pb.bones[found[side]].name;
    }
  }
  /* The names of the arms are kept while the list is rebuilt. */
  Vector<std::string> bare_names[2];
  for (const int side : IndexRange(2)) {
    if (bare[side]) {
      for (const int k : bare[side]->arm.bones) {
        bare_names[side].append(pb.bones[k].name);
      }
      bare_names[side].append(std::string());
    }
  }
  for (const int side : IndexRange(2)) {
    if (!bare[side]) {
      continue;
    }
    const Arm arm = arm_by_name(pb, bare[side]->arm, bare_names[side]);
    taken_chains.add(arm.chain);
    names[side] = free_name(pb, ctx.prefix + "shoulder", "");
    add_clavicle(ctx,
                 pb,
                 joints,
                 arm,
                 bare[side]->shoulder.joint,
                 bare[side]->shoulder.radius,
                 bare[side]->shoulder.drop,
                 0,
                 names[side],
                 std::nullopt,
                 arm.chain,
                 std::nullopt,
                 nullptr);
  }

  /* One shoulder: the other one is its mirror image about the middle of the body. */
  if (names[0].empty() == names[1].empty()) {
    return names[0].empty() ?
               std::nullopt :
               std::optional<PlainShoulders>(PlainShoulders{
                   middle_above(ctx, stance->hips_z, stance->top).x, {names[0], names[1]}});
  }
  const int have = names[0].empty() ? 1 : 0, missing = 1 - have;
  float3 joint;
  for (const BoneSpec &b : pb.bones) {
    if (b.name == names[have]) {
      joint = b.tail;
      radius = b.radius_tail;
    }
  }
  float3 middle = middle_above(ctx, joint.z, stance->top);
  if (!stands_as_shoulder(ctx, *stance, joint, middle.y)) {
    return std::nullopt;
  }
  /* A tilted head, a bent or a twisted torso has no mirror plane through the head. */
  const std::optional<float> mirror_x = mirror_of_torso(
      ctx, joint.z, middle.x, stance->top - *ctx.ground);
  if (!mirror_x) {
    return std::nullopt;
  }
  middle.x = *mirror_x;
  if (math::distance(joint.xy(), middle.xy()) <
      SHOULDER_WIDTH_MIN * (stance->top - *ctx.ground))
  {
    return std::nullopt;
  }
  joint.x = 2.0f * middle.x - joint.x;
  if ((joint.x - middle.x) * (missing == 0 ? 1.0f : -1.0f) <= 0.0f || !is_in_mesh(ctx, joint)) {
    return std::nullopt;
  }
  /* The arm that carries the weapon: a chain that passes by the joint and goes on outwards. */
  Arm other;
  int drop = 0;
  float nearest = MIRROR_REACH * radius;
  for (const int ci : chains.index_range()) {
    const Vector<int> bones = chain_bones(pb, ci);
    if (!is_free(ci) || bones.is_empty()) {
      continue;
    }
    const float3 end = pb.bones[bones.last()].tail;
    const float length = math::distance(end, joint);
    if (length < BARE_ARM_MIN * ctx.diagonal ||
        std::abs(end.x - middle.x) <= std::abs(joint.x - middle.x))
    {
      continue;
    }
    for (const int k : bones) {
      const float d = math::distance(
          joint, closest_on_segment(joint, pb.bones[k].head, pb.bones[k].tail));
      if (d < nearest) {
        nearest = d;
        other.chain = ci;
        other.bones = bones;
      }
    }
  }
  if (other.chain >= 0) {
    const float3 end = pb.bones[other.bones.last()].tail;
    const float3 along = math::normalize(end - joint);
    while (drop + 1 < other.bones.size() &&
           math::dot(pb.bones[other.bones[drop]].tail - joint, along) <
               0.15f * math::distance(end, joint))
    {
      drop++;
    }
  }
  names[missing] = free_name(pb, ctx.prefix + "shoulder", "");
  add_clavicle(ctx,
               pb,
               joints,
               other,
               joint,
               radius,
               drop,
               0,
               names[missing],
               middle.x,
               int(chains.size()),
               std::nullopt,
               nullptr);
  return PlainShoulders{middle.x, {names[0], names[1]}};
}

namespace {

void add_clavicle(const PartsContext &ctx,
                  PieceBones &pb,
                  JointIds &joints,
                  const Arm &arm,
                  const float3 &joint,
                  const float radius,
                  const int drop,
                  const char side,
                  const std::string &name,
                  const std::optional<float> middle_x,
                  const int joint_key,
                  const std::optional<float3> elbow,
                  Arm *twin)
{
  auto part_of = [&](const int k) { return k < pb.part.size() && pb.part[k] == 1; };
  const int first = arm.bones.is_empty() ? -1 : arm.bones[drop];
  /* The clavicle starts near the middle of the body: the mirror plane, else the spine. */
  const int arm_parent = first < 0 ? -1 : pb.bones[arm.bones.first()].parent;
  int parent = spine_bone_near(ctx, pb, arm_parent, joint);
  float3 middle(middle_x.value_or(ctx.x0), joint.y, joint.z);
  if (!ctx.symmetric && !middle_x && parent >= 0) {
    middle = closest_on_segment(joint, pb.bones[parent].head, pb.bones[parent].tail);
    middle.z = joint.z;
  }
  const float3 across = joint - middle;
  float3 start = middle + across * CLAVICLE_START;
  start.z = joint.z - CLAVICLE_DROP * math::length(across);
  if (ctx.symmetric || middle_x) {
    parent = spine_bone_near(ctx, pb, arm_parent, start);
  }
  if (parent < 0) {
    parent = arm_parent;
  }
  if (parent < 0 || (first >= 0 && parent >= first)) {
    return;
  }

  BoneSpec clavicle;
  clavicle.name = name;
  clavicle.head = start;
  clavicle.tail = joint;
  clavicle.radius_head = clavicle.radius_tail = clavicle.weight_radius_head = radius;
  clavicle.group = pb.bones[first < 0 ? parent : first].group;
  if (first < 0 && clavicle.group == BoneGroup::Root) {
    clavicle.group = BoneGroup::Main;
  }
  const BoneSpec &spine = pb.bones[parent];
  clavicle.joint_head = math::distance(start, spine.head) < math::distance(start, spine.tail) ?
                            spine.joint_head :
                            spine.joint_tail;
  clavicle.joint_tail = joints
                            .emplace(std::array<int, 4>{ctx.piece_index, 9, joint_key, 0},
                                     int(joints.size()))
                            .first->second;

  if (first < 0) {
    clavicle.parent = parent;
    pb.bones.append(std::move(clavicle));
    pb.chain.append(pb.chain[parent]);
    pb.side.append(side);
    pb.part.resize(pb.bones.size() - 1, 0);
    pb.part.append(0);
    return;
  }

  /* The arm starts at the joint. */
  BoneSpec &upper = pb.bones[first];
  upper.head = joint;
  upper.joint_head = clavicle.joint_tail;
  upper.connect = true;
  upper.radius_head = upper.weight_radius_head = radius;
  if (arm.hand >= 0 && arm.bones.size() == 4) {
    /* Detail High: the upper arm is two bones, the middle joint goes half way. */
    BoneSpec &lower = pb.bones[arm.bones[1]];
    upper.tail = math::midpoint(joint, pb.bones[arm.bones[2]].head);
    lower.head = upper.tail;
  }
  /* BFA - polish round 13 (#7373): the elbow moves with the shoulder, see #SURE_HEIGHT. */
  if (elbow && arm.hand >= 0 && (arm.bones.size() == 2 || arm.bones.size() == 4)) {
    const int half = arm.bones.size() / 2;
    pb.bones[arm.bones[half - 1]].tail = *elbow;
    pb.bones[arm.bones[half]].head = *elbow;
    if (half == 2) {
      const float3 wrist = pb.bones[arm.bones[3]].tail;
      upper.tail = pb.bones[arm.bones[1]].head = math::midpoint(joint, *elbow);
      pb.bones[arm.bones[2]].tail = pb.bones[arm.bones[3]].head = math::midpoint(*elbow, wrist);
    }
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
    return i >= 0 && i < drop;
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
  for (int i = drop; i < arm.bones.size(); i++) {
    out.bones[new_of[arm.bones[i]]].name = names[i - drop];
  }
  /* The twin's indices are those of the old list. */
  if (twin) {
    for (int &k : twin->bones) {
      k = new_of[k];
    }
    twin->hand = twin->hand >= 0 ? new_of[twin->hand] : -1;
  }
  pb = std::move(out);
}

}  // namespace

}  // namespace blender::ed::armature::from_mesh
