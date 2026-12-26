/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7301): the mirror plane of the shape and a symmetric centre line.
 * C++ port of `symmetry.py` (round 3 after the review).
 *
 * - #find_plane: the candidate planes (normals and offsets) are listed in the #7373 note below.
 *   The best plane is refined on a grid; the share of surface samples whose mirror image lies on
 *   the surface (within the tolerance) says whether the shape is symmetric. The user's origin is
 *   never moved.
 * - #Frame: everything after this file runs in a frame turned about Z so that the plane is
 *   `x = d`; the pipeline turns the bones back at the end.
 * - #symmetrize_graph: the centre line is made exactly symmetric BEFORE tree, chains and bones
 *   exist. What belongs to the middle (spine, head, snout, tail) is put on the plane, the better
 *   half is mirrored. Refuses (graph untouched, the plain path runs) when the mesh does not
 *   support the mirrored half.
 *
 * BFA - symmetry decided from the shape (#7373), the design in short:
 * 1. #find_plane decides from the mesh, before any bone. Candidate normals: local X and world X
 *    (the preferred left-right axis), and only when X does not qualify their horizontal
 *    perpendicular Y (a character that faces along X). Offsets: origin, box middle, centre of
 *    area, refined to the middle of the plateau of the best share. A plane qualifies at the
 *    strict tolerance (share 0.95 within 1.2 % of the size) or, for hand-modelled meshes, at
 *    #SYMMETRY_LOOSE x the tolerance (share 0.93). A second plane (a table, a star) is ignored:
 *    X wins. A posed character is not symmetric, no plane qualifies, the rig is plain.
 * 2. #symmetrize_graph makes the centre line exactly symmetric: the better half is mirrored; if
 *    that half is not supported by the mesh, the other half is tried; nodes taken for middle
 *    nodes that fall outside the mesh on the plane are demoted to side nodes; an edge across the
 *    plane (a crossbar) becomes a node on the plane; pieces that fell apart are joined again.
 * 3. After the chains exist (`from_mesh_chains.cc`, #enforce_chain_symmetry) the chains are made
 *    to follow: middle chains on the plane, every side chain an exact twin on the same joint.
 * Invariant: the tolerance of the plane (strict or loose) is the one the later steps use.
 *
 * Differences to Python: the random samples come from a seeded #RandomNumberGenerator, not from
 * numpy, so the exact sample points differ (the plane offset can differ in the last digits; the
 * accept/refuse decision and the half choice do not depend on them on the test shapes).
 */

#include <algorithm>
#include <cmath>
#include <limits>

#include "BLI_map.hh"
#include "BLI_math_vector.hh"
#include "BLI_rand.hh"
#include "BLI_set.hh"

#include "from_mesh_intern.hh"
#include "from_mesh_rig.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/* Constants of `symmetry.py`, each with the reason it has this value. */

/** A node is on the plane when nearer than max(tolerance, this x its inside radius): its mirror
 * ball overlaps its own ball (a thick body node a little off the plane is a body node). */
constexpr float MID_RADIUS = 1.0f;
/** A leaf branch is a middle part (snout) when this share of the segment from its tip to the
 * mirror image of the tip lies inside the mesh ... */
constexpr float LEAF_INSIDE = 0.85f;
/** ... and its tip is nearer to the plane than this x the inside radius of its junction (a snout
 * stays inside the head; a duck's wing lies on the body surface). */
constexpr float LEAF_REACH = 0.5f;
/** Share (by radius) of the mirrored and moved nodes that must lie inside the mesh or near its
 * surface (within #SUPPORT_NEAR x their radius), else no symmetric centre line. */
constexpr float SUPPORT_MIN = 0.85f;
constexpr float SUPPORT_NEAR = 0.35f;
/** BFA - review 20 (#7373): a node is matched by the other half when a node lies within this x its
 * inside radius of its mirror place (a limb that is only on one side is many radii away). */
constexpr float PREFER_NEAR = 2.0f;
/** ... or within this x the plane tolerance (the two halves of the centre line are not exact
 * mirrors near the body, and finger tips end in thin, uneven points). */
constexpr float PREFER_TOL = 8.0f;
/** A centre line with more nodes than this is not joined node by node (quadratic search). */
constexpr int JOIN_NODES_MAX = 4000;
/** |normal z| above this: the plane is not vertical and not used. */
constexpr float TILT_MAX = 0.05f;

static Vector<int> sample_indices(const int n, const int wanted, RandomNumberGenerator &rng)
{
  Vector<int> out;
  const int k = std::min(n, wanted);
  if (k >= n) {
    for (int i = 0; i < n; i++) {
      out.append(i);
    }
    return out;
  }
  Set<int> seen;
  while (out.size() < k) {
    const int i = int(rng.get_uint32() % uint32_t(n));
    if (seen.add(i)) {
      out.append(i);
    }
  }
  return out;
}

/** Distance of the mirror image of the points to the surface, per point. */
static Vector<float> mirror_dist(
    const SurfaceBVH &bvh, Span<float3> V, Span<int> idx, const float3 &n, const float d)
{
  Vector<float> out(idx.size());
  threading::parallel_for(idx.index_range(), 64, [&](const IndexRange range) {
    for (const int k : range) {
      const float3 &p = V[idx[k]];
      const float3 q = p - 2.0f * (math::dot(p, n) - d) * n;
      const SurfaceBVH::Nearest hit = bvh.nearest(q);
      out[k] = hit.tri >= 0 ? hit.distance : 1e30f;
    }
  });
  return out;
}

static float capped_mean(Span<float> e, const float cap)
{
  double sum = 0.0;
  for (const float v : e) {
    sum += std::min(v, cap);
  }
  return float(sum / double(std::max<int64_t>(e.size(), 1)));
}

static float share_within(Span<float> e, const float tol)
{
  int count = 0;
  for (const float v : e) {
    count += v <= tol;
  }
  return float(count) / float(std::max<int64_t>(e.size(), 1));
}

struct InsideResult {
  bool inside;
  float distance;
};

/** Inside = behind the face normal of the nearest triangle. */
static InsideResult is_inside(const TriMeshRef &mesh, const SurfaceBVH &bvh, const float3 &q)
{
  const SurfaceBVH::Nearest hit = bvh.nearest(q);
  if (hit.tri < 0) {
    return {false, 0.0f};
  }
  const int3 t = mesh.tris[hit.tri];
  const float3 a = mesh.positions[t.x], b = mesh.positions[t.y], c = mesh.positions[t.z];
  const float3 n = math::cross(b - a, c - a);
  return {math::dot(q - hit.point, n) < 0.0f, hit.distance};
}

static float segment_inside(const TriMeshRef &mesh,
                            const SurfaceBVH &bvh,
                            const float3 &p,
                            const float x0)
{
  const float3 q(2.0f * x0 - p.x, p.y, p.z);
  constexpr int k = 9;
  int ok = 0;
  for (int i = 0; i < k; i++) {
    const float t = 0.1f + 0.8f * float(i) / float(k - 1);
    ok += is_inside(mesh, bvh, p + (q - p) * t).inside;
  }
  return float(ok) / float(k);
}

}  // namespace

Vector<MirrorPlane> find_planes(const TriMeshRef &mesh,
                                const SurfaceBVH &bvh,
                                const float diag,
                                const float tol,
                                Span<PlaneCandidate> candidates)
{
  /* Sample counts: the share is a binomial estimate, its standard error at 0.95 is 0.0044 for 2500
   * samples (the accept decision, 0.93 to 0.95 limits), 0.0082 for 700 (only the cost of the
   * offset candidates is read there) and 0.0097 for 500 (the refinement grid, a smooth cost). */
  constexpr int samples = 2500, coarse = 700;
  const Span<float3> V = mesh.positions;
  RandomNumberGenerator rng(3);

  /* BFA - the plane of a hand-modelled character can be the Y plane of the object (it faces along
   * X), and its centre of area is a better offset than the origin for a mesh that was moved: every
   * candidate normal is tried as X (the preferred left-right axis: Blender's X-Mirror and the
   * .L/.R names use X of the armature, which is turned to the plane's normal anyway) and as Y
   * (its horizontal perpendicular). Offsets: the origin, the middle of the box, the centre of
   * area. */
  struct Cand {
    float3 n;
    PlaneNormalSource source;
    bool secondary;
    float offsets[3];
  };
  /* Centre of area, for the third offset. */
  float3 area_centre(0.0f);
  {
    double sum[3] = {0, 0, 0}, total = 0.0;
    for (const int3 &t : mesh.tris) {
      const float3 a = V[t.x], b = V[t.y], c = V[t.z];
      const double area = 0.5 * double(math::length(math::cross(b - a, c - a)));
      const float3 m = (a + b + c) / 3.0f;
      sum[0] += area * double(m.x);
      sum[1] += area * double(m.y);
      sum[2] += area * double(m.z);
      total += area;
    }
    if (total > 0.0) {
      area_centre = float3(float(sum[0] / total), float(sum[1] / total), float(sum[2] / total));
    }
  }
  Vector<Cand> cands;
  for (int pass = 0; pass < 2; pass++) {
    for (const PlaneCandidate &pc : candidates) {
      if (std::abs(pc.normal.z) > TILT_MAX) {
        continue;
      }
      float3 n(pc.normal.x, pc.normal.y, 0.0f);
      n = math::normalize(n);
      if (pass == 1) {
        n = float3(-n.y, n.x, 0.0f);
      }
      bool duplicate = false;
      for (const Cand &c : cands) {
        duplicate |= std::abs(math::dot(n, c.n)) > 0.9999f;
      }
      if (duplicate) {
        continue;
      }
      float lo = 1e30f, hi = -1e30f;
      for (const float3 &p : V) {
        const float proj = math::dot(p, n);
        lo = std::min(lo, proj);
        hi = std::max(hi, proj);
      }
      Cand c;
      c.n = n;
      c.source = pass == 0                              ? pc.source :
                 pc.source == PlaneNormalSource::LocalX ? PlaneNormalSource::LocalY :
                                                          PlaneNormalSource::WorldY;
      c.secondary = pass == 1;
      c.offsets[0] = math::dot(pc.origin, n);
      c.offsets[1] = 0.5f * (lo + hi);
      c.offsets[2] = math::dot(area_centre, n);
      cands.append(std::move(c));
    }
  }
  if (cands.is_empty()) {
    return {};
  }
  const Vector<int> sel = sample_indices(V.size(), coarse, rng);
  const Vector<int> sel2 = sample_indices(V.size(), 500, rng);
  const Vector<int> sel3 = sample_indices(V.size(), samples, rng);

  /* The best plane of each class (X first, Y second): offset by cost, then refined. */
  struct Best {
    bool found = false;
    float cost = 1e30f;
    float3 n = float3(1, 0, 0);
    float d = 0.0f;
    PlaneNormalSource normal = PlaneNormalSource::WorldX;
    PlaneOffsetSource offset = PlaneOffsetSource::Origin;
    float share_tol = 0.0f, share_loose = 0.0f;
  } best[2];
  for (int klass = 0; klass < 2; klass++) {
    Best &bs = best[klass];
    Vector<std::pair<float3, float>> seen;
    for (const Cand &c : cands) {
      if (c.secondary != (klass == 1)) {
        continue;
      }
      for (int o = 0; o < 3; o++) {
        const float d = c.offsets[o];
        bool dup = false;
        for (const auto &s : seen) {
          dup |= std::abs(d - s.second) < 1e-4f && std::abs(math::dot(c.n, s.first)) > 0.9999f;
        }
        if (dup) {
          continue; /* Origin on the box middle: one test. */
        }
        seen.append({c.n, d});
        const float cost = capped_mean(mirror_dist(bvh, V, sel, c.n, d), 3.0f * tol);
        if (cost < bs.cost) {
          bs.found = true;
          bs.cost = cost;
          bs.n = c.n;
          bs.d = d;
          bs.normal = c.source;
          bs.offset = o == 0 ? PlaneOffsetSource::Origin :
                      o == 1 ? PlaneOffsetSource::BoxMiddle :
                               PlaneOffsetSource::AreaCentre;
        }
      }
    }
    if (!bs.found) {
      continue;
    }
    /* A plane whose share at the loose tolerance is below this before refining is not a plane of
     * this shape: of the 552 class searches of the 281 units 251 stop here (all below 0.697), and
     * the 37 that pass with 0.70 to 0.80 all end below the loose limit 0.93 after refining. */
    if (share_within(mirror_dist(bvh, V, sel, bs.n, bs.d), SYMMETRY_LOOSE * tol) < 0.7f) {
      bs.found = false;
      continue;
    }
    /* Refine the offset: two passes on a grid, cost = mean of the mirror distance capped at 3
     * tolerances (smooth, unlike the share). */
    /* Spans of the two refinement passes, as shares of the size. Over the 218 X and 83 Y searches
     * that were refined, the offset after the first pass lies within 0.010 of the starting offset
     * (95 %; largest 0.030, the edge of the grid, a Y plane) and after the second within 0.012
     * (largest 0.034): the first grid reaches 0.03 around the start, the second 0.004 around the
     * result of the first. */
    const float spans[2] = {0.03f * diag, 0.004f * diag};
    const int steps[2] = {13, 9};
    for (int pass = 0; pass < 2; pass++) {
      float best_c = 1e30f, best_x = bs.d;
      for (int i = 0; i < steps[pass]; i++) {
        const float x = bs.d +
                        (-spans[pass] + 2.0f * spans[pass] * float(i) / float(steps[pass] - 1));
        const float cost = capped_mean(mirror_dist(bvh, V, sel2, bs.n, x), 3.0f * tol);
        if (cost < best_c) {
          best_c = cost;
          best_x = x;
        }
      }
      bs.d = best_x;
    }
    /* BFA - the cost above is a smooth stand-in; the decision is a share, so the last pass looks
     * for the offset with the best share at the loose tolerance (hand-modelled meshes: the robot's
     * share was 0.93 at the offset of the smooth cost and 0.97 at the best offset). */
    {
      /* The best offsets form a plateau (a symmetric shape has the share 1 over a range): the
       * middle of the plateau is taken, not its first step. The scan covers 0.006 of the size on
       * each side: of the 301 refined planes the plateau middle moved the offset by at most 0.006
       * (95 %: 0.0053); 162 had all nine steps on the plateau, 46 only two (a sharp optimum). A
       * step is on the plateau within 0.004 of the best share (two of the 500 samples). */
      float shares[9], x_of[9], best_share = -1.0f;
      for (int i = 0; i < 9; i++) {
        x_of[i] = bs.d + (-0.006f + 0.012f * float(i) / 8.0f) * diag;
        shares[i] = share_within(mirror_dist(bvh, V, sel2, bs.n, x_of[i]), SYMMETRY_LOOSE * tol);
        best_share = std::max(best_share, shares[i]);
      }
      double sum = 0.0;
      int count = 0;
      for (int i = 0; i < 9; i++) {
        if (shares[i] >= best_share - 0.004f) {
          sum += double(x_of[i]);
          count++;
        }
      }
      bs.d = float(sum / double(std::max(count, 1)));
    }
    const Vector<float> e = mirror_dist(bvh, V, sel3, bs.n, bs.d);
    bs.share_tol = share_within(e, tol);
    bs.share_loose = share_within(e, SYMMETRY_LOOSE * tol);
  }
  /* BFA - both classes are kept when both qualify: which of them is the left-right plane of the
   * shape is decided by the rig each one gives (#7373, review 10 D4), because a smooth body that
   * is front-to-back symmetric too (a metaball character, a posed one) qualifies for both. X comes
   * first: it wins unless its rig has no side limbs and the other one has. Only planes that
   * qualify are returned, so a plane that exists is a plane to use. */
  Vector<MirrorPlane> planes;
  for (const Best &b : best) {
    if (!(b.found &&
          (b.share_tol >= SYMMETRY_SHARE_MIN || b.share_loose >= SYMMETRY_LOOSE_SHARE_MIN)))
    {
      continue;
    }
    MirrorPlane plane;
    plane.normal = b.n;
    plane.d = b.d;
    plane.loose = b.share_tol < SYMMETRY_SHARE_MIN;
    plane.share = plane.loose ? b.share_loose : b.share_tol;
    plane.tolerance = plane.loose ? SYMMETRY_LOOSE * tol : tol;
    plane.normal_source = b.normal;
    plane.offset_source = b.offset;
    planes.append(plane);
  }
  return planes;
}

float segment_inside_share(const TriMeshRef &mesh,
                           const SurfaceBVH &bvh,
                           const float3 &a,
                           const float3 &b)
{
  constexpr int samples = 9;
  int inside = 0;
  for (int i = 0; i < samples; i++) {
    const float t = (float(i) + 0.5f) / float(samples);
    inside += is_inside(mesh, bvh, a + (b - a) * t).inside;
  }
  return float(inside) / float(samples);
}

float support_share(const TriMeshRef &mesh,
                    const SurfaceBVH &bvh,
                    Span<float3> points,
                    Span<float> radii)
{
  double good = 0.0, total = 0.0;
  for (const int i : points.index_range()) {
    const float r = std::max(i < radii.size() ? radii[i] : 0.0f, 1e-9f);
    const InsideResult a = is_inside(mesh, bvh, points[i]);
    total += r;
    if (a.inside || a.distance <= SUPPORT_NEAR * r) {
      good += r;
    }
  }
  return total > 0.0 ? float(good / total) : 0.0f;
}

/* BFA - the final check of a symmetric rig (#7373, review 10). Every rule is one a mirrored rig
 * needs for X-Mirror and pose mirroring to work, and each was seen broken on a real unit:
 * bones on top of each other (the ray's tail, 8 of 281 units), twins hung on the other side
 * (a goblin's limb on the left arm), twins without an exact twin (Blob, Max Bones). */

/** Both ends of two twin bones equal within this share of the size (the pipeline mirrors in float:
 * the largest error seen in 600 fuzz runs was 5.2e-5 of the size). */
constexpr float TWIN_TOLERANCE = TWIN_BONE_FLOOR;

static bool is_side_name(const std::string &name, char &side)
{
  const int64_t n = name.size();
  if (n < 3 || name[n - 2] != '.' || (name[n - 1] != 'L' && name[n - 1] != 'R')) {
    return false;
  }
  side = name[n - 1];
  return true;
}

SymmetryViolations symmetry_violations(const RigResult &rig, const float size)
{
  SymmetryViolations out;
  const Span<BoneSpec> bones = rig.bones;
  const int n = int(bones.size());
  const float3 nrm = rig.plane_normal;
  auto signed_dist = [&](const float3 &p) { return math::dot(p, nrm) - rig.plane_d; };
  auto mirror = [&](const float3 &p) { return p - 2.0f * signed_dist(p) * nrm; };
  const float tol = TWIN_TOLERANCE * size;
  const float band = SYMMETRY_PLANE_BAND * size;
  /* A connected bone starts at the tail of its parent whatever its head says (the armature does
   * the same when it is built); the rules look at the bones as they will be. */
  Vector<float3> head(n);
  for (int i = 0; i < n; i++) {
    head[i] = (bones[i].connect && bones[i].parent >= 0) ? bones[bones[i].parent].tail :
                                                           bones[i].head;
  }
  Map<std::string, int> index_of;
  for (int i = 0; i < n; i++) {
    index_of.add_overwrite(bones[i].name, i);
  }
  auto twin_index = [&](const int i) {
    std::string t = bones[i].name;
    t.back() = t.back() == 'L' ? 'R' : 'L';
    return index_of.lookup_default(t, -1);
  };
  /* Two deform bones on top of each other: the same direction, head and tail each within a tenth
   * of the shorter bone (but at least the twin tolerance): bones of a few thousandths of the size
   * that zigzag in place are different bones, not duplicates. */
  /* The pieces of a multi-piece rig (names `A.`, `B.`, ...) can overlap each other where the mesh
   * does: only bones of the same piece are compared. */
  auto piece_of = [&](const std::string &name) {
    const size_t dot = name.find('.');
    if (dot == std::string::npos || dot == 0) {
      return std::string();
    }
    for (size_t k = 0; k < dot; k++) {
      if (name[k] < 'A' || name[k] > 'Z') {
        return std::string();
      }
    }
    return name.substr(0, dot);
  };
  Vector<std::string> piece(n);
  for (int i = 0; i < n; i++) {
    piece[i] = piece_of(bones[i].name);
  }
  for (int i = 0; i < n; i++) {
    if (bones[i].no_deform) {
      continue;
    }
    const float li = math::distance(head[i], bones[i].tail);
    for (int j = i + 1; j < n; j++) {
      if (bones[j].no_deform || piece[i] != piece[j]) {
        continue;
      }
      /* The bones of one recognized hand are a template: the `hand` bone and a palm bone can run
       * along each other (Detail High, a heavy male body: palm.02 on hand), which is no pair of
       * twins and no reason to give up the rig. */
      auto hand_bone = [&](const int k) {
        return bones[k].group == BoneGroup::LeftHand || bones[k].group == BoneGroup::RightHand;
      };
      if (hand_bone(i) && hand_bone(j)) {
        continue;
      }
      const float lim = std::max(tol, 0.1f * std::min(li, math::distance(head[j], bones[j].tail)));
      if (math::distance(head[i], head[j]) <= lim &&
          math::distance(bones[i].tail, bones[j].tail) <= lim)
      {
        out.duplicates++;
      }
    }
  }
  for (int i = 0; i < n; i++) {
    const BoneSpec &b = bones[i];
    char side = 0;
    if (!is_side_name(b.name, side)) {
      if (!b.no_deform &&
          (std::abs(signed_dist(head[i])) > tol || std::abs(signed_dist(b.tail)) > tol))
      {
        out.middle_off_plane++;
      }
      char parent_side = 0;
      if (b.parent >= 0 && is_side_name(bones[b.parent].name, parent_side)) {
        out.middle_on_side++;
      }
      continue;
    }
    if (std::abs(signed_dist(head[i])) <= band && std::abs(signed_dist(b.tail)) <= band) {
      out.side_on_plane++;
    }
    const int t = twin_index(i);
    if (t < 0 || math::distance(mirror(head[i]), head[t]) > tol ||
        math::distance(mirror(b.tail), bones[t].tail) > tol)
    {
      out.no_twin++;
      continue;
    }
    char parent_side = 0;
    const bool side_parent = b.parent >= 0 && is_side_name(bones[b.parent].name, parent_side);
    if (side_parent && parent_side != side) {
      out.cross_parent++;
    }
    if (side == 'L') {
      /* The twins' parents: twins of each other, or the same middle bone (or both none). */
      const int pa = b.parent, pb = bones[t].parent;
      bool ok;
      if (pa < 0 || pb < 0) {
        ok = pa == pb;
      }
      else {
        char sa = 0, sb = 0;
        const bool a_side = is_side_name(bones[pa].name, sa);
        const bool b_side = is_side_name(bones[pb].name, sb);
        ok = a_side || b_side ? (a_side && b_side && twin_index(pa) == pb) : pa == pb;
      }
      out.twin_parent += !ok;
    }
  }
  return out;
}

Frame::Frame(const float3 &normal)
{
  theta = std::atan2(normal.y, normal.x);
  if (std::abs(theta) > 1e-12f) {
    c = std::cos(-theta);
    s = std::sin(-theta);
  }
}

float3 Frame::to_frame(const float3 &p) const
{
  return float3(c * p.x - s * p.y, s * p.x + c * p.y, p.z);
}

float3 Frame::to_world(const float3 &p) const
{
  return float3(c * p.x + s * p.y, -s * p.x + c * p.y, p.z);
}

namespace {

/** The centre line made symmetric from the half `H` (+1 or -1: the side of the plane that is
 * kept; the other side is the mirror image). `side` is -1, 0 (on the plane) or +1 per node.
 * Replaces `g` and returns true when the mirrored half is supported by the mesh and the centre
 * line stays in as many pieces as before; else `g` is untouched and `info.reason` says why. */
static bool mirror_half(Graph &g,
                        const TriMeshRef &mesh,
                        const SurfaceBVH &bvh,
                        const float x0,
                        Span<int> live,
                        Span<float> sd,
                        Span<int> side,
                        const int H,
                        const int pieces_before,
                        const bool no_loops,
                        Vector<int> &unsupported_mid,
                        SymmetryInfo &info)
{
  const int n = g.size();
  Vector<int> kept;
  Vector<int> new_id(n, -1), mir_id(n, -1);
  for (const int i : live) {
    if (side[i] == 0 || side[i] == H) {
      new_id[i] = kept.size();
      kept.append(i);
    }
  }
  Vector<float3> P;
  Vector<float> R, Rin;
  for (const int i : kept) {
    float3 p = g.P[i];
    if (side[i] == 0) {
      p.x = x0;
    }
    P.append(p);
    R.append(g.R[i]);
    Rin.append(g.Rin[i]);
  }
  for (const int i : kept) {
    if (side[i] == H) {
      mir_id[i] = P.size();
      P.append(float3(2.0f * x0 - g.P[i].x, g.P[i].y, g.P[i].z));
      R.append(g.R[i]);
      Rin.append(g.Rin[i]);
    }
    else {
      mir_id[i] = new_id[i];
    }
  }
  /* BFA - review 21 (#7373): a line made from large to small (`no_loops`) was joined to a tree,
   * and its mirror image can close a loop. The second leg of a standing person often hangs on the
   * first thigh, or the head on a shoulder: the legs were cut loose from the hips and named arms,
   * their toes became hands, the rig was refused and lost an arm. Invariant: a limb of the kept
   * half in `one_way` has exactly one way to the middle line. An edge to the dropped half is not
   * needed for it, and of several edges to the middle line only the one to the thickest node
   * stays, the other middle nodes are joined to it on the plane. When such a joint would leave the
   * mesh, nothing changes for the whole limb. */
  Vector<bool> one_way(n, false);
  Vector<int2> cut, middle_links;
  Vector<bool> seen(n, !no_loops);
  for (const int s : kept) {
    if (side[s] != H || seen[s]) {
      continue;
    }
    Vector<int2> touches;
    Vector<int> limb = {s};
    seen[s] = true;
    for (int read = 0; read < limb.size(); read++) {
      const int a = limb[read];
      for (const int b : g.adj[a]) {
        if (side[b] == 0) {
          touches.append(int2(a, b));
        }
        else if (side[b] == H && !seen[b]) {
          seen[b] = true;
          limb.append(b);
        }
      }
    }
    if (touches.is_empty()) {
      continue;
    }
    /* The thickest middle node first, then always the one nearest to those (chest, neck, head). */
    std::iter_swap(
        touches.begin(),
        std::max_element(touches.begin(), touches.end(), [&](const int2 &a, const int2 &b) {
          return g.Rin[a.y] < g.Rin[b.y];
        }));
    Vector<int2> joints;
    bool inside = true;
    for (int done = 1; done < touches.size() && inside; done++) {
      float best = std::numeric_limits<float>::max();
      int2 joint(0, done);
      for (const int from : IndexRange(done)) {
        for (const int to : touches.index_range().drop_front(done)) {
          const float d = math::distance(P[new_id[touches[from].y]], P[new_id[touches[to].y]]);
          if (d < best) {
            best = d;
            joint = int2(from, to);
          }
        }
      }
      joints.append(int2(touches[joint.x].y, touches[joint.y].y));
      std::swap(touches[done], touches[joint.y]);
      inside = segment_inside_share(
                   mesh, bvh, P[new_id[joints.last().x]], P[new_id[joints.last().y]]) >=
               LEAF_INSIDE;
    }
    if (!inside) {
      continue;
    }
    for (const int i : limb) {
      one_way[i] = true;
    }
    cut.extend(touches.as_span().drop_front(1));
    middle_links.extend(joints);
  }
  /* BFA - a crossbar: an edge from the kept half to the dropped half (a chair's back bar, an axle,
   * the rim of a wheel) would be cut and its mirror image would leave the two halves apart (the
   * centre line "falls apart"). It becomes a node ON the plane where the edge crosses it, joined
   * to the kept end and to its mirror image: the bar stays, now symmetric.
   * BFA - review 21 (#7373): not for a limb in `one_way`. */
  struct Bar {
    int node;  /* Kept end (index in the new graph). */
    int plane; /* The new plane node. */
  };
  Vector<Bar> bars;
  for (const int a : live) {
    for (const int b : g.adj[a]) {
      if (side[a] == H && side[b] == -H && !one_way[a]) {
        const float dx = g.P[b].x - g.P[a].x;
        const float t = std::min(std::max(dx != 0.0f ? (x0 - g.P[a].x) / dx : 0.5f, 0.0f), 1.0f);
        P.append(float3(
            x0, g.P[a].y + t * (g.P[b].y - g.P[a].y), g.P[a].z + t * (g.P[b].z - g.P[a].z)));
        R.append(g.R[a] + t * (g.R[b] - g.R[a]));
        Rin.append(g.Rin[a] + t * (g.Rin[b] - g.Rin[a]));
        bars.append({new_id[a], int(P.size()) - 1});
      }
    }
  }
  Vector<Vector<int>> adj(P.size());
  auto link = [&](const int a, const int b) {
    sorted_set::insert(adj[a], b);
    sorted_set::insert(adj[b], a);
  };
  for (const int a : kept) {
    for (const int b : g.adj[a]) {
      if (new_id[b] >= 0 && a < b && !cut.contains(int2(a, b)) && !cut.contains(int2(b, a))) {
        link(new_id[a], new_id[b]);
        if (mir_id[a] != new_id[a] || mir_id[b] != new_id[b]) {
          link(mir_id[a], mir_id[b]);
        }
      }
    }
  }
  for (const int2 &e : middle_links) {
    if (e.x != e.y) {
      link(new_id[e.x], new_id[e.y]);
    }
  }
  for (const Bar &bar : bars) {
    int mirror = -1;
    for (const int i : kept) {
      if (new_id[i] == bar.node) {
        mirror = mir_id[i];
        break;
      }
    }
    link(bar.node, bar.plane);
    if (mirror >= 0 && mirror != bar.node) {
      link(bar.plane, mirror);
    }
  }
  /* Support: a mirrored or moved node must have the mesh around it the way the node itself has
   * (inside or near the surface, or both inside / both outside at the same distance: an open mesh
   * has no inside). */
  double bad = 0.0, tot = 0.0;
  for (const int i : kept) {
    const bool moved = side[i] == 0 && std::abs(sd[i]) > 0.2f * g.Rin[i];
    if (side[i] == H || moved) {
      const float3 q = side[i] == H ? P[mir_id[i]] : P[new_id[i]];
      const InsideResult a = is_inside(mesh, bvh, q);
      const InsideResult b = is_inside(mesh, bvh, g.P[i]);
      const float w = std::max(g.Rin[i], 1e-9f);
      tot += w;
      const bool like_own = a.inside == b.inside &&
                            std::abs(a.distance - b.distance) <= SUPPORT_NEAR * g.Rin[i];
      if (!(a.inside || a.distance <= SUPPORT_NEAR * g.Rin[i] || like_own)) {
        if (moved) {
          unsupported_mid.append(i);
        }
        bad += w;
      }
    }
  }
  if (tot > 0.0 && bad / tot > 1.0 - SUPPORT_MIN) {
    info.reason = SymmetryRefusal::HalfOutside;
    return false;
  }
  /* Would the centre line fall apart? Count the pieces of the new graph.
   * BFA - when it has more pieces than the original (a limb whose joint with the body was on the
   * dropped half, a spine that wanders from one side of the plane to the other), the smallest
   * piece is joined to the nearest node of another piece, with the mirror image of that edge,
   * until it has no more pieces than before. The original was connected there, the join only
   * restores what the cut broke. A big graph (a thinned sheet) is not repaired: it is refused as
   * before. */
  Vector<int> partner_new(P.size(), -1);
  for (const int i : kept) {
    partner_new[new_id[i]] = mir_id[i];
    partner_new[mir_id[i]] = new_id[i];
  }
  for (const Bar &bar : bars) {
    partner_new[bar.plane] = bar.plane;
  }
  auto label_pieces = [&](Vector<int> &comp) {
    comp = Vector<int>(P.size(), -1);
    int count = 0;
    for (int s = 0; s < P.size(); s++) {
      if (comp[s] >= 0 || adj[s].is_empty()) {
        continue;
      }
      Vector<int> stack = {s};
      comp[s] = count;
      while (!stack.is_empty()) {
        const int u = stack.pop_last();
        for (const int v : adj[u]) {
          if (comp[v] < 0) {
            comp[v] = count;
            stack.append(v);
          }
        }
      }
      count++;
    }
    return count;
  };
  Vector<int> comp;
  int pieces = label_pieces(comp);
  while (pieces > pieces_before && P.size() <= JOIN_NODES_MAX) {
    Vector<int> size(pieces, 0);
    for (const int c : comp) {
      if (c >= 0) {
        size[c]++;
      }
    }
    int small = 0;
    for (int c = 1; c < pieces; c++) {
      if (size[c] < size[small]) {
        small = c;
      }
    }
    int bp = -1, bq = -1;
    float bd = 1e30f;
    for (int p = 0; p < P.size(); p++) {
      if (comp[p] != small) {
        continue;
      }
      for (int q = 0; q < P.size(); q++) {
        if (comp[q] < 0 || comp[q] == small) {
          continue;
        }
        const float d = math::distance_squared(P[p], P[q]);
        if (d < bd) {
          bd = d;
          bp = p;
          bq = q;
        }
      }
    }
    if (bp < 0) {
      break;
    }
    link(bp, bq);
    if (partner_new[bp] >= 0 && partner_new[bq] >= 0 && partner_new[bp] != bp) {
      link(partner_new[bp], partner_new[bq]);
    }
    pieces = label_pieces(comp);
  }
  if (pieces > pieces_before) {
    info.reason = SymmetryRefusal::FallsApart;
    return false;
  }
  g.P = std::move(P);
  g.R = std::move(R);
  g.Rin = std::move(Rin);
  g.face = Vector<int>(g.P.size(), -1);
  g.adj = std::move(adj);
  g.partner = Vector<int>(g.P.size(), 0);
  g.primary = Vector<bool>(g.P.size(), false);
  g.on_plane = Vector<bool>(g.P.size(), false);
  for (const Bar &bar : bars) {
    g.partner[bar.plane] = bar.plane;
    g.primary[bar.plane] = true;
    g.on_plane[bar.plane] = true;
  }
  for (const int i : kept) {
    g.partner[new_id[i]] = mir_id[i];
    g.partner[mir_id[i]] = new_id[i];
    g.primary[new_id[i]] = true;
    g.on_plane[new_id[i]] = side[i] == 0;
  }
  return true;
}

}  // namespace

bool symmetrize_graph(Graph &g,
                      const TriMeshRef &mesh,
                      const SurfaceBVH &bvh,
                      const float x0,
                      const float tol,
                      SymmetryInfo &info,
                      const int prefer_half,
                      const bool leg_pairs,
                      const bool no_loops)
{
  const int n = g.size();
  Vector<int> live;
  for (int i = 0; i < n; i++) {
    if (!g.adj[i].is_empty()) {
      live.append(i);
    }
  }
  Vector<float> sd(n, 0.0f);
  Vector<bool> mid(n, false);
  for (const int i : live) {
    sd[i] = g.P[i].x - x0;
    mid[i] = std::abs(sd[i]) <= std::max(tol, MID_RADIUS * g.Rin[i]);
  }
  /* Leaf branches: a tip back to the next junction. */
  for (const int e : live) {
    if (g.adj[e].size() != 1 || mid[e]) {
      continue;
    }
    Vector<int> path = {e};
    int prev = -1, cur = e, junc = -1;
    while (true) {
      int next = -1;
      for (const int x : g.adj[cur]) {
        if (x != prev) {
          next = x;
          break;
        }
      }
      if (g.adj[cur].size() >= 3 || next < 0) {
        if (g.adj[cur].size() >= 3) {
          path.remove(path.size() - 1); /* The junction itself stays as it is. */
          junc = cur;
        }
        break;
      }
      prev = cur;
      cur = next;
      path.append(cur);
    }
    /* BFA - review 21 (#7373): thin legs close together under a big round body are near the plane
     * too, both were put on it. A tip with its mirror image on the other side is one of a pair.
     * Only for a Blob with added legs (`leg_pairs`), the other shapes keep their middle line. */
    const float3 image(2.0f * x0 - g.P[e].x, g.P[e].y, g.P[e].z);
    if (leg_pairs && std::any_of(live.begin(),
                                 live.end(),
                                 [&](const int i) {
                                   return g.adj[i].size() == 1 && sd[i] * sd[e] < 0.0f &&
                                          math::distance(g.P[i], image) <= tol;
                                 }))
    {
      continue;
    }
    if (junc >= 0 && std::abs(sd[e]) <= LEAF_REACH * g.Rin[junc] &&
        segment_inside(mesh, bvh, g.P[e], x0) >= LEAF_INSIDE)
    {
      for (const int i : path) {
        mid[i] = true;
      }
    }
  }
  /* A run of two-neighbour nodes between two plane nodes is a part of the middle line too: without
   * this the mirror image would make a second path (a loop) and the main chain would run along it.
   */
  bool changed = true;
  while (changed) {
    changed = false;
    for (const int i : live) {
      if (mid[i] || g.adj[i].size() != 2) {
        continue;
      }
      Vector<int> ends, walked = {i};
      for (const int st : g.adj[i]) {
        int prev = i, cur = st;
        while (!mid[cur] && g.adj[cur].size() == 2 && cur != i) {
          walked.append(cur);
          int next = -1;
          for (const int x : g.adj[cur]) {
            if (x != prev) {
              next = x;
              break;
            }
          }
          if (next < 0) {
            break;
          }
          prev = cur;
          cur = next;
        }
        ends.append(cur);
      }
      if (ends.size() == 2 && mid[ends[0]] && mid[ends[1]]) {
        for (const int w : walked) {
          mid[w] = true;
        }
        changed = true;
      }
    }
  }
  /* A piece without any junction is one single chain (tentacle, stalk): on a symmetric shape it
   * lies in the plane, unless it is a U across the plane that is its own mirror image (trousers:
   * the line from one ankle over the crotch to the other), which keeps its halves. */
  const int pieces_before = g.pieces().size();
  for (const Vector<int> &comp : g.pieces()) {
    bool simple = true;
    for (const int i : comp) {
      simple &= g.adj[i].size() <= 2;
    }
    if (!simple) {
      continue;
    }
    double dm_sum = 0.0;
    float xmin = 1e30f, xmax = -1e30f;
    Vector<float> radii;
    for (const int i : comp) {
      const float3 m(2.0f * x0 - g.P[i].x, g.P[i].y, g.P[i].z);
      float dmin = 1e30f;
      for (const int j : comp) {
        dmin = std::min(dmin, math::distance(m, g.P[j]));
      }
      dm_sum += dmin;
      xmin = std::min(xmin, g.P[i].x);
      xmax = std::max(xmax, g.P[i].x);
      radii.append(g.Rin[i]);
    }
    std::sort(radii.begin(), radii.end());
    const int m = radii.size();
    const float median = m % 2 ? radii[m / 2] : 0.5f * (radii[m / 2 - 1] + radii[m / 2]);
    const bool own_mirror = dm_sum / double(comp.size()) <= std::max(tol, MID_RADIUS * median);
    const bool straddles = xmin < x0 - tol && xmax > x0 + tol;
    if (own_mirror && straddles) {
      continue;
    }
    for (const int i : comp) {
      mid[i] = true;
    }
  }
  /* Side of every other node, and the better half: more volume per node (an end node counts as
   * four: clutter loses against a clean limb); ties go to +x. */
  Vector<int> side(n, 0);
  for (const int i : live) {
    side[i] = mid[i] ? 0 : (sd[i] > 0.0f ? 1 : -1);
  }
  double vol[2] = {0.0, 0.0};
  int cnt[2] = {0, 0};
  auto slot = [](const int s) { return s > 0 ? 0 : 1; };
  for (const int i : live) {
    if (side[i] != 0) {
      cnt[slot(side[i])] += 1 + 3 * (g.adj[i].size() == 1);
    }
  }
  for (const int a : live) {
    for (const int b : g.adj[a]) {
      if (a < b) {
        const float r = 0.5f * (g.Rin[a] + g.Rin[b]);
        const double w = double(r) * r * math::distance(g.P[a], g.P[b]);
        if (side[a] != 0) {
          vol[slot(side[a])] += w;
        }
        if (side[b] != 0 && side[b] != side[a]) {
          vol[slot(side[b])] += w;
        }
      }
    }
  }
  /* BFA - review 20 (#7373): `prefer_half` (+1 or -1, 0 = none) is the half that holds the line of
   * a Blob limb whose twin has none. It overrides the volume rule only when nothing is lost by it:
   * every node of the other half has a node of this half, or of the middle, near its mirror place.
   * A front leg that only the other half has keeps the volume rule. */
  bool keeps_all = prefer_half != 0;
  for (const int j : live) {
    if (!keeps_all || side[j] != -prefer_half) {
      continue;
    }
    const float3 image(2.0f * x0 - g.P[j].x, g.P[j].y, g.P[j].z);
    keeps_all = std::any_of(live.begin(), live.end(), [&](const int i) {
      return side[i] != -prefer_half &&
             math::distance(g.P[i], image) <= std::max(PREFER_TOL * tol, PREFER_NEAR * g.Rin[j]);
    });
  }
  const int H_first = keeps_all ? prefer_half :
                      vol[0] / double(std::max(cnt[0], 1)) >=
                              vol[1] / double(std::max(cnt[1], 1)) ?
                                  1 :
                                  -1;
  /* BFA - the better half is tried first; when the mirror of it does not hold (the half support
   * test or a centre line that falls apart) the other half is tried before the shape is given up:
   * hand-modelled meshes are often clean on one side only, and the volume rule can pick the wrong
   * one. #SymmetryRefusal tells the reason of the FIRST half. */
  SymmetryRefusal first_reason = SymmetryRefusal::None;
  /* BFA - a node taken for a middle node and put on the plane that falls outside the mesh there
   * (the wing roots of a winged demon: 0.06 of the size from the plane, the body is 0.01 thick
   * there) is a side node after all. Those nodes are demoted and the two halves tried once more.
   */
  for (int round = 0; round < 2; round++) {
    Vector<int> demote;
    for (const int H : {H_first, -H_first}) {
      SymmetryInfo attempt;
      Vector<int> unsupported;
      if (mirror_half(
              g, mesh, bvh, x0, live, sd, side, H, pieces_before, no_loops, unsupported, attempt))
      {
        return true;
      }
      if (H == H_first && round == 0) {
        first_reason = attempt.reason;
      }
      for (const int i : unsupported) {
        demote.append(i);
      }
    }
    if (demote.is_empty()) {
      break;
    }
    for (const int i : demote) {
      side[i] = sd[i] > 0.0f ? 1 : -1;
    }
  }
  info.reason = first_reason;
  return false;
}

}  // namespace blender::ed::armature::from_mesh
