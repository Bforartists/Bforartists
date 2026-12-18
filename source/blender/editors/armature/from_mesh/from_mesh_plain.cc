/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7301): the FIRST PLAIN pipeline, to prove that the ported parts
 * fit together: contraction -> graph clean-up -> chain split into straight runs.
 *
 * PLACEHOLDER for part 2: the chain split here is NOT the design of the tool. A parallel review
 * of the Python prototype is still settling roots, hubs, junction placing, spacing, symmetry,
 * palm, names and variation rules; none of that is here. What is here:
 * - the root of each piece is its lowest node (the Python LOWEST mode without hub handling),
 * - the tree is a breadth first tree from the root (cycles are cut where they close),
 * - one bone per straight run: a run is a path between the root, branch points and end points,
 *   cut where it leaves a straight line by more than one local radius (Douglas-Peucker; the
 *   prototype's `straighten = 1.0`),
 * - no names beyond "Bone", no symmetry, no collections beyond one group.
 */

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <memory>

#include "BLI_math_vector.hh"

#include "from_mesh.hh"
#include "from_mesh_intern.hh"

namespace blender::ed::armature::from_mesh {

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
  return join_pieces(graph, face_label, touch);
}

namespace {

/** Distance of p to the segment a-b. */
static float segment_distance(const float3 &p, const float3 &a, const float3 &b)
{
  const float3 ab = b - a;
  const float l2 = std::max(math::dot(ab, ab), 1e-30f);
  const float t = std::clamp(math::dot(p - a, ab) / l2, 0.0f, 1.0f);
  return math::distance(p, a + ab * t);
}

/** Douglas-Peucker on the points `pts` between indices lo and hi, marks the ones to keep. */
static void simplify(Span<float3> pts, const int lo, const int hi, const float tol, Vector<bool> &keep)
{
  float worst = 0.0f;
  int worst_i = -1;
  for (int i = lo + 1; i < hi; i++) {
    const float d = segment_distance(pts[i], pts[lo], pts[hi]);
    if (d > worst) {
      worst = d;
      worst_i = i;
    }
  }
  if (worst_i >= 0 && worst > tol) {
    keep[worst_i] = true;
    simplify(pts, lo, worst_i, tol, keep);
    simplify(pts, worst_i, hi, tol, keep);
  }
}

}  // namespace

PlainRig make_plain_rig(const TriMeshRef &mesh, const float detail, ProgressFn progress)
{
  PlainRig rig;
  double t0 = now_seconds();
  ContractSettings cs;
  cs.detail = detail;
  const CentreLine line = contract_centre_line(mesh, cs, progress);
  if (!line.finished) {
    rig.finished = false;
    return rig;
  }
  rig.timing.append({"contract", now_seconds() - t0});
  for (const NamedValue &v : line.info) {
    rig.info.append(v);
  }

  t0 = now_seconds();
  Graph &g = rig.graph;
  g = graph_from_centre_line(line);
  const SurfaceBVH bvh(mesh.positions, mesh.tris);
  inside_radii(g, bvh);
  const int joins = join_graph_pieces(g, mesh);
  finish_radii(g);
  refine_centre(g, bvh);
  finish_radii(g);
  rig.timing.append({"graph", now_seconds() - t0});
  rig.info.append({"joins", double(joins)});
  rig.info.append({"pieces", double(g.pieces().size())});

  t0 = now_seconds();
  /* Biggest pieces first. */
  Vector<Vector<int>> pieces = g.pieces();
  auto piece_length = [&](const Vector<int> &comp) {
    double len = 0.0;
    for (const int a : comp) {
      for (const int b : g.adj[a]) {
        if (a < b) {
          len += math::distance(g.P[a], g.P[b]);
        }
      }
    }
    return len;
  };
  Vector<double> lengths;
  for (const Vector<int> &c : pieces) {
    lengths.append(piece_length(c));
  }
  Vector<int> piece_order(pieces.size());
  for (const int i : piece_order.index_range()) {
    piece_order[i] = i;
  }
  std::stable_sort(piece_order.begin(), piece_order.end(), [&](const int a, const int b) {
    return lengths[a] > lengths[b];
  });

  for (const int pi : piece_order) {
    const Vector<int> &comp = pieces[pi];
    int root = comp[0];
    for (const int n : comp) {
      if (g.P[n].z < g.P[root].z) {
        root = n;
      }
    }
    /* Breadth first tree: parent per node, children in id order. A cycle closes on a visited
     * node and the closing edge is simply not used. */
    Vector<int> parent(g.size(), -1);
    Vector<Vector<int>> children(g.size());
    Vector<bool> seen(g.size(), false);
    Vector<int> queue = {root};
    seen[root] = true;
    for (int qi = 0; qi < queue.size(); qi++) {
      const int u = queue[qi];
      for (const int v : g.adj[u]) {
        if (!seen[v]) {
          seen[v] = true;
          parent[v] = u;
          children[u].append(v);
          queue.append(v);
        }
      }
    }
    /* Runs from key nodes (root, branch points) to the next key node or end. Breadth first over
     * key nodes, so a parent bone always comes before its children. */
    struct Start {
      int node;
      int parent_bone;
    };
    Vector<Start> starts = {{root, -1}};
    for (int si = 0; si < starts.size(); si++) {
      const Start s = starts[si];
      for (const int first : children[s.node]) {
        Vector<int> path = {s.node, first};
        int cur = first;
        while (children[cur].size() == 1) {
          cur = children[cur][0];
          path.append(cur);
        }
        Vector<float3> pts;
        float mean_radius = 0.0f;
        for (const int n : path) {
          pts.append(g.P[n]);
          mean_radius += g.Rin[n];
        }
        mean_radius /= float(path.size());
        Vector<bool> keep(path.size(), false);
        keep[0] = keep.last() = true;
        simplify(pts, 0, path.size() - 1, 1.0f * mean_radius, keep);
        int previous = s.parent_bone;
        int prev_index = 0;
        for (int i = 1; i < path.size(); i++) {
          if (!keep[i]) {
            continue;
          }
          BoneSpec bone;
          bone.name = "Bone";
          bone.head = pts[prev_index];
          bone.tail = pts[i];
          bone.radius_head = g.Rin[path[prev_index]];
          bone.radius_tail = g.Rin[path[i]];
          bone.parent = previous;
          bone.connect = previous >= 0;
          bone.group = BoneGroup::Main;
          previous = rig.bones.size();
          rig.bones.append(std::move(bone));
          prev_index = i;
        }
        if (!children[cur].is_empty()) {
          starts.append({cur, previous});
        }
      }
    }
  }
  /* Unique names: Bone, Bone.001, ... */
  for (const int i : rig.bones.index_range()) {
    char name[16];
    if (i == 0) {
      std::snprintf(name, sizeof(name), "Bone");
    }
    else {
      std::snprintf(name, sizeof(name), "Bone.%03d", i);
    }
    rig.bones[i].name = name;
  }
  rig.timing.append({"chains_placeholder", now_seconds() - t0});
  rig.info.append({"bones", double(rig.bones.size())});
  return rig;
}

}  // namespace blender::ed::armature::from_mesh
