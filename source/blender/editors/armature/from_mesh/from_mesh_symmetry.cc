/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7301): the mirror plane of the shape and a symmetric centre line.
 * C++ port of `symmetry.py` (round 3 after the review).
 *
 * - #find_plane: candidate normals are the local X axis of the object (one mesh object selected)
 *   and world X; candidate offsets the object's origin and the middle of the box along the normal.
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
 * Differences to Python: the random samples come from a seeded #RandomNumberGenerator, not from
 * numpy, so the exact sample points differ (the plane offset can differ in the last digits; the
 * accept/refuse decision and the half choice do not depend on them on the test shapes).
 */

#include <algorithm>
#include <cmath>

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

std::optional<MirrorPlane> find_plane(const TriMeshRef &mesh,
                                      const SurfaceBVH &bvh,
                                      const float diag,
                                      const float tol,
                                      Span<PlaneCandidate> candidates)
{
  constexpr int samples = 2500, coarse = 700;
  const Span<float3> V = mesh.positions;
  RandomNumberGenerator rng(3);

  struct Cand {
    float3 n;
    PlaneNormalSource source;
    float offsets[2];
  };
  Vector<Cand> cands;
  for (const PlaneCandidate &pc : candidates) {
    if (std::abs(pc.normal.z) > TILT_MAX) {
      continue;
    }
    float3 n(pc.normal.x, pc.normal.y, 0.0f);
    n = math::normalize(n);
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
    c.source = pc.source;
    c.offsets[0] = math::dot(pc.origin, n);
    c.offsets[1] = 0.5f * (lo + hi);
    cands.append(std::move(c));
  }
  if (cands.is_empty()) {
    return std::nullopt;
  }
  const Vector<int> sel = sample_indices(V.size(), coarse, rng);
  float best_cost = 1e30f;
  float3 best_n(1, 0, 0);
  float best_d = 0.0f;
  PlaneNormalSource best_normal = PlaneNormalSource::WorldX;
  PlaneOffsetSource best_offset = PlaneOffsetSource::Origin;
  Vector<std::pair<float3, float>> seen;
  for (const Cand &c : cands) {
    for (int o = 0; o < 2; o++) {
      const float d = c.offsets[o];
      bool dup = false;
      for (const auto &s : seen) {
        dup |= std::abs(d - s.second) < 1e-4f && std::abs(math::dot(c.n, s.first)) > 0.9999f;
      }
      if (dup) {
        continue; /* Origin on the box middle: one test. */
      }
      seen.append({c.n, d});
      const Vector<float> e = mirror_dist(bvh, V, sel, c.n, d);
      const float cost = capped_mean(e, 3.0f * tol);
      if (cost < best_cost) {
        best_cost = cost;
        best_n = c.n;
        best_d = d;
        best_normal = c.source;
        best_offset = o == 0 ? PlaneOffsetSource::Origin : PlaneOffsetSource::BoxMiddle;
      }
    }
  }
  if (share_within(mirror_dist(bvh, V, sel, best_n, best_d), tol) < 0.7f) {
    return std::nullopt;
  }
  /* Refine the offset: two passes on a grid, cost = mean of the mirror distance capped at 3
   * tolerances (smooth, unlike the share). */
  const Vector<int> sel2 = sample_indices(V.size(), 500, rng);
  const float spans[2] = {0.03f * diag, 0.004f * diag};
  const int steps[2] = {13, 9};
  for (int pass = 0; pass < 2; pass++) {
    float best_c = 1e30f, best_x = best_d;
    for (int i = 0; i < steps[pass]; i++) {
      const float x = best_d +
                      (-spans[pass] + 2.0f * spans[pass] * float(i) / float(steps[pass] - 1));
      const float cost = capped_mean(mirror_dist(bvh, V, sel2, best_n, x), 3.0f * tol);
      if (cost < best_c) {
        best_c = cost;
        best_x = x;
      }
    }
    best_d = best_x;
  }
  const Vector<int> sel3 = sample_indices(V.size(), samples, rng);
  MirrorPlane plane;
  plane.normal = best_n;
  plane.d = best_d;
  plane.share = share_within(mirror_dist(bvh, V, sel3, best_n, best_d), tol);
  plane.normal_source = best_normal;
  plane.offset_source = best_offset;
  plane.ok = plane.share >= SYMMETRY_SHARE_MIN;
  return plane;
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

bool symmetrize_graph(Graph &g,
                      const TriMeshRef &mesh,
                      const SurfaceBVH &bvh,
                      const float x0,
                      const float tol,
                      SymmetryInfo &info)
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
  const int H = vol[0] / double(std::max(cnt[0], 1)) >= vol[1] / double(std::max(cnt[1], 1)) ? 1 :
                                                                                               -1;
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
  Vector<Vector<int>> adj(P.size());
  auto link = [&](const int a, const int b) {
    sorted_set::insert(adj[a], b);
    sorted_set::insert(adj[b], a);
  };
  for (const int a : kept) {
    for (const int b : g.adj[a]) {
      if (new_id[b] >= 0 && a < b) {
        link(new_id[a], new_id[b]);
        if (mir_id[a] != new_id[a] || mir_id[b] != new_id[b]) {
          link(mir_id[a], mir_id[b]);
        }
      }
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
        bad += w;
      }
    }
  }
  if (tot > 0.0 && bad / tot > 1.0 - SUPPORT_MIN) {
    info.reason = SymmetryRefusal::HalfOutside;
    return false;
  }
  /* Would the centre line fall apart? Count the pieces of the new graph. */
  {
    Vector<bool> seen(P.size(), false);
    int pieces = 0;
    for (int s = 0; s < P.size(); s++) {
      if (seen[s] || adj[s].is_empty()) {
        continue;
      }
      pieces++;
      Vector<int> stack = {s};
      seen[s] = true;
      while (!stack.is_empty()) {
        const int u = stack.pop_last();
        for (const int v : adj[u]) {
          if (!seen[v]) {
            seen[v] = true;
            stack.append(v);
          }
        }
      }
    }
    if (pieces > pieces_before) {
      info.reason = SymmetryRefusal::FallsApart;
      return false;
    }
  }
  g.P = std::move(P);
  g.R = std::move(R);
  g.Rin = std::move(Rin);
  g.face = Vector<int>(g.P.size(), -1);
  g.adj = std::move(adj);
  g.partner = Vector<int>(g.P.size(), 0);
  g.primary = Vector<bool>(g.P.size(), false);
  g.on_plane = Vector<bool>(g.P.size(), false);
  for (const int i : kept) {
    g.partner[new_id[i]] = mir_id[i];
    g.partner[mir_id[i]] = new_id[i];
    g.primary[new_id[i]] = true;
    g.on_plane[new_id[i]] = side[i] == 0;
  }
  return true;
}

}  // namespace blender::ed::armature::from_mesh
