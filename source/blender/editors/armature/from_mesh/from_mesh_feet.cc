/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh, smart parts (#7373), stage 2: recognize feet, then fit a foot template
 * to what was measured. Same idea as the hands (`from_mesh_parts.cc`): the centre line does not
 * know what a foot is. It runs on into one toe, hangs the toes as stubs on the sole and zigzags
 * across the small toes (the maintainer's picture of a realistic body). A foot is read from the
 * SURFACE, in four steps, and only where the rig says a foot can be:
 *
 *   1. Where. The end of a leg: a chain of the rig that comes down to the ground, is upright and
 *      long enough. A biped has one or two of them; a rig with three or more legs on the ground
 * (an animal, a chair, a spider) is left alone, its feet are hooves and props, not feet.
 *   2. Direction. The shin is the vertical column of surface under the leg chain. The horizontal
 *      direction from the shin axis to the far points of the sole is "forward".
 *   3. Foot or pillar. Along that direction the sole must reach well beyond the shin and behind
 *      it (heel), and be longer than wide. Otherwise nothing changes (hoof, post, stump).
 *   4. Toes. The surface under the foot is a graph. The geodesic distance from the shin is a
 *      landscape in which every toe tip is a summit (the same merge tree as the fingers of a
 *      hand). Summits in the front part of the foot that stick out far enough are toes; ordered
 *      across the foot they cannot cross each other. A foot with fewer than two toes (a shoe, a
 *      cartoon foot, a paw) gets one toe bone, or two across the front at High. So does a foot
 *      whose toes are hidden in a shoe that is a shell of its own.
 *
 * The template follows the Detail option like the hands: Low = foot and one toe bone, Medium =
 * foot, big toe and one bone for the other toes, High = foot and per toe two bones.
 *
 * Invariants:
 * - "None of these" is an answer: when any test fails the rig stays as the chains made it.
 * - A mirrored rig is fitted once (the L leg) and mirrored exactly (`x -> 2 x0 - x`).
 * - Fixed order loops over arrays, no dependence on threads or hash order.
 */

#include <algorithm>
#include <cmath>
#include <cstdio>

#include "BLI_math_geom_c.hh"
#include "BLI_math_vector.hh"

#include "from_mesh_intern.hh"
#include "from_mesh_parts.hh"
#include "from_mesh_patch.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/* -------------------------------------------------------------------- */
/** \name Constants (human proportions, measured on the 44 humanoid test units)
 * \{ */

/** The shin column is read at this share of the hip height; the sole is the part below
 * #SOLE_HEIGHT and the patch is cut at #PATCH_HEIGHT (shares of the hip height). */
constexpr float SHIN_HEIGHT = 0.26f, SOLE_HEIGHT = 0.10f, PATCH_HEIGHT = 0.34f;
/** The patch is the vertices nearer than this (hip heights) to the shin axis. */
constexpr float PATCH_REACH = 0.5f;
/** The ring on top of the patch (the sources of the geodesic distance) is this deep (hip heights).
 */
constexpr float RING_DEPTH = 0.05f;
/** The far points of the sole: this share of its vertices, at least #FAR_MIN. */
constexpr float FAR_SHARE = 0.08f;
constexpr int FAR_MIN = 3;
/** The two halves of a foot front without toes lie this share of the foot width off the middle. */
constexpr float HALF_OFFSET = 0.22f;
/** A sole needs at least this many measuring points (a low-poly shoe has a box of four). */
constexpr int SOLE_POINTS_MIN = 4;
/** A foot reaches this many shin radii beyond the shin, is this many times longer than the shin
 * is thick, and longer than wide. Human 0.26 against 0.027 radius: 9.6; shoes 4 to 6. */
constexpr float FOOT_REACH_MIN = 1.3f, FOOT_LENGTH_MIN = 3.0f, FOOT_ASPECT_MIN = 1.5f;
/** The ankle joint above the ground, as a share of the hip height (the reference rigs of the
 * humanoid units put it at 0.09 to 0.10, the anthropometric value is 0.075). */
constexpr float ANKLE_HEIGHT = 0.085f;
/** The ball of the foot (toe joints) from the heel, as a share of heel to longest toe. */
constexpr float BALL_POSITION = 0.72f;
/** Height of the ball joint above the ground, as a share of the ankle height. */
constexpr float BALL_HEIGHT = 0.30f;
/** Toes are summits in the front of the foot (share of the foot length from the heel) that stick
 * out at least this share of the foot length, and are at least #TOE_GAP apart across the foot. */
constexpr float TOE_ZONE = 0.62f, TOE_PERSISTENCE = 0.045f, TOE_GAP = 0.035f;
/** The shortest toe is at least this share of the foot length long, else the ball moves back. */
constexpr float TOE_LENGTH_MIN = 0.08f;
/** The tip joint lies this share of the foot length inside the tip of the surface. */
constexpr float TIP_INSET = 0.03f;
constexpr int TOES_MAX = 5;
/** A shoe lies closer than this share of the foot length around the toes. */
constexpr float SHOE_REACH = 0.25f;
/** A shell whose size differs less than this share from the foot's own is a copy of the skin (an
 * outline hull, the inner side of a Solidify modifier), not a shoe. */
constexpr float SKIN_COPY_SHARE = 0.02f;
/** Bones of the leg whose head is lower than this (hip heights) above the ankle are replaced. */
constexpr float CUT_ABOVE_ANKLE = 0.06f;
/** The leg bone that ends at the ankle must be at least this many hip heights long. */
constexpr float LAST_LEG_BONE_MIN = 0.03f;

/** The ends of the sole whose surface heights are compared (heel or toes): this share of the sole
 * length at either end. The lower end is the toe end when it stands lower than #HEEL_CONTRAST
 * times the other (measured: human feet and shoes 0.1 to 0.25, the low-poly boots that pointed
 * backward 0.32 or above 1, cartoon blob feet 0.8 to 1.0). */
constexpr float SOLE_END = 0.15f, HEEL_CONTRAST = 0.7f;

/** \} */

/* -------------------------------------------------------------------- */
/** \name Fitting one foot
 * \{ */

float2 horizontal(const float3 &p)
{
  return float2(p.x, p.y);
}

/** The value below which `share` of `values` lie (sorts `values`). */
float quantile(Vector<float> &values, const float share)
{
  std::sort(values.begin(), values.end());
  return values[std::min(int(share * float(values.size())), int(values.size()) - 1)];
}

enum class HeelSide { Back, Front, Unknown };

/**
 * Which end of the sole (along `fwd`) is the heel: the heel rises into the leg, the toes do not,
 * so the surface over the heel end stands clearly higher. The far points of the sole are the toes
 * on a bare or shod human foot, but on a chunky low-poly boot or a crouched leg whose calf hangs
 * back they are the heel (three of the six low-poly characters with feet got a foot bone pointing
 * backward). Where both ends stand about as high (a blob of a cartoon foot) the direction is not
 * known: Unknown. Only points within the width of the sole count, a high quantile keeps a stray
 * point from deciding.
 */
HeelSide heel_side(
    Span<float3> meas, Span<int> sole, const float2 &axis, const float2 &fwd, const float ground)
{
  const float2 side(-fwd.y, fwd.x);
  float a_min = 1e30f, a_max = -1e30f, s_min = 1e30f, s_max = -1e30f;
  for (const int i : sole) {
    const float2 d = horizontal(meas[i]) - axis;
    a_min = std::min(a_min, math::dot(d, fwd));
    a_max = std::max(a_max, math::dot(d, fwd));
    s_min = std::min(s_min, math::dot(d, side));
    s_max = std::max(s_max, math::dot(d, side));
  }
  const float slab = SOLE_END * (a_max - a_min);
  Vector<float> front, back;
  for (const float3 &p : meas) {
    const float2 d = horizontal(p) - axis;
    const float a = math::dot(d, fwd), s = math::dot(d, side);
    if (s < s_min || s > s_max) {
      continue;
    }
    if (a > a_max - slab) {
      front.append(p.z);
    }
    else if (a < a_min + slab) {
      back.append(p.z);
    }
  }
  if (front.is_empty() || back.is_empty()) {
    return HeelSide::Unknown;
  }
  const float front_z = quantile(front, 0.9f) - ground, back_z = quantile(back, 0.9f) - ground;
  if (front_z < HEEL_CONTRAST * back_z) {
    return HeelSide::Back;
  }
  if (back_z < HEEL_CONTRAST * front_z) {
    return HeelSide::Front;
  }
  return HeelSide::Unknown;
}

struct ToeFit {
  float3 base;
  float3 tip;
  float radius = 0.0f;
};

struct FootFit {
  float3 ankle = float3(0.0f);
  float3 ball = float3(0.0f);
  float3 front = float3(0.0f);
  float ankle_radius = 0.0f;
  float ball_radius = 0.0f;
  /** Hip height (leg top to ground), for the limits of the cut. */
  float hip_height = 0.0f;
  /** Toes from the inner one (big toe) outward; empty = no separate toes were found. */
  Vector<ToeFit> toes;
  /**
   * BFA - pieces and presets (#7373): a foot without separate toes (a shoe) at High gets the
   * Medium template: the inner half and the outer half of the front, so the toes of the foot in
   * the shoe can still wriggle. Inner half first; empty when the foot has separate toes.
   */
  Vector<ToeFit> halves;
};

/** One toe for all the toes but the big one. */
ToeFit other_toes(Span<ToeFit> toes)
{
  ToeFit t;
  t.base = t.tip = float3(0.0f);
  float width = 0.0f;
  for (const int i : toes.index_range().drop_front(1)) {
    t.base += toes[i].base;
    t.tip += toes[i].tip;
    width = std::max(width, math::distance(toes[i].tip, toes[1].tip));
  }
  t.base /= float(toes.size() - 1);
  t.tip /= float(toes.size() - 1);
  t.radius = std::max(0.5f * width, toes[1].radius);
  return t;
}

/** Chains that hang on `root` (directly or through other chains), `root` included. */
Vector<char> chains_below(const Vector<Chain> &chains, const int root)
{
  Vector<char> in(chains.size(), 0);
  in[root] = 1;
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
  return in;
}

/** The point of the polyline at height `z` (the last point when it never gets that low). */
float3 point_at_height(Span<float3> line, const float z)
{
  for (int i = 0; i + 1 < line.size(); i++) {
    const float3 &a = line[i], &b = line[i + 1];
    if ((a.z - z) * (b.z - z) <= 0.0f && a.z != b.z) {
      return math::interpolate(a, b, (a.z - z) / (a.z - b.z));
    }
  }
  return line.last();
}

/** The toe tips of the front of the foot, ordered across it; empty when fewer than two. */
struct TipFind {
  int peak = -1;
  float persistence = 0.0f;
  float lateral = 0.0f;
  float along = 0.0f;
};

/**
 * BFA - pieces and presets (#7373): the toes are hidden in a closed shoe. Close above and close in
 * front of the tips of more than half of the toes lies another shell (`shoe`, three corners per
 * triangle). A sandal or a strap is open in front, a toenail is not in front of the tip, a skirt
 * is far above it.
 */
bool toes_in_shoe(const Patch &patch,
                  Span<TipFind> toes,
                  Span<float3> shoe,
                  const float2 &fwd,
                  const float reach)
{
  const float3 directions[2] = {float3(0.0f, 0.0f, 1.0f), float3(fwd.x, fwd.y, 0.0f)};
  int covered = 0;
  for (const TipFind &toe : toes) {
    const float3 &tip = patch.P[toe.peak];
    bool all = true;
    for (const float3 &direction : directions) {
      bool hit = false;
      for (int i = 0; i < shoe.size() && !hit; i += 3) {
        float distance;
        hit = isect_ray_tri_v3(
                  tip, direction, shoe[i], shoe[i + 1], shoe[i + 2], &distance, nullptr) &&
              distance < reach;
      }
      all &= hit;
    }
    covered += all;
  }
  return 2 * covered > toes.size();
}

/**
 * Fit the foot of one leg. `capsules` are the bones of the piece, `bone_in` marks the leg's (its
 * chain and everything that hangs on it). `inner` is the horizontal direction from the leg to the
 * middle of the body (where the big toe is). Returns false for "none of these".
 */
bool fit_foot(const PartsContext &ctx,
              const Chain &leg,
              Span<WeightBone> capsules,
              Span<char> bone_in,
              const float2 &inner,
              FootFit &r_fit)
{
  const float g = *ctx.ground;
  const float hip_height = leg.pts[0].z - g;
  const float3 shin = point_at_height(leg.pts, g + SHIN_HEIGHT * hip_height);
  const float z_cut = g + PATCH_HEIGHT * hip_height;

  /* The patch: the surface under the leg's bones, below the cut, near the shin axis. */
  Vector<int> cand;
  Vector<float3> cand_pos;
  for (const int v : ctx.positions.index_range()) {
    const float3 &q = ctx.positions[v];
    if (q.z <= z_cut && math::distance(horizontal(q), horizontal(shin)) < PATCH_REACH * hip_height)
    {
      cand.append(v);
      cand_pos.append(q);
    }
  }
  if (cand.size() < 30) {
    return false;
  }
  const Array<int> nearest = nearest_bones(cand_pos, capsules);
  Vector<char> keep(ctx.positions.size(), 0);
  for (const int i : cand.index_range()) {
    keep[cand[i]] = bone_in[nearest[i]];
  }
  const Patch patch_all = make_patch(ctx.positions, ctx.tris, keep);
  /* The shell that has the shin: the one with the most vertices in the top ring. */
  const int n_all = patch_all.P.size();
  if (n_all < 30) {
    return false;
  }
  Vector<int> label(n_all, -1);
  Vector<int> shell_top;
  Vector<int> shell_size;
  {
    Vector<int> stack;
    for (int i = 0; i < n_all; i++) {
      if (label[i] >= 0) {
        continue;
      }
      const int id = shell_size.size();
      shell_size.append(0);
      shell_top.append(0);
      label[i] = id;
      stack.append(i);
      while (!stack.is_empty()) {
        const int u = stack.pop_last();
        shell_size[id]++;
        shell_top[id] += patch_all.P[u].z >= z_cut - RING_DEPTH * hip_height;
        for (int k = patch_all.start[u]; k < patch_all.start[u + 1]; k++) {
          if (label[patch_all.nbr[k]] < 0) {
            label[patch_all.nbr[k]] = id;
            stack.append(patch_all.nbr[k]);
          }
        }
      }
    }
  }
  int shell = 0;
  for (const int s : shell_size.index_range()) {
    if (shell_top[s] > shell_top[shell]) {
      shell = s;
    }
  }
  Vector<char> in_shell(ctx.positions.size(), 0);
  for (const int i : patch_all.P.index_range()) {
    in_shell[patch_all.global[i]] = label[i] == shell;
  }
  const Patch patch = make_patch(ctx.positions, ctx.tris, in_shell);
  const int n = patch.P.size();
  /* Measuring points: the vertices of everything that follows the leg (the shoe is often a shell
   * of its own) and the centres of the triangles of it, so that a low-poly foot (a few big faces)
   * has a sole, a ring and a width too. */
  Vector<float3> meas = patch_all.P;
  for (const int3 &t : ctx.tris) {
    if (keep[t.x] && keep[t.y] && keep[t.z]) {
      meas.append((ctx.positions[t.x] + ctx.positions[t.y] + ctx.positions[t.z]) / 3.0f);
    }
  }
  const int m = meas.size();

  /* The shin ring: the top of the patch. */
  Vector<int> ring_points;
  double2 ring_sum(0.0);
  for (int i = 0; i < m; i++) {
    if (meas[i].z >= z_cut - RING_DEPTH * hip_height) {
      ring_points.append(i);
      ring_sum += double2(horizontal(meas[i]));
    }
  }
  if (ring_points.size() < 4) {
    return false;
  }
  const float2 axis = float2(ring_sum / double(ring_points.size()));
  float shin_radius = 0.0f;
  for (const int i : ring_points) {
    shin_radius += math::distance(horizontal(meas[i]), axis);
  }
  shin_radius /= float(ring_points.size());
  if (!(shin_radius > 0.0f)) {
    return false;
  }

  /* Forward: from the shin axis to the far points of the sole. */
  Vector<int> sole;
  for (int i = 0; i < m; i++) {
    if (meas[i].z < g + SOLE_HEIGHT * hip_height) {
      sole.append(i);
    }
  }
  if (sole.size() < SOLE_POINTS_MIN) {
    return false;
  }
  Vector<float> dist(sole.size());
  for (const int k : sole.index_range()) {
    dist[k] = math::distance(horizontal(meas[sole[k]]), axis);
  }
  Vector<int> by_far(sole.size());
  for (const int k : sole.index_range()) {
    by_far[k] = k;
  }
  std::stable_sort(
      by_far.begin(), by_far.end(), [&](const int a, const int b) { return dist[a] > dist[b]; });
  const int far_count = std::max(FAR_MIN, int(FAR_SHARE * float(sole.size())));
  float2 far_mean(0.0f);
  const int far_used = std::min(far_count, int(by_far.size()));
  for (int k = 0; k < far_used; k++) {
    far_mean += horizontal(meas[sole[by_far[k]]]);
  }
  far_mean /= float(far_used);
  float2 fwd = far_mean - axis;
  if (math::length(fwd) < FOOT_REACH_MIN * shin_radius) {
    return false; /* the sole does not reach beyond the shin: a post */
  }
  fwd = math::normalize(fwd);
  /* The far points can be the heel: then forward is the other way, toward the far points of the
   * sole on that side (the toes may point a little outward). Not known: no foot. */
  const HeelSide heel = heel_side(meas, sole, axis, fwd, g);
  if (heel == HeelSide::Unknown) {
    return false;
  }
  if (heel == HeelSide::Front) {
    float2 toe_mean(0.0f);
    int toe_used = 0;
    for (int k = 0; k < by_far.size() && toe_used < far_count; k++) {
      const float2 p = horizontal(meas[sole[by_far[k]]]);
      if (math::dot(p - axis, fwd) < 0.0f) {
        toe_mean += p;
        toe_used++;
      }
    }
    if (toe_used == 0) {
      return false;
    }
    fwd = toe_mean / float(toe_used) - axis;
    if (math::length(fwd) < FOOT_REACH_MIN * shin_radius) {
      return false; /* the sole does not reach beyond the shin on the toe side */
    }
    fwd = math::normalize(fwd);
  }
  const float2 side = float2(-fwd.y, fwd.x);

  /* Extent of the sole along and across. */
  float e_min = 1e30f, e_max = -1e30f, l_min = 1e30f, l_max = -1e30f;
  Vector<float> along(m), across(m);
  for (int i = 0; i < m; i++) {
    const float2 d = horizontal(meas[i]) - axis;
    along[i] = math::dot(d, fwd);
    across[i] = math::dot(d, side);
  }
  for (const int i : sole) {
    e_min = std::min(e_min, along[i]);
    e_max = std::max(e_max, along[i]);
    l_min = std::min(l_min, across[i]);
    l_max = std::max(l_max, across[i]);
  }
  const float foot_length = e_max - e_min;
  const float foot_width = std::max(l_max - l_min, 1e-9f);
  if (foot_length < FOOT_LENGTH_MIN * shin_radius || foot_length < FOOT_ASPECT_MIN * foot_width ||
      e_min > 0.0f)
  {
    return false; /* a hoof, a stump, a post: no heel behind the shin or not longer than wide */
  }

  /* The toes: summits in the front zone, seen from the shin. */
  /* The sources of the distance: the top of the shell that has the shin. */
  Vector<int> ring;
  for (int i = 0; i < n; i++) {
    if (patch.P[i].z >= z_cut - RING_DEPTH * hip_height) {
      ring.append(i);
    }
  }
  Vector<TipFind> tips;
  if (!ring.is_empty()) {
    const Vector<float> d = geodesic(patch, ring);
    const MergeTree tree = merge_tree(patch, d);
    for (const Branch &b : tree.branches) {
      const float persistence = b.birth - b.death;
      const int p = b.peak;
      const float2 q = horizontal(patch.P[p]) - axis;
      const float tip_along = math::dot(q, fwd);
      if (tip_along < e_min + TOE_ZONE * foot_length ||
          persistence < TOE_PERSISTENCE * foot_length ||
          patch.P[p].z > g + SOLE_HEIGHT * hip_height * 1.5f)
      {
        continue;
      }
      TipFind t;
      t.peak = p;
      t.persistence = persistence;
      t.lateral = math::dot(q, side);
      t.along = tip_along;
      tips.append(t);
    }
  }
  /* Across the foot, tips that are closer than the gap are one toe (the more prominent stays). */
  std::stable_sort(tips.begin(), tips.end(), [](const TipFind &a, const TipFind &b) {
    return a.persistence != b.persistence ? a.persistence > b.persistence : a.peak < b.peak;
  });
  Vector<TipFind> toes;
  for (const TipFind &t : tips) {
    bool close = false;
    for (const TipFind &o : toes) {
      close |= std::abs(o.lateral - t.lateral) < TOE_GAP * foot_length;
    }
    if (!close && toes.size() < TOES_MAX) {
      toes.append(t);
    }
  }
  std::stable_sort(toes.begin(), toes.end(), [](const TipFind &a, const TipFind &b) {
    return a.lateral < b.lateral;
  });
  /* The big toe is on the side of the body: first. The toes are ordered by their place along
   * `side`, so the inner one is first unless the body lies on the positive side. */
  if (math::dot(inner, side) > 0.0f) {
    std::reverse(toes.begin(), toes.end());
  }

  /* The ball of the foot: where the toes start; a toe shorter than #TOE_LENGTH_MIN moves it back.
   */
  float ball_along = e_min + BALL_POSITION * foot_length;
  if (toes.size() >= 2) {
    float shortest = 1e30f;
    for (const TipFind &t : toes) {
      shortest = std::min(shortest, t.along);
    }
    ball_along = std::min(ball_along, shortest - TOE_LENGTH_MIN * foot_length);
    ball_along = std::max(ball_along, e_min + 0.5f * foot_length);
  }
  /* Lateral middle of the foot at the ball. */
  float ball_side = 0.0f, ball_lo = 1e30f, ball_hi = -1e30f;
  int ball_count = 0;
  for (const int i : sole) {
    if (std::abs(along[i] - ball_along) < 0.08f * foot_length) {
      ball_side += across[i];
      ball_lo = std::min(ball_lo, across[i]);
      ball_hi = std::max(ball_hi, across[i]);
      ball_count++;
    }
  }
  if (ball_count < 3) {
    return false;
  }
  ball_side /= float(ball_count);
  auto place = [&](const float a, const float s, const float z) {
    const float2 p = axis + fwd * a + side * s;
    return float3(p.x, p.y, z);
  };
  const float ankle_z = g + ANKLE_HEIGHT * hip_height;
  const float ball_z = g + BALL_HEIGHT * (ankle_z - g);
  r_fit.hip_height = hip_height;
  r_fit.ankle = float3(axis.x, axis.y, ankle_z);
  r_fit.ball = place(ball_along, ball_side, ball_z);
  r_fit.ankle_radius = shin_radius;
  r_fit.ball_radius = std::max(0.5f * (ball_hi - ball_lo), 1e-6f);
  r_fit.front = place(e_max - TIP_INSET * foot_length, ball_side, ball_z);
  if (r_fit.ankle.z <= ball_z + 1e-6f) {
    return false;
  }
  r_fit.toes.clear();
  r_fit.halves.clear();
  if (toes.size() < 2) {
    const float inner_sign = math::dot(inner, side) > 0.0f ? 1.0f : -1.0f;
    for (int half = 0; half < 2; half++) {
      const float lateral = ball_side +
                            (half == 0 ? inner_sign : -inner_sign) * HALF_OFFSET * foot_width;
      ToeFit t;
      t.base = place(ball_along, lateral, ball_z);
      t.tip = place(e_max - TIP_INSET * foot_length, lateral, g + 0.8f * (ball_z - g));
      t.radius = std::max(HALF_OFFSET * foot_width, 1e-6f);
      r_fit.halves.append(t);
    }
  }
  if (toes.size() >= 2) {
    float gap = 0.0f;
    for (int i = 0; i + 1 < toes.size(); i++) {
      gap += std::abs(toes[i + 1].lateral - toes[i].lateral);
    }
    gap /= float(toes.size() - 1);
    for (const int i : toes.index_range()) {
      ToeFit t;
      t.base = place(ball_along, toes[i].lateral, ball_z);
      t.tip = place(
          toes[i].along - TIP_INSET * foot_length, toes[i].lateral, g + 0.8f * (ball_z - g));
      t.radius = std::max(0.5f * gap * (i == 0 ? 1.3f : 1.0f), 1e-6f);
      r_fit.toes.append(t);
    }
    /* BFA - pieces and presets (#7373): bare toes in a shoe of its own shell. Toe bones per toe
     * would sit unseen in the shoe, so the foot is a shoe: one toe bone, two across the front at
     * High (the big toe and the others together). */
    if (hand_depth(ctx.detail) != HandDepth::Mitten) {
      Vector<int> label_of(ctx.positions.size(), -1);
      for (const int i : patch_all.global.index_range()) {
        label_of[patch_all.global[i]] = label[i];
      }
      Vector<float3> shoe;
      for (const int3 &t : ctx.tris) {
        const int s = label_of[t.x];
        if (s < 0 || s == shell || label_of[t.y] != s || label_of[t.z] != s ||
            std::abs(shell_size[s] - shell_size[shell]) < SKIN_COPY_SHARE * shell_size[shell])
        {
          continue;
        }
        shoe.extend({ctx.positions[t.x], ctx.positions[t.y], ctx.positions[t.z]});
      }
      /* A small shoe is left out of the analysis (it only follows the body). */
      for (const int3 &t : ctx.left_out_tris) {
        const float3 corners[3] = {
            ctx.left_out_positions[t.x], ctx.left_out_positions[t.y], ctx.left_out_positions[t.z]};
        if (std::min({corners[0].z, corners[1].z, corners[2].z}) <= z_cut) {
          shoe.extend({corners[0], corners[1], corners[2]});
        }
      }
      if (toes_in_shoe(patch, toes, shoe, fwd, SHOE_REACH * foot_length)) {
        r_fit.halves.append(r_fit.toes[0]);
        r_fit.halves.append(other_toes(r_fit.toes));
        r_fit.toes.clear();
      }
    }
  }
  return true;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Bones of the template
 * \{ */

float3 mirror_point(const float3 &p, const float x0)
{
  return float3(2.0f * x0 - p.x, p.y, p.z);
}

struct FootBuild {
  Vector<BoneSpec> bones;
  Vector<int> parent_local;
  /** Index of the foot bone (the one that hangs on the leg). */
  int foot = -1;
};

/** Bones of one foot; positions are mirrored about `x0` when `mirror` is set. */
void build_foot(const FootFit &fit,
                const HandDepth depth,
                const bool mirror,
                const float x0,
                const char side,
                const std::string &prefix,
                const int first_joint_id,
                FootBuild &out)
{
  auto P = [&](const float3 &p) { return mirror ? mirror_point(p, x0) : p; };
  const std::string suffix = side ? std::string(".") + side : std::string();
  int next_joint = first_joint_id;
  out.bones.clear();
  out.parent_local.clear();
  auto add = [&](const std::string &name,
                 const float3 &head,
                 const float3 &tail,
                 const float rh,
                 const float rt,
                 const int parent,
                 const bool connect,
                 const int joint_head,
                 const int joint_tail) {
    BoneSpec b;
    b.name = prefix + name + suffix;
    b.head = P(head);
    b.tail = P(tail);
    b.radius_head = rh;
    b.radius_tail = rt;
    b.weight_radius_head = rh;
    b.parent = parent;
    b.connect = connect;
    b.joint_head = joint_head;
    b.joint_tail = joint_tail;
    out.bones.append(std::move(b));
    out.parent_local.append(parent);
    return int(out.bones.size()) - 1;
  };
  const int ankle_joint = next_joint++;
  const int ball_joint = next_joint++;
  const int foot = add("foot",
                       fit.ankle,
                       fit.ball,
                       std::max(fit.ankle_radius, 1e-6f),
                       fit.ball_radius,
                       -1,
                       false,
                       ankle_joint,
                       ball_joint);
  out.foot = foot;
  const bool separate = !fit.toes.is_empty();
  auto toe_chain = [&](const std::string &base,
                       const float3 &from,
                       const float3 &to,
                       const float radius,
                       const int bones) {
    int prev = foot;
    int head_joint = ball_joint;
    for (int k = 0; k < bones; k++) {
      const float t0 = float(k) / float(bones), t1 = float(k + 1) / float(bones);
      const int tail_joint = next_joint++;
      char num[8];
      std::snprintf(num, sizeof(num), ".%02d", k + 1);
      prev = add(bones > 1 ? base + num : base,
                 math::interpolate(from, to, t0),
                 math::interpolate(from, to, t1),
                 radius * (1.0f - 0.25f * t0),
                 radius * (1.0f - 0.25f * t1),
                 prev,
                 k > 0,
                 head_joint,
                 tail_joint);
      head_joint = tail_joint;
    }
  };
  if (!separate && depth == HandDepth::High && fit.halves.size() == 2) {
    /* BFA - pieces and presets (#7373): no separate toes at High: two bones across the front (the
     * Medium template), the inner half and the rest, so the toes can wriggle in a shoe. */
    toe_chain("toe.big", fit.halves[0].base, fit.halves[0].tip, fit.halves[0].radius, 1);
    toe_chain("toe", fit.halves[1].base, fit.halves[1].tip, fit.halves[1].radius, 1);
    return;
  }
  if (!separate || depth == HandDepth::Mitten) {
    /* Low, or no separate toes: one toe bone from the ball to the front (all toes together). */
    float3 to = fit.front;
    if (separate) {
      float3 sum(0.0f);
      for (const ToeFit &t : fit.toes) {
        sum += t.tip;
      }
      to = sum / float(fit.toes.size());
    }
    toe_chain("toe", fit.ball, to, fit.ball_radius, 1);
    return;
  }
  const int count = fit.toes.size();
  if (depth == HandDepth::Medium) {
    /* The big toe, and one bone for the others when there are others. */
    toe_chain("toe.big", fit.toes[0].base, fit.toes[0].tip, fit.toes[0].radius, 1);
    if (count > 1) {
      const ToeFit others = other_toes(fit.toes);
      toe_chain("toe", others.base, others.tip, others.radius, 1);
    }
    return;
  }
  /* High: per toe two bones, each toe from its own joint along its own axis. */
  for (const int i : fit.toes.index_range()) {
    const ToeFit &t = fit.toes[i];
    if (i == 0) {
      toe_chain("toe.big", t.base, t.tip, t.radius, 2);
    }
    else {
      char name[16];
      std::snprintf(name, sizeof(name), "toe.%02d", i + 1);
      toe_chain(name, t.base, t.tip, t.radius, 2);
    }
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Finding the legs and putting the feet into the bones of a piece
 * \{ */

struct Leg {
  int chain = -1;
  int partner = -1;
  char side = 0;
  bool mirror = false;
  FootFit fit;
  int last_bone = -1;
};

}  // namespace

void recognize_feet(const PartsContext &ctx,
                    const Vector<Chain> &chains,
                    PieceBones &pb,
                    JointIds &joints,
                    Vector<RecognizedFoot> &report)
{
  const int nb = pb.bones.size();
  if (nb == 0 || chains.size() < 2 || !ctx.ground.has_value() || ctx.positions.is_empty()) {
    return;
  }
  const HandDepth depth = hand_depth(ctx.detail);

  /* 1. The legs: chains that come down to the ground, upright, long enough. */
  Vector<WeightBone> capsules;
  for (const BoneSpec &b : pb.bones) {
    WeightBone w;
    w.head = b.head;
    w.tail = b.tail;
    w.radius_head = b.weight_radius_head > 0.0f ? b.weight_radius_head : b.radius_head;
    w.radius_tail = b.radius_tail;
    capsules.append(w);
  }
  const Vector<int> legs = find_biped_legs(ctx, chains, pb, FOOT_LEG_MIN);
  if (legs.is_empty()) {
    return;
  }

  /* The middle of the body, for the side of the big toe: the main chain at the height of the leg.
   */
  auto body_middle = [&](const float3 &at) {
    float best = 1e30f;
    float2 mid = horizontal(at);
    for (const float3 &p : chains[0].pts) {
      const float dz = std::abs(p.z - at.z);
      if (dz < best) {
        best = dz;
        mid = horizontal(p);
      }
    }
    return mid;
  };

  Vector<Leg> found;
  for (const int ci : legs) {
    const Chain &c = chains[ci];
    Leg leg;
    leg.chain = ci;
    leg.side = c.side;
    leg.partner = c.pairs;
    if (ctx.symmetric) {
      if (c.pairs < 0 || c.side != 'L') {
        continue; /* a pair is fitted once, from its L chain; a leg without twin is left alone */
      }
    }
    const Vector<char> in = chains_below(chains, ci);
    Vector<char> bone_in(nb, 0);
    for (const int k : pb.bones.index_range()) {
      bone_in[k] = pb.chain[k] >= 0 && in[pb.chain[k]];
    }
    float2 inner = body_middle(chains[ci].pts[0]) - horizontal(chains[ci].pts[0]);
    if (ctx.symmetric) {
      inner = float2(ctx.x0 - chains[ci].pts[0].x, 0.0f);
    }
    if (math::length(inner) < 1e-9f) {
      inner = float2(1.0f, 0.0f);
    }
    if (!fit_foot(ctx, c, capsules, bone_in, math::normalize(inner), leg.fit)) {
      continue;
    }
    found.append(std::move(leg));
  }
  if (found.is_empty()) {
    return;
  }
  /* Both legs of a biped must be done or none: one foot of two would not be a rig an animator
   * expects (and a mirrored rig needs both sides). */
  if (!ctx.symmetric && found.size() != legs.size()) {
    return;
  }

  /* 2. Each found foot is applied to its leg and, mirrored, to the twin. */
  Vector<Leg> applied;
  int single_count = 0;
  for (const Leg &l : found) {
    Leg a = l;
    if (ctx.symmetric) {
      Leg r = l;
      r.mirror = true;
      r.side = 'R';
      r.chain = l.partner;
      applied.append(std::move(a));
      applied.append(std::move(r));
    }
    else {
      a.side = single_count == 0 ? 0 : char('A' + single_count);
      single_count++;
      applied.append(std::move(a));
    }
  }
  Vector<char> removed(nb, 0);
  for (Leg &a : applied) {
    const FootFit &f = a.fit;
    const float3 ankle = a.mirror ? mirror_point(f.ankle, ctx.x0) : f.ankle;
    const float limit = ankle.z + CUT_ABOVE_ANKLE * f.hip_height;
    const Vector<char> in = chains_below(chains, a.chain);
    /* The chain's own bones above the cut stay; all the rest of the leg, the toe chains and what
     * hangs on the foot, goes. */
    int last = -1;
    for (const int k : pb.bones.index_range()) {
      const int c = pb.chain[k];
      if (c < 0 || !in[c]) {
        continue;
      }
      if (c == a.chain && pb.bones[k].head.z > limit) {
        last = k;
      }
      else if (pb.bones[k].head.z <= limit || c != a.chain) {
        removed[k] = 1;
      }
    }
    if (last < 0 || pb.bones[last].head.z - ankle.z < LAST_LEG_BONE_MIN * f.hip_height) {
      return; /* the leg has no bone above the ankle that is long enough: leave the rig alone */
    }
    a.last_bone = last;
  }
  for (const int k : pb.bones.index_range()) {
    const int p = pb.bones[k].parent;
    if (p >= 0 && removed[p]) {
      removed[k] = 1;
    }
  }
  for (const Leg &a : applied) {
    if (removed[a.last_bone]) {
      return;
    }
  }

  /* 3. The new bones, each foot with a block of joint ids of its own. */
  constexpr int JOINT_BLOCK = 64;
  int joint_counter = 0;
  for (const auto &item : joints) {
    if (item.first[1] == 7 && item.first[0] == ctx.piece_index) {
      joint_counter = std::max(joint_counter, item.first[2] + 1);
    }
  }
  Vector<FootBuild> builds;
  for (const Leg &a : applied) {
    const int first_joint = int(joints.size());
    for (int i = 0; i < JOINT_BLOCK; i++) {
      joints.emplace(std::array<int, 4>{ctx.piece_index, 7, joint_counter + i, 0},
                     int(joints.size()));
    }
    joint_counter += JOINT_BLOCK;
    FootBuild fb;
    build_foot(a.fit, depth, a.mirror, ctx.x0, a.side, ctx.prefix, first_joint, fb);
    BoneSpec &leg_bone = pb.bones[a.last_bone];
    leg_bone.tail = fb.bones[fb.foot].head;
    leg_bone.radius_tail = std::max(a.fit.ankle_radius, 1e-6f);
    leg_bone.joint_tail = fb.bones[fb.foot].joint_head;
    builds.append(std::move(fb));
  }

  /* 4. Compact the bones and append the feet. */
  Vector<int> new_index(nb, -1);
  PieceBones out;
  for (const int k : pb.bones.index_range()) {
    if (!removed[k]) {
      new_index[k] = out.bones.size();
      out.bones.append(pb.bones[k]);
      out.chain.append(pb.chain[k]);
      out.side.append(pb.side[k]);
      out.part.append(k < pb.part.size() ? pb.part[k] : 0);
    }
  }
  for (BoneSpec &b : out.bones) {
    b.parent = b.parent >= 0 ? new_index[b.parent] : -1;
  }
  for (const int h : applied.index_range()) {
    const Leg &a = applied[h];
    const FootBuild &fb = builds[h];
    const int offset = out.bones.size();
    for (const int i : fb.bones.index_range()) {
      BoneSpec b = fb.bones[i];
      if (i == fb.foot) {
        b.parent = new_index[a.last_bone];
        b.connect = true;
      }
      else {
        b.parent = offset + fb.parent_local[i];
      }
      out.bones.append(std::move(b));
      out.chain.append(a.chain);
      out.side.append(a.side);
      out.part.append(0);
    }
  }
  pb = std::move(out);

  /* One entry per group of equal feet (a pair is one entry with count 2). */
  for (const Leg &a : applied) {
    const int toes = int(a.fit.toes.size());
    bool counted = false;
    for (RecognizedFoot &entry : report) {
      if (entry.toes == toes && entry.piece == ctx.piece_index) {
        entry.count++;
        counted = true;
        break;
      }
    }
    if (!counted) {
      RecognizedFoot rf;
      rf.count = 1;
      rf.toes = toes;
      rf.toe_bones = toes == 0 && depth == HandDepth::High && !a.fit.halves.is_empty() ? 2 : 1;
      rf.piece = ctx.piece_index;
      report.append(rf);
    }
  }
}

/** \} */

}  // namespace blender::ed::armature::from_mesh
