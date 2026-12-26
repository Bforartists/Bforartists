/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7301): centre line by mesh contraction. C++ port of
 * `skeleton_contract.py` (round 3 of the Python prototype, `7301_try3\bfa_quick_rig`).
 *
 * Idea followed (published): Au, Tai, Chu, Cohen-Or, Lee, "Skeleton Extraction by Mesh
 * Contraction", SIGGRAPH 2008. (1) Contract the mesh by repeatedly solving
 * `[WL * L ; WH] V' = [0 ; WH * V]` (L cotangent Laplacian, WL grows each step, WH holds the
 * vertices that have already shrunk). (2) Collapse the edges of the contracted mesh, shortest
 * first, until no face is left. (3) Thin out nodes closer than `spacing` local radii.
 * (4) Prune spurs that do not stick out of the branch they sit on. No code of the paper's
 * authors was used; whether the method is patented was not checked (same note as in Python).
 *
 * Connection: takes plain triangles (world space), returns a #CentreLine that
 * `graph_from_centre_line` turns into a #Graph. Pieces that are not connected are NOT joined here.
 *
 * Differences to the Python file (all on purpose, see PORT_NOTES.md):
 * - The linear system is solved by a hand-written Jacobi preconditioned conjugate gradient on the
 *   same implicit mean-curvature form (`squared = 0` in Python, the default); the Au et al.
 *   squared form is not ported, the tool never used it. Eigen was not needed: the matrix-free
 *   product is a few lines and the solve is 3 independent right hand sides on one matrix.
 * - Neighbour sets are sorted vectors, so loops have a fixed order.
 * - The nearest-vertex radius of the pruning uses #KDTree on single precision coordinates.
 * - Dot products are summed in fixed chunks (`ordered_sum`), so the result does not depend on the
 *   thread count.
 *
 * Invariants: everything is scaled to a box diagonal of 1 inside, so the settings are scale free.
 * Vertices closer than 1e-6 of the diagonal are welded first (Python does the same).
 */

#include <algorithm>
#include <cmath>
#include <functional>
#include <limits>
#include <queue>
#include <tuple>

#include "BLI_kdtree_new.hh"
#include "BLI_math_vector.hh"

#include "from_mesh.hh"
#include "from_mesh_intern.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/* -------------------------------------------------------------------- */
/** \name Welding
 * \{ */

struct WeldKey {
  int64_t v[3];
  bool operator<(const WeldKey &o) const
  {
    return std::tie(v[0], v[1], v[2]) < std::tie(o.v[0], o.v[1], o.v[2]);
  }
};

struct WeldedMesh {
  Vector<double3> positions;
  Vector<int3> tris;
};

/** Merge vertices closer than `tol` (grid cells), drop degenerate triangles and unused vertices.
 */
static WeldedMesh weld(const TriMeshRef &mesh, const double tol)
{
  const int n = mesh.positions.size();
  Vector<WeldKey> keys(n);
  for (const int i : IndexRange(n)) {
    const float3 &p = mesh.positions[i];
    for (int c = 0; c < 3; c++) {
      keys[i].v[c] = int64_t(std::nearbyint(double(p[c]) / tol));
    }
  }
  Vector<int> order(n);
  for (const int i : IndexRange(n)) {
    order[i] = i;
  }
  std::stable_sort(order.begin(), order.end(), [&](int a, int b) { return keys[a] < keys[b]; });
  /* Group id in sorted key order, representative = the lowest input index of the group. */
  Vector<int> group_of(n);
  Vector<int> group_first;
  for (const int k : IndexRange(n)) {
    const int i = order[k];
    if (k == 0 || keys[order[k - 1]] < keys[i]) {
      group_first.append(i);
    }
    group_of[i] = group_first.size() - 1;
  }
  Vector<int> remap(group_first.size(), -1);
  WeldedMesh out;
  Vector<int3> tris;
  tris.reserve(mesh.tris.size());
  for (const int3 &t : mesh.tris) {
    const int3 g(group_of[t[0]], group_of[t[1]], group_of[t[2]]);
    if (g[0] == g[1] || g[1] == g[2] || g[0] == g[2]) {
      continue;
    }
    tris.append(g);
  }
  Vector<bool> used(group_first.size(), false);
  for (const int3 &t : tris) {
    used[t[0]] = used[t[1]] = used[t[2]] = true;
  }
  for (const int g : group_first.index_range()) {
    if (used[g]) {
      remap[g] = out.positions.size();
      const float3 &p = mesh.positions[group_first[g]];
      out.positions.append(double3(p.x, p.y, p.z));
    }
  }
  out.tris.reserve(tris.size());
  for (const int3 &t : tris) {
    out.tris.append(int3(remap[t[0]], remap[t[1]], remap[t[2]]));
  }
  return out;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Contraction
 * \{ */

/** Fixed connectivity: unique edges and per-vertex neighbour lists in compressed rows. */
struct ContractMesh {
  int n = 0;
  Span<int3> F;
  Vector<int> edge_a;
  Vector<int> edge_b;
  /** Edge opposite to corner k of face f is `corner_edge[3 * f + k]`. */
  Vector<int> corner_edge;
  Vector<int> row_start;
  Vector<int> row_other;
  Vector<int> row_edge;

  ContractMesh(const int vert_num, Span<int3> faces) : n(vert_num), F(faces)
  {
    const int face_num = F.size();
    Vector<std::pair<int64_t, int>> keyed(face_num * 3);
    for (const int f : IndexRange(face_num)) {
      for (int k = 0; k < 3; k++) {
        const int a = F[f][(k + 1) % 3];
        const int b = F[f][(k + 2) % 3];
        keyed[3 * f + k] = {int64_t(std::min(a, b)) * n + std::max(a, b), 3 * f + k};
      }
    }
    std::sort(keyed.begin(), keyed.end());
    corner_edge.resize(face_num * 3);
    int64_t last_key = -1;
    for (const auto &[key, corner] : keyed) {
      if (key != last_key) {
        edge_a.append(int(key / n));
        edge_b.append(int(key % n));
        last_key = key;
      }
      corner_edge[corner] = edge_a.size() - 1;
    }
    Vector<int> count(n + 1, 0);
    for (const int e : edge_a.index_range()) {
      count[edge_a[e] + 1]++;
      count[edge_b[e] + 1]++;
    }
    for (const int i : IndexRange(n)) {
      count[i + 1] += count[i];
    }
    row_start = count;
    row_other.resize(edge_a.size() * 2);
    row_edge.resize(edge_a.size() * 2);
    Vector<int> fill(row_start.as_span().take_front(n));
    for (const int e : edge_a.index_range()) {
      const int a = edge_a[e], b = edge_b[e];
      row_other[fill[a]] = b;
      row_edge[fill[a]++] = e;
      row_other[fill[b]] = a;
      row_edge[fill[b]++] = e;
    }
  }

  /** Cotangent weight per unique edge, clamped to [1e-3, 100]: negative or huge values make the
   * system unstable on the sliver triangles that contraction produces. */
  void cot_weights(Span<double3> X, MutableSpan<double> w) const
  {
    w.fill(0.0);
    for (const int f : F.index_range()) {
      const double3 &P0 = X[F[f][0]];
      const double3 &P1 = X[F[f][1]];
      const double3 &P2 = X[F[f][2]];
      const double3 e0 = P2 - P1, e1 = P0 - P2, e2 = P1 - P0;
      const double cr = math::length(math::cross(e1, e2)) + 1e-30;
      const double c[3] = {
          -math::dot(e1, e2) / cr, -math::dot(e2, e0) / cr, -math::dot(e0, e1) / cr};
      for (int k = 0; k < 3; k++) {
        w[corner_edge[3 * f + k]] += c[k] * 0.5;
      }
    }
    for (double &value : w) {
      value = std::clamp(value, 1e-3, 100.0);
    }
  }

  /** Area share of every vertex (a third of the triangles around it); returns the total area. */
  double one_ring_area(Span<double3> X, MutableSpan<double> area) const
  {
    area.fill(0.0);
    double total = 0.0;
    for (const int3 &t : F) {
      const double a = math::length(math::cross(X[t[1]] - X[t[0]], X[t[2]] - X[t[0]])) * 0.5;
      total += a;
      area[t[0]] += a;
      area[t[1]] += a;
      area[t[2]] += a;
    }
    for (double &value : area) {
      value /= 3.0;
    }
    return total;
  }
};

/** Per-column dot product (sum over vertices of a_i * b_i, x, y and z apart), repeatable. */
static double3 dot_columns(Span<double3> a, Span<double3> b)
{
  double3 out;
  for (int c = 0; c < 3; c++) {
    out[c] = ordered_sum(a.size(), [&](const int64_t i) { return a[i][c] * b[i][c]; });
  }
  return out;
}

struct ContractStats {
  int steps = 0;
  int cg_total = 0;
  /** Area of the contracted mesh / start area (for the comparison with Python). */
  double area_ratio = 0.0;
};

/**
 * Au et al. contraction on the welded mesh scaled to diagonal 1. Returns false when stopped.
 * Python: `contract`.
 */
static bool contract(const int n,
                     Span<int3> F,
                     const ContractSettings &p,
                     MutableSpan<double3> X,
                     ContractStats &stats,
                     ProgressFn progress)
{
  const ContractMesh M(n, F);
  Vector<double> A0i(n), Ai(n), w(M.edge_a.size()), S(n), wh2(n), diag(n);
  const double A0 = M.one_ring_area(X, A0i);
  const double sl = double(p.growth) * double(p.growth_factor);
  double wl = p.weight_start;
  Vector<double3> B(n), Y(n), R(n), Z(n), Pd(n), Ap(n);
  /* The first `max_iter` steps always run. A thick, flat shape is still a sheet then (gingerbread:
   * 66 % of the area left after 40 steps; the face collapse that follows leaves fat hub nodes that
   * swallow head, neck and chest), so the iteration goes on, up to `max_iter_thick`, as long as
   * more than `thick_area` of the area is left. Shapes that are thin enough pay nothing. */
  for (int it = 0; it < p.max_iter_thick; it++) {
    if (it >= p.max_iter && stats.area_ratio <= p.thick_area) {
      break;
    }
    /* BFA - the extra steps (up to `max_iter_thick`) must not push the progress past 1: the bar
     * would stand still and the callback gets a value outside 0..1. */
    if (progress && !progress(std::min(1.0f, float(it) / float(p.max_iter)))) {
      return false;
    }
    M.cot_weights(X, w);
    M.one_ring_area(X, Ai);
    /* Hold weight: grows where the one-ring has shrunk, so tips that are already thin stay put. */
    for (const int i : IndexRange(n)) {
      wh2[i] = std::clamp(std::pow(A0i[i] / std::max(Ai[i], 1e-30), double(p.hold_power)),
                          1.0,
                          double(p.hold_max));
    }
    /* Jacobi preconditioner: diagonal of (-wl L + wh2) is wl * S_i + wh2, S_i = sum_j w_ij. */
    threading::parallel_for(IndexRange(n), 4096, [&](const IndexRange range) {
      for (const int i : range) {
        double s = 0.0;
        for (int k = M.row_start[i]; k < M.row_start[i + 1]; k++) {
          s += w[M.row_edge[k]];
        }
        S[i] = s;
        diag[i] = wl * s + wh2[i];
      }
    });
    /* (-wl L + wh2) Y: L is symmetric, (L Y)_i = sum_j w_ij (Y_j - Y_i). */
    auto apply = [&](Span<double3> in, MutableSpan<double3> out) {
      threading::parallel_for(IndexRange(n), 2048, [&](const IndexRange range) {
        for (const int i : range) {
          double3 sum(0.0);
          for (int k = M.row_start[i]; k < M.row_start[i + 1]; k++) {
            sum += w[M.row_edge[k]] * in[M.row_other[k]];
          }
          out[i] = wl * (S[i] * in[i] - sum) + wh2[i] * in[i];
        }
      });
    };
    for (const int i : IndexRange(n)) {
      B[i] = wh2[i] * X[i];
      Y[i] = X[i];
    }
    apply(Y, Ap);
    double bn2 = 0.0;
    for (const int i : IndexRange(n)) {
      R[i] = B[i] - Ap[i];
      Z[i] = R[i] / diag[i];
      Pd[i] = Z[i];
      bn2 += math::dot(B[i], B[i]);
    }
    double3 rz = dot_columns(R, Z);
    const double bn = std::sqrt(bn2) + 1e-30;
    int k = 0;
    for (; k < p.cg_iterations; k++) {
      apply(Pd, Ap);
      const double3 pap = dot_columns(Pd, Ap);
      double3 alpha;
      for (int c = 0; c < 3; c++) {
        alpha[c] = rz[c] / std::max(pap[c], 1e-300);
      }
      double rn2 = 0.0;
      for (const int i : IndexRange(n)) {
        Y[i] += alpha * Pd[i];
        R[i] -= alpha * Ap[i];
        rn2 += math::dot(R[i], R[i]);
      }
      if (std::sqrt(rn2) / bn < p.cg_tolerance) {
        break;
      }
      for (const int i : IndexRange(n)) {
        Z[i] = R[i] / diag[i];
      }
      const double3 rz2 = dot_columns(R, Z);
      double3 beta;
      for (int c = 0; c < 3; c++) {
        beta[c] = rz2[c] / std::max(rz[c], 1e-300);
      }
      for (const int i : IndexRange(n)) {
        Pd[i] = Z[i] + beta * Pd[i];
      }
      rz = rz2;
    }
    stats.cg_total += std::min(k, p.cg_iterations - 1) + 1;
    for (const int i : IndexRange(n)) {
      X[i] = Y[i];
    }
    /* Capped, otherwise nothing can hold the thin parts any more. */
    wl = std::min(wl * sl, double(p.weight_max));
    stats.steps = it + 1;
    Vector<double> tmp(n);
    const double At2 = M.one_ring_area(X, tmp);
    stats.area_ratio = At2 / A0;
    if (At2 / A0 < p.area_stop) {
      break;
    }
  }
  return true;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Edge collapse
 * \{ */

/**
 * Edge collapse on a face and edge structure with a lazy heap. The position of a node is the mean
 * of the contracted positions of the vertices it holds. Python: `_Collapser`.
 */
struct Collapser {
  struct HeapItem {
    double key;
    int a, b, va, vb;
    bool operator>(const HeapItem &o) const
    {
      return std::tie(key, a, b, va, vb) > std::tie(o.key, o.a, o.b, o.va, o.vb);
    }
  };
  using Heap = std::priority_queue<HeapItem, std::vector<HeapItem>, std::greater<HeapItem>>;

  int n;
  Vector<double3> pos;
  Vector<int> cnt;
  Vector<bool> alive;
  Vector<int> ver;
  Vector<int> parent;
  Vector<int3> faces;
  Vector<bool> face_alive;
  Vector<Vector<int>> vf;
  Vector<Vector<int>> adj;
  int nfaces = 0;
  /** Phase 2: radius per node (mean distance of its vertices), merged on collapse. */
  Vector<double> rad;
  bool track_radius = false;

  Collapser(Span<double3> X, Span<int3> F) : n(X.size())
  {
    pos = Vector<double3>(X);
    cnt.resize(n, 1);
    alive.resize(n, true);
    ver.resize(n, 0);
    parent.resize(n);
    for (const int i : IndexRange(n)) {
      parent[i] = i;
    }
    faces = Vector<int3>(F);
    face_alive.resize(F.size(), true);
    vf.resize(n);
    adj.resize(n);
    for (const int f : F.index_range()) {
      const int3 &t = F[f];
      for (int k = 0; k < 3; k++) {
        vf[t[k]].append(f);
        sorted_set::insert(adj[t[k]], t[(k + 1) % 3]);
        sorted_set::insert(adj[t[k]], t[(k + 2) % 3]);
      }
    }
    /* Faces were appended in increasing order, so the lists are sorted already. */
    nfaces = F.size();
  }

  double length(const int a, const int b) const
  {
    return math::distance(pos[a], pos[b]);
  }

  /** Merge node b into node a. */
  void collapse(const int a, const int b)
  {
    if (track_radius) {
      const double ca = std::max(cnt[a], 1), cb = std::max(cnt[b], 1);
      rad[a] = (rad[a] * ca + rad[b] * cb) / (ca + cb);
    }
    const double ca = cnt[a], cb = cnt[b], t = ca + cb;
    pos[a] = (pos[a] * ca + pos[b] * cb) / t;
    cnt[a] = int(t);
    alive[b] = false;
    parent[b] = a;
    ver[a]++;
    const Vector<int> faces_of_b = vf[b];
    for (const int f : faces_of_b) {
      int3 &tri = faces[f];
      if (tri[0] == a || tri[1] == a || tri[2] == a) {
        for (int k = 0; k < 3; k++) {
          sorted_set::erase(vf[tri[k]], f);
        }
        face_alive[f] = false;
        nfaces--;
      }
      else {
        for (int k = 0; k < 3; k++) {
          if (tri[k] == b) {
            tri[k] = a;
          }
        }
        sorted_set::insert(vf[a], f);
      }
    }
    vf[b].clear();
    sorted_set::erase(adj[a], b);
    const Vector<int> adj_of_b = adj[b];
    for (const int nb : adj_of_b) {
      if (nb != a) {
        sorted_set::erase(adj[nb], b);
        sorted_set::insert(adj[nb], a);
        sorted_set::insert(adj[a], nb);
      }
    }
    adj[b].clear();
  }

  /** Phase 1: collapse the shortest edge that lies in a face until no face is left. */
  void run_faces()
  {
    Heap heap;
    for (int a = 0; a < n; a++) {
      for (const int b : adj[a]) {
        if (a < b) {
          heap.push({length(a, b), a, b, 0, 0});
        }
      }
    }
    while (!heap.empty() && nfaces > 0) {
      const HeapItem item = heap.top();
      heap.pop();
      const int a = item.a, b = item.b;
      if (!(alive[a] && alive[b]) || ver[a] != item.va || ver[b] != item.vb) {
        continue;
      }
      /* The edge is no longer in a face: it stays a skeleton edge. */
      if (!sorted_set::intersects(vf[a], vf[b])) {
        continue;
      }
      collapse(a, b);
      for (const int nb : adj[a]) {
        if (sorted_set::intersects(vf[a], vf[nb])) {
          heap.push({length(a, nb), a, nb, ver[a], ver[nb]});
        }
      }
    }
  }

  /** Phase 2: collapse every edge shorter than `limit` (in summed radii). */
  void run_short(const double limit, const double radius_floor)
  {
    auto radius_of = [&](const int a) { return std::max(rad[a], radius_floor); };
    auto key = [&](const int a, const int b) {
      return length(a, b) / std::max(radius_of(a) + radius_of(b), 1e-12);
    };
    Heap heap;
    for (int a = 0; a < n; a++) {
      if (alive[a]) {
        for (const int b : adj[a]) {
          if (a < b) {
            heap.push({key(a, b), a, b, ver[a], ver[b]});
          }
        }
      }
    }
    while (!heap.empty()) {
      const HeapItem item = heap.top();
      heap.pop();
      const int a = item.a, b = item.b;
      if (!(alive[a] && alive[b]) || ver[a] != item.va || ver[b] != item.vb) {
        continue;
      }
      if (item.key >= limit) {
        break;
      }
      collapse(a, b);
      for (const int nb : adj[a]) {
        heap.push({key(a, nb), a, nb, ver[a], ver[nb]});
      }
    }
  }

  /** Root node of every vertex (union-find with path compression). */
  Vector<int> roots()
  {
    Vector<int> out(n);
    for (int i = 0; i < n; i++) {
      int r = i;
      while (parent[r] != r) {
        r = parent[r];
      }
      int j = i;
      while (parent[j] != r) {
        const int next = parent[j];
        parent[j] = r;
        j = next;
      }
      out[i] = r;
    }
    return out;
  }
};

/** \} */

/* -------------------------------------------------------------------- */
/** \name Spur pruning
 * \{ */

struct SpurCandidate {
  double ratio;
  int end;
  Vector<int> path;
};

/**
 * Every end branch as (ratio, end node, path end -> junction). ratio = (branch length + radius of
 * its end) / largest radius of the junction and its other neighbours. Bare chains (no junction)
 * are skipped. Python: `spur_candidates`.
 */
static Vector<SpurCandidate> spur_candidates(Span<double3> P,
                                             Span<double> R,
                                             const Vector<Vector<int>> &adj)
{
  Vector<SpurCandidate> out;
  const int n = adj.size();
  for (int l = 0; l < n; l++) {
    if (adj[l].size() != 1) {
      continue;
    }
    Vector<int> path = {l};
    int prev = -1, cur = l;
    double length = 0.0;
    int junction = -1;
    bool found = false;
    while (true) {
      int next = -1;
      for (const int x : adj[cur]) {
        if (x != prev) {
          next = x;
          break;
        }
      }
      if (cur != l && adj[cur].size() != 2) {
        junction = adj[cur].size() >= 3 ? cur : -1;
        found = true;
        break;
      }
      if (next < 0) {
        break;
      }
      length += math::distance(P[next], P[cur]);
      prev = cur;
      cur = next;
      path.append(cur);
      if (path.size() > n) {
        break;
      }
    }
    if (!found || junction < 0) {
      continue;
    }
    /* Max, not mean: sibling stubs of a blob hub must not lower the reference. */
    double rref = R[junction];
    const int came_from = path[path.size() - 2];
    for (const int x : adj[junction]) {
      if (x != came_from) {
        rref = std::max(rref, R[x]);
      }
    }
    out.append({(length + R[l]) / std::max(rref, 1e-12), l, std::move(path)});
  }
  return out;
}

/**
 * Remove end branches whose ratio is below `k`: they do not stick out of the branch they sit on
 * by more than k of its radii. Weakest first; a junction keeps at least two branches.
 * Python: `prune_spurs` of skeleton_contract.
 */
static int prune_spurs(Span<double3> P, Span<double> R, Vector<Vector<int>> &adj, const double k)
{
  int removed = 0;
  while (true) {
    Vector<SpurCandidate> cands;
    for (SpurCandidate &c : spur_candidates(P, R, adj)) {
      if (c.ratio < k) {
        cands.append(std::move(c));
      }
    }
    if (cands.is_empty()) {
      return removed;
    }
    std::stable_sort(
        cands.begin(), cands.end(), [](const SpurCandidate &a, const SpurCandidate &b) {
          return a.ratio < b.ratio;
        });
    bool did = false;
    for (const SpurCandidate &c : cands) {
      const int j = c.path.last();
      if (adj[j].size() < 3 || adj[c.end].size() != 1) {
        continue;
      }
      bool interior_branch = false;
      for (int i = 0; i < c.path.size() - 1; i++) {
        if (adj[c.path[i]].size() > 2) {
          interior_branch = true;
        }
      }
      if (interior_branch) {
        continue;
      }
      for (int i = 0; i < c.path.size() - 1; i++) {
        const int q = c.path[i];
        for (const int nb : Vector<int>(adj[q])) {
          sorted_set::erase(adj[nb], q);
        }
        adj[q].clear();
        removed++;
      }
      did = true;
    }
    if (!did) {
      return removed;
    }
  }
}

/** Detail 0..1 -> spur threshold in local radii: 8 * (1 - detail)^1.2 (value of the prototype). */
static double prune_threshold(const double detail)
{
  const double d = std::clamp(detail, 0.0, 1.0);
  return 8.0 * std::pow(1.0 - d, 1.2);
}

/** \} */

}  // namespace

/* -------------------------------------------------------------------- */
/** \name Entry point
 * \{ */

CentreLine contract_centre_line(const TriMeshRef &mesh,
                                const ContractSettings &settings,
                                ProgressFn progress)
{
  CentreLine out;
  if (mesh.positions.is_empty() || mesh.tris.is_empty()) {
    return out;
  }
  double t0 = now_seconds();
  float3 lo = mesh.positions[0], hi = mesh.positions[0];
  for (const float3 &p : mesh.positions) {
    lo = math::min(lo, p);
    hi = math::max(hi, p);
  }
  const double diag = math::distance(double3(lo), double3(hi));
  const double3 c0 = (double3(lo) + double3(hi)) / 2.0;
  WeldedMesh welded = weld(mesh, 1e-6 * diag);
  const int nv = welded.positions.size();
  if (nv == 0) {
    return out;
  }
  Vector<double3> Vn(nv);
  for (const int i : IndexRange(nv)) {
    Vn[i] = (welded.positions[i] - c0) / diag;
  }
  out.timing.append({"build", now_seconds() - t0});

  t0 = now_seconds();
  Vector<double3> X = Vn;
  ContractStats cstats;
  if (!contract(nv, welded.tris, settings, X, cstats, progress)) {
    out.finished = false;
    return out;
  }
  out.timing.append({"contract", now_seconds() - t0});

  t0 = now_seconds();
  Collapser C(X, welded.tris);
  C.run_faces();
  /* Vertex weights for centring: one-ring area of the ORIGINAL mesh, so dense and sparse regions
   * count alike. */
  Vector<double> Wv(nv);
  ContractMesh(nv, welded.tris).one_ring_area(Vn, Wv);
  for (double &w : Wv) {
    w = std::max(w, 1e-30);
  }

  struct Snapshot {
    Vector<int> alive;
    Vector<int> node_index;
    Vector<int> vnode;
    Vector<double3> Pn;
    Vector<double> Rn;
  };
  auto snapshot = [&]() {
    Snapshot s;
    const Vector<int> root = C.roots();
    s.node_index.resize(nv, -1);
    for (const int i : IndexRange(nv)) {
      if (C.alive[i]) {
        s.node_index[i] = s.alive.size();
        s.alive.append(i);
      }
    }
    const int nn = s.alive.size();
    s.vnode.resize(nv);
    for (const int i : IndexRange(nv)) {
      s.vnode[i] = s.node_index[root[i]];
    }
    /* Node = area-weighted mean of the ORIGINAL vertices that collapsed into it. The contraction
     * shortens limbs at their tips; the mean of the cross-section ring is the true centre again.
     */
    Vector<double> sw(nn, 0.0);
    s.Pn.resize(nn, double3(0.0));
    for (const int i : IndexRange(nv)) {
      sw[s.vnode[i]] += Wv[i];
      s.Pn[s.vnode[i]] += Wv[i] * Vn[i];
    }
    for (const int k : IndexRange(nn)) {
      s.Pn[k] /= std::max(sw[k], 1e-30);
    }
    s.Rn.resize(nn, 0.0);
    for (const int i : IndexRange(nv)) {
      s.Rn[s.vnode[i]] += Wv[i] * math::distance(Vn[i], s.Pn[s.vnode[i]]);
    }
    for (const int k : IndexRange(nn)) {
      s.Rn[k] /= std::max(sw[k], 1e-30);
    }
    return s;
  };

  Snapshot snap = snapshot();
  const int nodes_after_faces = snap.alive.size();
  /* Phase 2: thin out nodes closer than spacing * radius. */
  C.rad.resize(nv, 0.0);
  for (const int k : snap.alive.index_range()) {
    const int a = snap.alive[k];
    C.pos[a] = snap.Pn[k];
    C.rad[a] = snap.Rn[k];
  }
  C.track_radius = true;
  const double spacing = settings.spacing;
  C.run_short(spacing / 2.0, settings.min_spacing / std::max(spacing, 1e-9));
  snap = snapshot();
  const int nn = snap.alive.size();
  Vector<Vector<int>> adj(nn);
  for (const int k : IndexRange(nn)) {
    for (const int b : C.adj[snap.alive[k]]) {
      const int nb = snap.node_index[b];
      if (nb >= 0 && nb != k) {
        sorted_set::insert(adj[k], nb);
      }
    }
  }
  out.timing.append({"extract", now_seconds() - t0});

  t0 = now_seconds();
  /* Radius for the pruning: distance to the nearest original vertex (a slight over-estimate of the
   * distance to the surface, by at most the vertex spacing). The radius from the mean distance of
   * mapped vertices is unreliable for nodes that hold only a few vertices (hubs of blobs). */
  Vector<float3> vn_f(nv);
  for (const int i : IndexRange(nv)) {
    vn_f[i] = float3(Vn[i]);
  }
  const KDTree<float3> kd(vn_f.as_span());
  Vector<double> Rin(nn);
  threading::parallel_for(IndexRange(nn), 256, [&](const IndexRange range) {
    for (const int k : range) {
      float d_sq = 0.0f;
      kd.find_nearest(float3(snap.Pn[k]), std::numeric_limits<float>::max(), &d_sq);
      Rin[k] = std::sqrt(double(d_sq));
    }
  });
  const double kprune = prune_threshold(settings.detail) * settings.prune_scale;
  const int removed = prune_spurs(snap.Pn, Rin, adj, kprune);
  Vector<int> new_id(nn, -1);
  Vector<int> keep;
  for (const int i : IndexRange(nn)) {
    if (!adj[i].is_empty()) {
      new_id[i] = keep.size();
      keep.append(i);
    }
  }
  if (keep.is_empty()) {
    for (const int i : IndexRange(nn)) {
      new_id[i] = i;
      keep.append(i);
    }
  }
  for (const int i : keep) {
    const double3 pw = snap.Pn[i] * diag + c0;
    out.positions.append(float3(pw));
    out.radii.append(float(snap.Rn[i] * diag));
  }
  for (const int a : keep) {
    for (const int b : adj[a]) {
      if (a < b && new_id[b] >= 0) {
        out.edges.append(int2(new_id[a], new_id[b]));
      }
    }
  }
  out.timing.append({"prune", now_seconds() - t0});
  double total = 0.0;
  for (const NamedValue &t : out.timing) {
    total += t.value;
  }
  out.timing.append({"total", total});
  out.info.append({"vertices", double(nv)});
  out.info.append({"triangles", double(welded.tris.size())});
  out.info.append({"contract_steps", double(cstats.steps)});
  out.info.append({"cg_total", double(cstats.cg_total)});
  out.info.append({"area_ratio", cstats.area_ratio});
  {
    double checksum = 0.0;
    for (const double3 &x : X) {
      checksum += math::length(x);
    }
    out.info.append({"contracted_checksum", checksum});
  }
  out.info.append({"nodes_after_faces", double(nodes_after_faces)});
  out.info.append({"nodes_before_prune", double(nn)});
  out.info.append({"removed_by_prune", double(removed)});
  out.info.append({"nodes_final", double(out.positions.size())});
  return out;
}

/** \} */

}  // namespace blender::ed::armature::from_mesh
