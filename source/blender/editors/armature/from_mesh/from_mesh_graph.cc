/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7301): the graph basics. C++ port of the parts of `graph.py` that
 * the review of round 3 does not change: the #Graph type, inside radii, joining pieces,
 * refining the centre line, shells and touching shells.
 *
 * NOT here (part 2, they are being redesigned in the Python prototype): hubs, junction placing,
 * choosing the method, roots, trees and chains.
 *
 * Connection: input is a #CentreLine of `contract_centre_line` or `voxel_centre_line`; the
 * result feeds `analyse_rig` (`from_mesh_pipeline.cc`).
 *
 * Invariants:
 * - Everything is world space, metres. #Graph::R is the radius of the centre-line method (used
 *   for the join test and thin rods); #Graph::Rin is the true inside radius used everywhere else.
 * - A node without edges is dead; nodes are never deleted, only added (edge splits).
 * - Neighbour lists are sorted vectors, so every loop has a fixed order (Python used sets).
 */

#include <algorithm>
#include <cmath>
#include <limits>
#include <memory>
#include <tuple>

#include "BLI_disjoint_set.hh"
#include "BLI_kdtree_new.hh"
#include "BLI_math_vector.hh"

#include "from_mesh.hh"
#include "from_mesh_air.hh"
#include "from_mesh_intern.hh"
#include "from_mesh_rig.hh"

namespace blender::ed::armature::from_mesh {

/* -------------------------------------------------------------------- */
/** \name Graph type
 * \{ */

int Graph::add_node(const float3 &p, const float r, const float rin)
{
  P.append(p);
  R.append(r);
  Rin.append(rin);
  face.append(-1);
  adj.append({});
  return P.size() - 1;
}

void Graph::link(const int a, const int b)
{
  sorted_set::insert(adj[a], b);
  sorted_set::insert(adj[b], a);
}

void Graph::unlink(const int a, const int b)
{
  sorted_set::erase(adj[a], b);
  sorted_set::erase(adj[b], a);
}

int Graph::split_edge(const int a, const int b, const float t)
{
  const float3 p = P[a] + (P[b] - P[a]) * t;
  const int w = add_node(p, R[a] + (R[b] - R[a]) * t, Rin[a] + (Rin[b] - Rin[a]) * t);
  face[w] = t < 0.5f ? face[a] : face[b];
  unlink(a, b);
  link(a, w);
  link(w, b);
  return w;
}

Vector<Vector<int>> Graph::pieces() const
{
  Vector<bool> seen(P.size(), false);
  Vector<Vector<int>> out;
  for (const int s : P.index_range()) {
    if (seen[s] || adj[s].is_empty()) {
      continue;
    }
    Vector<int> stack = {s};
    Vector<int> comp;
    seen[s] = true;
    while (!stack.is_empty()) {
      const int u = stack.pop_last();
      comp.append(u);
      for (const int v : adj[u]) {
        if (!seen[v]) {
          seen[v] = true;
          stack.append(v);
        }
      }
    }
    out.append(std::move(comp));
  }
  return out;
}

int Graph::ends() const
{
  int count = 0;
  for (const Vector<int> &a : adj) {
    count += a.size() == 1;
  }
  return count;
}

int Graph::branch_points() const
{
  int count = 0;
  for (const Vector<int> &a : adj) {
    count += a.size() >= 3;
  }
  return count;
}

float Graph::total_length() const
{
  double sum = 0.0;
  for (const int a : P.index_range()) {
    for (const int b : adj[a]) {
      if (a < b) {
        sum += math::distance(P[a], P[b]);
      }
    }
  }
  return float(sum);
}

Graph graph_from_centre_line(const CentreLine &line)
{
  Graph g;
  g.P = line.positions;
  g.R = line.radii;
  g.Rin = line.radii;
  g.face.resize(line.positions.size(), -1);
  g.adj.resize(line.positions.size());
  for (const int2 &e : line.edges) {
    if (e.x != e.y) {
      g.link(e.x, e.y);
    }
  }
  return g;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Radii and centring
 * \{ */

void inside_radii(Graph &graph, const SurfaceBVH &bvh)
{
  threading::parallel_for(graph.P.index_range(), 128, [&](const IndexRange range) {
    for (const int i : range) {
      if (graph.adj[i].is_empty()) {
        continue;
      }
      const SurfaceBVH::Nearest hit = bvh.nearest(graph.P[i]);
      if (hit.tri >= 0) {
        graph.Rin[i] = hit.distance;
        graph.face[i] = hit.tri;
      }
    }
  });
}

void finish_radii(Graph &graph, const float floor)
{
  for (const int i : graph.P.index_range()) {
    if (!graph.adj[i].is_empty()) {
      graph.Rin[i] = std::max(graph.Rin[i], floor * graph.R[i]);
    }
  }
}

static float3 unit_or_zero(const float3 &v)
{
  const float len = math::length(v);
  return len > 1e-30f ? v / len : float3(0.0f);
}

/**
 * Put the nodes of a contraction graph into the middle of the tube. The contraction graph has a
 * node every 1 to 2 radii and the straight line between two nodes cuts across a bent limb. Here
 * 1. every edge longer than `spacing` x its local radius is cut into pieces of about that length;
 * 2. every node with two neighbours moves to the centre of its cross-section: `rays` rays are
 *    cast from the node in the plane perpendicular to the line, hits farther than 3 inside radii
 *    are ignored (another part of the shape), the node moves to the mean of the hit points, by at
 *    most 0.6 inside radius per round, along the plane only;
 * 3. the inside radius of all nodes is measured again.
 * Junction nodes, end nodes and nodes whose rays mostly miss (open meshes) stay where they are.
 * Python: `refine_centre`.
 */
void refine_centre(Graph &graph, const SurfaceBVH &bvh, const RefineSettings &s)
{
  /* 1. Subdivide. Like Python, the loop covers the nodes that exist at the start and walks the
   * edges as they are while it runs (a new node is linked to a higher id, so it is met again). */
  const int original = graph.size();
  for (int a = 0; a < original; a++) {
    if (graph.size() > s.max_nodes) {
      break;
    }
    for (const int b : Vector<int>(graph.adj[a])) {
      if (a < b) {
        const float L = math::distance(graph.P[a], graph.P[b]);
        const float r = std::max(0.5f * (graph.Rin[a] + graph.Rin[b]), 1e-9f);
        /* BFA - a node on the surface of an open mesh has a radius of about 0 and the edge was cut
         * into hundreds of millions of pieces (a chicken of 2000 triangles made 11 million nodes
         * and took 17 s). The node limit now holds inside one edge too: no more pieces than what
         * is left of it. */
        const int n = int(std::min<float>(L / (s.spacing * r),
                                          float(std::max(s.max_nodes - graph.size(), 0) + 1)));
        if (n >= 2) {
          int cur = a;
          for (int k = 1; k < n; k++) {
            cur = graph.split_edge(cur, b, 1.0f / float(n - k + 1));
          }
        }
      }
    }
  }
  /* 2. Centre. All nodes of a round are moved together after the loop. */
  for (int round = 0; round < s.rounds; round++) {
    Vector<float3> moved(graph.size());
    Vector<uint8_t> has(graph.size(), 0);
    threading::parallel_for(IndexRange(graph.size()), 64, [&](const IndexRange range) {
      for (const int i : range) {
        if (graph.adj[i].size() != 2) {
          continue;
        }
        const float3 t = unit_or_zero(graph.P[graph.adj[i][0]] - graph.P[graph.adj[i][1]]);
        if (math::length(t) < 0.5f) {
          continue;
        }
        const float3 h = std::abs(t.x) < 0.9f ? float3(1, 0, 0) : float3(0, 1, 0);
        const float3 u = unit_or_zero(math::cross(t, h));
        const float3 v = math::cross(t, u);
        const float r = std::max(graph.Rin[i], 1e-9f);
        float3 sum(0.0f);
        int hits = 0;
        for (int k = 0; k < s.rays; k++) {
          const float a = 2.0f * float(M_PI) * float(k) / float(s.rays);
          const float3 d = u * std::cos(a) + v * std::sin(a);
          const SurfaceBVH::Hit hit = bvh.ray_cast(graph.P[i], d, 3.0f * r);
          if (hit.tri >= 0) {
            sum += hit.point;
            hits++;
          }
        }
        if (hits < 0.7f * s.rays) {
          continue;
        }
        float3 delta = sum / float(hits) - graph.P[i];
        delta -= t * math::dot(delta, t);
        const float len = math::length(delta);
        if (len > 0.6f * r) {
          delta *= 0.6f * r / len;
        }
        moved[i] = graph.P[i] + delta;
        has[i] = 1;
      }
    });
    for (const int i : IndexRange(graph.size())) {
      if (has[i]) {
        graph.P[i] = moved[i];
      }
    }
  }
  /* 3. Radii. */
  inside_radii(graph, bvh);
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Shells
 * \{ */

Vector<int> vertex_shells(const TriMeshRef &mesh)
{
  const int n = mesh.positions.size();
  DisjointSet<int> set(n);
  for (const int3 &t : mesh.tris) {
    set.join(t[0], t[1]);
    set.join(t[1], t[2]);
  }
  Vector<int> lowest(n, std::numeric_limits<int>::max());
  for (int i = 0; i < n; i++) {
    const int r = set.find_root(i);
    lowest[r] = std::min(lowest[r], i);
  }
  Vector<int> label(n);
  for (int i = 0; i < n; i++) {
    label[i] = lowest[set.find_root(i)];
  }
  return label;
}

Vector<int> face_shells(const TriMeshRef &mesh)
{
  const Vector<int> vertex_label = vertex_shells(mesh);
  Vector<int> out(mesh.tris.size());
  for (const int i : mesh.tris.index_range()) {
    out[i] = vertex_label[mesh.tris[i][0]];
  }
  return out;
}

bool touching_shells(const TriMeshRef &mesh,
                     Span<int> face_label,
                     Span<int> labels,
                     Span<float> eps,
                     Vector<int2> &r_pairs,
                     const int max_shells)
{
  r_pairs.clear();
  if (labels.size() > max_shells) {
    return false;
  }
  Vector<Vector<int>> members(labels.size());
  for (const int i : face_label.index_range()) {
    const auto it = std::lower_bound(labels.begin(), labels.end(), face_label[i]);
    if (it != labels.end() && *it == face_label[i]) {
      members[it - labels.begin()].append(i);
    }
  }
  std::vector<std::unique_ptr<SurfaceBVH>> trees;
  for (const int l : labels.index_range()) {
    trees.push_back(
        std::make_unique<SurfaceBVH>(mesh.positions, mesh.tris, members[l].as_span(), eps[l]));
  }
  for (const int a : labels.index_range()) {
    for (int b = a + 1; b < labels.size(); b++) {
      if (trees[a]->overlaps(*trees[b])) {
        r_pairs.append(int2(labels[a], labels[b]));
      }
    }
  }
  return true;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Joining pieces
 * \{ */

namespace {

struct Sample {
  /** Edge (a, b) and fraction t along it. */
  int a, b;
  float t;
  float radius;
};

/**
 * Sample points along the edges of a piece, dense enough that the closest pair of two pieces is
 * found to about half a radius. Python: `_samples`.
 */
static void piece_samples(const Graph &g,
                          Span<int> comp,
                          Vector<float3> &r_points,
                          Vector<Sample> &r_meta)
{
  constexpr float step_scale = 0.5f;
  constexpr int cap = 24;
  for (const int a : comp) {
    for (const int b : g.adj[a]) {
      if (a < b) {
        const float L = math::distance(g.P[a], g.P[b]);
        const float r = std::max(std::min(g.Rin[a], g.Rin[b]), 1e-9f);
        const int n = int(std::min<float>(cap, std::max(1.0f, std::ceil(L / (step_scale * r)))));
        for (int k = 0; k <= n; k++) {
          const float t = float(k) / float(n);
          r_points.append(g.P[a] + (g.P[b] - g.P[a]) * t);
          r_meta.append({a, b, t, g.Rin[a] + (g.Rin[b] - g.Rin[a]) * t});
        }
      }
    }
  }
  if (r_points.is_empty()) {
    for (const int c : comp) {
      r_points.append(g.P[c]);
      r_meta.append({c, c, 0.0f, g.Rin[c]});
    }
  }
}

/** Sample pairs tried for a link that stays on the object, see #join_pieces. */
constexpr int BRIDGE_TRIES = 24;

/** The node at a sample: the end node when t is near an end, else a node inserted into the edge.
 */
static int attach(Graph &g, const Sample &m)
{
  if (m.t <= 0.08f || m.a == m.b) {
    return m.a;
  }
  if (m.t >= 0.92f) {
    return m.b;
  }
  /* The edge was split by an earlier join: use the end nearest to t (rare). */
  if (!sorted_set::contains(g.adj[m.a], m.b)) {
    return m.t < 0.5f ? m.a : m.b;
  }
  return g.split_edge(m.a, m.b, m.t);
}

}  // namespace

int join_pieces(Graph &g,
                Span<int> face_label,
                Span<int2> touch,
                const float gap_factor,
                const FunctionRef<float(const float3 &, const float3 &)> air_length)
{
  const Vector<Vector<int>> comps = g.pieces();
  const int nc = comps.size();
  if (nc <= 1) {
    return 0;
  }
  /* The shells of a piece are the shells of the mesh triangles nearest to its nodes. */
  Vector<Vector<int>> shells(nc);
  Vector<float> thick(nc, 0.0f);
  for (const int i : comps.index_range()) {
    for (const int n : comps[i]) {
      if (!face_label.is_empty() && g.face[n] >= 0) {
        shells[i].append(face_label[g.face[n]]);
      }
      /* R (centre-line method) too: the end nodes of a short rod lie on its cap, where the
       * inside radius is 0. */
      thick[i] = std::max({thick[i], g.Rin[n], g.R[n]});
    }
    std::sort(shells[i].begin(), shells[i].end());
    shells[i].resize(std::unique(shells[i].begin(), shells[i].end()) - shells[i].begin());
  }
  Vector<Vector<float3>> sample_points(nc);
  Vector<Vector<Sample>> sample_meta(nc);
  for (const int i : comps.index_range()) {
    piece_samples(g, comps[i], sample_points[i], sample_meta[i]);
  }
  struct Best {
    float gap, dist;
    int ia, ib;
    int i, j;
    /* BFA - the link runs through empty space, see from_mesh_air.hh. */
    bool air;
  };
  Vector<Best> best;
  /* BFA - two big pieces (a thinned sheet is made of thousands of samples) took 8 s to compare
   * every sample with every sample. Above this many sample pairs the best column of a row is
   * looked for in a k-d tree of the other piece; the result is the same (see below). */
  constexpr int64_t BRUTE_FORCE_PAIRS = 4000000;
  Vector<std::unique_ptr<KDTree<float3>>> trees(nc);
  Vector<float> max_radius(nc, 0.0f);
  for (const int i : IndexRange(nc)) {
    for (const Sample &m : sample_meta[i]) {
      max_radius[i] = std::max(max_radius[i], m.radius);
    }
  }
  Vector<int2> touch_sorted(touch);
  std::sort(touch_sorted.begin(), touch_sorted.end(), [](const int2 &a, const int2 &b) {
    return std::tie(a.x, a.y) < std::tie(b.x, b.y);
  });
  auto touching = [&](const int a, const int b) {
    const int2 key(std::min(a, b), std::max(a, b));
    return std::binary_search(
        touch_sorted.begin(), touch_sorted.end(), key, [](const int2 &p, const int2 &q) {
          return std::tie(p.x, p.y) < std::tie(q.x, q.y);
        });
  };
  /* BFA - a join is only made when the gap of a pair is within `gap_factor` times the thinner
   * piece (or the meshes of the two pieces touch), and no gap is smaller than the distance of the
   * two boxes of the samples minus the two largest radii. A pair beyond that cannot be joined, so
   * it is not compared at all: a thinned thin shell (a voxel centre line of 474 pieces and 88000
   * samples) took 8 s to 67 s in the all-pairs scan, now only the pieces that lie near each other
   * are compared. The pairs that are compared give the same gaps, so the joins are the same. */
  Vector<float3> box_lo(nc), box_hi(nc);
  for (const int i : IndexRange(nc)) {
    box_lo[i] = box_hi[i] = sample_points[i][0];
    for (const float3 &p : sample_points[i]) {
      box_lo[i] = math::min(box_lo[i], p);
      box_hi[i] = math::max(box_hi[i], p);
    }
  }
  auto cannot_join = [&](const int i, const int j) {
    const float3 d = math::max(math::max(box_lo[j] - box_hi[i], box_lo[i] - box_hi[j]),
                               float3(0.0f));
    const float lower = math::length(d) - max_radius[i] - max_radius[j];
    const float limit = gap_factor * std::max(std::min(thick[i], thick[j]), 1e-9f);
    /* A margin for rounding. */
    if (lower <= limit + 1e-3f * (std::abs(lower) + limit)) {
      return false;
    }
    for (const int a : shells[i]) {
      for (const int c : shells[j]) {
        if (touching(a, c)) {
          return false;
        }
      }
    }
    return true;
  };
  for (int i = 0; i < nc; i++) {
    const Vector<float3> &A = sample_points[i];
    for (int j = i + 1; j < nc; j++) {
      const Vector<float3> &B = sample_points[j];
      if (cannot_join(i, j)) {
        continue;
      }
      const bool use_tree = int64_t(A.size()) * int64_t(B.size()) > BRUTE_FORCE_PAIRS;
      if (use_tree && !trees[j]) {
        trees[j] = std::make_unique<KDTree<float3>>(B.as_span());
      }
      /* Per row of A the best column, found in parallel; rows are then scanned in order, so ties
       * go to the first row and column like `np.argmin`. */
      Vector<float> row_gap(A.size());
      Vector<int> row_col(A.size());
      Vector<float> row_dist(A.size());
      threading::parallel_for(A.index_range(), 16, [&](const IndexRange range) {
        Vector<int> candidates;
        for (const int ia : range) {
          float bg = 1e30f, bd = 0.0f;
          int bc = 0;
          auto consider = [&](const int ib) {
            const float d = math::distance(A[ia], B[ib]);
            const float gap = d - (sample_meta[i][ia].radius + sample_meta[j][ib].radius);
            if (gap < bg) {
              bg = gap;
              bd = d;
              bc = ib;
            }
          };
          if (!use_tree) {
            for (const int ib : B.index_range()) {
              consider(ib);
            }
          }
          else {
            /* The best column has d - r_b <= d_nearest - r_nearest, so d <= d_nearest +
             * max radius of B: only the columns inside that radius can win, and they are
             * visited in index order like the full scan (the first of equal gaps wins). The
             * radius has a margin for the rounding of the tree's squared distances. */
            float nearest_sq = 0.0f;
            trees[j]->find_nearest(A[ia], std::numeric_limits<float>::max(), &nearest_sq);
            const float radius = (std::sqrt(nearest_sq) + max_radius[j]) * 1.0001f + 1e-9f;
            candidates.clear();
            trees[j]->foreach_in_radius(
                A[ia], radius, [&](const int ib, const float /*d_sq*/) { candidates.append(ib); });
            std::sort(candidates.begin(), candidates.end());
            for (const int ib : candidates) {
              consider(ib);
            }
          }
          row_gap[ia] = bg;
          row_col[ia] = bc;
          row_dist[ia] = bd;
        }
      });
      Best b = {1e30f, 0.0f, 0, 0, i, j, false};
      for (const int ia : A.index_range()) {
        if (row_gap[ia] < b.gap) {
          b = {row_gap[ia], row_dist[ia], ia, row_col[ia], i, j, false};
        }
      }
      /* BFA - gaps (#7373): the closest samples of two parts may face each other across the air
       * (a hand that rests near the hip), while the parts grow into each other elsewhere (the arm
       * at its shoulder). Then the closest pair whose link stays on the object is taken. */
      const float limit = gap_factor * std::max(std::min(thick[i], thick[j]), 1e-9f);
      bool meshes_touch = false;
      for (const int a : shells[i]) {
        for (const int c : shells[j]) {
          meshes_touch |= touching(a, c);
        }
      }
      if (air_length && (meshes_touch || b.gap <= limit)) {
        b.air = air_length(A[b.ia], B[b.ib]) > 0.0f;
        if (b.air) {
          Vector<int> rows(A.size());
          for (const int ia : rows.index_range()) {
            rows[ia] = ia;
          }
          std::stable_sort(rows.begin(), rows.end(), [&](const int x, const int y) {
            return row_gap[x] < row_gap[y];
          });
          /* The nearest rows one by one, then a spread of the rest: the shoulder end of an arm can
           * be far down this list. */
          const int stride = std::max<int>(1, rows.size() / BRIDGE_TRIES);
          for (int k = 0; k < rows.size(); k += k < BRIDGE_TRIES ? 1 : stride) {
            const int ia = rows[k];
            if (!meshes_touch && row_gap[ia] > limit) {
              break;
            }
            if (air_length(A[ia], B[row_col[ia]]) == 0.0f) {
              b = {row_gap[ia], row_dist[ia], ia, row_col[ia], i, j, false};
              break;
            }
          }
        }
      }
      best.append(b);
    }
  }
  Vector<int> parent(nc);
  for (const int i : IndexRange(nc)) {
    parent[i] = i;
  }
  auto find = [&](int x) {
    while (parent[x] != x) {
      parent[x] = parent[parent[x]];
      x = parent[x];
    }
    return x;
  };
  /* BFA - gaps (#7373): every part is first joined by links that stay on the object. */
  std::stable_sort(best.begin(), best.end(), [](const Best &a, const Best &b) {
    return a.air != b.air ? b.air : a.gap < b.gap;
  });
  int joins = 0;
  for (const Best &b : best) {
    const bool near = b.gap <= gap_factor * std::max(std::min(thick[b.i], thick[b.j]), 1e-9f);
    bool meshes_touch = false;
    for (const int a : shells[b.i]) {
      for (const int c : shells[b.j]) {
        meshes_touch |= touching(a, c);
      }
    }
    /* The limit depends on the pair, so a later pair may still qualify. */
    if (!(near || meshes_touch)) {
      continue;
    }
    if (find(b.i) == find(b.j)) {
      continue;
    }
    parent[find(b.i)] = find(b.j);
    const int na = attach(g, sample_meta[b.i][b.ia]);
    const int nb = attach(g, sample_meta[b.j][b.ib]);
    g.link(na, nb);
    joins++;
  }
  return joins;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Joining with shells
 * \{ */

/** BFA - gaps (#7373): a mesh this thick or with this many square edges is a figure of blocks. The
 * toy animals and characters of the tests are at 0.11 and more, or have nothing but square edges;
 * the low-poly character whose hand was joined to its hip is at 0.057. */
constexpr float BLOCK_FIGURE_THICKNESS = 0.1f;
constexpr float BLOCK_FIGURE_SQUARE_EDGES = 0.11f;
/** Centre line pieces up to which links are kept out of the air (the figures of the tests have 12
 * at most). */
constexpr int AIR_MAX_PIECES = 32;

int join_graph_pieces(Graph &graph, const TriMeshRef &mesh)
{
  if (graph.pieces().size() <= 1) {
    return 0;
  }
  const Vector<int> face_label = face_shells(mesh);
  /* Per shell: a quarter of the median inside radius of the nodes nearest to it is how far its
   * triangle boxes are grown for the touch test. */
  Vector<int> labels(face_label.as_span());
  std::sort(labels.begin(), labels.end());
  labels.resize(std::unique(labels.begin(), labels.end()) - labels.begin());
  Vector<Vector<float>> radii(labels.size());
  for (const int n : graph.P.index_range()) {
    if (!graph.adj[n].is_empty() && graph.face[n] >= 0) {
      const int l = std::lower_bound(labels.begin(), labels.end(), face_label[graph.face[n]]) -
                    labels.begin();
      radii[l].append(graph.Rin[n]);
    }
  }
  Vector<int> used_labels;
  Vector<float> eps;
  for (const int l : labels.index_range()) {
    if (radii[l].is_empty()) {
      continue;
    }
    std::sort(radii[l].begin(), radii[l].end());
    const int m = radii[l].size();
    const float median = m % 2 ? radii[l][m / 2] : 0.5f * (radii[l][m / 2 - 1] + radii[l][m / 2]);
    used_labels.append(labels[l]);
    eps.append(0.25f * median);
  }
  Vector<int2> touch;
  /* More than the limit of shells: the gap rule alone decides (Python gets None here). */
  touching_shells(mesh, face_label, used_labels, eps, touch);
  /* BFA - gaps (#7373): a plant of hundreds of leaves has no links without air to find, and
   * looking for them among all pairs took seconds. */
  if (graph.pieces().size() > AIR_MAX_PIECES) {
    return join_pieces(graph, face_label, touch, 1.0f);
  }
  /* BFA - gaps (#7373): which links would run through empty space. Not asked for figures made of
   * thick blocks: their parts grow into each other and the closest pair is the joint, another one
   * took the arms out of the rig. */
  const ShapeMeasures measures = measure_shape(mesh);
  if (measures.thickness >= BLOCK_FIGURE_THICKNESS ||
      measures.square_edges >= BLOCK_FIGURE_SQUARE_EDGES)
  {
    return join_pieces(graph, face_label, touch, 1.0f);
  }
  const SurfaceBVH bvh(mesh.positions, mesh.tris);
  float3 lo = mesh.positions[0], hi = mesh.positions[0];
  for (const float3 &p : mesh.positions) {
    lo = math::min(lo, p);
    hi = math::max(hi, p);
  }
  const AirTest air(mesh.positions, mesh.tris, bvh, math::distance(lo, hi));
  return join_pieces(graph, face_label, touch, 1.0f, [&](const float3 &a, const float3 &b) {
    return air.length(a, b);
  });
}

/** \} */

}  // namespace blender::ed::armature::from_mesh
