/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7301): from the rooted tree to chains, joints and bones. C++ port of
 * `chains.py` (round 3 after the review).
 *
 * - #build_piece_chains: walk the tree from the root; at a junction the chain CONTINUES into the
 *   through child, every other child starts a new chain. Small limbs are pruned (stubs, Detail
 *   below 0.6), joints are placed (spacing Auto / Even / Follow Bends), the number of bones is
 *   kept below Max Bones.
 * - #make_palms: one palm bone where three or more limbs leave a short flat run.
 * - #symmetrize_chains: mirror pairs are made exact copies, sides L and R.
 * - #assign_roles, #name_chains: leg, arm, wing, neck, snout, tail, head; `spine` or `main`.
 * - #make_bones: the flat bone list with parents, connections and weight radii.
 *
 * Invariants:
 * - A chain's first node is the attach node on its parent (or the root). Joints are on the
 *   centre line (arc length) or on a node.
 * - Chains come parents before children (#make_palms reorders when it appends new chains).
 *
 * Decisions of 2026-12-18 that differ from the Python reference:
 * - Spacing Auto: the chain is spaced evenly first; a side branch hangs on the nearest even joint
 *   when it is within #EVEN_BRANCH_SNAP of the even bone length, only a branch farther away gets
 *   its own joint (the review forced a joint at every branch: uneven spine).
 * - Head and tail: on a symmetric rig whose main chain runs into the tail (T-rex, dog) the end
 *   that carries the short thick stub is the head; see #fix_head_and_tail.
 */

#include <algorithm>
#include <cmath>
#include <cstdio>

#include "BLI_function_ref.hh"
#include "BLI_math_solvers.hh"
#include "BLI_math_vector.hh"

#include "from_mesh_intern.hh"
#include "from_mesh_rig.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/** A chain with no twin whose points are on average nearer to the plane than this share of its
 * own radius lies inside the middle volume of the shape (a spine, neck or tail that drifted a
 * little): it is a middle chain, not a limb that lost its twin. */
constexpr float MIDDLE_RADIUS_SHARE = 0.5f;
/** An unpaired chain whose mean distance to the mirror image of another one is below this share of
 * its own radius is the same limb (attached to another chain), not a second limb. */
constexpr float DUPLICATE_RADIUS_SHARE = 0.6f;

/* Constants of `chains.py`; the comments say where each value comes from. */

/** Bones of a chain as long as the shape's size (box diagonal); grows with the square root of
 * the length (fitted in the review on the 28 shapes: 20 of 28 within 0.67..1.5 x the truth). */
constexpr float AUTO_GAIN = 5.0f;
/** Joints of a thin twig are never closer than this many local radii, but not more than
 * #STRAIGHT_CAP (a coiled hose must keep its coils). */
constexpr float STRAIGHT_CAP = 1.5f;
/** Straightening tolerance is at least this share of the chain length (wiggles of thin limbs). */
constexpr float STRAIGHT_LEN_FLOOR = 0.02f;
/** An OFFSET limb keeps at least this share of its length beyond its first joint ... */
constexpr float LIMB_KEEP = 0.5f;
/** ... when it is at least this many of its own radii long. */
constexpr float LIMB_KEEP_ASPECT = 3.0f;
/** No bone shorter than this many mean radii of its chain from the count rule. */
constexpr float THICK_BONE = 2.0f;
constexpr int MAX_CHAIN_BONES = 16;
/** Auto: a side branch makes a joint unless closer than this x the bone length to another joint.
 */
constexpr float EVEN_BRANCH_MIN = 0.5f;
/** Auto: a chain that bends in at most this many places keeps its joints at the bends. */
constexpr int SPACING_FOLLOW_MAX_BENDS = 2;

/**
 * Joints at the thinnest place (BFA - the real-mesh benchmark): an evenly spaced joint is moved
 * to a waist of the chain's radius profile when there is one near it. A knee, an elbow, a wrist
 * and an ankle are the thinnest places of a limb between two bulges (thigh and calf, upper arm
 * and forearm); even spacing put joints 2 to 3 local radii beside them on all four real bodies of
 * the benchmark, so a posed knee bent the thigh or the shin instead of the knee. The joint may
 * move at most #WAIST_REACH of its bone length (the neighbours stay at least 0.3 bone lengths
 * away), and only to a minimum inside that reach (not to its edge) whose radius is smaller by at
 * least #WAIST_RISE than the largest radius one bone length to both sides. Values: reach and
 * window follow from "keep the bone lengths within 0.65 to 1.35 of the even ones" (the reach was
 * first 0.35 and missed the knee of the female body, which lies at 0.34 of a bone length from
 * the even joint); the rise of 4 % was chosen on the tune set of the benchmark: 8 % found the
 * knee of two of four bodies, 4 % of four of four and the elbow of two, and moved the joints of
 * the scripted shapes by at most 0.2 of their size (mushroom, whose two bones are long), mostly
 * under 0.06, without a visible change in the pictures checked.
 */
constexpr float WAIST_REACH = 0.5f;
constexpr float WAIST_RISE = 0.04f;
/** Half width of the box filter that smooths the radius profile, in bone lengths. */
constexpr float WAIST_SMOOTH = 0.12f;

constexpr int PALM_MIN_KIDS = 3;
constexpr float PALM_FLAT = 0.35f;
constexpr float PALM_FAN_DEG = 125.0f;
constexpr float PALM_AXIS_COS = 0.17f;
constexpr float PALM_WIDTH_MIN = 1.5f, PALM_WIDTH_MAX = 8.0f;
constexpr float PALM_STUB = 1.5f;
constexpr float KNUCKLE_BAND = 0.5f;
constexpr float PALM_WRIST_FLAT = 0.5f;

constexpr int ROLE_MAX_PAIRS = 3;
/** BFA - with more pairs than that, the ones shorter than this share of the longest pair are no
 * limbs and are not counted (#7373). At Detail High a realistic human has pairs at the nose, the
 * eyes and the chest, 0.07 of the leg length or less, against 0.72 for the arms: they took the
 * names of arms and legs away. */
constexpr float ROLE_SMALL_PAIR = 0.1f;
/** BFA - the same when that leaves too many: at Detail High a cartoon man has ears and hair of
 * 0.18 and less, a wolf has six pairs on its head of 0.19 and less. */
constexpr float ROLE_SMALLER_PAIR = 0.2f;
/** BFA - the main line is a stub when a middle chain at its start is longer than this many times
 * it: at Detail High the main line of some humans ends in the crotch (0.01 of the size) and the
 * spine is a chain on it, 30 times as long (#7373). */
constexpr float ROLE_TRUNK_LONGER = 5.0f;

/**
 * Head and tail rule (#fix_head_and_tail): a midline stub on the first half of the main chain is
 * the head when it is at most this share as long as the rest of the main chain beyond its attach
 * joint and at least #HEAD_THICKER times as thick (mean radius). Measured on the 58 shapes of the
 * track: the loose rule "shorter and thicker" renamed the eagle's tail fan and the frog (a
 * thickness ratio of 1.10 and 1.00), a ratio of 1.3 fires on none of them.
 */
constexpr float HEAD_SHORTER = 0.7f;
constexpr float HEAD_THICKER = 1.3f;
/**
 * Second form of the head and tail rule (review of part 2): a tail tapers to a thin tip, a head
 * ends blunt. When the midline side chain ends at least this many times as thick (radius at its
 * last joint) as the main chain's last joint, the main chain ran into the tail. Measured on the
 * T-rex: the real tail tip has a radius of 0.002 to 0.018, the real head end 0.049 to 0.051
 * (ratio 2.8 and more when the chains are swapped, 0.04 when they are right).
 */
constexpr float HEAD_TIP_THICKER = 2.0f;

constexpr float DETAIL_THETA0 = 0.08f;
constexpr float DETAIL_POWER = 4.0f;
constexpr float AUTO_PICK_DETAIL = 0.6f;

static float3 unit(const float3 &v)
{
  const float n = math::length(v);
  return n > 1e-12f ? v / n : float3(0.0f);
}

static float polyline_length(Span<float3> pts)
{
  double sum = 0.0;
  for (int i = 0; i + 1 < pts.size(); i++) {
    sum += math::distance(pts[i + 1], pts[i]);
  }
  return float(sum);
}

static int round_half_even(const float x)
{
  return int(std::nearbyint(x));
}

/** Eigenvalues (ascending) of the covariance of `pts` projected on the plane across `axis`
 * (axis zero: no projection). */
static void covariance_eigenvalues(Span<float3> pts, const float3 &axis, float r_values[3])
{
  double3 mean(0.0);
  for (const float3 &p : pts) {
    mean += double3(p);
  }
  mean /= double(std::max<int64_t>(pts.size(), 1));
  double m[3][3] = {};
  for (const float3 &p : pts) {
    double3 q = double3(p) - mean;
    if (math::length_squared(axis) > 0.0f) {
      const double a = math::dot(q, double3(axis));
      q -= double3(axis) * a;
    }
    for (int i = 0; i < 3; i++) {
      for (int j = 0; j < 3; j++) {
        m[i][j] += q[i] * q[j];
      }
    }
  }
  const double scale = 1.0 / double(std::max<int64_t>(pts.size() - 1, 1));
  float m3[3][3];
  for (int i = 0; i < 3; i++) {
    for (int j = 0; j < 3; j++) {
      m3[i][j] = float(m[i][j] * scale);
    }
  }
  float vec[3][3];
  BLI_eigen_solve_selfadjoint_m3(m3, r_values, vec);
  std::sort(r_values, r_values + 3);
}

}  // namespace

std::string letters(int i)
{
  std::string s;
  i += 1;
  while (i > 0) {
    const int r = (i - 1) % 26;
    i = (i - 1) / 26;
    s.insert(s.begin(), char('A' + r));
  }
  return s;
}

float Chain::length() const
{
  return pts.size() > 1 ? polyline_length(pts) : 0.0f;
}

/* -------------------------------------------------------------------- */
/** \name Chains from a tree
 * \{ */

namespace {

static Vector<Chain> extract_chains(Tree &T)
{
  Graph &g = *T.g;
  Vector<Chain> chains;
  struct Item {
    int attach; /* -1 = the root chain */
    int first;
    int parent;
  };
  Vector<Item> queue = {{-1, T.root, -1}};
  for (int qi = 0; qi < queue.size(); qi++) {
    const Item it = queue[qi];
    Chain ch;
    ch.parent = it.parent;
    ch.attach = it.attach;
    ch.exit_ok = it.attach >= 0 && it.first < T.placed.size() && T.placed[it.first];
    const int idx = chains.size();
    Vector<int> run;
    if (it.attach < 0) {
      run = {it.first};
    }
    else {
      run = {it.attach, it.first};
    }
    int cur = it.first;
    struct Pend {
      int pos, node, child;
      float angle;
    };
    Vector<Pend> pend;
    while (!T.children[cur].is_empty()) {
      const int t = through_child(T, cur);
      for (const int c : T.children[cur]) {
        if (c != t) {
          const float3 d = g.P[c] - g.P[cur];
          pend.append({int(run.size()) - 1, cur, c, std::atan2(d.y, d.x)});
        }
      }
      if (t < 0) {
        break; /* A symmetric fork: the chain ends here, every child starts a new chain. */
      }
      run.append(t);
      cur = t;
    }
    ch.nodes = run;
    chains.append(std::move(ch));
    std::stable_sort(pend.begin(), pend.end(), [](const Pend &a, const Pend &b) {
      return a.pos != b.pos ? a.pos < b.pos : a.angle < b.angle;
    });
    for (const Pend &p : pend) {
      queue.append({p.node, p.child, idx});
    }
  }
  return chains;
}

/** Remove the leaf chain `ch` from the tree. */
static void cut_chain(Tree &T, const Chain &ch)
{
  Graph &g = *T.g;
  const int first = ch.nodes[1], a = ch.nodes[0];
  T.children[a].remove_if([&](const int c) { return c == first; });
  if (T.through[a] == first) {
    T.through[a] = -1;
  }
  for (int k = 1; k < ch.nodes.size(); k++) {
    const int n = ch.nodes[k];
    const Vector<int> nb = g.adj[n];
    for (const int y : nb) {
      g.unlink(n, y);
    }
    T.parent[n] = -2;
    T.children[n].clear();
  }
}

static Vector<bool> has_child_flags(Span<Chain> chains)
{
  Vector<bool> has(chains.size(), false);
  for (const Chain &c : chains) {
    if (c.parent >= 0) {
      has[c.parent] = true;
    }
  }
  return has;
}

/** Leaf chains shorter than `factor` x their own mean radius: stubs, voxel noise, bumps. */
static void prune_short_chains(Tree &T, const float factor, const int passes = 4)
{
  const Graph &g = *T.g;
  for (int pass = 0; pass < passes; pass++) {
    Vector<Chain> chains = extract_chains(T);
    const Vector<bool> has_child = has_child_flags(chains);
    bool did = false;
    for (const int i : chains.index_range()) {
      const Chain &ch = chains[i];
      if (i == 0 || has_child[i] || ch.parent < 0) {
        continue;
      }
      double L = 0.0, r = 0.0;
      for (int k = 0; k + 1 < ch.nodes.size(); k++) {
        L += math::distance(g.P[ch.nodes[k + 1]], g.P[ch.nodes[k]]);
      }
      for (int k = 1; k < ch.nodes.size(); k++) {
        r += g.Rin[ch.nodes[k]];
      }
      r /= double(ch.nodes.size() - 1);
      if (L < factor * r) {
        cut_chain(T, ch);
        did = true;
      }
    }
    if (!did) {
      break;
    }
  }
}

/** Detail 0..1 -> the smallest limb (share of the shape) that still gets a chain:
 * 0.08 x (1 - detail)^4, zero at the default Detail 0.6 and above. */
static float limb_share_threshold(const float detail)
{
  const float d = std::min(std::max(detail, 0.0f), 1.0f);
  return std::max(0.0f,
                  DETAIL_THETA0 * (std::pow(1.0f - d, DETAIL_POWER) -
                                   std::pow(1.0f - AUTO_PICK_DETAIL, DETAIL_POWER)));
}

/** BFA - review 21 (#7373): a ball of a Blob on the mirror plane with this share of the largest
 * radius is a head, a smaller one is a bump. */
constexpr float BLOB_HEAD = 0.5f;

/** Leaf chains whose share of the piece is below theta (sqrt(volume share x length share)). */
static void prune_small_limbs(Tree &T, const float theta, const bool blob, const int passes = 6)
{
  if (theta <= 0.0f) {
    return;
  }
  const Graph &g = *T.g;
  Vector<Chain> chains = extract_chains(T);
  float widest = 0.0f;
  for (const Chain &c : chains) {
    for (const int i : c.nodes) {
      widest = std::max(widest, g.Rin[i]);
    }
  }
  auto own = [&](const Chain &ch) {
    Vector<int> ns;
    for (int k = ch.parent >= 0 ? 1 : 0; k < ch.nodes.size(); k++) {
      ns.append(ch.nodes[k]);
    }
    double v = 0.0, L = 0.0;
    if (blob && ns.size() == 1 && g.is_on_plane(ns[0]) && g.Rin[ns[0]] >= BLOB_HEAD * widest) {
      /* BFA - review 21 (#7373): a round head is one ball in a Blob made from large to small. Its
       * size was 0 here and Detail Low always cut it off, it counts with its own diameter. */
      const double r = g.Rin[ns[0]];
      return std::pair<double, double>(2.0 * r * r * r, 2.0 * r);
    }
    if (ns.size() < 2) {
      return std::pair<double, double>(0.0, 0.0);
    }
    for (int k = 0; k + 1 < ns.size(); k++) {
      const double len = math::distance(g.P[ns[k + 1]], g.P[ns[k]]);
      const double rs = g.Rin[ns[k]] + g.Rin[ns[k + 1]];
      v += 0.25 * rs * rs * len;
      L += len;
    }
    return std::pair<double, double>(v, L);
  };
  double tv = 0.0, tl = 0.0;
  for (const Chain &c : chains) {
    const auto [v, L] = own(c);
    tv += v;
    tl += L;
  }
  tv = std::max(tv, 1e-30);
  tl = std::max(tl, 1e-30);
  for (int pass = 0; pass < passes; pass++) {
    chains = extract_chains(T);
    const Vector<bool> has_child = has_child_flags(chains);
    bool did = false;
    for (const int i : chains.index_range()) {
      const Chain &ch = chains[i];
      if (i == 0 || has_child[i] || ch.parent < 0) {
        continue;
      }
      const auto [v, L] = own(ch);
      if (std::sqrt((v / tv) * (L / tl)) < theta) {
        cut_chain(T, ch);
        did = true;
      }
    }
    if (!did) {
      break;
    }
  }
}

static void drop_shortest_leaves(Tree &T, Span<Chain> chains, const int count)
{
  const Vector<bool> has_child = has_child_flags(chains);
  Vector<std::pair<float, int>> leaves;
  for (int i = 1; i < chains.size(); i++) {
    if (!has_child[i]) {
      leaves.append({chains[i].length(), i});
    }
  }
  std::stable_sort(leaves.begin(), leaves.end(), [](const auto &a, const auto &b) {
    return a.first != b.first ? a.first < b.first : a.second < b.second;
  });
  for (int k = 0; k < std::min<int>(count, leaves.size()); k++) {
    cut_chain(T, chains[leaves[k].second]);
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Joints of a chain
 * \{ */

/** Douglas-Peucker with a tolerance per point on P[a..b]; marks the kept indices. */
static void douglas_peucker(
    Span<float3> P, Span<float> tol, const int a, const int b, Vector<bool> &keep)
{
  if (b - a < 2) {
    return;
  }
  const float3 A = P[a], ab = P[b] - A;
  const float L2 = math::dot(ab, ab);
  float best = 0.0f;
  int bi = -1;
  for (int i = a + 1; i < b; i++) {
    const float3 seg = P[i] - A;
    float d;
    if (L2 < 1e-18f) {
      d = math::length(seg);
    }
    else {
      const float t = std::min(1.0f, std::max(0.0f, math::dot(seg, ab) / L2));
      d = math::length(seg - ab * t);
    }
    const float ex = d - tol[i];
    if (bi < 0 || ex > best) {
      best = ex;
      bi = i;
    }
  }
  if (bi >= 0 && best > 0.0f) {
    keep[bi] = true;
    douglas_peucker(P, tol, a, bi, keep);
    douglas_peucker(P, tol, bi, b, keep);
  }
}

/** Target number of bones of a chain of length L and mean inside radius r_mean. */
static int chain_bone_count(const float L,
                            const float r_mean,
                            const float size,
                            const float bone_length,
                            const float scale)
{
  if (L <= 1e-12f) {
    return 1;
  }
  float n;
  if (bone_length > 0.0f) {
    n = L / (bone_length * scale * std::max(r_mean, 1e-9f));
  }
  else {
    n = std::min(AUTO_GAIN * std::sqrt(L / std::max(size, 1e-9f)) / scale,
                 L / (THICK_BONE * scale * std::max(r_mean, 1e-9f)));
  }
  const int r = round_half_even(n);
  return bone_length > 0.0f ? std::min(MAX_CHAIN_BONES * 2, std::max(1, r)) :
                              std::min(MAX_CHAIN_BONES, std::max(1, r));
}

/** Point and radius at arc length u between polyline indices a and b. */
static void arc_point(Span<float3> P,
                      Span<float> Rn,
                      Span<float> s,
                      const int a,
                      const int b,
                      const float u,
                      float3 &r_p,
                      float &r_r)
{
  int k = int(std::upper_bound(s.begin(), s.end(), u) - s.begin()) - 1;
  k = std::min(std::max(k, a), b - 1);
  const float seg = s[k + 1] - s[k];
  const float f = seg <= 1e-15f ? 0.0f : (u - s[k]) / seg;
  r_p = P[k] + (P[k + 1] - P[k]) * f;
  r_r = Rn[k] + (Rn[k + 1] - Rn[k]) * f;
}

/** Radius of the chain at arc length u (linear between the nodes). */
static float radius_at(Span<float> Rn, Span<float> s, const float u)
{
  const int k = std::min(std::max(int(std::upper_bound(s.begin(), s.end(), u) - s.begin()) - 1, 0),
                         int(s.size()) - 2);
  const float seg = s[k + 1] - s[k];
  const float f = seg <= 1e-15f ? 0.0f : std::min(1.0f, std::max(0.0f, (u - s[k]) / seg));
  return Rn[k] + (Rn[k + 1] - Rn[k]) * f;
}

/** Radius profile smoothed over +-WAIST_SMOOTH x h. */
static float smooth_radius_at(Span<float> Rn, Span<float> s, const float u, const float h)
{
  const float L = s.last();
  float sum = 0.0f;
  for (int i = -2; i <= 2; i++) {
    const float uu = std::min(std::max(u + WAIST_SMOOTH * h * float(i) / 2.0f, 0.0f), L);
    sum += radius_at(Rn, s, uu);
  }
  return sum / 5.0f;
}

/**
 * The arc length near `u` of the thinnest place between two thicker ones (see #WAIST_REACH), or
 * `u` itself when there is none. `h` is the bone length, `lo` and `hi` bound the result.
 */
static float waist_near(
    Span<float> Rn, Span<float> s, const float u, const float h, const float lo, const float hi)
{
  constexpr int STEPS = 14;
  const float L = s.last();
  float best_u = u, best_r = 1e30f;
  int best_i = -1;
  for (int i = 0; i <= STEPS; i++) {
    const float uu = std::min(
        std::max(u + (2.0f * float(i) / float(STEPS) - 1.0f) * WAIST_REACH * h, lo), hi);
    const float r = smooth_radius_at(Rn, s, uu, h);
    if (r < best_r) {
      best_r = r;
      best_u = uu;
      best_i = i;
    }
  }
  if (best_i <= 0 || best_i >= STEPS) {
    return u; /* the minimum is at the edge of the reach: no waist here */
  }
  float max_left = 0.0f, max_right = 0.0f;
  for (int i = 0; i <= 8; i++) {
    const float f = float(i) / 8.0f;
    max_left = std::max(max_left, smooth_radius_at(Rn, s, std::max(best_u - f * h, 0.0f), h));
    max_right = std::max(max_right, smooth_radius_at(Rn, s, std::min(best_u + f * h, L), h));
  }
  if (std::min(max_left, max_right) < (1.0f + WAIST_RISE) * best_r) {
    return u;
  }
  return best_u;
}

/**
 * Joints: the anchors, and between two anchors counts[k] bones of equal arc length. `branch_u`:
 * arc lengths of side branches that hang on the nearest joint instead of being an anchor; the
 * waist move must not change which joint that is: the nearest joint keeps its even place, every
 * other joint stays farther from the branch than it.
 */
static void place_even(Span<float3> P,
                       Span<float> Rn,
                       Span<int> nodes,
                       Span<float> s,
                       Span<int> anchors,
                       Span<int> counts,
                       Chain &ch,
                       Span<float> branch_u = {})
{
  ch.pts = {P[anchors[0]]};
  ch.rad = {Rn[anchors[0]]};
  ch.jn = {nodes[anchors[0]]};
  for (int k = 0; k + 1 < anchors.size(); k++) {
    const int a = anchors[k], b = anchors[k + 1], n = counts[k];
    const float h = (s[b] - s[a]) / float(n);
    /* A side branch hangs on the joint nearest to it (see #EVEN_BRANCH_SNAP). Moved to a waist,
     * that joint or a neighbour coming closer would hang the branch on another bone (measured
     * without this: the tentacles of the squid moved from the root to the next bone, three
     * branches of the trees and one of the flower changed their parent bone). */
    Vector<bool> pinned(n + 1, false);
    Vector<float> lo_bound(n + 1, -1e30f), hi_bound(n + 1, 1e30f);
    for (const float bu : branch_u) {
      if (!(bu > s[a] && bu < s[b] && h > 0.0f)) {
        continue;
      }
      const int near = std::min(std::max(int(std::nearbyint((bu - s[a]) / h)), 0), n);
      const float d = std::abs(bu - (s[a] + h * float(near)));
      pinned[near] = true;
      for (int i = 1; i < n; i++) {
        if (i > near) {
          lo_bound[i] = std::max(lo_bound[i], bu + d);
        }
        else if (i < near) {
          hi_bound[i] = std::min(hi_bound[i], bu - d);
        }
      }
    }
    float prev_u = s[a];
    for (int i = 1; i < n; i++) {
      float3 p;
      float r;
      float u = s[a] + h * float(i);
      /* BFA - joints at the thinnest place near the even position (see #WAIST_REACH); the
       * neighbours stay at least 0.3 bone lengths away. */
      const float lo = std::max(prev_u + 0.3f * h, lo_bound[i]);
      const float hi = std::min(s[b] - 0.3f * h, hi_bound[i]);
      if (!pinned[i] && lo <= u && u <= hi) {
        u = waist_near(Rn, s, u, h, lo, hi);
      }
      prev_u = u;
      arc_point(P, Rn, s, a, b, u, p, r);
      ch.pts.append(p);
      ch.rad.append(r);
      ch.jn.append(-1);
    }
    ch.pts.append(P[b]);
    ch.rad.append(Rn[b]);
    ch.jn.append(nodes[b]);
  }
}

/**
 * EVEN spacing: n bones of equal length along the centre line (the count rule of
 * #chain_bone_count, at least one bone more than the chain has bends, at least the main-chain
 * minimum). Auto on a chain that carries side branches (`branch_idx`): see the file header, a
 * branch within `snap` x the bone length of an even joint hangs on it; a branch farther away is a
 * joint too (unless closer than #EVEN_BRANCH_MIN bone lengths to another joint or an end), and
 * the n bones are shared among the stretches between these joints. With `snap` = 0 this is the
 * review's rule (a joint at every branch).
 */
static void even_joints(Chain &ch,
                        Span<int> nodes,
                        Span<float3> P,
                        Span<float> Rn,
                        const LinkMode mode,
                        const ChainParams &prm,
                        const float scale,
                        const int min_bones,
                        Span<int> branch_idx)
{
  Vector<float> s(P.size(), 0.0f);
  for (int i = 1; i < P.size(); i++) {
    s[i] = s[i - 1] + math::distance(P[i], P[i - 1]);
  }
  const float L = s.last();
  const int last = P.size() - 1;
  float mean_all = 0.0f;
  for (const float r : Rn) {
    mean_all += r;
  }
  mean_all /= float(Rn.size());
  float r_mean = mean_all;
  if (ch.parent >= 0 && mode != LinkMode::Offset && Rn.size() > 1) {
    float m = 0.0f;
    for (int i = 1; i < Rn.size(); i++) {
      m += Rn[i];
    }
    r_mean = m / float(Rn.size() - 1);
  }
  r_mean = std::max({r_mean, 0.35f * mean_all, 1e-6f});
  int n = std::max(
      {chain_bone_count(L, r_mean, prm.size, prm.bone_length, scale), ch.min_bones, min_bones});
  if (n < 2 && L > (mode == LinkMode::Offset ? 1.2f : 4.0f) * r_mean) {
    n = 2;
  }
  const float h = L / float(std::max(n, 1));
  Vector<int> anchors = {0};
  /* BFA - branches that hang on an even joint, see #place_even. */
  Vector<float> branch_u;
  for (const int i : branch_idx) {
    if (prm.branch_snap > 0.0f) {
      /* Compromise: close to an even joint, the branch hangs on that joint. */
      const float k = std::nearbyint(s[i] / std::max(h, 1e-12f));
      if (std::abs(s[i] - k * h) <= prm.branch_snap * h) {
        branch_u.append(s[i]);
        continue;
      }
    }
    if (s[i] - s[anchors.last()] >= EVEN_BRANCH_MIN * h && s[last] - s[i] >= EVEN_BRANCH_MIN * h) {
      anchors.append(i);
    }
    else {
      branch_u.append(s[i]);
    }
  }
  anchors.append(last);
  Vector<float> seg;
  Vector<int> counts(anchors.size() - 1, 1);
  for (int k = 0; k + 1 < anchors.size(); k++) {
    seg.append(s[anchors[k + 1]] - s[anchors[k]]);
  }
  for (int it = 0; it < std::max(0, n - int(counts.size())); it++) {
    int best = 0;
    for (int k = 1; k < counts.size(); k++) {
      if (seg[k] / float(counts[k]) > seg[best] / float(counts[best])) {
        best = k;
      }
    }
    counts[best]++;
  }
  place_even(P, Rn, nodes, s, anchors, counts, ch, branch_u);
  ch.even = true;
}

/** BFA - large to small Blob (#7373): a radius minimum at most this share of the larger radius on
 * both sides is a narrowing (the neck between two balls) and gets a joint. */
constexpr float BLOB_NARROWING = 0.85f;
/** A piece between two such joints longer than this many of its mean radii is split, into at most
 * #BLOB_BONES_MAX bones. */
constexpr float BLOB_BONE_RADII = 4.0f;
constexpr int BLOB_BONES_MAX = 3;

/** BFA - large to small Blob (#7373): the joints of a blob chain are its ends and narrowings. */
static void blob_joints(Chain &ch,
                        Span<int> nodes,
                        Span<float3> P,
                        Span<float> Rn,
                        const ChainParams &prm,
                        const float scale)
{
  Vector<float> s(P.size(), 0.0f);
  for (int i = 1; i < P.size(); i++) {
    s[i] = s[i - 1] + math::distance(P[i], P[i - 1]);
  }
  Vector<int> narrow;
  for (int i = 1; i + 1 < P.size(); i++) {
    if (Rn[i] > Rn[i - 1] || Rn[i] > Rn[i + 1]) {
      continue;
    }
    float before = 0.0f, after = 0.0f;
    for (const int k : IndexRange(i)) {
      before = std::max(before, Rn[k]);
    }
    for (const int k : IndexRange(i + 1, P.size() - i - 1)) {
      after = std::max(after, Rn[k]);
    }
    const float wide = std::min(before, after);
    /* By more than the voxel steps of the radius: a finger or a tail is not full of necks. */
    if (Rn[i] <= BLOB_NARROWING * wide && wide - Rn[i] >= prm.noise) {
      narrow.append(i);
    }
  }
  /* The narrowest first; one joint where a neck reads as several minima: two joints of a chain are
   * at least the radius at the new joint apart. */
  std::stable_sort(
      narrow.begin(), narrow.end(), [&](const int a, const int b) { return Rn[a] < Rn[b]; });
  Vector<int> anchors = {0, int(P.size()) - 1};
  for (const int i : narrow) {
    if (std::all_of(anchors.begin(),
                    anchors.end(),
                    [&](const int a) { return std::abs(s[i] - s[a]) >= Rn[i]; }))
    {
      anchors.append(i);
    }
  }
  std::sort(anchors.begin(), anchors.end());
  Vector<int> counts(anchors.size() - 1, 1);
  for (const int k : counts.index_range()) {
    const int a = anchors[k], b = anchors[k + 1];
    float radius = 0.0f;
    for (int i = a; i <= b; i++) {
      radius += Rn[i];
    }
    radius /= float(b - a + 1);
    const float per_bone = (prm.bone_length > 0.0f ? prm.bone_length : BLOB_BONE_RADII) * radius *
                           scale;
    const int count = std::max(1, int(std::lround((s[b] - s[a]) / std::max(per_bone, 1e-9f))));
    counts[k] = prm.bone_length > 0.0f ? count : std::min(count, BLOB_BONES_MAX);
  }
  place_even(P, Rn, nodes, s, anchors, counts, ch, {});
  ch.even = true;
}

static void simplify_chain(
    Chain &ch, const Graph &g, const ChainParams &prm, const float straighten, const float scale)
{
  const bool want_offset = ch.parent >= 0 && ch.exit_ok && ch.nodes.size() >= 3;
  const LinkMode mode = want_offset ? LinkMode::Offset : LinkMode::Centre;
  ch.link_mode = mode;
  Vector<int> nodes = ch.nodes;
  std::optional<float3> first_pt;
  if (mode == LinkMode::Offset) {
    /* A limb that hugs its parent leaves the parent's volume close to its tip: starting it at the
     * exit point left a stub. When less than LIMB_KEEP of its length lies beyond the exit point
     * the limb starts LIMB_KEEP of its length before its tip (on the line attach -> exit). */
    Vector<float> seg;
    for (int k = 0; k + 1 < nodes.size(); k++) {
      seg.append(math::distance(g.P[nodes[k + 1]], g.P[nodes[k]]));
    }
    double Lf = 0.0, Lb = 0.0;
    for (int k = 0; k < seg.size(); k++) {
      Lf += seg[k];
      Lb += k >= 1 ? seg[k] : 0.0;
    }
    double r_limb = 0.0;
    for (int k = 1; k < nodes.size(); k++) {
      r_limb += std::max(g.Rin[nodes[k]], 1e-9f);
    }
    r_limb /= double(nodes.size() - 1);
    if (Lf > 0.0 && Lb < LIMB_KEEP * Lf && seg[0] > 1e-12f && Lf >= LIMB_KEEP_ASPECT * r_limb) {
      const float u = std::min(1.0f, float((1.0 - LIMB_KEEP) * Lf / seg[0]));
      first_pt = g.P[nodes[0]] + (g.P[nodes[1]] - g.P[nodes[0]]) * u;
    }
    nodes.remove(0);
  }
  Vector<float3> P;
  Vector<float> Rn;
  for (const int n : nodes) {
    P.append(g.P[n]);
    Rn.append(std::max(g.Rin[n], 1e-9f));
  }
  if (first_pt.has_value()) {
    /* The new first joint has no graph node; its radius is the limb's own at the exit. */
    P.insert(0, *first_pt);
    Rn.insert(0, Rn[0]);
    nodes.insert(0, -1);
  }
  const float Lchain = polyline_length(P);
  float mean_r = 0.0f;
  for (const float r : Rn) {
    mean_r += r;
  }
  mean_r /= float(Rn.size());
  /* Tolerance per node: max(straighten x radius, noise, min(2 % of the chain, 1.5 radii)). */
  Vector<float> tol(P.size());
  for (int i = 0; i < P.size(); i++) {
    float floor_tol = 0.0f;
    if (straighten > 0.0f && Lchain > 0.0f) {
      floor_tol = std::min(STRAIGHT_LEN_FLOOR * Lchain, STRAIGHT_CAP * Rn[i]);
    }
    tol[i] = std::max({straighten * Rn[i], prm.noise, floor_tol});
  }
  ch.even = false;
  if (prm.blob) {
    blob_joints(ch, nodes, P, Rn, prm, scale);
    return;
  }
  if (prm.spacing != Spacing::Follow) {
    /* Bends of the chain with the chain's own ends as the only fixed joints. */
    Vector<bool> kb(P.size(), false);
    kb[0] = kb[P.size() - 1] = true;
    douglas_peucker(P, tol, 0, P.size() - 1, kb);
    int nbend = 0;
    for (int i = 1; i + 1 < P.size(); i++) {
      nbend += kb[i];
    }
    ch.n_bends = nbend;
    if (prm.spacing == Spacing::Even || nbend == 0 || nbend > SPACING_FOLLOW_MAX_BENDS) {
      Vector<int> branch_idx;
      if (prm.spacing == Spacing::Auto) {
        for (int i = 1; i + 1 < nodes.size(); i++) {
          if (nodes[i] >= 0 && ch.anchor_nodes.as_span().contains(nodes[i])) {
            branch_idx.append(i);
          }
        }
      }
      even_joints(ch, nodes, P, Rn, mode, prm, scale, std::max(nbend + 1, 1), branch_idx);
      return;
    }
  }
  /* Follow Bends: joints at the ends, at every node where a child chain attaches and at bends. */
  Vector<bool> keep(P.size(), false);
  Vector<int> anchors;
  for (int i = 0; i < nodes.size(); i++) {
    if (i == 0 || i == nodes.size() - 1 ||
        (nodes[i] >= 0 && ch.anchor_nodes.as_span().contains(nodes[i])))
    {
      anchors.append(i);
      keep[i] = true;
    }
  }
  for (int k = 0; k + 1 < anchors.size(); k++) {
    douglas_peucker(P, tol, anchors[k], anchors[k + 1], keep);
  }
  Vector<int> K;
  for (int i = 0; i < P.size(); i++) {
    if (keep[i]) {
      K.append(i);
    }
  }
  if (K.size() < 2) {
    /* BFA - a chain of one node (what a low Max Bones leaves of a short branch) has no segment to
     * cut: it stays one joint, as the even spacing makes it. The code below read segment 0 of an
     * empty list (found by the Max Bones fuzz run: Follow Bends, Max Bones 60, two thin plates).
     */
    ch.pts = {P[0]};
    ch.rad = {Rn[0]};
    ch.jn = {nodes[0]};
    return;
  }
  if (prm.floor_len > 0.0f) {
    Vector<int> K2 = {K[0]};
    for (int k = 1; k < K.size(); k++) {
      const int idx = K[k];
      if (anchors.as_span().contains(idx) ||
          math::distance(P[idx], P[K2.last()]) >= 0.7f * prm.floor_len)
      {
        K2.append(idx);
      }
    }
    if (K2.last() != K.last()) {
      K2.last() = K.last();
    }
    K = K2;
  }
  Vector<float> s(P.size(), 0.0f);
  for (int i = 1; i < P.size(); i++) {
    s[i] = s[i - 1] + math::distance(P[i], P[i - 1]);
  }
  const float L = s.last();
  float r_mean = mean_r;
  if (ch.parent >= 0 && mode != LinkMode::Offset && Rn.size() > 1) {
    float m = 0.0f;
    for (int i = 1; i < Rn.size(); i++) {
      m += Rn[i];
    }
    r_mean = m / float(Rn.size() - 1);
  }
  r_mean = std::max({r_mean, 0.35f * mean_r, 1e-6f});
  const int n_target = std::max(chain_bone_count(L, r_mean, prm.size, prm.bone_length, scale),
                                ch.min_bones);
  Vector<int> counts(K.size() - 1, 1);
  Vector<float> seg_len;
  for (int k = 0; k + 1 < K.size(); k++) {
    seg_len.append(s[K[k + 1]] - s[K[k]]);
  }
  for (int it = 0; it < std::max(0, n_target - int(counts.size())); it++) {
    int best = 0;
    for (int k = 1; k < counts.size(); k++) {
      if (seg_len[k] / float(counts[k]) > seg_len[best] / float(counts[best])) {
        best = k;
      }
    }
    counts[best]++;
  }
  place_even(P, Rn, nodes, s, K, counts, ch);
  /* A limb longer than 4 radii has at least 2 bones (an OFFSET limb: 1.2 radii, it is shorter
   * than its first-round version, and the Puppet Pose map takes branches of two bones as limbs).
   */
  if (ch.pts.size() == 2 && L > (mode == LinkMode::Offset ? 1.2f : 4.0f) * r_mean) {
    float3 p;
    float r;
    arc_point(P, Rn, s, 0, P.size() - 1, L / 2.0f, p, r);
    ch.pts = {ch.pts[0], p, ch.pts[1]};
    ch.rad = {ch.rad[0], r, ch.rad[1]};
    ch.jn = {ch.jn[0], -1, ch.jn[1]};
  }
  ch.even = false;
}

}  // namespace

Vector<Chain> build_piece_chains(Tree &T, const ChainParams &params)
{
  if (params.min_len > 0.0f) {
    prune_short_chains(T, params.min_len);
  }
  prune_small_limbs(T, limb_share_threshold(params.detail), params.blob);
  const Graph &g = *T.g;
  ChainParams prm = params;
  float scale = params.bone_scale;
  float straighten = params.straighten;
  Vector<Chain> chains;
  for (int rnd = 0; rnd < 40; rnd++) {
    chains = extract_chains(T);
    int n_kids = 0;
    for (const Chain &c : chains) {
      n_kids += c.parent == 0;
    }
    for (const int i : chains.index_range()) {
      chains[i].anchor_nodes.clear();
      /* The main chain of a mirror symmetric shape with limbs has at least 3 bones: the Puppet
       * Pose map reads the chest as an inner joint of the main path. */
      chains[i].min_bones = (i == 0 && n_kids >= 2) ? prm.main_min : 0;
    }
    for (const Chain &c : chains) {
      if (c.parent >= 0) {
        chains[c.parent].anchor_nodes.append(c.attach);
      }
    }
    for (Chain &c : chains) {
      simplify_chain(c, g, prm, straighten, scale);
    }
    int total = 0;
    for (const Chain &c : chains) {
      total += c.pts.size() - 1;
    }
    if (total <= prm.max_bones) {
      break;
    }
    if (rnd < 12) {
      scale *= 1.3f;
      straighten *= 1.15f;
    }
    else {
      drop_shortest_leaves(T, chains, std::max<int>(1, chains.size() / 10));
    }
  }
  /* The joint of the parent chain that sits on the attach node. */
  for (Chain &ch : chains) {
    if (ch.parent >= 0) {
      const Chain &par = chains[ch.parent];
      int found = -1;
      for (int k = 0; k < par.jn.size(); k++) {
        if (par.jn[k] == ch.attach && ch.attach >= 0) {
          found = k;
          break;
        }
      }
      if (found >= 0) {
        ch.attach_joint = found;
      }
      else if (par.even) {
        /* An even chain has no joint at the attach node: the nearest joint stands for it. */
        int best = 0;
        float bd = 1e30f;
        for (int k = 0; k < par.pts.size(); k++) {
          const float d = math::distance(par.pts[k], g.P[ch.attach]);
          if (d < bd) {
            bd = d;
            best = k;
          }
        }
        ch.attach_joint = best;
      }
      else {
        ch.attach_joint = -1;
      }
    }
  }
  return chains;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Palm
 * \{ */

namespace {

struct PalmCandidate {
  int x;
  Vector<int> fingers;
  Vector<int> stubs;
  bool inside; /* false = 'end' */
};

/** Thin / wide extent of the mesh cross-section at joint k: 1 = round, small = flat. */
static float cross_flatness(Span<float3> V, const Chain &c, const int k)
{
  const float3 p = c.pts[k];
  const float3 d = unit(c.pts[std::min<int>(k + 1, c.pts.size() - 1)] - c.pts[std::max(k - 1, 0)]);
  const float rr = 1.5f * std::max(c.rad[k], 1e-9f);
  Vector<float3> Y;
  for (const float3 &v : V) {
    if (math::distance(v, p) < rr) {
      Y.append(v - p);
    }
  }
  if (Y.size() < 12) {
    return 1.0f;
  }
  float w[3];
  covariance_eigenvalues(Y, d, w);
  return std::sqrt(std::max(w[1], 0.0f) / std::max(w[2], 1e-30f));
}

static Vector<PalmCandidate> palm_candidates(const Vector<Chain> &chains, Span<float3> V)
{
  Vector<PalmCandidate> out;
  for (const int xi : chains.index_range()) {
    const Chain &X = chains[xi];
    Vector<int> kids;
    for (const int i : chains.index_range()) {
      if (chains[i].parent == xi && chains[i].pts.size() >= 2) {
        kids.append(i);
      }
    }
    if (kids.size() < 2 || X.pts.size() < 2) {
      continue;
    }
    float xr = 0.0f;
    for (const float r : X.rad) {
      xr += r;
    }
    xr /= float(X.rad.size());
    Vector<int> stubs, fing;
    for (const int i : kids) {
      (chains[i].length() < PALM_STUB * xr ? stubs : fing).append(i);
    }
    const int last = X.pts.size() - 1;
    int e_lo = last, e_hi = last;
    if (!fing.is_empty()) {
      e_lo = e_hi = chains[fing[0]].attach_joint;
      for (const int i : fing) {
        e_lo = std::min(e_lo, chains[i].attach_joint);
        e_hi = std::max(e_hi, chains[i].attach_joint);
      }
    }
    const bool end_mode = e_lo >= last - 1;
    const int cont = (!end_mode && e_hi < last) ? 1 : 0;
    if (int(fing.size()) + cont < PALM_MIN_KIDS || fing.size() < 2) {
      continue;
    }
    float3 c0(0.0f);
    for (const int i : fing) {
      c0 += chains[i].pts[0];
    }
    c0 /= float(fing.size());
    float w = 0.0f;
    for (const int a : fing) {
      for (const int b : fing) {
        w = std::max(w, math::distance(chains[a].pts[0], chains[b].pts[0]));
      }
    }
    if (!(PALM_WIDTH_MIN <= w / std::max(xr, 1e-9f) && w / std::max(xr, 1e-9f) <= PALM_WIDTH_MAX))
    {
      continue;
    }
    Vector<float3> Y;
    const float rad = 0.75f * w + 1.5f * xr;
    for (const float3 &v : V) {
      if (math::distance(v, c0) < rad) {
        Y.append(v);
      }
    }
    if (Y.size() < 30) {
      continue;
    }
    float ev[3];
    covariance_eigenvalues(Y, float3(0.0f), ev);
    if (std::sqrt(std::max(ev[0], 0.0f) / std::max(ev[1], 1e-30f)) > PALM_FLAT) {
      continue;
    }
    Vector<float3> dirs;
    for (const int i : fing) {
      dirs.append(unit(chains[i].pts.last() - chains[i].pts[0]));
    }
    if (cont) {
      dirs.append(unit(X.pts.last() - X.pts[e_hi]));
    }
    float min_dot = 1.0f;
    for (const float3 &a : dirs) {
      for (const float3 &b : dirs) {
        min_dot = std::min(min_dot, math::dot(a, b));
      }
    }
    const float fan = std::acos(std::min(1.0f, std::max(-1.0f, min_dot))) * 180.0f / float(M_PI);
    const float3 axis = unit(c0 - X.pts[0]);
    float min_axis = 1e30f;
    for (const float3 &d : dirs) {
      min_axis = std::min(min_axis, math::dot(d, axis));
    }
    if (fan > PALM_FAN_DEG || min_axis < PALM_AXIS_COS) {
      continue;
    }
    out.append({xi, fing, stubs, !end_mode});
  }
  return out;
}

/** Straight chain pieces: split the longest bone until there are n bones. */
static void split_to_count(Chain &c, const int n)
{
  while (c.pts.size() - 1 < n) {
    int best = 0;
    float bl = -1.0f;
    for (int i = 0; i + 1 < c.pts.size(); i++) {
      const float l = math::distance(c.pts[i + 1], c.pts[i]);
      if (l > bl) {
        bl = l;
        best = i;
      }
    }
    c.pts.insert(best + 1, 0.5f * (c.pts[best] + c.pts[best + 1]));
    c.rad.insert(best + 1, 0.5f * (c.rad[best] + c.rad[best + 1]));
    c.jn.insert(best + 1, -1);
  }
}

}  // namespace

int make_palms(Vector<Chain> &chains_in, Span<float3> V, const float size, const float bone_length)
{
  const Vector<PalmCandidate> cands = palm_candidates(chains_in, V);
  if (cands.is_empty()) {
    return 0;
  }
  Vector<Chain> chains = chains_in;
  Vector<bool> drop(chains.size(), false);
  struct Extra {
    Chain chain;
    Vector<int> fingers; /* 'end' palm: fingers that move onto it */
    bool is_palm;
  };
  Vector<Extra> extra;
  /* Parent of a chain that hangs on a new chain: -100 - index into `extra`. */
  for (const PalmCandidate &cand : cands) {
    const int xi = cand.x;
    Chain &X = chains[xi];
    const Vector<int> &fing = cand.fingers;
    float3 ax(0.0f), P0mean(0.0f);
    for (const int i : fing) {
      P0mean += chains[i].pts[0];
    }
    P0mean /= float(fing.size());
    /* The knuckle line is made of the finger starts at the far end of the palm; a finger that
     * starts lower (a thumb, by more than half the width of the fan along the palm axis) is not
     * part of it. */
    ax = unit(P0mean - X.pts[0]);
    float wfan = 0.0f;
    for (const int a : fing) {
      for (const int b : fing) {
        wfan = std::max(wfan, math::distance(chains[a].pts[0], chains[b].pts[0]));
      }
    }
    Vector<float> proj;
    float pmax = -1e30f;
    for (const int i : fing) {
      proj.append(math::dot(chains[i].pts[0] - X.pts[0], ax));
      pmax = std::max(pmax, proj.last());
    }
    float3 knuckle(0.0f);
    float t_knuckle = 0.0f;
    int ntop = 0;
    for (const int k : fing.index_range()) {
      if (proj[k] >= pmax - KNUCKLE_BAND * wfan) {
        knuckle += chains[fing[k]].pts[0];
        t_knuckle += proj[k];
        ntop++;
      }
    }
    knuckle /= float(ntop);
    t_knuckle /= float(ntop);
    float rk = 0.0f;
    for (const int i : fing) {
      rk += chains[i].rad[0];
    }
    rk /= float(fing.size());
    int e_hi = chains[fing[0]].attach_joint, e_lo = e_hi;
    for (const int i : fing) {
      e_hi = std::max(e_hi, chains[i].attach_joint);
      e_lo = std::min(e_lo, chains[i].attach_joint);
    }
    const int last = X.pts.size() - 1;
    for (const int i : cand.stubs) {
      drop[i] = true;
    }
    if (!cand.inside) {
      /* The palm is a new chain from the last joint of X (the wrist) to the knuckles; the
       * fingers move onto it. */
      Chain pc;
      pc.parent = xi;
      pc.attach = X.nodes.is_empty() ? -1 : X.nodes.last();
      pc.attach_joint = last;
      pc.link_mode = LinkMode::Centre;
      pc.pts = {X.pts[last], knuckle};
      pc.rad = {X.rad[last], rk};
      pc.jn = {X.jn[last], -1};
      if (!X.nodes.is_empty()) {
        pc.nodes = {X.nodes.last()};
      }
      pc.name_override = "palm";
      extra.append({std::move(pc), fing, true});
    }
    else {
      /* The palm is the start of X up to the lowest finger, ending at the middle of the
       * knuckles; the rest of X (above the highest finger) is one more finger. The palm starts at
       * the WRIST: walking back from the lowest finger, joints stay in the palm while the mesh
       * cross-section is flat. */
      int s = std::max(e_lo, 0);
      while (s > 0 && cross_flatness(V, X, s - 1) <= PALM_WRIST_FLAT) {
        s--;
      }
      std::optional<Chain> cut;
      if (e_hi < last) {
        Chain fc;
        fc.parent = xi;
        fc.attach = -1;
        fc.attach_joint = 1;
        fc.link_mode = LinkMode::Offset;
        for (int k = e_hi; k <= last; k++) {
          fc.pts.append(X.pts[k]);
          fc.rad.append(X.rad[k]);
          fc.jn.append(X.jn[k]);
        }
        /* The continuing finger starts on the knuckle line (where its polyline reaches the
         * knuckles' place along the palm axis), like the other fingers. */
        Vector<float> pr;
        int kk = 0;
        bool any = false;
        for (const int k : fc.pts.index_range()) {
          pr.append(math::dot(fc.pts[k] - X.pts[0], ax));
        }
        for (const int k : pr.index_range()) {
          if (pr[k] >= t_knuckle) {
            kk = k;
            any = true;
            break;
          }
        }
        if (!any) {
          kk = 0;
        }
        if (0 < kk && kk < fc.pts.size() - 1) {
          const float f = (t_knuckle - pr[kk - 1]) / std::max(pr[kk] - pr[kk - 1], 1e-12f);
          const float3 p = fc.pts[kk - 1] + (fc.pts[kk] - fc.pts[kk - 1]) * f;
          const float r = fc.rad[kk - 1] + (fc.rad[kk] - fc.rad[kk - 1]) * f;
          Vector<float3> np = {p};
          Vector<float> nr = {r};
          Vector<int> nj = {-1};
          for (int k = kk; k < fc.pts.size(); k++) {
            np.append(fc.pts[k]);
            nr.append(fc.rad[k]);
            nj.append(fc.jn[k]);
          }
          fc.pts = np;
          fc.rad = nr;
          fc.jn = nj;
        }
        const int jh = X.jn[e_hi];
        int k = X.nodes.size() - 1;
        for (int q = 0; q < X.nodes.size(); q++) {
          if (jh >= 0 && X.nodes[q] == jh) {
            k = q;
            break;
          }
        }
        for (int q = k; q < X.nodes.size(); q++) {
          fc.nodes.append(X.nodes[q]);
        }
        /* The centre-line nodes of the palm part (tests measure the bones against them). */
        X.nodes.resize(k + 1);
        const float Lf = polyline_length(fc.pts);
        float mean_rad = 0.0f;
        for (const float r : fc.rad) {
          mean_rad += r;
        }
        mean_rad /= float(fc.rad.size());
        int nb = chain_bone_count(Lf, std::max(mean_rad, 1e-6f), size, bone_length, 1.0f);
        if (Lf > 1.2f * mean_rad) {
          nb = std::max(nb, 2);
        }
        split_to_count(fc, nb);
        cut = std::move(fc);
      }
      Vector<float3> npts;
      Vector<float> nrad;
      Vector<int> njn;
      for (int k = 0; k <= s; k++) {
        npts.append(X.pts[k]);
        nrad.append(X.rad[k]);
        njn.append(X.jn[k]);
      }
      npts.append(knuckle);
      nrad.append(rk);
      njn.append(-1);
      X.pts = npts;
      X.rad = nrad;
      X.jn = njn;
      X.name_override.clear();
      for (const int i : fing) {
        chains[i].attach_joint = X.pts.size() - 1;
      }
      const int cut_index = extra.size();
      if (cut.has_value()) {
        cut->attach_joint = X.pts.size() - 1;
        extra.append({std::move(*cut), {}, false});
        /* Other limbs of X above the palm hang on the finger piece, below it stay on X. */
        for (const int i : chains.index_range()) {
          Chain &c = chains[i];
          if (c.parent == xi && !fing.as_span().contains(i) && !cand.stubs.as_span().contains(i) &&
              c.attach_joint > e_hi)
          {
            c.parent = -100 - cut_index;
            c.attach_joint = c.attach_joint - e_hi;
          }
        }
      }
    }
  }
  /* Assemble: old chains without the dropped ones, then the new chains; parents get new indices.
   */
  Vector<int> newidx(chains.size(), -1);
  Vector<Chain> res;
  for (const int i : chains.index_range()) {
    if (!drop[i]) {
      newidx[i] = res.size();
      res.append(chains[i]);
    }
  }
  Vector<int> where;
  for (const Extra &e : extra) {
    where.append(res.size());
    res.append(e.chain);
  }
  for (Chain &c : res) {
    if (c.parent <= -100) {
      c.parent = where[-100 - c.parent];
    }
    else if (c.parent >= 0) {
      if (newidx[c.parent] < 0) {
        /* The parent was dropped (a stub folded into the palm): the chain hangs on the nearest
         * ancestor that is kept, at that chain's joint nearest to its start. Without this the
         * chain had no parent and #make_bones read chain -1 (hand_open, Detail 0.9, Variation
         * 3). */
        int p = c.parent;
        while (p >= 0 && newidx[p] < 0) {
          p = chains[p].parent;
        }
        c.parent = p >= 0 ? newidx[p] : 0;
        const Chain &par = res[c.parent];
        const int n = int(std::min(par.jn.size(), par.pts.size()));
        int best = -1;
        float bd = 1e30f;
        for (int k = 0; k < n && !c.pts.is_empty(); k++) {
          const float d = math::distance(par.pts[k], c.pts[0]);
          if (d < bd) {
            bd = d;
            best = k;
          }
        }
        c.attach_joint = best;
        c.attach = best >= 0 ? par.jn[best] : -1;
      }
      else {
        c.parent = newidx[c.parent];
      }
    }
  }
  for (const int k : extra.index_range()) {
    if (extra[k].is_palm) {
      for (const int i : extra[k].fingers) {
        res[newidx[i]].parent = where[k];
        res[newidx[i]].attach_joint = 1;
      }
    }
  }
  /* Parents before children (the palm chain was appended at the end). */
  Vector<int> order;
  Vector<bool> placed(res.size(), false);
  while (order.size() < res.size()) {
    bool progress = false;
    for (const int i : res.index_range()) {
      if (!placed[i] && (res[i].parent < 0 || placed[res[i].parent])) {
        placed[i] = true;
        order.append(i);
        progress = true;
      }
    }
    if (!progress) {
      for (const int i : res.index_range()) {
        if (!placed[i]) {
          placed[i] = true;
          order.append(i);
        }
      }
    }
  }
  Vector<int> new_pos(res.size());
  for (const int k : order.index_range()) {
    new_pos[order[k]] = k;
  }
  chains_in.clear();
  for (const int k : order.index_range()) {
    Chain c = res[order[k]];
    if (c.parent >= 0) {
      c.parent = new_pos[c.parent];
    }
    chains_in.append(std::move(c));
  }
  return cands.size();
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Mirror pairs
 * \{ */

namespace {

static Vector<float3> resample(Span<float3> pts, const int n = 9)
{
  Vector<float3> out;
  Vector<float> s(pts.size(), 0.0f);
  for (int i = 1; i < pts.size(); i++) {
    s[i] = s[i - 1] + math::distance(pts[i], pts[i - 1]);
  }
  if (s.last() < 1e-12f) {
    for (int i = 0; i < n; i++) {
      out.append(pts[0]);
    }
    return out;
  }
  for (int k = 0; k < n; k++) {
    const float u = s.last() * float(k) / float(n - 1);
    int j = int(std::upper_bound(s.begin(), s.end(), u) - s.begin()) - 1;
    j = std::min(std::max(j, 0), int(pts.size()) - 2);
    const float seg = s[j + 1] - s[j];
    const float f = seg <= 1e-15f ? 0.0f : std::min(1.0f, std::max(0.0f, (u - s[j]) / seg));
    out.append(pts[j] + (pts[j + 1] - pts[j]) * f);
  }
  return out;
}

static float mean_distance(Span<float3> a, Span<float3> b)
{
  double sum = 0.0;
  for (int i = 0; i < a.size(); i++) {
    sum += math::distance(a[i], b[i]);
  }
  return float(sum / double(a.size()));
}

static float mean_x(Span<float3> pts, const int from)
{
  double sum = 0.0;
  for (int i = from; i < pts.size(); i++) {
    sum += pts[i].x;
  }
  return float(sum / double(std::max<int64_t>(pts.size() - from, 1)));
}

}  // namespace

int symmetrize_chains(Vector<Chain> &chains,
                      const float x0,
                      const float tol,
                      const bool keep_pairs,
                      const float pair_tol)
{
  int npairs = 0;
  if (!keep_pairs) {
    for (Chain &ch : chains) {
      ch.pairs = -1;
      ch.side = 0;
    }
  }
  /* The centre line is already exactly symmetric: what is left only removes rounding noise of
   * chains that lie on the plane. */
  auto on_plane = [&](const Chain &c) {
    for (const float3 &p : c.pts) {
      if (std::abs(p.x - x0) > tol) {
        return false;
      }
    }
    return true;
  };
  for (Chain &ch : chains) {
    if (!ch.pts.is_empty() && on_plane(ch)) {
      for (float3 &p : ch.pts) {
        p.x = x0;
      }
    }
  }
  Vector<int> partner_of(chains.size(), -2);
  for (const int i : chains.index_range()) {
    partner_of[i] = chains[i].pairs >= 0 ? chains[i].pairs : -2;
  }
  for (const int i : chains.index_range()) {
    Chain &a = chains[i];
    if (a.pairs >= 0 || a.parent < 0 || a.pts.is_empty()) {
      continue;
    }
    if (on_plane(a)) {
      continue;
    }
    if (mean_x(a.pts, 1) <= x0) {
      continue; /* The left side (x > x0) is the master. */
    }
    /* BFA - the head of `a` is put on its parent's joint before it is mirrored. A start that was
     * set before the parent's joints moved (even spacing, waist rule) is stale: the mirror copy
     * below would then be snapped to the parent's current joint on the right side only, and the
     * two sides of the pair would start on different joints (up to 1.3 % of the size, found by the
     * mirror check). The snap is made on a copy and kept only when a twin is found: a limb without
     * a twin is not changed by the pairing. */
    Vector<float3> snapped = a.pts;
    if (a.link_mode != LinkMode::Offset && a.attach_joint >= 0 && chains[a.parent].side != 'R') {
      const Chain &apar = chains[a.parent];
      if (!apar.even && a.attach_joint < std::min(apar.jn.size(), apar.pts.size())) {
        snapped[0] = apar.pts[a.attach_joint];
      }
    }
    Vector<float3> ma = snapped;
    for (float3 &p : ma) {
      p.x = 2.0f * x0 - p.x;
    }
    int best = -1;
    float be = 1e30f;
    for (const int j : chains.index_range()) {
      const Chain &b = chains[j];
      if (j == i || b.pairs >= 0 || b.parent < 0) {
        continue;
      }
      const int pa = a.parent, pb = b.parent;
      if (!(pa == pb || partner_of[pa] == pb)) {
        continue;
      }
      if (mean_x(b.pts, 1) >= x0) {
        continue;
      }
      float e = mean_distance(resample(ma), resample(b.pts));
      /* Also compared without the attach joint: two arms hanging on two spine joints 2 cm apart
       * were never paired. */
      if (ma.size() > 2 && b.pts.size() > 2) {
        e = std::min(e,
                     mean_distance(resample(Span<float3>(ma).drop_front(1)),
                                   resample(Span<float3>(b.pts).drop_front(1))));
      }
      if (e < be) {
        best = j;
        be = e;
      }
    }
    if (best >= 0 && be <= (pair_tol >= 0.0f ? pair_tol : tol)) {
      Chain &b = chains[best];
      a.pts = std::move(snapped);
      a.pairs = best;
      b.pairs = i;
      partner_of[i] = best;
      partner_of[best] = i;
      b.pts = ma;
      b.rad = a.rad;
      b.jn.clear();
      for (int k = 0; k < a.jn.size(); k++) {
        b.jn.append(-2 - k); /* mirrored joints have no node; unique negative ids */
      }
      b.attach_joint = a.attach_joint;
      const Chain &bpar = chains[b.parent];
      if (std::min(bpar.jn.size(), bpar.pts.size()) == 0) {
        b.attach_joint = -1;
      }
      else if (b.attach_joint >= std::min(bpar.jn.size(), bpar.pts.size())) {
        /* The attach joint of `a` counts the joints of a parent that was replaced by a mirror copy
         * with fewer joints (eagle, Variation 1): it does not exist on b's parent. Take b's
         * parent's joint nearest to b's start (the same line of `chains.py` raises an IndexError;
         * reading past the end stopped the program on an assertion). */
        int nearest = 0;
        float nd = 1e30f;
        for (const int k : bpar.pts.index_range().take_front(bpar.jn.size())) {
          const float d = math::distance(bpar.pts[k], b.pts[0]);
          if (d < nd) {
            nd = d;
            nearest = k;
          }
        }
        b.attach_joint = nearest;
      }
      if (b.attach_joint >= 0 && b.parent >= 0) {
        b.attach = bpar.jn[b.attach_joint];
      }
      b.link_mode = a.link_mode;
      /* BFA - the pair must be built by the same rule on both sides: the "spacing was even" flag
       * decides whether a child starts at the joint of this chain or stays free (and which bone it
       * hangs on). `b` kept its own flag, so a limb on the right side could start on a joint
       * while its left twin stayed free (found by the mirror check in port/round5/mirror.py). */
      b.even = a.even;
      if (a.link_mode != LinkMode::Offset && !bpar.even && b.attach_joint >= 0) {
        b.pts[0] = bpar.pts[b.attach_joint];
      }
      a.side = 'L';
      b.side = 'R';
      npairs++;
    }
  }
  /* Chains that are not paired but hang on a chain that was replaced by a mirror copy:
   * re-attach to the nearest joint. */
  for (Chain &ch : chains) {
    if (ch.parent >= 0 && chains[ch.parent].side == 'R' && ch.side == 0) {
      const Chain &par = chains[ch.parent];
      int best = 0;
      float bd = 1e30f;
      for (int k = 0; k < par.pts.size(); k++) {
        const float d = math::distance(par.pts[k], ch.pts[0]);
        if (d < bd) {
          bd = d;
          best = k;
        }
      }
      ch.attach_joint = best;
      if (ch.link_mode != LinkMode::Offset && !par.even) {
        ch.pts[0] = par.pts[best];
      }
    }
  }
  /* Invariant for #make_bones: every attach joint exists on its parent. A chain whose parent was
   * replaced by a mirror copy with fewer joints can point past its end (eagle, Variation 1, a
   * paired chain on the mirrored parent); it goes to the parent's joint nearest to its start. */
  for (Chain &ch : chains) {
    if (ch.parent < 0 || ch.pts.is_empty()) {
      continue;
    }
    const Chain &par = chains[ch.parent];
    const int n = int(std::min(par.jn.size(), par.pts.size()));
    if (ch.attach_joint < n) {
      continue;
    }
    int best = -1;
    float bd = 1e30f;
    for (int k = 0; k < n; k++) {
      const float d = math::distance(par.pts[k], ch.pts[0]);
      if (d < bd) {
        bd = d;
        best = k;
      }
    }
    ch.attach_joint = best;
    if (best >= 0) {
      ch.attach = par.jn[best];
    }
  }
  return npairs;
}

namespace {

/* -------------------------------------------------------------------- */
/* BFA - twins on the mirror plane and twins on the wrong side (#7373, review 10 D1, D2).
 *
 * The centre line of a symmetric shape can reach a part of the middle (the tail of a ray, the head
 * of a goblin) through a SIDE node only, so the chain that leads there leaves the body on one
 * side, reaches the plane and runs on along it. Its mirror twin does the same: two chains on top
 * of each other on the plane, or one limb hung on the other side's chain. What the rig must be
 * (the invariants #enforce_chain_symmetry ends with, and #symmetry_violations checks on the final
 * bones):
 *  - a side chain is cut where it reaches the plane; the twins end on the same joint there, and
 *    the part on the plane is ONE middle chain that hangs on the nearest middle chain above;
 *  - twins hang on twin parents (or on the same middle parent), never on the other side;
 *  - a middle chain hangs on a middle chain, never on one side of the body. */

/** The nearest chain above `i` that is not a side chain (the main chain at the latest). */
static int middle_ancestor(const Vector<Chain> &chains, const int i)
{
  int p = chains[i].parent;
  while (p > 0 && chains[p].side != 0) {
    p = chains[p].parent;
  }
  return std::max(p, 0);
}

/** Joint of `p` nearest to `q` (-1 when `p` has no joints). */
static int nearest_joint(const Chain &p, const float3 &q)
{
  const int nj = int(std::min(p.jn.size(), p.pts.size()));
  int best = -1;
  float bd = 1e30f;
  for (int k = 0; k < nj; k++) {
    const float d = math::distance(p.pts[k], q);
    if (d < bd) {
      bd = d;
      best = k;
    }
  }
  return best;
}

/** Hang chain `i` on `anc` at the joint nearest to its start, not connected (the limb keeps its
 * own first joint, the parent bone carries it). */
static void hang_on(Vector<Chain> &chains, const int i, const int anc)
{
  Chain &c = chains[i];
  c.parent = anc;
  c.link_mode = LinkMode::Offset;
  c.attach_joint = nearest_joint(chains[anc], c.pts[0]);
  c.attach = c.attach_joint >= 0 ? chains[anc].jn[c.attach_joint] : -1;
}

/**
 * Remove the chains in `gone` (and what hangs on them or is their twin) and put the rest in an
 * order where parents come before children (#make_bones needs it; a new chain is appended).
 */
static void compact_chains(Vector<Chain> &chains, Vector<bool> gone)
{
  bool again = true;
  while (again) {
    again = false;
    for (const int i : chains.index_range()) {
      if (!gone[i] && ((chains[i].parent >= 0 && gone[chains[i].parent]) ||
                       (chains[i].pairs >= 0 && gone[chains[i].pairs])))
      {
        gone[i] = true;
        again = true;
      }
    }
  }
  Vector<int> order;
  Vector<bool> done(chains.size(), false);
  bool progress = true;
  while (progress) {
    progress = false;
    for (const int i : chains.index_range()) {
      if (!gone[i] && !done[i] && (chains[i].parent < 0 || done[chains[i].parent])) {
        order.append(i);
        done[i] = true;
        progress = true;
      }
    }
  }
  Vector<int> remap(chains.size(), -1);
  for (const int k : order.index_range()) {
    remap[order[k]] = k;
  }
  Vector<Chain> out;
  for (const int i : order) {
    Chain c = std::move(chains[i]);
    c.parent = c.parent >= 0 ? remap[c.parent] : -1;
    c.pairs = c.pairs >= 0 ? remap[c.pairs] : -1;
    out.append(std::move(c));
  }
  chains = std::move(out);
}

/**
 * A side chain whose last points run along the plane (bones with both ends within `band` of it)
 * is cut at the first of them. Returns the number of chains changed.
 */
static int cut_plane_runs(Vector<Chain> &chains, const float x0, const float band)
{
  int changed = 0;
  Vector<bool> gone(chains.size(), false);
  const int original = chains.size();
  auto near_plane = [&](const float3 &p) { return std::abs(p.x - x0) <= band; };
  for (int i = 0; i < original; i++) {
    if (gone[i] || chains[i].side != 'L' || chains[i].pairs < 0 || chains[i].pts.size() < 2 ||
        chains[i].parent < 0)
    {
      continue;
    }
    const int b = chains[i].pairs;
    const int n = int(chains[i].pts.size());
    int k = -1;
    for (int j = 0; j + 1 < n; j++) {
      if (near_plane(chains[i].pts[j]) && near_plane(chains[i].pts[j + 1])) {
        k = j;
        break;
      }
    }
    if (k < 0) {
      continue;
    }
    /* The run on the plane is the joints k to e; what comes after it (the chain leaves the plane
     * again) is dropped with what hangs on it: a simpler rig beats a loop. */
    int e = k + 1;
    while (e + 1 < n && near_plane(chains[i].pts[e + 1])) {
      e++;
    }
    const int anc = middle_ancestor(chains, i);
    int target;
    if (k == 0) {
      /* The chain starts on the plane and stays there: it is a middle chain, once. */
      Chain &a = chains[i];
      a.pts.resize(e + 1);
      a.rad.resize(e + 1);
      a.jn.resize(std::min<int64_t>(a.jn.size(), e + 1));
      for (float3 &p : a.pts) {
        p.x = x0;
      }
      a.side = 0;
      a.pairs = -1;
      if (chains[a.parent].side != 0) {
        hang_on(chains, i, anc);
      }
      gone[b] = true;
      target = i;
    }
    else {
      Chain m;
      const Chain &a = chains[i];
      for (int j = k; j <= e; j++) {
        m.pts.append(float3(x0, a.pts[j].y, a.pts[j].z));
        m.rad.append(a.rad[j]);
        if (j < a.jn.size()) {
          m.jn.append(a.jn[j]);
        }
      }
      m.even = a.even;
      m.parent = anc;
      m.link_mode = LinkMode::Offset;
      m.attach_joint = nearest_joint(chains[anc], m.pts[0]);
      m.attach = m.attach_joint >= 0 ? chains[anc].jn[m.attach_joint] : -1;
      target = chains.size();
      for (const int t : {i, b}) {
        Chain &s = chains[t];
        s.pts.resize(k + 1);
        s.rad.resize(k + 1);
        s.jn.resize(std::min<int64_t>(s.jn.size(), k + 1));
        s.pts[k].x = x0;
      }
      chains.append(std::move(m));
      gone.append(false);
    }
    changed++;
    /* What hung on the twins: on the part that became the middle chain it now hangs on that;
     * beyond its end it goes; a middle chain on the side part goes to the middle ancestor. */
    for (int j = 0; j < chains.size(); j++) {
      Chain &c = chains[j];
      if (j == i || j == b || j == target || gone[j] || (c.parent != i && c.parent != b)) {
        continue;
      }
      if (c.attach_joint >= k) {
        if (c.attach_joint > e) {
          gone[j] = true;
          continue;
        }
        c.parent = target;
        if (k > 0) {
          c.attach_joint -= k;
        }
        const Chain &tp = chains[target];
        c.attach = c.attach_joint < tp.jn.size() ? tp.jn[c.attach_joint] : -1;
      }
      else if (c.side == 0) {
        hang_on(chains, j, anc);
      }
    }
  }
  if (changed > 0) {
    compact_chains(chains, std::move(gone));
  }
  return changed;
}

/**
 * Twins hang on twin parents: the left chain of a pair on the left chain of its parent pair, the
 * right chain on the right one (or both on the same middle chain), at the same joint. A middle
 * chain that hangs on a side chain hangs on the nearest middle chain instead.
 */
static int fix_side_parents(Vector<Chain> &chains)
{
  int changed = 0;
  auto settle = [&](Chain &c) {
    const Chain &p = chains[c.parent];
    const int nj = int(std::min(p.jn.size(), p.pts.size()));
    if (nj == 0) {
      c.attach_joint = -1;
    }
    else if (c.attach_joint >= nj) {
      c.attach_joint = nearest_joint(p, c.pts[0]);
    }
    c.attach = c.attach_joint >= 0 ? p.jn[c.attach_joint] : -1;
  };
  /* The left chains first (their parent decides), then the right ones follow their twin. */
  for (const int i : chains.index_range()) {
    Chain &c = chains[i];
    if (c.parent < 0 || c.pts.is_empty() || c.side != 'L' || c.pairs < 0) {
      continue;
    }
    const int par = (chains[c.parent].side == 'R' && chains[c.parent].pairs >= 0) ?
                        chains[c.parent].pairs :
                        c.parent;
    changed += par != c.parent;
    c.parent = par;
    settle(c);
  }
  for (const int i : chains.index_range()) {
    Chain &c = chains[i];
    if (c.parent < 0 || c.pts.is_empty() || c.side != 'R' || c.pairs < 0) {
      continue;
    }
    const Chain &a = chains[c.pairs];
    const int par = chains[a.parent].pairs >= 0 ? chains[a.parent].pairs : a.parent;
    changed += par != c.parent;
    c.parent = par;
    c.attach_joint = a.attach_joint;
    c.link_mode = a.link_mode;
    c.even = a.even;
    settle(c);
  }
  for (const int i : chains.index_range()) {
    if (chains[i].side == 0 && chains[i].parent >= 0 && !chains[i].pts.is_empty() &&
        chains[chains[i].parent].side != 0)
    {
      hang_on(chains, i, middle_ancestor(chains, i));
      changed++;
    }
  }
  return changed;
}

/**
 * Bones lie on top of each other when both ends coincide within a tenth of the shorter bone (at
 * least `floor`): bones of a few thousandths of the size are judged by their own length.
 */
static bool bones_coincide(
    const float3 &h1, const float3 &t1, const float3 &h2, const float3 &t2, const float floor)
{
  const float lim = std::max(floor,
                             0.1f * std::min(math::distance(h1, t1), math::distance(h2, t2)));
  return math::distance(h1, h2) <= lim && math::distance(t1, t2) <= lim;
}

/**
 * The first bones of a chain run over bones of another chain (the same limb found twice: a ship
 * wheel's spoke on its own parent, two sibling chains from one joint, a wing and an arm of the
 * same bird). The chain that comes later loses the shared bones: the rest hangs on the other
 * chain where they part, or the whole chain goes when nothing is left. Children move with the
 * joints. Twins are treated alike (the left chain decides). Returns the number of chains changed.
 */
static int trim_overlapping_chains(Vector<Chain> &chains, const float floor)
{
  int changed = 0;
  Vector<bool> gone(chains.size(), false);
  /* Trim chain `b` by `t` bones that coincide with the bones of `a` from bone `q` on. */
  auto trim = [&](const int b, const int a, const int q, const int t) {
    Chain &cb = chains[b];
    const int nb = int(cb.pts.size()) - 1;
    const Chain &ca = chains[a];
    const int a_last = int(std::min(ca.jn.size(), ca.pts.size())) - 1;
    for (int j = 0; j < chains.size(); j++) {
      Chain &c = chains[j];
      if (c.parent != b || gone[j]) {
        continue;
      }
      if (c.attach_joint < t || t >= nb) {
        c.parent = a;
        c.attach_joint = std::min(q + std::max(c.attach_joint, 0), a_last);
        c.attach = chains[a].jn[c.attach_joint];
      }
      else {
        const int old = c.attach_joint;
        c.attach_joint = old - t;
        c.attach = old < cb.jn.size() ? cb.jn[old] : -1;
      }
    }
    if (t >= nb) {
      gone[b] = true;
      return;
    }
    Vector<float3> pts;
    Vector<float> rad;
    Vector<int> jn;
    for (int k = t; k < cb.pts.size(); k++) {
      pts.append(cb.pts[k]);
      rad.append(cb.rad[k]);
      if (k < cb.jn.size()) {
        jn.append(cb.jn[k]);
      }
    }
    cb.pts = std::move(pts);
    cb.rad = std::move(rad);
    cb.jn = std::move(jn);
    cb.parent = a;
    cb.link_mode = LinkMode::Offset;
    cb.attach_joint = std::min(q + t, a_last);
    cb.attach = chains[a].jn[cb.attach_joint];
  };
  for (int b = 1; b < chains.size(); b++) {
    if (gone[b] || chains[b].side == 'R' || chains[b].parent < 0 || chains[b].pts.size() < 2) {
      continue;
    }
    const Chain &cb = chains[b];
    const int nb = int(cb.pts.size()) - 1;
    int best_a = -1, best_q = 0, best_t = 0;
    for (int a = 0; a < chains.size(); a++) {
      const Chain &ca = chains[a];
      if (a == b || gone[a] || a == cb.pairs || ca.side == 'R' || ca.pts.size() < 2) {
        continue;
      }
      /* A chain below `b` (its own descendant) cannot be what it runs over. */
      bool below = false;
      for (int p = ca.parent; p >= 0 && !below; p = chains[p].parent) {
        below = p == b;
      }
      if (below) {
        continue;
      }
      for (int q = 0; q + 1 < ca.pts.size(); q++) {
        int t = 0;
        while (t < nb && q + t + 1 < ca.pts.size() &&
               bones_coincide(cb.pts[t], cb.pts[t + 1], ca.pts[q + t], ca.pts[q + t + 1], floor))
        {
          t++;
        }
        if (t > best_t) {
          best_a = a;
          best_q = q;
          best_t = t;
        }
      }
    }
    if (best_a < 0) {
      continue;
    }
    const int twin_b = chains[b].pairs;
    const int twin_a = chains[best_a].side == 0 ? best_a : chains[best_a].pairs;
    trim(b, best_a, best_q, best_t);
    if (twin_b >= 0 && twin_a >= 0) {
      trim(twin_b, twin_a, best_q, best_t);
    }
    else if (twin_b >= 0) {
      gone[twin_b] = true;
    }
    changed++;
  }
  if (changed > 0) {
    compact_chains(chains, std::move(gone));
  }
  return changed;
}

/**
 * A chain that turns back on itself in two bones: bone k + 2 lies on bone k (a main chain of a
 * few thousandths of the size that goes up, down and up again, found on a wrench, a wheelchair
 * and a ship wheel). The two points of the second pass go, the chain goes on from the first one.
 * Twins are treated alike. Returns the number of chains changed.
 */
static int remove_zigzags(Vector<Chain> &chains, const float floor)
{
  int changed = 0;
  auto drop = [&](const int i, const int k) {
    Chain &c = chains[i];
    Vector<float3> pts;
    Vector<float> rad;
    Vector<int> jn;
    for (int j = 0; j < c.pts.size(); j++) {
      if (j == k + 2 || j == k + 3) {
        continue;
      }
      pts.append(c.pts[j]);
      rad.append(c.rad[j]);
      if (j < c.jn.size()) {
        jn.append(c.jn[j]);
      }
    }
    c.pts = std::move(pts);
    c.rad = std::move(rad);
    c.jn = std::move(jn);
    if (c.tail_from > k + 1) {
      c.tail_from -= 2;
    }
    for (Chain &ch : chains) {
      if (&ch == &c || ch.parent != i) {
        continue;
      }
      /* The joints k + 2 and k + 3 were the same places as k and k + 1; what comes after moves up.
       */
      if (ch.attach_joint >= k + 2) {
        ch.attach_joint -= 2;
      }
      ch.attach = ch.attach_joint >= 0 && ch.attach_joint < c.jn.size() ? c.jn[ch.attach_joint] :
                                                                          -1;
    }
  };
  for (const int i : chains.index_range()) {
    if (chains[i].side == 'R') {
      continue;
    }
    bool again = true;
    while (again) {
      again = false;
      const Chain &c = chains[i];
      for (int k = 0; k + 3 < c.pts.size(); k++) {
        if (bones_coincide(c.pts[k], c.pts[k + 1], c.pts[k + 2], c.pts[k + 3], floor)) {
          const int twin = c.pairs;
          drop(i, k);
          if (twin >= 0) {
            drop(twin, k);
          }
          changed++;
          again = true;
          break;
        }
      }
    }
  }
  return changed;
}

}  // namespace

int enforce_chain_symmetry(Vector<Chain> &chains,
                           const float x0,
                           const float tol,
                           const float size,
                           const int max_bones,
                           FunctionRef<bool(const Chain &)> mirror_supported)
{
  /* BFA - a rig of a mirror symmetric shape is symmetric. The chain stage can leave chains the
   * pairing did not take: a limb whose twin was pruned (another threshold decision on a mesh that
   * is a little different on the two sides), a spine, neck or tail that wanders off the plane.
   * The animator knows the shape is symmetric, so the rig is made so, in this order:
   * 1. a chain with no twin that lies (mostly) inside the middle volume of the shape goes onto
   *    the plane: it is a middle chain;
   * 2. the pairing is repeated for what is left with no distance limit, but only between chains
   *    that hang on the same chain (or on two twins);
   * 3. a chain that still has no twin gets one: its mirror image, when the mesh is there
   *    (`mirror_supported`), else the chain and what hangs on it are removed (a simpler symmetric
   *    rig beats a richer lopsided one); a pair that does not fit Max Bones is removed, the
   *    smallest first;
   * 4. a side chain that runs along the plane is cut where it reaches it and the part on the plane
   *    becomes one middle chain; twins hang on twin parents; bones that lie on top of each other
   *    are removed (#cut_plane_runs, #fix_side_parents, #trim_overlapping_chains,
   *    #remove_zigzags);
   * 5. every right chain is the exact mirror image of its left twin, and a chain that starts at a
   *    joint of its parent starts there. */
  int changed = 0;
  auto lies_in_middle = [&](const Chain &c) {
    double dx = 0.0, r = 0.0;
    int k = 0;
    for (int i = 0; i < c.pts.size(); i++) {
      dx += std::abs(c.pts[i].x - x0);
      r += i < c.rad.size() ? c.rad[i] : 0.0f;
      k++;
    }
    return k > 0 && dx / k <= std::max<double>(tol, MIDDLE_RADIUS_SHARE * r / k);
  };
  auto off_plane = [&](const Chain &c) {
    for (const float3 &p : c.pts) {
      if (std::abs(p.x - x0) > 1e-6f) {
        return true;
      }
    }
    return false;
  };
  for (Chain &c : chains) {
    if (c.pairs >= 0 || c.pts.is_empty()) {
      continue;
    }
    if (off_plane(c) && (c.parent < 0 || lies_in_middle(c))) {
      for (float3 &p : c.pts) {
        p.x = x0;
      }
      changed++;
    }
  }
  symmetrize_chains(chains, x0, tol, true, 1e30f);
  /* Twins for what is left (parents come before children, so a twin of the parent exists). */
  const int original = chains.size();
  Vector<bool> drop(original, false);
  Vector<bool> added(original, false);
  for (int i = 0; i < original; i++) {
    if (chains[i].pairs >= 0 || !off_plane(chains[i])) {
      continue;
    }
    const int par = chains[i].parent;
    bool ok = par >= 0 && !drop[par];
    int tpar = -1;
    if (ok) {
      tpar = chains[par].pairs >= 0 ? chains[par].pairs : (off_plane(chains[par]) ? -2 : par);
      ok = tpar >= 0;
    }
    if (ok) {
      Chain m = chains[i];
      for (float3 &p : m.pts) {
        p.x = 2.0f * x0 - p.x;
      }
      ok = mirror_supported(m);
      if (ok) {
        /* The same limb can hang on two different chains on the two sides (one arm on the
         * shoulder chain, the other on the spine): an unpaired chain on the other side that is
         * (nearly) this mirror image is that limb, and the one that is kept is this one. */
        double rsum = 0.0;
        for (const float r : m.rad) {
          rsum += r;
        }
        const float near_tol = std::max(
            tol,
            DUPLICATE_RADIUS_SHARE * float(rsum / double(std::max<int64_t>(m.rad.size(), 1))));
        for (int j = 0; j < original; j++) {
          if (j == i || drop[j] || chains[j].pairs >= 0 || chains[j].parent < 0 ||
              chains[j].pts.size() < 2 || !off_plane(chains[j]))
          {
            continue;
          }
          const bool other_side = (mean_x(chains[j].pts, 1) > x0) !=
                                  (mean_x(chains[i].pts, 1) > x0);
          if (other_side && mean_distance(resample(m.pts), resample(chains[j].pts)) <= near_tol) {
            drop[j] = true;
            break;
          }
        }
        m.parent = tpar;
        m.pairs = i;
        m.name.clear();
        m.role.clear();
        m.jn.clear();
        for (int k = 0; k < chains[i].jn.size(); k++) {
          m.jn.append(-2 - k);
        }
        const Chain &bp = chains[tpar];
        const int nj = int(std::min(bp.jn.size(), bp.pts.size()));
        if (nj == 0) {
          m.attach_joint = -1;
        }
        else if (m.attach_joint >= nj) {
          int nearest = 0;
          float nd = 1e30f;
          for (int k = 0; k < nj; k++) {
            const float d = math::distance(bp.pts[k], m.pts[0]);
            if (d < nd) {
              nd = d;
              nearest = k;
            }
          }
          m.attach_joint = nearest;
        }
        if (m.attach_joint >= 0) {
          m.attach = bp.jn[m.attach_joint];
        }
        const bool left = mean_x(chains[i].pts, 1) > x0;
        m.side = left ? 'R' : 'L';
        chains[i].side = left ? 'L' : 'R';
        chains[i].pairs = chains.size();
        chains.append(std::move(m));
        added.append(true);
        drop.append(false);
        changed++;
        continue;
      }
    }
    drop[i] = true;
  }
  /* Max Bones: the pairs this step added are removed, the smallest first, until the rig fits. */
  auto bone_count = [&]() {
    int total = 0;
    for (const int i : chains.index_range()) {
      if (!drop[i]) {
        total += std::max<int>(int(chains[i].pts.size()) - 1, 0);
      }
    }
    return total;
  };
  while (bone_count() > max_bones) {
    int worst = -1, worst_len = 1 << 30;
    for (const int i : chains.index_range()) {
      if (i >= original && added[i] && !drop[i]) {
        bool has_kid = false;
        for (const int j : chains.index_range()) {
          has_kid |= !drop[j] && chains[j].parent == i;
        }
        const int len = int(chains[i].pts.size());
        if (!has_kid && len < worst_len) {
          worst = i;
          worst_len = len;
        }
      }
    }
    if (worst < 0) {
      break;
    }
    drop[worst] = true;
    drop[chains[worst].pairs] = true;
  }
  bool again = true;
  while (again) {
    again = false;
    for (const int i : chains.index_range()) {
      if (!drop[i] && ((chains[i].parent >= 0 && drop[chains[i].parent]) ||
                       (chains[i].pairs >= 0 && drop[chains[i].pairs])))
      {
        drop[i] = true;
        again = true;
      }
    }
  }
  Vector<int> remap(chains.size(), -1);
  int kept = 0;
  for (const int i : chains.index_range()) {
    if (!drop[i]) {
      remap[i] = kept++;
    }
  }
  if (kept < chains.size()) {
    Vector<Chain> out;
    for (const int i : chains.index_range()) {
      if (!drop[i]) {
        Chain c = std::move(chains[i]);
        c.parent = c.parent >= 0 ? remap[c.parent] : -1;
        c.pairs = c.pairs >= 0 ? remap[c.pairs] : -1;
        out.append(std::move(c));
      }
      else {
        changed++;
      }
    }
    chains = std::move(out);
  }
  /* BFA - 5. twins on the plane and on the wrong side are repaired (#7373, review 10 D1, D2). */
  changed += cut_plane_runs(chains, x0, SYMMETRY_PLANE_BAND * size);
  changed += fix_side_parents(chains);
  changed += trim_overlapping_chains(chains, TWIN_BONE_FLOOR * size);
  changed += remove_zigzags(chains, TWIN_BONE_FLOOR * size);
  changed += fix_side_parents(chains);
  /* Exact twins; a chain starts on the joint of its parent it hangs on. */
  for (const int i : chains.index_range()) {
    Chain &c = chains[i];
    if (c.parent >= 0 && c.pairs >= 0 && c.side != 'R' && c.link_mode != LinkMode::Offset &&
        c.attach_joint >= 0)
    {
      const Chain &par = chains[c.parent];
      if (!par.even && c.attach_joint < par.pts.size() && !c.pts.is_empty()) {
        c.pts[0] = par.pts[c.attach_joint];
      }
    }
    if (c.side == 'R' && c.pairs >= 0) {
      const Chain &a = chains[c.pairs];
      c.pts = a.pts;
      for (float3 &p : c.pts) {
        p.x = 2.0f * x0 - p.x;
      }
    }
  }
  return changed;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Roles and names
 * \{ */

namespace {

/** Which of the chains `ids` are flat sheets (a wing) and not round limbs: the mesh vertices
 * nearest to a chain are projected on the plane across the chain; small / large standard
 * deviation below 0.5 = flat (round limb about 1, a wing sheet 0.1 to 0.4). */
static Vector<bool> flat_chains(const Vector<Chain> &chains, Span<float3> V_in, Span<int> ids)
{
  constexpr int nmax = 6000;
  Vector<float3> V;
  if (V_in.size() > nmax) {
    for (int k = 0; k < nmax; k++) {
      V.append(V_in[int64_t(k) * V_in.size() / nmax]);
    }
  }
  else {
    V.extend(V_in);
  }
  Vector<float3> S;
  Vector<int> owner;
  for (const int ci : chains.index_range()) {
    const Chain &c = chains[ci];
    if (c.pts.size() < 2) {
      continue;
    }
    const float L = c.length();
    float mr = 0.0f;
    for (const float r : c.rad) {
      mr += r;
    }
    mr /= float(c.rad.size());
    int n = std::max(4, int(L / std::max(0.25f * mr, 1e-6f)));
    n = std::min(n, 60);
    Vector<float> s(c.pts.size(), 0.0f);
    for (int i = 1; i < c.pts.size(); i++) {
      s[i] = s[i - 1] + math::distance(c.pts[i], c.pts[i - 1]);
    }
    for (int k = 0; k < n; k++) {
      const float u = s.last() * float(k) / float(n - 1);
      int j = int(std::upper_bound(s.begin(), s.end(), u) - s.begin()) - 1;
      j = std::min(std::max(j, 0), int(c.pts.size()) - 2);
      const float seg = s[j + 1] - s[j];
      const float f = seg <= 1e-15f ? 0.0f : std::min(1.0f, std::max(0.0f, (u - s[j]) / seg));
      S.append(c.pts[j] + (c.pts[j + 1] - c.pts[j]) * f);
      owner.append(ci);
    }
  }
  Vector<bool> out(chains.size(), false);
  if (S.is_empty()) {
    return out;
  }
  Vector<int> near(V.size());
  threading::parallel_for(V.index_range(), 64, [&](const IndexRange range) {
    for (const int v : range) {
      float best = 1e30f;
      int bi = 0;
      for (const int k : S.index_range()) {
        const float d = math::distance_squared(V[v], S[k]);
        if (d < best) {
          best = d;
          bi = k;
        }
      }
      near[v] = owner[bi];
    }
  });
  for (const int ci : ids) {
    Vector<float3> X;
    for (const int v : V.index_range()) {
      if (near[v] == ci) {
        X.append(V[v]);
      }
    }
    const Chain &c = chains[ci];
    if (X.size() < 20) {
      continue;
    }
    const float3 d = unit(c.pts.last() - c.pts[0]);
    float w[3];
    covariance_eigenvalues(X, d, w);
    if (w[2] > 0.0f && std::sqrt(std::max(w[1], 0.0f) / w[2]) < 0.5f) {
      out[ci] = true;
    }
  }
  return out;
}

static float mean_of(Span<float> v)
{
  double s = 0.0;
  for (const float x : v) {
    s += x;
  }
  return float(s / double(std::max<int64_t>(v.size(), 1)));
}

}  // namespace

/**
 * Head and tail (decision 2026-12-18). The main chain runs from the root into the heavier, longer
 * direction, which on a T-rex or a dog is the TAIL: the head is then a short side chain on the
 * midline that the role rule called `tail`. Rule: a midline chain hanging on the first half of the
 * main chain (role `tail`) that is SHORTER and THICKER (mean radius) than the part of the main
 * chain beyond its attach joint is the head; the long thin end of the main chain is the tail.
 * The main chain keeps its place in the hierarchy (the head hangs from the spine); only the names
 * change: the side chain becomes `head`, the main chain's bones beyond the attach joint `tail`.
 * Stricter than it looks: a chain that hangs on the far half of the main chain (snout) or climbs
 * (neck) is never touched, and the main chain beyond the attach joint needs two bones.
 */
static void fix_head_and_tail(Vector<Chain> &chains, const int last0)
{
  const Chain &main = chains[0];
  for (const int i : chains.index_range()) {
    Chain &h = chains[i];
    if (i == 0 || h.parent != 0 || h.pairs >= 0 || h.role != "tail" || h.pts.size() < 2) {
      continue;
    }
    const int a = h.attach_joint;
    if (a < 0 || a > last0 / 2 || last0 - a < 2) {
      continue;
    }
    float e_len = 0.0f, e_r = 0.0f, h_r = 0.0f;
    for (int k = a; k + 1 < main.pts.size(); k++) {
      e_len += math::distance(main.pts[k + 1], main.pts[k]);
    }
    for (int k = a; k < main.rad.size(); k++) {
      e_r += main.rad[k];
    }
    e_r /= float(main.rad.size() - a);
    for (int k = 1; k < h.rad.size(); k++) {
      h_r += h.rad[k];
    }
    h_r /= float(std::max<int>(h.rad.size() - 1, 1));
    /* The tip form: a blunt end against a thin one, whatever the lengths (the T-rex head with its
     * neck is longer than the tail beyond the attach joint, and thinner on average). */
    /* ... and the blunt end is not below the thin one (by more than its tip radius): a seal's
     * hind flippers end blunter than its pointed snout, but lower (tips 0.056 / 0.012, ends at
     * z 0.05 / 0.19); the T-rex head sits high above its tail tip. */
    const bool blunt_tip = !h.rad.is_empty() && !main.rad.is_empty() && h.rad.last() > 0.0f &&
                           h.rad.last() >= HEAD_TIP_THICKER * main.rad.last() &&
                           h.pts.last().z >= main.pts.last().z - h.rad.last();
    if ((h.length() <= HEAD_SHORTER * e_len && h_r >= HEAD_THICKER * e_r) || blunt_tip) {
      h.role = "head";
      chains[0].tail_from = a;
      return;
    }
  }
}

bool assign_roles(Vector<Chain> &chains,
                  const float x0,
                  const float tol,
                  const std::optional<float> ground_z,
                  const float size,
                  Span<float3> V)
{
  for (Chain &c : chains) {
    c.role.clear();
  }
  /* BFA - the chain the limbs hang on: the main one. When it has none and is only a stub, the
   * spine on it, see #ROLE_TRUNK_LONGER. One pair there is no body yet (arms and legs are two). */
  int trunk = 0;
  auto pairs_on = [&](const int parent) {
    Vector<int> found;
    for (const int i : chains.index_range()) {
      const Chain &c = chains[i];
      if (i > 0 && c.parent == parent && c.pairs >= 0 && c.side == 'L') {
        found.append(i);
      }
    }
    return found;
  };
  Vector<int> pairs = pairs_on(0);
  if (pairs.is_empty()) {
    for (const int i : chains.index_range()) {
      const Chain &c = chains[i];
      if (i > 0 && c.parent == 0 && c.side == 0 && c.pairs < 0 &&
          c.length() > ROLE_TRUNK_LONGER * chains[0].length() &&
          (trunk == 0 || c.length() > chains[trunk].length()))
      {
        trunk = i;
      }
    }
    if (trunk != 0) {
      pairs = pairs_on(trunk);
      if (pairs.size() < 2) {
        return false;
      }
    }
  }
  if (pairs.size() > ROLE_MAX_PAIRS) {
    float longest = 0.0f;
    for (const int i : pairs) {
      longest = std::max(longest, chains[i].length());
    }
    /* BFA - a limb is not longer than the whole shape: that is a line which winds through the
     * frame of a thing (a chair, 1.17). Its tiny pairs say nothing, it gets no body names. */
    if (longest > size) {
      return false;
    }
    for (const float share : {ROLE_SMALL_PAIR, ROLE_SMALLER_PAIR}) {
      if (pairs.size() > ROLE_MAX_PAIRS) {
        pairs.remove_if([&](const int i) { return chains[i].length() < share * longest; });
      }
    }
  }
  if (pairs.is_empty() || pairs.size() > ROLE_MAX_PAIRS) {
    return false;
  }
  /* Pairs that do not reach the ground are tested for being flat sheets (wings). */
  Vector<int> legless;
  const float ground = ground_z.value_or(-1e9f);
  for (const int i : pairs) {
    const Chain &c = chains[i];
    float zmin = 1e30f;
    for (const float3 &p : c.pts) {
      zmin = std::min(zmin, p.z);
    }
    if (std::min(zmin, c.pts.last().z) - ground > std::max(0.06f * size, 2.0f * mean_of(c.rad))) {
      legless.append(i);
    }
  }
  Vector<bool> flat(chains.size(), false);
  if (!legless.is_empty()) {
    flat = flat_chains(chains, V, legless);
  }
  for (const int i : pairs) {
    const Chain &c = chains[i];
    float zmin = 1e30f;
    for (const float3 &p : c.pts) {
      zmin = std::min(zmin, p.z);
    }
    const float tip_h = std::min(zmin, c.pts.last().z) - ground;
    const float rm = mean_of(c.rad);
    if (ground_z.has_value() && tip_h <= std::max(0.06f * size, 2.0f * rm)) {
      chains[i].role = "leg";
    }
    else if (flat[i]) {
      chains[i].role = "wing";
    }
    else {
      chains[i].role = "arm";
    }
  }
  /* BFA - a pair that hangs on another MIDDLE chain than the main one (the hind legs of a pig hang
   * on its tail chain, the centre line there runs through the body) and reaches the ground is a
   * leg too (#7373, review 10 D8): the roles looked only at the pairs on the main chain, so the
   * legs of such a body stayed `limb.X`, and what was named instead was an ear. A pair that does
   * not reach the ground keeps its name. */
  for (const int i : chains.index_range()) {
    const Chain &c = chains[i];
    if (!ground_z.has_value() || i == 0 || c.pairs < 0 || c.side != 'L' || c.parent <= 0 ||
        !c.role.empty() || chains[c.parent].side != 0)
    {
      continue;
    }
    float zmin = 1e30f;
    for (const float3 &p : c.pts) {
      zmin = std::min(zmin, p.z);
    }
    if (zmin - ground <= std::max(0.06f * size, 2.0f * mean_of(c.rad))) {
      chains[i].role = "leg";
    }
  }
  const int last0 = std::max<int>(chains[trunk].pts.size() - 1, 1);
  for (const int i : chains.index_range()) {
    Chain &c = chains[i];
    if (i > 0 && i != trunk && c.parent == trunk && c.pairs < 0 && c.pts.size() > 1) {
      bool in_plane = true;
      for (const float3 &p : c.pts) {
        in_plane &= std::abs(p.x - x0) <= tol;
      }
      if (!in_plane) {
        continue;
      }
      /* A midline chain that climbs (the giraffe's neck) is a neck; one that hangs on the far
       * half of the main chain (toward the head, which the main chain ends in) is a snout; any
       * other a tail. */
      if (c.pts.last().z - c.pts[0].z > 0.6f * c.length()) {
        c.role = "neck";
      }
      else {
        c.role = c.attach_joint > 0.5f * float(last0) ? "snout" : "tail";
      }
    }
  }
  for (const int i : chains.index_range()) {
    if (!chains[i].role.empty() && chains[i].pairs >= 0) {
      chains[chains[i].pairs].role = chains[i].role;
    }
  }
  if (trunk == 0) {
    fix_head_and_tail(chains, last0);
  }
  else {
    chains[0].role = "tail";
  }
  chains[trunk].role = "spine";
  return true;
}

void name_chains(Vector<Chain> &chains, const std::string &prefix, const bool has_roles)
{
  int letter = 0;
  Vector<bool> done(chains.size(), false);
  std::map<std::string, int> used;
  /* BFA - `tail` when the spine is another chain, see #ROLE_TRUNK_LONGER. */
  const bool main_is_stub = has_roles && chains[0].role == "tail";
  chains[0].name = prefix + (main_is_stub ? "tail" : has_roles ? "spine" : "main");
  if (main_is_stub) {
    used["tail"] = 1;
  }
  for (Chain &c : chains) {
    c.head_last = has_roles && c.role == "spine" && c.pts.size() - 1 >= 3 && c.tail_from < 0;
  }
  if (has_roles && chains[0].tail_from >= 0) {
    /* The main chain's far end is named `tail.001` ... (#make_bones): another midline chain with
     * the role tail becomes `tail.B`, else two bones had the same name and the armature renamed
     * one, which lost its vertex group (T-rex, Detail 0.9, Variation 4). */
    used["tail"] = 1;
  }
  for (const int i : chains.index_range()) {
    Chain &ch = chains[i];
    if (i == 0 || done[i]) {
      continue;
    }
    const std::string let = letters(letter);
    letter++;
    if (!ch.name_override.empty()) {
      ch.name = prefix + ch.name_override;
      continue;
    }
    std::string base;
    if (has_roles && !ch.role.empty()) {
      int &n = used[ch.role];
      base = prefix + ch.role + (n == 0 ? "" : "." + letters(n));
      n++;
    }
    else {
      base = prefix + "limb." + let;
    }
    ch.name = base;
    if (ch.pairs >= 0 && !done[ch.pairs]) {
      chains[ch.pairs].name = base;
      done[ch.pairs] = true;
    }
    done[i] = true;
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Bones
 * \{ */

/**
 * BFA - hands round 2 (review 8, design question): the stub of a branching base used to span from
 * the ground (or the root position) to the junction of the chains, 115 of 281 stubs longer than
 * 10 % of the size (a standing figure from the ground to the pelvis 52 %, a head without a neck
 * through its lower half 72 %). The stub is non-deforming, so that region had no deform bone of
 * its own. A stub longer than #ROOT_STUB_SPLIT_MIN is now a short handle at the root position
 * (#ROOT_HANDLE_MIN to #ROOT_HANDLE_MAX of the size, the thickness of the first bone in between).
 * What happens with the rest of the segment depends on where it lies (review 9, D2): when it lies
 * INSIDE the shape (the head without a neck: the segment is the lower half of the head) it is a
 * normal deform bone, the first bone of the main chain, connected to the handle; the limbs that
 * left the junction hang on the bone that ends there. When it lies in the AIR (a standing figure:
 * from the floor to the pelvis between the legs) a deform bone there would be a pole that takes
 * weight from the crotch, the belly and the inner feet (legs turned 40 degrees: edge stretch of
 * two of nine bodies worse). There the first body bone starts at the junction and hangs on the
 * handle without being connected (a dashed parent line, as Rigify and Mixamo do), and no bone
 * runs through the air.
 */
constexpr float ROOT_STUB_SPLIT_MIN = 0.10f;
/** Share of the stub segment (nine samples) that must lie inside the mesh to get a deform bone.
 * Measured on the 122 long stubs of the 281 units: 39 lie at 0.6 or more inside (head without a
 * neck 0.56 to 1.00, cow head 1.00), 59 below 0.3 (every standing biped and quadruped); the legs
 * pose test of review 9 is worst for the dino at 0.67 and the punk at 0.22. */
constexpr float ROOT_STUB_INSIDE_MIN = 0.75f;
constexpr float ROOT_HANDLE_MIN = 0.01f, ROOT_HANDLE_MAX = 0.05f;

PieceBones make_bones(const Vector<Chain> &chains,
                      const bool root_stub,
                      const std::string &prefix,
                      const std::optional<float> ground_z,
                      const int piece_index,
                      JointIds &joints,
                      const float size,
                      FunctionRef<float(const float3 &, const float3 &)> segment_inside_share)
{
  PieceBones out;
  Vector<BoneSpec> &bones = out.bones;
  Vector<int> first_of_chain(chains.size(), -1);
  Vector<int> parent_bone(chains.size(), -1);
  auto joint = [&](const int ci, const int k) {
    const int nid = chains[ci].jn[k];
    std::array<int, 4> key = nid >= 0 ? std::array<int, 4>{piece_index, 0, nid, 0} :
                                        std::array<int, 4>{piece_index, 1, ci, k};
    auto it = joints.find(key);
    if (it == joints.end()) {
      it = joints.emplace(key, int(joints.size())).first;
    }
    return it->second;
  };
  /* The bone that carries the chains at the junction: the stub, or the deform bone after the
   * handle when the stub was split. */
  int trunk_idx = -1;
  int name_shift = 0;
  bool handle_in_air = false;
  if (root_stub) {
    const Chain &c0 = chains[0];
    const float3 p_root = c0.pts[0];
    float3 head;
    if (ground_z.has_value() && p_root.z - *ground_z > 1.0f * std::max(c0.rad[0], 1e-9f)) {
      head = float3(p_root.x, p_root.y, *ground_z);
    }
    else {
      const float3 d = c0.pts[1] - c0.pts[0];
      const float n = math::length(d);
      head = p_root - (n > 0.0f ? d / n : float3(0, 0, 1)) * std::max(c0.rad[0], 1e-6f);
    }
    trunk_idx = 0;
    const float full = math::distance(head, p_root);
    const float handle = std::clamp(c0.rad[0], ROOT_HANDLE_MIN * size, ROOT_HANDLE_MAX * size);
    const bool long_stub = size > 0.0f && full > ROOT_STUB_SPLIT_MIN * size &&
                           full > 2.0f * handle;
    /* The share is only asked for a long stub (nine mesh queries). Without a function the segment
     * counts as air (no deform pole). */
    const bool split = long_stub && segment_inside_share &&
                       segment_inside_share(head, p_root) >= ROOT_STUB_INSIDE_MIN;
    /* A long stub in the air: the handle only, the body hangs on it without a connection. */
    handle_in_air = long_stub && !split;
    BoneSpec b;
    b.name = prefix + "root";
    b.head = head;
    b.tail = long_stub ? head + (p_root - head) * (handle / full) : p_root;
    b.radius_head = b.radius_tail = c0.rad[0];
    b.weight_radius_head = c0.rad[0];
    b.parent = -1;
    b.connect = false;
    b.joint_head =
        joints.emplace(std::array<int, 4>{piece_index, 2, 0, 0}, int(joints.size())).first->second;
    b.joint_tail = long_stub ?
                       joints.emplace(std::array<int, 4>{piece_index, 2, 1, 0}, int(joints.size()))
                           .first->second :
                       joint(0, 0);
    const float3 handle_tail = b.tail;
    const int handle_joint = b.joint_tail;
    bones.append(std::move(b));
    out.chain.append(-1);
    out.side.append(0);
    if (split) {
      /* The rest of the segment: a deform bone of the main chain, connected to the handle. The
       * bones of chain 0 are numbered after it. */
      BoneSpec t;
      t.name = c0.name + ".001" + (c0.side ? std::string(".") + c0.side : std::string());
      t.head = handle_tail;
      t.tail = p_root;
      t.radius_head = t.radius_tail = t.weight_radius_head = c0.rad[0];
      t.parent = 0;
      t.connect = true;
      t.joint_head = handle_joint;
      t.joint_tail = joint(0, 0);
      bones.append(std::move(t));
      out.chain.append(0);
      out.side.append(c0.side);
      trunk_idx = 1;
      name_shift = 1;
    }
  }
  for (const int ci : chains.index_range()) {
    const Chain &ch = chains[ci];
    const int nb = ch.pts.size() - 1;
    for (int k = 0; k < nb; k++) {
      char num[16];
      std::string name;
      /* BFA - the first bone of the main chain used to be called "root" when the rig had no stub.
       * Every rig now gets a root bone of its own that carries no part of the shape (see
       * #ensure_root_bone in the pipeline), so the body bones are always named after their chain.
       */
      std::snprintf(num, sizeof(num), ".%03d", k + 1 + (ci == 0 ? name_shift : 0));
      name = ch.name + num + (ch.side ? std::string(".") + ch.side : std::string());
      if (k == nb - 1 && ch.head_last) {
        name = prefix + "head";
      }
      if (ci == 0 && ch.tail_from >= 0 && k >= ch.tail_from) {
        std::snprintf(num, sizeof(num), ".%03d", k - ch.tail_from + 1);
        name = prefix + "tail" + num;
      }
      int jh = joint(ci, k);
      int par;
      bool conn;
      if (k == 0) {
        if (ci == 0) {
          par = root_stub ? (handle_in_air ? 0 : trunk_idx) : -1;
          conn = root_stub && !handle_in_air;
        }
        else {
          const int e = ch.attach_joint;
          if (e >= 0) {
            jh = joint(ch.parent, e);
          }
          if ((ch.link_mode == LinkMode::Offset || chains[ch.parent].even) &&
              first_of_chain[ch.parent] >= 0)
          {
            /* The limb starts at the surface of its parent's volume. Parent link = the nearest
             * bone of the parent chain, NOT connected, so the joint (hip, shoulder) stays where
             * the limb leaves the body and the body bone carries the limb rigidly. A mirror pair
             * uses the same parent bone. */
            const int pf = first_of_chain[ch.parent];
            const int npb = chains[ch.parent].pts.size() - 1;
            const int partner = ch.pairs;
            if (partner >= 0 && parent_bone[partner] >= 0 && chains[partner].parent == ch.parent) {
              par = parent_bone[partner];
            }
            else {
              /* The bones next to the attach joint e: the one ending there and the one starting
               * there; the nearer one to the limb's first joint carries the limb. */
              Vector<int> cand;
              if (e == 0 && ch.parent == 0 && trunk_idx >= 0) {
                cand.append(trunk_idx); /* the stub bone ends at the root joint */
              }
              for (const int kk : {e - 1, e}) {
                if (0 <= kk && kk < npb) {
                  cand.append(pf + kk);
                }
              }
              if (cand.is_empty()) {
                cand.append(pf);
              }
              const float3 q = ch.pts[0];
              int best = cand[0];
              float bd = 1e30f;
              for (const int bi : cand) {
                const float3 a_ = bones[bi].head, b_ = bones[bi].tail;
                const float3 ab = b_ - a_;
                const float t_ = std::min(
                    1.0f,
                    std::max(0.0f, math::dot(q - a_, ab) / std::max(math::dot(ab, ab), 1e-18f)));
                /* The bone ending at the joint wins unless the other is nearer by half a radius
                 * (octopus: arms on the bone below the hub, not on the long head bone). */
                const float dd = math::distance(q, a_ + ab * t_) -
                                 0.5f * ch.rad[0] * float(bi == cand[0]);
                if (dd < bd) {
                  best = bi;
                  bd = dd;
                }
              }
              par = best;
            }
            parent_bone[ci] = par;
            /* Connected only when it starts exactly at the tail of that bone (a head on top of
             * the spine); OFFSET limbs are never connected. */
            conn = ch.link_mode != LinkMode::Offset &&
                   math::distance(ch.pts[0], bones[par].tail) < 1e-7f;
          }
          else if (e >= 1 && first_of_chain[ch.parent] >= 0) {
            par = first_of_chain[ch.parent] + (e - 1);
            conn = true;
          }
          else {
            par = root_stub ? (handle_in_air ? 0 : trunk_idx) : -1;
            conn = root_stub && !handle_in_air;
          }
        }
      }
      else {
        par = bones.size() - 1;
        conn = true;
      }
      if (k == 0) {
        first_of_chain[ci] = bones.size();
      }
      BoneSpec b;
      b.name = name;
      b.head = ch.pts[k];
      b.tail = ch.pts[k + 1];
      b.radius_head = ch.rad[k];
      b.radius_tail = ch.rad[k + 1];
      /* The first bone of a child chain starts at the parent's node, where the inside radius is
       * the PARENT's (thick). Its capsule must not swallow the parent's body: it starts with its
       * own thickness. */
      b.weight_radius_head = (k == 0 && ci > 0) ? std::min(ch.rad[k], ch.rad[k + 1]) : ch.rad[k];
      b.parent = par;
      b.connect = conn;
      b.joint_head = jh;
      b.joint_tail = joint(ci, k + 1);
      bones.append(std::move(b));
      out.chain.append(ci);
      out.side.append(ch.side);
    }
  }
  return out;
}

/** \} */

}  // namespace blender::ed::armature::from_mesh
