/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh, smart parts (#7373), stage 3: knees and elbows. The chains put their
 * joints on an even grid (or where the centre line bends), so a leg got no joint at the knee, two
 * joints near it, or a joint in the thigh (the maintainer: "knees seem to fail a lot on the
 * humanoid bipeds"). The leg of a biped and the arm of a recognized hand are therefore re-jointed:
 * exactly an upper and a lower bone (thigh and shin, upper arm and forearm) with the joint at the
 * knee or the elbow. At Detail High each of them is split in two, and the knee stays one of the
 * joints.
 *
 * Where the joint goes, in this order:
 *   1. The bend of the leg's own centre line: when one joint of the chain, near the middle of the
 *      limb, turns the line by at least #BEND_ANGLE, that joint is the knee.
 *   2. Else the ratio of the human body: #KNEE_RATIO, #ELBOW_RATIO of the arc length from the hip
 *      (shoulder), on the centre line.
 *   3. A leg with a recognized foot: the knee at least a little in front of the hip-ankle line
 *      (#KNEE_FORWARD), so that IK bends it the right way.
 * Legs are re-jointed only in a body with a recognized hand or foot, arms only with a hand.
 * A thickness profile of the leg was tried (the narrowest section between thigh and calf) and
 * dropped: it found the knee in none of the three reference rigs it could be checked on.
 *
 * Invariants:
 * - A mirrored rig is fitted once (the L limb) and mirrored exactly (`x -> 2 x0 - x`).
 * - A limb that does not look like what the rule expects is left as the chains made it.
 */

#include <algorithm>
#include <cmath>
#include <cstdio>

#include "BLI_math_vector.hh"
#include "BLI_set.hh"

#include "from_mesh_intern.hh"
#include "from_mesh_parts.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/** A leg is upright when its top is this share of its length above its end, and the leg is at
 * least this share of the size long. */
constexpr float LEG_UPRIGHT = 0.6f;
/** The leg of a humanoid is at least this share of the size long (a bird's, a fork's prongs are
 * not: the knee rule is for the humanoid biped, the feet look at shorter legs too). */
constexpr float HUMANOID_LEG_MIN = 0.25f;
/** More legs than this on the ground: not a biped. */
constexpr int BIPED_LEGS_MAX = 2;
/** A leg comes down to the ground: its lowest bone is within this share of the size (or 1.2 radii)
 * of it. The hands round used 0.06 and 2 radii for "stands on the ground"; a chunky character's
 * arm that hangs to the hips passed that (the arms of `qt_matt`). */
constexpr float GROUND_BAND = 0.04f;
/** A joint of the centre line where the limb turns by at least this angle (radians, 22 degrees) is
 * a bend (the knee of a walking pose); below it the limb counts as straight. Measured on the
 * standing humanoids: the joints of a straight leg turn by up to 12 degrees (the centre line of a
 * thick thigh wanders), a joint off the straight hip-ankle line by a share of the length was no
 * measure: the hip sits beside the leg and put the "bend" in the middle of the thigh. */
constexpr float BEND_ANGLE = 0.38f;
/** A bend only counts as the knee when it lies near the middle of the limb: within this share of
 * the arc of the ratio below. A bend near the top is the link from the pelvis to the hip (the
 * heavy male's leg chain starts at the middle of the body and runs out to the hip first: a 40
 * degree turn 35 % down the arc, which is no knee). */
constexpr float BEND_WINDOW = 0.12f;
/** Share of the arc from the hip (shoulder) where the knee (elbow) is on a straight limb. Knee:
 * measured on the MakeHuman bodies of the test set, whose reference rig is known: the reference
 * knee lies at 0.451 (sd 0.018, 16 legs) of the way from the hip joint of the chain to the ankle,
 * not at the half the anatomy tables give, because the chain's hip joint sits higher than the
 * hip. Elbow: upper arm and forearm are 0.186 and 0.146 of the body height; 0.56 puts a joint
 * within 3 % of the height of the reference elbow on 44 of 44 arms. */
constexpr float KNEE_RATIO = 0.45f, ELBOW_RATIO = 0.56f;
/** The ankle joint of a leg without a recognized foot: share of the hip height above the ground.
 */
constexpr float ANKLE_HEIGHT = 0.085f;
/** The knee of a leg with a recognized foot lies at least this share of the hip-ankle distance in
 * front of the hip-ankle line (at most half the leg's radius there): an IK constraint then bends
 * the knee forward. On the line (a straight standing leg) the direction of the bend is left to
 * chance, and a knee a hair behind the line bends backward. */
constexpr float KNEE_FORWARD = 0.02f;
/** Joint ids of the new joints: one block per limb, like the hands. */
constexpr int JOINT_BLOCK = 8;

float3 mirror_point(const float3 &p, const float x0)
{
  return float3(2.0f * x0 - p.x, p.y, p.z);
}

/** Point at arc length `s` along the polyline (clamped to its ends). */
float3 at_arc(Span<float3> line, float s)
{
  if (s <= 0.0f || line.size() < 2) {
    return line[0];
  }
  for (int i = 0; i + 1 < line.size(); i++) {
    const float seg = math::distance(line[i], line[i + 1]);
    if (s <= seg && seg > 0.0f) {
      return math::interpolate(line[i], line[i + 1], s / seg);
    }
    s -= seg;
  }
  return line.last();
}

/** One limb to re-joint: the bones of its chain from the first one to the end bone (the one that
 * ends at the ankle or the wrist). */
struct Limb {
  int chain = -1;
  Vector<int> bones;
  bool arm = false;
  /** A leg with a recognized foot: the horizontal direction of the foot (zero = unknown). */
  float2 forward = float2(0.0f);
};

/** New joints of a limb: positions, radius at every one, hip to ankle. */
struct Refit {
  Vector<float3> joint;
  Vector<float> radius;
};

/** Move the knee of a straight leg forward (see #knee_forward_move); the joints between it and the
 * hip and the ankle (Detail High) move half as far. */
void knee_forward(Refit &fit, const float2 &forward, const bool detail_high)
{
  const int knee = detail_high ? 2 : 1;
  if (fit.joint.size() <= knee + 1) {
    return;
  }
  const float3 move = knee_forward_move(
      fit.joint[0], fit.joint.last(), fit.joint[knee], fit.radius[knee], forward);
  fit.joint[knee] += move;
  if (detail_high) {
    fit.joint[1] += 0.5f * move;
    fit.joint[3] += 0.5f * move;
  }
}

/** Where the knee (elbow) goes on the limb with the joints `J`; the arc length of it. */
float3 pick_knee(Span<float3> J, const float ratio, float &r_arc)
{
  Vector<float> arc(J.size(), 0.0f);
  for (int i = 1; i < J.size(); i++) {
    arc[i] = arc[i - 1] + math::distance(J[i - 1], J[i]);
  }
  const float length = arc.last();
  int bend = -1;
  float sharpest = 0.0f;
  for (int i = 1; i + 1 < J.size(); i++) {
    const float3 up = J[i] - J[0], down = J.last() - J[i];
    if (math::length(up) <= 0.0f || math::length(down) <= 0.0f) {
      continue;
    }
    const float turn = std::acos(
        std::clamp(math::dot(math::normalize(up), math::normalize(down)), -1.0f, 1.0f));
    if (turn > sharpest) {
      sharpest = turn;
      bend = i;
    }
  }
  if (bend >= 0 && sharpest >= BEND_ANGLE &&
      std::abs(arc[bend] / std::max(length, 1e-12f) - ratio) <= BEND_WINDOW)
  {
    r_arc = arc[bend];
    return J[bend];
  }
  r_arc = ratio * length;
  return at_arc(J, r_arc);
}

/** The joints of the new limb: hip, [mid thigh], knee, [mid shin], ankle. `detail_high` splits the
 * two bones in two. */
Refit refit_limb(Span<float3> J, Span<float> R, const float ratio, const bool detail_high)
{
  float knee_arc = 0.0f;
  const float3 knee = pick_knee(J, ratio, knee_arc);
  float length = 0.0f;
  Vector<float> arc(J.size(), 0.0f);
  for (int i = 1; i < J.size(); i++) {
    arc[i] = arc[i - 1] + math::distance(J[i - 1], J[i]);
  }
  length = arc.last();
  auto radius_at = [&](const float s) {
    for (int i = 0; i + 1 < J.size(); i++) {
      if (s <= arc[i + 1] && arc[i + 1] > arc[i]) {
        return math::interpolate(R[i], R[i + 1], (s - arc[i]) / (arc[i + 1] - arc[i]));
      }
    }
    return R.last();
  };
  Refit out;
  auto add = [&](const float3 &p, const float s) {
    out.joint.append(p);
    out.radius.append(radius_at(s));
  };
  add(J[0], 0.0f);
  if (detail_high) {
    add(at_arc(J, 0.5f * knee_arc), 0.5f * knee_arc);
  }
  add(knee, knee_arc);
  if (detail_high) {
    const float mid = 0.5f * (knee_arc + length);
    add(at_arc(J, mid), mid);
  }
  add(J.last(), length);
  return out;
}

}  // namespace

float3 knee_forward_move(const float3 &hip,
                         const float3 &ankle,
                         const float3 &knee,
                         const float radius,
                         const float2 &forward)
{
  if (math::length(forward) <= 0.0f) {
    return float3(0.0f);
  }
  const float3 line = ankle - hip;
  const float length = math::length(line);
  if (length <= 0.0f) {
    return float3(0.0f);
  }
  float3 dir(forward.x, forward.y, 0.0f);
  dir -= line * (math::dot(dir, line) / (length * length));
  if (math::length(dir) < 0.5f) {
    return float3(0.0f); /* the leg lies along the foot: no sensible forward across it */
  }
  dir = math::normalize(dir);
  const float target = std::min(KNEE_FORWARD * length, 0.5f * radius);
  const float now = math::dot(knee - hip, dir);
  if (now >= target || now < -target) {
    return float3(0.0f);
  }
  return dir * (target - now);
}

Vector<int> find_biped_legs(const PartsContext &ctx,
                            const Vector<Chain> &chains,
                            const PieceBones &pb,
                            const float length_min)
{
  Vector<int> legs;
  if (!ctx.ground.has_value()) {
    return legs;
  }
  const float g = *ctx.ground;
  for (const int ci : chains.index_range()) {
    const Chain &c = chains[ci];
    if (ci == 0 || c.pts.size() < 2 || c.parent < 0) {
      continue;
    }
    /* A mirrored pair that hangs on another limb is a toe or a finger, not a leg. */
    if (ctx.symmetric && chains[c.parent].pairs >= 0) {
      continue;
    }
    /* The chain, with what hangs on it (toes), comes down to the ground, is upright and long
     * enough (a toe is not). */
    Vector<char> in(chains.size(), 0);
    in[ci] = 1;
    for (int round = 0; round < chains.size(); round++) {
      bool grew = false;
      for (const int i : chains.index_range()) {
        if (!in[i] && chains[i].parent >= 0 && in[chains[i].parent]) {
          in[i] = 1;
          grew = true;
        }
      }
      if (!grew) {
        break;
      }
    }
    float low = 1e30f;
    float max_r = 0.0f;
    for (const int k : pb.bones.index_range()) {
      if (pb.chain[k] >= 0 && in[pb.chain[k]]) {
        low = std::min(low, std::min(pb.bones[k].head.z, pb.bones[k].tail.z));
        max_r = std::max(max_r, std::max(pb.bones[k].radius_head, pb.bones[k].radius_tail));
      }
    }
    const float length = c.length();
    if (low - g > std::max(GROUND_BAND * ctx.diagonal, 1.2f * max_r) ||
        length < length_min * ctx.diagonal || c.pts[0].z - c.pts.last().z < LEG_UPRIGHT * length)
    {
      continue;
    }
    legs.append(ci);
  }
  /* The chain that the legs hang on (the pelvis) reaches the ground through them: only the
   * deepest chains count. */
  Vector<int> deepest;
  for (const int a : legs.index_range()) {
    bool has_child = false;
    for (const int b : legs.index_range()) {
      has_child |= chains[legs[b]].parent == legs[a];
    }
    if (!has_child) {
      deepest.append(legs[a]);
    }
  }
  if (deepest.size() > BIPED_LEGS_MAX) {
    deepest.clear();
  }
  return deepest;
}

void shape_limb_joints(const PartsContext &ctx,
                       const Vector<Chain> &chains,
                       PieceBones &pb,
                       JointIds &joints)
{
  const int nb = pb.bones.size();
  if (nb == 0 || chains.size() < 2 || ctx.positions.is_empty()) {
    return;
  }
  const bool high = hand_depth(ctx.detail) == HandDepth::High;

  /* The limbs: biped legs, and the arms that end in a recognized hand. */
  Vector<Limb> limbs;
  auto part_of = [&](const int k) { return k < pb.part.size() && pb.part[k] == 1; };
  auto add_limb = [&](const int chain, const int end_bone, const bool arm) {
    Limb l;
    l.chain = chain;
    l.arm = arm;
    for (const int k : pb.bones.index_range()) {
      if (pb.chain[k] == chain && k <= end_bone && !part_of(k)) {
        l.bones.append(k);
      }
    }
    if (!l.bones.is_empty() && l.bones.last() == end_bone) {
      limbs.append(std::move(l));
    }
  };
  /* Arms: the bone that carries a hand. */
  for (const int k : pb.bones.index_range()) {
    const bool is_hand = part_of(k) && pb.bones[k].parent >= 0 && !part_of(pb.bones[k].parent);
    if (!is_hand) {
      continue;
    }
    const int wrist = pb.bones[k].parent;
    if (pb.chain[wrist] > 0) {
      bool known = false;
      for (const Limb &l : limbs) {
        known |= l.chain == pb.chain[wrist];
      }
      if (!known) {
        add_limb(pb.chain[wrist], wrist, true);
      }
    }
  }
  /* Legs: the end bone is the one above a recognized foot, else the bone whose tail is nearest to
   * the height of the ankle. Only in a body with a recognized hand or foot (review 13): two long
   * upright chains on the ground are also a squid's tentacles, a horseshoe, a plant's stems or a
   * dragon's wing tips, where two bones with a knee are worse than the chains. */
  const std::string foot_name = ctx.prefix + "foot";
  bool body = false;
  for (const int k : pb.bones.index_range()) {
    body |= part_of(k) || pb.bones[k].name.compare(0, foot_name.size(), foot_name) == 0;
  }
  const float g = ctx.ground.value_or(0.0f);
  for (const int ci : body ? find_biped_legs(ctx, chains, pb, FOOT_LEG_MIN) : Vector<int>()) {
    /* All legs on the ground are counted first (a fox has four, two of them short), only the long
     * ones of a humanoid are re-jointed. */
    if (chains[ci].length() < HUMANOID_LEG_MIN * ctx.diagonal) {
      continue;
    }
    /* A chain that carries a hand is an arm (a creature whose hands reach the ground): it is
     * re-jointed once, as an arm. */
    bool known = false;
    for (const Limb &l : limbs) {
      known |= l.chain == ci;
    }
    if (known) {
      continue;
    }
    int end_bone = -1;
    float2 forward(0.0f);
    for (const int k : pb.bones.index_range()) {
      const BoneSpec &b = pb.bones[k];
      if (pb.chain[k] == ci && b.parent >= 0 && pb.chain[b.parent] == ci &&
          b.name.compare(0, foot_name.size(), foot_name) == 0)
      {
        end_bone = b.parent;
        forward = float2(b.tail.x - b.head.x, b.tail.y - b.head.y);
        if (math::length(forward) > 0.0f) {
          forward = math::normalize(forward);
        }
      }
    }
    if (end_bone < 0) {
      const float ankle_z = g + ANKLE_HEIGHT * (chains[ci].pts[0].z - g);
      float best = 1e30f;
      for (const int k : pb.bones.index_range()) {
        if (pb.chain[k] == ci) {
          const float d = std::abs(pb.bones[k].tail.z - ankle_z);
          if (d < best) {
            best = d;
            end_bone = k;
          }
        }
      }
    }
    if (end_bone >= 0) {
      add_limb(ci, end_bone, false);
      if (!limbs.is_empty() && limbs.last().chain == ci) {
        limbs.last().forward = forward;
      }
    }
  }
  if (limbs.is_empty()) {
    return;
  }

  /* Mirrored pairs: the L limb is fitted and its twin gets the mirror image. */
  Vector<int> twin_of(limbs.size(), -1);
  Vector<char> is_twin(limbs.size(), 0);
  if (ctx.symmetric) {
    for (const int i : limbs.index_range()) {
      const Chain &c = chains[limbs[i].chain];
      if (c.pairs < 0 || c.side != 'L') {
        continue;
      }
      for (const int j : limbs.index_range()) {
        if (limbs[j].chain == c.pairs && limbs[j].bones.size() == limbs[i].bones.size()) {
          twin_of[i] = j;
          is_twin[j] = 1;
        }
      }
    }
  }

  /* The joints of every limb (the twin: the mirror image of the L limb's joints). */
  auto limb_joints = [&](const Limb &l, Vector<float3> &J, Vector<float> &R) {
    J.append(pb.bones[l.bones[0]].head);
    R.append(pb.bones[l.bones[0]].radius_head);
    for (const int k : l.bones) {
      J.append(pb.bones[k].tail);
      R.append(pb.bones[k].radius_tail);
    }
  };
  Vector<Refit> fits(limbs.size());
  for (const int i : limbs.index_range()) {
    if (is_twin[i]) {
      continue;
    }
    Vector<float3> J;
    Vector<float> R;
    limb_joints(limbs[i], J, R);
    fits[i] = refit_limb(J, R, limbs[i].arm ? ELBOW_RATIO : KNEE_RATIO, high);
    if (!limbs[i].arm) {
      knee_forward(fits[i], limbs[i].forward, high);
    }
    if (twin_of[i] >= 0) {
      Refit &t = fits[twin_of[i]];
      t = fits[i];
      for (float3 &p : t.joint) {
        p = mirror_point(p, ctx.x0);
      }
    }
  }

  /* The new bones of every limb, with a block of joint ids of its own. */
  struct Replacement {
    Vector<BoneSpec> bones;
    /** Arc position (share of the limb) at the end of every new bone and of every old bone. */
    Vector<float> new_end;
    Vector<float> old_end;
  };
  Vector<Replacement> repl(limbs.size());
  int joint_counter = 0;
  for (const auto &item : joints) {
    if (item.first[1] == 8 && item.first[0] == ctx.piece_index) {
      joint_counter = std::max(joint_counter, item.first[2] + 1);
    }
  }
  /* Names that stay as they are, for the new ones to avoid. */
  Set<std::string> taken;
  {
    Vector<char> replaced(nb, 0);
    for (const Limb &l : limbs) {
      for (const int k : l.bones) {
        replaced[k] = 1;
      }
    }
    for (const int k : pb.bones.index_range()) {
      if (!replaced[k]) {
        taken.add(pb.bones[k].name);
      }
    }
  }
  for (const int i : limbs.index_range()) {
    const Limb &l = limbs[i];
    const Refit &fit = fits[i];
    Replacement &out = repl[i];
    const BoneSpec &first = pb.bones[l.bones[0]];
    const BoneSpec &last = pb.bones[l.bones.last()];
    const int n = fit.joint.size() - 1;
    /* Joint ids: the hip and the ankle keep theirs, the new ones come from a block. */
    Vector<int> jid(n + 1);
    jid[0] = first.joint_head;
    jid[n] = last.joint_tail;
    const int block = int(joints.size());
    for (int b = 0; b < JOINT_BLOCK; b++) {
      joints.emplace(std::array<int, 4>{ctx.piece_index, 8, joint_counter + b, 0},
                     int(joints.size()));
    }
    joint_counter += JOINT_BLOCK;
    for (int b = 1; b < n; b++) {
      jid[b] = block + b;
    }
    /* Names: those of the first old bones; a limb that had fewer bones than it gets now takes the
     * number from its own first name. */
    for (int b = 0; b < n; b++) {
      BoneSpec bone;
      bone.head = fit.joint[b];
      bone.tail = fit.joint[b + 1];
      bone.radius_head = fit.radius[b];
      bone.radius_tail = fit.radius[b + 1];
      bone.weight_radius_head = (b == 0 && first.weight_radius_head > 0.0f) ?
                                    first.weight_radius_head :
                                    fit.radius[b];
      bone.joint_head = jid[b];
      bone.joint_tail = jid[b + 1];
      bone.connect = b > 0 || first.connect;
      bone.group = first.group;
      bone.roll_axis = first.roll_axis;
      std::string name;
      if (b < l.bones.size()) {
        name = pb.bones[l.bones[b]].name;
      }
      else {
        /* A limb that had fewer bones than it gets now: the next free number of its own name (the
         * chain goes on after it, a name used twice would be renamed by the armature and the
         * vertex group of the bone would not be found again). */
        for (int number = b + 1; name.empty() || taken.contains(name); number++) {
          name = first.name;
          const size_t dot = name.find(".001");
          if (dot != std::string::npos) {
            char num[8];
            std::snprintf(num, sizeof(num), ".%03d", number);
            name.replace(dot, 4, num);
          }
          else {
            name += "." + std::to_string(number);
          }
        }
      }
      taken.add(name);
      bone.name = name;
      out.bones.append(std::move(bone));
    }
    Vector<float> new_arc(n + 1, 0.0f);
    for (int b = 1; b <= n; b++) {
      new_arc[b] = new_arc[b - 1] + math::distance(fit.joint[b - 1], fit.joint[b]);
    }
    for (int b = 1; b <= n; b++) {
      out.new_end.append(new_arc[b] / std::max(new_arc[n], 1e-12f));
    }
    Vector<float> old_arc(l.bones.size() + 1, 0.0f);
    for (const int b : l.bones.index_range()) {
      old_arc[b + 1] = old_arc[b] +
                       math::distance(pb.bones[l.bones[b]].head, pb.bones[l.bones[b]].tail);
    }
    for (const int b : l.bones.index_range()) {
      out.old_end.append(old_arc[b + 1] / std::max(old_arc.last(), 1e-12f));
    }
  }

  /* Compact: the first old bone of a limb is replaced by its new bones, the other old bones of the
   * limb go; whatever hung on an old bone hangs on the new bone that ends at the same share of the
   * limb. */
  Vector<int> limb_of(nb, -1), slot_of(nb, -1);
  for (const int i : limbs.index_range()) {
    for (const int b : limbs[i].bones.index_range()) {
      limb_of[limbs[i].bones[b]] = i;
      slot_of[limbs[i].bones[b]] = b;
    }
  }
  PieceBones out;
  Vector<int> new_of(nb, -1);
  Vector<int> old_parent;
  Vector<Vector<int>> limb_new(limbs.size());
  for (const int k : pb.bones.index_range()) {
    const int i = limb_of[k];
    if (i < 0) {
      new_of[k] = out.bones.size();
      out.bones.append(pb.bones[k]);
      out.chain.append(pb.chain[k]);
      out.side.append(pb.side[k]);
      out.part.append(k < pb.part.size() ? pb.part[k] : 0);
      old_parent.append(pb.bones[k].parent);
      continue;
    }
    if (slot_of[k] == 0) {
      for (const int b : repl[i].bones.index_range()) {
        limb_new[i].append(out.bones.size());
        out.bones.append(repl[i].bones[b]);
        out.chain.append(pb.chain[k]);
        out.side.append(pb.side[k]);
        out.part.append(0);
        /* The first one hangs on what the old first bone hung on; the others on the one before
         * (a new index, coded as -1 - own index: -2 and below). */
        const int own = int(out.bones.size()) - 1;
        old_parent.append(b == 0 ? pb.bones[k].parent : -1 - own);
      }
    }
  }
  /* Old bones of a limb: the new bone that ends at the same place (or the first one after). */
  for (const int i : limbs.index_range()) {
    for (const int b : limbs[i].bones.index_range()) {
      const float at = repl[i].old_end[b];
      int pick = repl[i].new_end.size() - 1;
      for (const int n : repl[i].new_end.index_range()) {
        if (repl[i].new_end[n] >= at - 1e-4f) {
          pick = n;
          break;
        }
      }
      new_of[limbs[i].bones[b]] = limb_new[i][pick];
    }
  }
  for (const int k : out.bones.index_range()) {
    const int p = old_parent[k];
    out.bones[k].parent = p >= 0 ? new_of[p] : (p <= -2 ? -2 - p : -1);
  }
  pb = std::move(out);
}

}  // namespace blender::ed::armature::from_mesh
