/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7301): hubs, roots, the tree over a centre line, the child that
 * continues a chain, and the placing of junctions. C++ port of the second half of `graph.py`
 * (round 3 after the review).
 *
 * - #merge_hubs: the centre-line methods put several junctions into a thick part (palm, octopus
 *   body); junctions closer than one local radius become one hub, so the limbs leave one place.
 * - #choose_root: LOWEST (things stand on the ground), THICKEST, CURSOR.
 * - #make_tree: shortest-path tree from the root, cycles cut. On a symmetric centre line the tree
 *   is grown on the primary half only and mirrored, so both sides come out the same.
 * - #through_child: which child continues the chain at a junction (volume beyond, straightness,
 *   symmetric forks end the chain, side limbs that turn back are not taken).
 * - #place_junctions: a limb starts where it leaves the volume of its parent line, not at the hub.
 *
 * Invariants:
 * - Tree arrays are indexed by graph node id and grow with the graph (#Tree::grow).
 * - parent -1 = root, -2 = removed. A removed node has no graph edges.
 * - Python used sets and dicts; every loop here has a fixed order (sorted neighbour lists, ids).
 */

#include <algorithm>
#include <cmath>
#include <functional>
#include <queue>

#include "BLI_math_vector.hh"

#include "from_mesh_intern.hh"
#include "from_mesh_rig.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/** Constants of `graph.py`. */
constexpr float MIRROR_TWIN_RATIO = 0.7f;
constexpr float STRAIGHT_BONUS = 0.25f;
constexpr float FOLD_BACK_DEG = 120.0f;

static float3 unit(const float3 &v)
{
  const float n = math::length(v);
  return n > 1e-12f ? v / n : float3(0.0f);
}

/** Dijkstra distances (edge lengths) from `src` inside one piece. */
static Vector<float> dist_from(const Graph &g, const int src)
{
  Vector<float> dist(g.size(), 1e30f);
  using Item = std::pair<float, int>;
  std::priority_queue<Item, std::vector<Item>, std::greater<Item>> heap;
  dist[src] = 0.0f;
  heap.push({0.0f, src});
  while (!heap.empty()) {
    const auto [d, u] = heap.top();
    heap.pop();
    if (d > dist[u]) {
      continue;
    }
    for (const int v : g.adj[u]) {
      const float nd = d + math::distance(g.P[u], g.P[v]);
      if (nd < dist[v]) {
        dist[v] = nd;
        heap.push({nd, v});
      }
    }
  }
  return dist;
}

}  // namespace

/* -------------------------------------------------------------------- */
/** \name Hubs
 * \{ */

int merge_hubs(Graph &g,
               const SurfaceBVH *bvh,
               const float factor,
               const std::optional<float> x0,
               const Vector<bool> *only)
{
  constexpr int max_rounds = 60;
  struct Cand {
    float length;
    int u, w;
    Vector<int> path;
  };
  int merged = 0;
  for (int round = 0; round < max_rounds; round++) {
    Vector<Cand> cands;
    for (int u = 0; u < g.size(); u++) {
      if (g.adj[u].size() < 3) {
        continue;
      }
      for (const int v0 : g.adj[u]) {
        Vector<int> path;
        float length = 0.0f;
        int prev = u, cur = v0;
        while (true) {
          length += math::distance(g.P[cur], g.P[prev]);
          if (g.adj[cur].size() != 2 || cur == u) {
            break;
          }
          path.append(cur);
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
          if (length > 4.0f * std::max(g.Rin[u], 1e-9f)) {
            break;
          }
        }
        if (cur != u && g.adj[cur].size() >= 3 &&
            length < factor * std::max({g.Rin[u], g.Rin[cur], 1e-9f}))
        {
          if (only != nullptr) {
            /* Symmetric centre line: only hubs ON the plane merge (a side hub would break it). */
            bool all = u < only->size() && (*only)[u] && cur < only->size() && (*only)[cur];
            for (const int p : path) {
              all &= p < only->size() && (*only)[p];
            }
            if (!all) {
              continue;
            }
          }
          cands.append({length, u, cur, std::move(path)});
        }
      }
    }
    if (cands.is_empty()) {
      break;
    }
    std::stable_sort(cands.begin(), cands.end(), [](const Cand &a, const Cand &b) {
      return a.length < b.length;
    });
    Vector<bool> used(g.size(), false);
    int did = 0;
    for (const Cand &c : cands) {
      bool path_used = false;
      for (const int p : c.path) {
        path_used |= used[p];
      }
      if (used[c.u] || used[c.w] || path_used || g.adj[c.u].size() < 3 || g.adj[c.w].size() < 3) {
        continue;
      }
      const int u = c.u, w = c.w;
      used[u] = used[w] = true;
      for (const int p : c.path) {
        used[p] = true;
      }
      float3 mid = 0.5f * (g.P[u] + g.P[w]);
      const float rr = std::max(g.Rin[u], g.Rin[w]);
      const float rR = std::max(g.R[u], g.R[w]);
      if (x0.has_value() && std::abs(mid.x - *x0) <= 0.6f * rr) {
        mid.x = *x0;
      }
      for (const int p : c.path) {
        const Vector<int> nb = g.adj[p];
        for (const int y : nb) {
          g.unlink(p, y);
        }
      }
      const Vector<int> wn = g.adj[w];
      for (const int y : wn) {
        g.unlink(w, y);
        if (y != u && !c.path.as_span().contains(y)) {
          g.link(u, y);
        }
      }
      sorted_set::erase(g.adj[u], w);
      g.P[u] = mid;
      g.R[u] = rR;
      g.Rin[u] = rr;
      if (bvh != nullptr) {
        const SurfaceBVH::Nearest hit = bvh->nearest(mid);
        if (hit.tri >= 0) {
          g.Rin[u] = std::max(hit.distance, 0.6f * rR);
        }
      }
      did++;
    }
    merged += did;
    if (!did) {
      break;
    }
  }
  return merged;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Root
 * \{ */

int choose_root(const Graph &g,
                Span<int> comp,
                const RootMode mode,
                const float3 *cursor,
                const float ground_band)
{
  Vector<float> Z;
  for (const int i : comp) {
    Z.append(g.P[i].z - g.Rin[i]);
  }
  if (mode == RootMode::Cursor && cursor != nullptr) {
    int best = comp[0];
    float bd = 1e30f;
    for (const int i : comp) {
      const float d = math::distance(g.P[i], *cursor);
      if (d < bd) {
        bd = d;
        best = i;
      }
    }
    return best;
  }
  if (mode == RootMode::Thickest) {
    int best = comp[0];
    for (const int i : comp) {
      if (g.Rin[i] > g.Rin[best]) {
        best = i;
      }
    }
    return best;
  }
  float zmin = 1e30f, zmax = -1e30f;
  for (const int k : comp.index_range()) {
    zmin = std::min(zmin, Z[k]);
    zmax = std::max(zmax, g.P[comp[k]].z + g.Rin[comp[k]]);
  }
  const float band = zmin + ground_band * std::max(zmax - zmin, 1e-9f);
  Vector<int> S;
  for (const int k : comp.index_range()) {
    if (Z[k] <= band) {
      S.append(comp[k]);
    }
  }
  if (S.size() == 1) {
    return S[0];
  }
  /* A piece without junctions on the ground (snake, scarf, hose ring) is rooted at its LOWER END,
   * a ring at its lowest node (review patch: "nearest to all ground nodes" is its middle, which
   * split the run into two chains). */
  size_t max_deg = 0;
  for (const int i : comp) {
    max_deg = std::max<size_t>(max_deg, g.adj[i].size());
  }
  if (max_deg <= 2) {
    Vector<int> ends;
    for (const int i : comp) {
      if (g.adj[i].size() == 1) {
        ends.append(i);
      }
    }
    Span<int> pool = ends.size() == 2 ? Span<int>(ends) : comp;
    int best = pool[0];
    for (const int i : pool) {
      if (g.P[i].z - g.Rin[i] < g.P[best].z - g.Rin[best]) {
        best = i;
      }
    }
    return best;
  }
  if (S.size() > 40) {
    /* Keep the work small: the 40 lowest ground nodes are enough to find the centre. */
    std::stable_sort(S.begin(), S.end(), [&](const int a, const int b) {
      return g.P[a].z - g.Rin[a] < g.P[b].z - g.Rin[b];
    });
    S.resize(40);
  }
  Vector<Vector<float>> D;
  for (const int l : S) {
    D.append(dist_from(g, l));
  }
  int best = -1;
  double best_max = 0.0, best_sum = 0.0;
  for (const int i : comp) {
    double mx = 0.0, sum = 0.0;
    for (const Vector<float> &d : D) {
      mx = std::max<double>(mx, d[i]);
      sum += d[i];
    }
    mx = std::round(mx * 1e9) / 1e9;
    if (best < 0 || mx < best_max || (mx == best_max && sum < best_sum)) {
      best = i;
      best_max = mx;
      best_sum = sum;
    }
  }
  return best;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Tree
 * \{ */

void Tree::grow()
{
  parent.append(-1);
  children.append({});
  through.append(-1);
  placed.append(false);
  stops.append(false);
}

Vector<int> Tree::order() const
{
  Vector<int> out, stack = {root};
  /* BFA - every node once, whatever the links say. #make_tree gives a tree (the primary half is
   * grown as one, the other half is its mirror image), but when that once did not hold, this loop
   * used up the memory and crashed. A wrong link now costs a bone, not the program. */
  Vector<bool> seen(children.size(), false);
  while (!stack.is_empty()) {
    const int u = stack.pop_last();
    if (seen[u]) {
      continue;
    }
    seen[u] = true;
    out.append(u);
    for (int k = children[u].size() - 1; k >= 0; k--) {
      stack.append(children[u][k]);
    }
  }
  return out;
}

int Tree::insert_on_edge(const int u, const int v, const float t)
{
  const int w = g->split_edge(u, v, t);
  grow();
  parent[w] = u;
  parent[v] = w;
  for (int &c : children[u]) {
    if (c == v) {
      c = w;
    }
  }
  children[w] = {v};
  if (through[u] == v) {
    through[u] = w;
  }
  through[w] = v;
  return w;
}

Tree make_tree(Graph &g, const int root)
{
  Tree T;
  T.g = &g;
  T.root = root;
  const int n = g.size();
  T.parent.resize(n, -1);
  T.children.resize(n);
  T.through.resize(n, -1);
  T.placed.resize(n, false);
  T.stops.resize(n, false);
  /* A pure ring (every node has two neighbours) is cut AT the root, so it is one chain that runs
   * all the way round instead of two chains from the root that meet on the far side. */
  {
    bool ring = true;
    Vector<bool> seen(n, false);
    seen[root] = true;
    Vector<int> stack = {root};
    int count = 1;
    while (!stack.is_empty() && ring) {
      const int u = stack.pop_last();
      if (g.adj[u].size() != 2) {
        ring = false;
      }
      for (const int v : g.adj[u]) {
        if (!seen[v]) {
          seen[v] = true;
          count++;
          stack.append(v);
        }
      }
    }
    if (ring && count > 2) {
      int higher = g.adj[root][0];
      for (const int v : g.adj[root]) {
        if (g.P[v].z > g.P[higher].z) {
          higher = v;
        }
      }
      g.unlink(root, higher);
    }
  }
  Vector<float> dist(n, 1e30f);
  Vector<int> par(n, -3); /* -3 = not reached */
  using Item = std::pair<float, int>;
  std::priority_queue<Item, std::vector<Item>, std::greater<Item>> heap;
  dist[root] = 0.0f;
  par[root] = -1;
  heap.push({0.0f, root});
  const bool use_primary = !g.primary.is_empty();
  /* BFA - a root on the mirrored half (a piece without a node on the plane) grows nothing: its
   * twin on the primary half makes both sides. #place_junctions of an earlier piece can link such
   * a root to the plane (seen with a low Max Bones and a Variation). Growing from it, the
   * mirroring below gave the root a parent of its own, and #Tree::order went round in that loop
   * until the memory was used up. */
  const bool mirrored_root = use_primary && !g.is_primary(root);
  while (!heap.empty()) {
    const auto [d, u] = heap.top();
    heap.pop();
    if (d > dist[u]) {
      continue;
    }
    for (const int v : g.adj[u]) {
      if (mirrored_root || (use_primary && !g.is_primary(v))) {
        continue;
      }
      const float nd = d + math::distance(g.P[u], g.P[v]);
      if (nd < dist[v] - 1e-12f) {
        dist[v] = nd;
        par[v] = u;
        heap.push({nd, v});
      }
    }
  }
  Vector<int> reached;
  for (int v = 0; v < n; v++) {
    if (par[v] != -3) {
      reached.append(v);
    }
  }
  if (use_primary) {
    /* ... and mirrored: the mirror image of a node hangs on the mirror image of its parent (a
     * plane node is its own image), so both sides are the same tree. */
    for (const int v : reached) {
      if (par[v] < 0) {
        continue; /* The root (a node added later has no entry in #Graph::partner). */
      }
      const int m = g.partner[v];
      if (m != v) {
        par[m] = g.partner[par[v]];
      }
    }
    reached.clear();
    for (int v = 0; v < n; v++) {
      if (par[v] != -3) {
        reached.append(v);
      }
    }
  }
  for (const int v : reached) {
    if (par[v] >= 0) {
      T.parent[v] = par[v];
    }
  }
  for (const int v : reached) {
    if (par[v] >= 0) {
      T.children[par[v]].append(v);
    }
  }
  /* Cut every edge that is not in the tree (cycle closure). */
  for (const int v : reached) {
    const Vector<int> nb = g.adj[v];
    for (const int w : nb) {
      if (T.parent[v] != w && T.parent[w] != v) {
        g.unlink(v, w);
      }
    }
  }
  for (Vector<int> &c : T.children) {
    std::sort(c.begin(), c.end());
  }
  return T;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Through child
 * \{ */

namespace {

/** Like walking forward but follows the stored through child (or the thickest), so #through_child
 * is not called recursively. */
static Vector<int> walk_forward_plain(const Tree &T, const int start, const float length)
{
  const Graph &g = *T.g;
  Vector<int> out = {start};
  float acc = 0.0f;
  int cur = start;
  while (!T.children[cur].is_empty() && acc < length) {
    int nx;
    if (T.through[cur] >= 0 && T.children[cur].as_span().contains(T.through[cur])) {
      nx = T.through[cur];
    }
    else {
      nx = T.children[cur][0];
      for (const int c : T.children[cur]) {
        if (g.Rin[c] > g.Rin[nx]) {
          nx = c;
        }
      }
    }
    acc += math::distance(g.P[nx], g.P[cur]);
    out.append(nx);
    cur = nx;
  }
  return out;
}

/** Volume carried beyond the junction j along its child c: sum of (mean inside radius of the
 * edge)^2 x edge length over the edge j->c and everything below c. */
static float volume_beyond(const Tree &T, const int j, const int c)
{
  const Graph &g = *T.g;
  double tot = 0.0;
  Vector<std::pair<int, int>> stack = {{j, c}};
  while (!stack.is_empty()) {
    const auto [a, b] = stack.pop_last();
    const float r = 0.5f * (g.Rin[a] + g.Rin[b]);
    tot += double(r) * r * math::distance(g.P[b], g.P[a]);
    for (const int x : T.children[b]) {
      stack.append({b, x});
    }
  }
  return float(tot);
}

}  // namespace

int through_child(Tree &T, const int j)
{
  if (T.stops[j]) {
    return -1;
  }
  if (T.through[j] >= 0 && T.children[j].as_span().contains(T.through[j])) {
    return T.through[j];
  }
  const Vector<int> &ch = T.children[j];
  if (ch.size() == 1) {
    T.through[j] = ch[0];
    return ch[0];
  }
  const Graph &g = *T.g;
  const float rj = std::max(g.Rin[j], 1e-9f);
  Vector<float> vol(ch.size());
  for (const int k : ch.index_range()) {
    vol[k] = volume_beyond(T, j, ch[k]);
  }
  if (T.has_mirror && T.parent[j] >= 0) {
    /* A symmetric fork (two children on opposite sides of the plane that carry about the same
     * volume: the two ears of a head, two horns, the halves of a pelvis) ends the chain. */
    Vector<int> top;
    for (int k = 0; k < ch.size(); k++) {
      top.append(k);
    }
    std::stable_sort(
        top.begin(), top.end(), [&](const int a, const int b) { return vol[a] > vol[b]; });
    /* BFA - review 21 (#7373): the twin of the largest limb is not always the second largest. Four
     * short legs on one round body are about the same size, front and back leg became one chain
     * and that chain went to the middle. Only for a Blob with added legs (#Tree::leg_pairs). */
    const int last = T.leg_pairs ? top.size() - 1 : std::min<int>(top.size() - 1, 1);
    for (int k = 1; k <= last && vol[top[k]] >= MIRROR_TWIN_RATIO * vol[top[0]]; k++) {
      const float3 fa = g.P[walk_forward_plain(T, ch[top[0]], 3.0f * rj).last()];
      const float3 fb = g.P[walk_forward_plain(T, ch[top[k]], 3.0f * rj).last()];
      const float dx0 = fa.x - T.mirror, dx1 = fb.x - T.mirror;
      const float3 mir(2.0f * T.mirror - fa.x, fa.y, fa.z);
      if (dx0 * dx1 < 0.0f && std::min(std::abs(dx0), std::abs(dx1)) > 0.35f * rj &&
          math::distance(mir, fb) < 1.0f * rj)
      {
        T.stops[j] = true;
        return -1;
      }
    }
  }
  if (T.parent[j] < 0) {
    /* The root of a symmetric centre line lies on the plane, and the main chain follows the
     * plane when a child does (head, tail): two mirror twins (wings, a crown of bananas) are
     * never "the" continuation. */
    int best = -1;
    bool any_plane = false;
    for (const int c : ch) {
      any_plane |= g.is_on_plane(c);
    }
    for (const int k : ch.index_range()) {
      if (any_plane && !g.is_on_plane(ch[k])) {
        continue;
      }
      if (best < 0 || vol[k] > vol[best]) {
        best = k;
      }
    }
    T.through[j] = ch[best];
    return ch[best];
  }
  /* Way in: from the node about 1.5 radii back along the parent line. */
  int back = T.parent[j], prev = j;
  float acc = 0.0f;
  while (T.parent[back] >= 0 && acc < 1.5f * rj) {
    acc += math::distance(g.P[back], g.P[prev]);
    prev = back;
    back = T.parent[back];
  }
  const float3 din = unit(g.P[j] - g.P[back]);
  Vector<float3> douts(ch.size());
  Vector<bool> side(ch.size());
  for (const int k : ch.index_range()) {
    const Vector<int> line = walk_forward_plain(T, ch[k], 3.0f * rj);
    const int far = line.size() > 1 ? line.last() : ch[k];
    douts[k] = unit(g.P[far] - g.P[j]);
    /* A side limb of a mirror symmetric shape (not on the mirror plane). */
    side[k] = T.has_mirror && std::abs(g.P[far].x - T.mirror) > rj;
  }
  /* A chain never folds back on itself: a child that turns back by more than FOLD_BACK_DEG
   * against the way in is only taken when every child does. Only on the final tree, and only for
   * side limbs of a symmetric shape (a leg), not for a midline child. */
  Vector<bool> ok(ch.size(), true);
  if (T.final) {
    const float limit = std::cos(FOLD_BACK_DEG * float(M_PI) / 180.0f);
    int n_ok = 0;
    for (const int k : ch.index_range()) {
      ok[k] = !(side[k] && math::dot(din, douts[k]) <= limit);
      n_ok += ok[k];
    }
    if (n_ok == 0) {
      for (const int k : ch.index_range()) {
        ok[k] = true;
      }
    }
  }
  int best = 0;
  float bs = -1.0f;
  for (const int k : ch.index_range()) {
    if (!ok[k]) {
      continue;
    }
    const float sc = vol[k] * (1.0f + STRAIGHT_BONUS * std::max(0.0f, math::dot(din, douts[k])));
    if (sc > bs) {
      best = k;
      bs = sc;
    }
  }
  T.through[j] = ch[best];
  return ch[best];
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Junction placing
 * \{ */

namespace {

/** Nodes of the through line from `start` for about `length` metres. */
static Vector<int> walk_forward(Tree &T, const int start, const float length)
{
  const Graph &g = *T.g;
  Vector<int> out = {start};
  float acc = 0.0f;
  int cur = start;
  while (!T.children[cur].is_empty() && acc < length) {
    const int nx = through_child(T, cur);
    if (nx < 0) {
      break;
    }
    acc += math::distance(g.P[nx], g.P[cur]);
    out.append(nx);
    cur = nx;
  }
  return out;
}

/** The parent line of junction j: back along through links (at most `length`) and forward. */
static Vector<int> chain_line(Tree &T, const int j, const float length)
{
  const Graph &g = *T.g;
  Vector<int> back;
  float acc = 0.0f;
  int cur = j;
  while (T.parent[cur] >= 0 && through_child(T, T.parent[cur]) == cur && acc < length) {
    const int p = T.parent[cur];
    acc += math::distance(g.P[p], g.P[cur]);
    back.append(p);
    cur = p;
  }
  Vector<int> line;
  for (int k = back.size() - 1; k >= 0; k--) {
    line.append(back[k]);
  }
  line.extend(walk_forward(T, j, length));
  return line;
}

struct NearestOnLine {
  float d = 1e30f;
  int seg = 0;
  float t = 0.0f;
  float r = 0.0f;
};

static NearestOnLine nearest_on_polyline(const Graph &g, Span<int> line, const float3 &q)
{
  NearestOnLine best;
  for (int k = 0; k + 1 < line.size(); k++) {
    const float3 a = g.P[line[k]], b = g.P[line[k + 1]];
    const float3 ab = b - a;
    const float L2 = math::dot(ab, ab);
    const float t = L2 < 1e-30f ? 0.0f : std::min(1.0f, std::max(0.0f, math::dot(q - a, ab) / L2));
    const float d = math::distance(q, a + ab * t);
    if (d < best.d) {
      best.d = d;
      best.seg = k;
      best.t = t;
      best.r = g.Rin[line[k]] + (g.Rin[line[k + 1]] - g.Rin[line[k]]) * t;
    }
  }
  return best;
}

}  // namespace

int place_junctions(Tree &T)
{
  constexpr float leave = 1.0f, snap = 0.3f;
  Graph &g = *T.g;
  int moved = 0;
  Vector<bool> placed(g.size(), false);
  auto is_placed = [&](const int i) { return i < placed.size() && placed[i]; };
  auto mark_placed = [&](const int i) {
    if (i >= placed.size()) {
      placed.resize(i + 1, false);
    }
    placed[i] = true;
  };
  Vector<int> work;
  for (const int u : T.order()) {
    if (T.children[u].size() >= 2) {
      work.append(u);
    }
  }
  for (const int j : work) {
    if (T.children[j].size() < 2) {
      continue;
    }
    const int t = through_child(T, j);
    const float rj = std::max(g.Rin[j], 1e-9f);
    /* BFA - review 21 (#7373): the main line of a round body is only its short bone upward. The
     * legs below stay on the body node: extended back along their direction they reached the end
     * of that bone, one leg became the main line and its pair was lost. */
    const bool body_only = T.leg_pairs && T.parent[j] < 0 && t >= 0 && g.is_on_plane(t) &&
                           T.children[t].is_empty();
    Vector<int> todo;
    for (const int c : T.children[j]) {
      if (c != t && !is_placed(c)) {
        todo.append(c);
      }
    }
    for (const int c : todo) {
      Vector<int> line = chain_line(T, j, 6.0f * rj);
      if (line.size() < 2) {
        continue;
      }
      /* The child's centre line, walked from j. */
      Vector<int> cl = {j};
      cl.extend(walk_forward(T, c, 8.0f * rj));
      const float h = 0.2f * rj;
      bool found = false;
      int hk = 0, seg = 0;
      float tq = 0.0f, tt = 0.0f;
      float3 q(0.0f);
      for (int k = 0; k + 1 < cl.size() && !found; k++) {
        const float3 a = g.P[cl[k]], b = g.P[cl[k + 1]];
        const float L = math::distance(b, a);
        const int ns = std::max(1, int(std::ceil(L / h)));
        for (int s = (k == 0 ? 0 : 1); s <= ns; s++) {
          const float3 qq = a + (b - a) * (float(s) / float(ns));
          const NearestOnLine nl = nearest_on_polyline(g, line, qq);
          if (k == 0 && s == 0) {
            continue;
          }
          if (nl.d >= leave * nl.r) {
            found = true;
            hk = k;
            tq = float(s) / float(ns);
            q = qq;
            seg = nl.seg;
            tt = nl.t;
            break;
          }
        }
      }
      if (!found) {
        continue;
      }
      const int k = hk;
      /* Direction of the child just after it left the volume (over about 1.5 radii), and the
       * attach point: where the child's line, extended BACK from Q along that direction, comes
       * closest to the parent line. For an oblique branch the nearest point of the axis to Q lies
       * above the real base by r / tan(angle); the extended line does not. */
      float3 ahead(0.0f);
      bool have_ahead = false;
      float accum = 0.0f;
      float3 prevp = q;
      for (int m = k + 1; m < cl.size(); m++) {
        const float3 step = g.P[cl[m]] - prevp;
        accum += math::length(step);
        prevp = g.P[cl[m]];
        if (accum >= 1.5f * rj) {
          ahead = prevp;
          have_ahead = true;
          break;
        }
      }
      if (!have_ahead) {
        ahead = prevp;
      }
      const float3 dvec = unit(ahead - q);
      if (math::length(dvec) > 0.5f &&
          !(body_only && math::dot(dvec, g.P[line.last()] - g.P[line[0]]) < 0.0f))
      {
        NearestOnLine best;
        for (int ks = 0; ks < 40; ks++) {
          const float ts = float(ks) * 0.1f * rj;
          const NearestOnLine n2 = nearest_on_polyline(g, line, q - dvec * ts);
          if (n2.d < best.d) {
            best = n2;
          }
        }
        if (best.d < best.r) { /* The back-extended line really meets the parent's volume. */
          seg = best.seg;
          tt = best.t;
        }
      }
      /* Attach point on the parent line. */
      const int a_id = line[seg], b_id = line[seg + 1];
      const float seglen = math::distance(g.P[b_id], g.P[a_id]);
      int A;
      if (tt * seglen <= snap * rj) {
        A = a_id;
      }
      else if ((1.0f - tt) * seglen <= snap * rj) {
        A = b_id;
      }
      else {
        /* The parent line goes top-down in the tree: a_id may be above or below b_id. */
        int u, v;
        if (T.parent[b_id] == a_id) {
          u = a_id;
          v = b_id;
        }
        else {
          u = b_id;
          v = a_id;
        }
        const float t_uv = (u == a_id) ? tt : 1.0f - tt;
        A = T.insert_on_edge(u, v, t_uv);
      }
      /* Q: a node on the child's path at fraction tq of its segment cl[k] -> cl[k+1]. */
      int u0, v0;
      if (k == 0) {
        u0 = j;
        v0 = cl[1];
      }
      else {
        u0 = cl[k];
        v0 = cl[k + 1];
      }
      int Q;
      if (tq >= 0.999f) {
        Q = v0;
      }
      else if (tq <= 0.001f && k > 0) {
        Q = u0;
      }
      else {
        if (T.parent[v0] != u0) {
          continue;
        }
        Q = T.insert_on_edge(u0, v0, tq);
      }
      /* Drop the child nodes before Q (cl[1..k]); their side branches hang on Q. */
      Vector<int> dropped;
      for (int m = 1; m <= k && m < cl.size(); m++) {
        if (cl[m] != Q) {
          dropped.append(cl[m]);
        }
      }
      if (dropped.as_span().contains(Q)) {
        continue;
      }
      for (const int x : dropped) {
        const Vector<int> sides = T.children[x];
        for (const int sd : sides) {
          if (dropped.as_span().contains(sd) || sd == Q) {
            continue;
          }
          T.parent[sd] = Q;
          T.children[Q].append(sd);
          g.unlink(x, sd);
          g.link(Q, sd);
        }
        T.children[x].clear();
      }
      /* Unlink Q from its parent chain (dropped last node or j) and hang Q on A. */
      const int pq = T.parent[Q];
      if (pq >= 0) {
        T.children[pq].remove_if([&](const int x) { return x == Q; });
        g.unlink(pq, Q);
      }
      T.children[j].remove_if([&](const int x) { return x == c; });
      for (const int x : dropped) {
        T.parent[x] = -2; /* dead */
        const Vector<int> nb = g.adj[x];
        for (const int y : nb) {
          g.unlink(x, y);
        }
      }
      T.parent[Q] = A;
      T.children[A].append(Q);
      g.link(A, Q);
      if (T.through[j] == c) {
        T.through[j] = -1;
      }
      if (!(T.through[A] >= 0 && T.children[A].as_span().contains(T.through[A]))) {
        T.through[A] = -1;
      }
      mark_placed(Q);
      moved++;
    }
  }
  /* The through links were cached while the tree was still being re-hung (volumes beyond a
   * junction change when limbs move): decide again on the final tree. */
  for (int &t : T.through) {
    t = -1;
  }
  for (const int i : T.stops.index_range()) {
    T.stops[i] = false;
  }
  T.final = true;
  for (const int i : placed.index_range()) {
    if (placed[i] && i < T.placed.size()) {
      T.placed[i] = true;
    }
  }
  return moved;
}

/** \} */

}  // namespace blender::ed::armature::from_mesh
