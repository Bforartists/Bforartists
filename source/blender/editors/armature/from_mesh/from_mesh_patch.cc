/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh, smart parts (#7373): surface patch, geodesic distance and merge tree.
 * See `from_mesh_patch.hh`.
 */

#include <algorithm>
#include <cmath>
#include <functional>
#include <queue>

#include "BLI_math_vector.hh"

#include "from_mesh_patch.hh"

namespace blender::ed::armature::from_mesh {

/* -------------------------------------------------------------------- */
/** \name Surface patch: a part of the mesh as a graph
 * \{ */

/** The patch of the vertices with `keep[v]`, and the triangles whose three corners are kept. */
Patch make_patch(Span<float3> V, Span<int3> tris, Span<char> keep)
{
  Patch p;
  Vector<int> local(V.size(), -1);
  for (const int v : V.index_range()) {
    if (keep[v]) {
      local[v] = p.P.size();
      p.P.append(V[v]);
      p.global.append(v);
    }
  }
  Vector<uint64_t> keys;
  for (const int3 &t : tris) {
    const int a = local[t.x], b = local[t.y], c = local[t.z];
    if (a < 0 || b < 0 || c < 0) {
      continue;
    }
    const int e[3][2] = {{a, b}, {b, c}, {c, a}};
    for (const auto &k : e) {
      const uint32_t lo = uint32_t(std::min(k[0], k[1])), hi = uint32_t(std::max(k[0], k[1]));
      keys.append((uint64_t(lo) << 32) | hi);
    }
  }
  std::sort(keys.begin(), keys.end());
  keys.resize(std::unique(keys.begin(), keys.end()) - keys.begin());
  const int n = p.P.size();
  Vector<int> degree(n + 1, 0);
  for (const uint64_t k : keys) {
    degree[int(k >> 32)]++;
    degree[int(k & 0xffffffffu)]++;
  }
  p.start = Vector<int>(n + 1, 0);
  for (int i = 0; i < n; i++) {
    p.start[i + 1] = p.start[i] + degree[i];
  }
  p.nbr = Vector<int>(p.start[n], 0);
  Vector<int> fill(n, 0);
  double total = 0.0;
  /* The keys are sorted by (lo, hi), but a vertex gets its smaller neighbours from other keys than
   * its larger ones, so its list is not sorted after this loop: every list is sorted below. */
  for (const uint64_t k : keys) {
    const int a = int(k >> 32), b = int(k & 0xffffffffu);
    p.nbr[p.start[a] + fill[a]++] = b;
    p.nbr[p.start[b] + fill[b]++] = a;
    total += double(math::distance(p.P[a], p.P[b]));
  }
  for (int i = 0; i < n; i++) {
    std::sort(p.nbr.begin() + p.start[i], p.nbr.begin() + p.start[i + 1]);
  }
  p.mean_edge = keys.is_empty() ? 0.0f : float(total / double(keys.size()));
  return p;
}

/** Geodesic distance (along edges) from the sources; unreached vertices get a negative value. */
Vector<float> geodesic(const Patch &p, Span<int> sources)
{
  const int n = p.P.size();
  Vector<float> d(n, -1.0f);
  using Item = std::pair<float, int>;
  std::priority_queue<Item, std::vector<Item>, std::greater<Item>> heap;
  for (const int s : sources) {
    d[s] = 0.0f;
    heap.push({0.0f, s});
  }
  while (!heap.empty()) {
    const Item top = heap.top();
    heap.pop();
    if (top.first > d[top.second]) {
      continue;
    }
    const int u = top.second;
    for (int k = p.start[u]; k < p.start[u + 1]; k++) {
      const int w = p.nbr[k];
      const float nd = top.first + math::distance(p.P[u], p.P[w]);
      if (d[w] < 0.0f || nd < d[w]) {
        d[w] = nd;
        heap.push({nd, w});
      }
    }
  }
  return d;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Merge tree of the geodesic landscape
 * \{ */

MergeTree merge_tree(const Patch &p, Span<float> d)
{
  MergeTree t;
  const int n = p.P.size();
  t.owner = Vector<int>(n, -1);
  Vector<int> order;
  for (int i = 0; i < n; i++) {
    if (d[i] >= 0.0f) {
      order.append(i);
    }
  }
  std::sort(order.begin(), order.end(), [&](const int a, const int b) {
    return d[a] != d[b] ? d[a] < d[b] : a < b;
  });
  t.by_height = order;
  Vector<int> uf(n);
  for (int i = 0; i < n; i++) {
    uf[i] = i;
  }
  /* Branch of a union-find root. */
  Vector<int> branch_of(n, -1);
  Vector<char> done(n, 0);
  auto find = [&](int x) {
    while (uf[x] != x) {
      uf[x] = uf[uf[x]];
      x = uf[x];
    }
    return x;
  };
  for (int k = order.size() - 1; k >= 0; k--) {
    const int v = order[k];
    Vector<int> roots;
    for (int e = p.start[v]; e < p.start[v + 1]; e++) {
      const int w = p.nbr[e];
      if (done[w]) {
        const int r = find(w);
        if (!roots.as_span().contains(r)) {
          roots.append(r);
        }
      }
    }
    done[v] = 1;
    if (roots.is_empty()) {
      Branch b;
      b.peak = v;
      b.birth = d[v];
      b.death = d[v];
      branch_of[v] = t.branches.size();
      t.owner[v] = t.branches.size();
      t.branches.append(b);
      continue;
    }
    /* The survivor is the branch with the highest summit (the lowest vertex id on a tie). */
    int best = roots[0];
    for (const int r : roots) {
      const Branch &a = t.branches[branch_of[r]], &b = t.branches[branch_of[best]];
      if (a.birth > b.birth || (a.birth == b.birth && a.peak < b.peak)) {
        best = r;
      }
    }
    for (const int r : roots) {
      if (r != best) {
        Branch &dying = t.branches[branch_of[r]];
        dying.death = d[v];
        dying.parent = branch_of[best];
        uf[r] = best;
      }
    }
    uf[v] = best;
    t.owner[v] = branch_of[best];
    t.branches[branch_of[best]].death = d[v];
  }
  return t;
}

/** \} */

}  // namespace blender::ed::armature::from_mesh
