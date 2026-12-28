/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Selection (#7381): the plan of the rig, from the shapes of the objects.
 * Pure: no context, no scene, no threads, so the same selection always gives the same rig.
 *
 * Words used here: a PART is one selected object, a NODE is what gets one bone (one part, or one
 * part together with empties that sit on its pivot).
 *
 * Steps: merge empties into their child, build the tree of the nodes (object hierarchy, or large
 * to small over touching parts), find wrong origins, place the heads, place the tails.
 */

#include <algorithm>
#include <array>
#include <cmath>
#include <limits>

#include "BLI_map.hh"
#include "BLI_math_vector.hh"
#include "BLI_math_vector_c.hh"
#include "BLI_set.hh"
#include "BLI_string_utf8.hh"

#include "from_selection.hh"

namespace blender::ed::armature::from_selection {

using from_mesh::BoneFit;
using from_mesh::OrientedBox;
using from_mesh::SurfaceBVH;
using from_mesh::TriMeshRef;

namespace {

/* All lengths are shares of the size of the selection (the planning frame has size 1). */

/** Parts closer than this touch. */
constexpr float TOUCH = 0.01f;
/** Among touching parts, those within this of the nearest one count as equally real. */
constexpr float TOUCH_TIE = TOUCH * 0.25f;
/** Two pivots closer than this are one point. */
constexpr float SAME_POINT = 1e-4f;
/** Shortest bone. */
constexpr float MIN_LENGTH = 0.01f;
/** A largest child is only "the largest" when no other child is this close to its volume. */
constexpr float TWIN_VOLUME = 0.9f;
/** Sides this close to the longest are alike. */
constexpr float LONG_SIDE = 0.75f;
/** A part this many times longer than wide is a stick: its bone stays on its long side. */
constexpr float STICK = 2.0f;
/** A child of a stick is on its way when it is within about 37 degrees of the long side. */
constexpr float ON_THE_WAY = 0.8f;
/** A bone to a child that leaves the long center line of its part by more than about 20 degrees
 * looks crooked: it runs along the center line instead. */
constexpr float CROOKED = 0.94f;
/** Only a part this many times longer than wide has a center line of its own to follow. */
constexpr float LONG_PART = 1.5f;
/** An origin within this share of the half length from the middle of a long part is in its middle
 * ("Origin to Geometry"), not at one of its joints. */
constexpr float IN_THE_MIDDLE = 0.2f;
/** The same for a standing part without a parent: a torso is stockier than a limb. */
constexpr float LONG_TORSO = 1.2f;
/** The parent sits toward one end of a part when it is this share of the half length away from the
 * middle (an ankle over the heel of a foot: 0.6). */
constexpr float TOWARD_END = 0.3f;
/** Steeper than this a child is below the trunk (30 degrees under the horizon). */
constexpr float BELOW = -0.5f;
/** BFA - diagonal bones (#7381), see #straight_box. A shape is symmetric about a plane when this
 * share of its points has the surface at the mirrored place, within this share of its size. */
constexpr float MIRROR_SHARE = 0.9f, MIRROR_OFF = 0.02f;
/** Points tested per plane. */
constexpr int MIRROR_SAMPLES = 500;
/** The fitted box lies along the bounding box already (cosine, about 1 degree). */
constexpr float SAME_AXIS = 0.99985f;
/** Two mirror planes are one (cosine, about 4 degrees). */
constexpr float SAME_PLANE = 0.998f;
/** The fitted box is much smaller than the bounding box at this share of its volume. In brackets
 * what decided it: bodies in T and A pose 0.86 to 0.96, a leaning plank 0.1 to 0.4. */
constexpr float MUCH_TIGHTER = 0.6f, TIGHTER = 0.7f, NOT_TIGHTER = 0.8f;
/** The upright box of a body in a T or A pose against the smallest one, that lies askew. */
constexpr float ABOUT_AS_SMALL = 1.2f;
/** Cosines of the angle to the nearest side of the bounding box: 15 and 30 degrees. */
constexpr float SMALL_TILT = 0.966f, LARGE_TILT = 0.866f;
/** A part this many times longer than wide keeps its own direction from the small tilt on. */
constexpr float VERY_LONG = 3.0f;
/** Sides of the bounding box this close to the longest are alike, for a part on its own. */
constexpr float ALONE_LONG_SIDE = 0.95f;
/** A child of the trunk with less than this share of its volume is an accessory (the eyes of a
 * head): the trunk has its own direction then, however stocky it is. */
constexpr float ACCESSORY_VOLUME = 0.1f;
constexpr int BONE_NAME_BYTES = 63;
/** Sampled points per part for distances, and edges tested for crossing surfaces. */
constexpr int DISTANCE_SAMPLES = 1500;
constexpr int CROSS_EDGES = 6000;

/* -------------------------------------------------------------------- */
/** \name Box helpers
 * \{ */

static float half(const OrientedBox &box, const int i)
{
  return 0.5f * box.extent[i];
}

static float max_half(const OrientedBox &box)
{
  return 0.5f * std::max({box.extent.x, box.extent.y, box.extent.z});
}

/** Half length of the box along \a axis. */
static float half_along(const OrientedBox &box, const float3 &axis)
{
  float sum = 0.0f;
  for (int i = 0; i < 3; i++) {
    sum += std::abs(math::dot(axis, box.axis[i])) * half(box, i);
  }
  return sum;
}

/** Distance of a point from the part (its box, or its pivot without a shape). */
static float outside(const Part &part, const float3 &point)
{
  if (!part.has_shape()) {
    return math::distance(part.pivot, point);
  }
  const float3 offset = point - part.box.centre;
  float sum = 0.0f;
  for (int i = 0; i < 3; i++) {
    const float d = std::max(0.0f,
                             std::abs(math::dot(offset, part.box.axis[i])) - half(part.box, i));
    sum += d * d;
  }
  return std::sqrt(sum);
}

static float3 center_of(const Part &part)
{
  return part.has_shape() ? part.box.centre : part.pivot;
}

/** A direction without a sign of its own: up, or positive along its largest axis. */
static float3 upward(const float3 &axis)
{
  if (std::abs(axis.z) >= 0.3f) {
    return axis.z < 0.0f ? -axis : axis;
  }
  const int k = std::abs(axis.x) >= std::abs(axis.y) ? 0 : 1;
  return axis[k] < 0.0f ? -axis : axis;
}

static float3 toward_sign(const float3 &axis, const float3 &want)
{
  const float d = math::dot(axis, want);
  if (std::abs(d) < 0.05f) {
    return upward(axis);
  }
  return d < 0.0f ? -axis : axis;
}

/**
 * The direction of a part's own bone, pointing along \a want where it can.
 * - A part that carries nothing: its longest side (a foot lies along the foot, never up).
 * - A part with children: the rule of Armature from Mesh (Separate Pieces), where a stocky part
 *   that hangs on another one (a pelvis under a chest) takes the side that points away instead of
 *   lying across.
 * `long_side`: how long a side is, against the longest one, to be a candidate.
 */
static float3 own_axis(const OrientedBox &box,
                       const float3 &want,
                       const bool has_parent,
                       const bool branching,
                       const float long_side = LONG_SIDE)
{
  if (branching) {
    const BoneFit fit = from_mesh::fit_piece_bone(box, want, has_parent);
    const float3 axis = math::normalize(fit.tail - fit.head);
    return has_parent ? axis : toward_sign(axis, want);
  }
  const float longest = max_half(box);
  int pick = 0;
  float best = -1.0f;
  for (int i = 0; i < 3; i++) {
    if (half(box, i) >= longest * long_side) {
      const float score = std::abs(math::dot(box.axis[i], want));
      if (score > best + 1e-4f) {
        best = score;
        pick = i;
      }
    }
  }
  /* A stocky part beside its parent (the hood in front of a cab) does not lie across the way to
   * it when its second side points that way. Not for a part above or below: a foot lies along the
   * foot, also a high one. The sides of the box are sorted, the longest is first. */
  if (std::abs(want.z) < 0.7f && box.extent.x < STICK * box.extent.y &&
      std::abs(math::dot(box.axis[pick], want)) < 0.5f &&
      std::abs(math::dot(box.axis[1], want)) >= 0.5f)
  {
    pick = 1;
  }
  return toward_sign(box.axis[pick], want);
}

/** How far the surface reaches from \a start along \a direction. */
static float reach(const Part &part, const float3 &start, const float3 &direction)
{
  float best = 0.0f;
  bool first = true;
  for (const float3 &p : part.points) {
    const float d = math::dot(p - start, direction);
    if (first || d > best) {
      best = d;
      first = false;
    }
  }
  return best;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Distances between parts
 * \{ */

static const SurfaceBVH *surface(Part &part)
{
  if (!part.bvh && !part.tris.is_empty()) {
    part.bvh = std::make_unique<SurfaceBVH>(part.points, part.tris);
  }
  return part.bvh.get();
}

/** Does an edge of \a source pass through the surface of \a target? */
static bool edges_cross(const Part &source, const SurfaceBVH &target, const Part &target_part)
{
  const int64_t step = std::max<int64_t>(1, source.tris.size() * 3 / CROSS_EDGES);
  int64_t counter = 0;
  for (const int3 &t : source.tris) {
    for (int k = 0; k < 3; k++, counter++) {
      if (counter % step != 0) {
        continue;
      }
      const float3 &a = source.points[t[k]];
      const float3 &b = source.points[t[(k + 1) % 3]];
      if (math::reduce_max(math::min(a, b) - target_part.hi) > 0.0f ||
          math::reduce_max(target_part.lo - math::max(a, b)) > 0.0f)
      {
        continue;
      }
      const float length = math::distance(a, b);
      if (length > 1e-9f && target.ray_cast(a, (b - a) / length, length).tri >= 0) {
        return true;
      }
    }
  }
  return false;
}

/** Distance between two parts, 0 when they cross or one is inside the other. Far apart parts
 * (more than #TOUCH between their bounds) give the distance of their bounds, which is cheap. */
class Distances {
 public:
  Distances(MutableSpan<Part> parts) : parts_(parts) {}

  float operator()(const int i, const int j)
  {
    const int a = std::min(i, j), b = std::max(i, j);
    const int64_t key = int64_t(a) * parts_.size() + b;
    return cache_.lookup_or_add_cb(key, [&]() { return this->measure(parts_[a], parts_[b]); });
  }

 private:
  float measure(Part &a, Part &b)
  {
    const float3 lo_a = a.has_shape() ? a.lo : a.pivot, hi_a = a.has_shape() ? a.hi : a.pivot;
    const float3 lo_b = b.has_shape() ? b.lo : b.pivot, hi_b = b.has_shape() ? b.hi : b.pivot;
    const float3 gaps = math::max(math::max(lo_a - hi_b, lo_b - hi_a), float3(0.0f));
    const float gap = math::length(gaps);
    if (gap > TOUCH) {
      return gap;
    }
    const SurfaceBVH *tree_a = surface(a);
    const SurfaceBVH *tree_b = surface(b);
    if (tree_a && tree_b && tree_a->overlaps(*tree_b)) {
      /* Boxes of triangles overlap: test whether the surfaces really cross. */
      if (edges_cross(a, *tree_b, b) || edges_cross(b, *tree_a, a)) {
        return 0.0f;
      }
    }
    float best = std::numeric_limits<float>::max();
    for (const int pass : IndexRange(2)) {
      const Part &source = pass == 0 ? a : b;
      const Part &target = pass == 0 ? b : a;
      const SurfaceBVH *tree = pass == 0 ? tree_b : tree_a;
      if (!source.has_shape()) {
        /* A light inside its lamp shade. */
        if (target.has_shape() && outside(target, source.pivot) == 0.0f) {
          return 0.0f;
        }
        best = std::min(
            best, tree ? tree->nearest(source.pivot).distance : outside(target, source.pivot));
        continue;
      }
      const int64_t step = std::max<int64_t>(1, source.points.size() / DISTANCE_SAMPLES);
      for (int64_t v = 0; v < source.points.size(); v += step) {
        const float3 &p = source.points[v];
        best = std::min(best, tree ? tree->nearest(p).distance : outside(target, p));
      }
      /* One part fully inside the other one does not cross its surface. */
      if (target.has_shape() && outside(target, source.box.centre) == 0.0f &&
          max_half(source.box) <= max_half(target.box))
      {
        return 0.0f;
      }
    }
    return best;
  }

  MutableSpan<Part> parts_;
  Map<int64_t, float> cache_;
};

/** \} */

/* -------------------------------------------------------------------- */
/** \name The tree
 * \{ */

struct Node {
  /** The part that gives the node its shape, pivot and name. */
  int part = -1;
  int parent = -1;
  bool alive = true;
};

struct Tree {
  Vector<Node> nodes;
  /** Node of every part. */
  Vector<int> node_of;

  Vector<Vector<int>> children() const
  {
    Vector<Vector<int>> result(nodes.size());
    for (const int i : nodes.index_range()) {
      if (nodes[i].alive && nodes[i].parent >= 0) {
        result[nodes[i].parent].append(i);
      }
    }
    return result;
  }

  /** Node \a from takes no bone of its own: its parts move to node \a into. */
  void merge(const int from, const int into)
  {
    if (nodes[into].parent == from) {
      nodes[into].parent = nodes[from].parent;
    }
    for (Node &node : nodes) {
      if (node.parent == from) {
        node.parent = into;
      }
    }
    for (int &n : node_of) {
      if (n == from) {
        n = into;
      }
    }
    nodes[from].alive = false;
    nodes[from].parent = -1;
  }
};

/**
 * BFA - an empty that sits on the same point as its single child gets no bone of its own (it
 * would lie on top of the child's bone): both objects use the child's bone. Chains of empties
 * collapse one after the other. Returns the number of merged empties.
 */
static int merge_empties(Tree &tree, const Span<Part> parts)
{
  int merged = 0;
  bool again = true;
  while (again) {
    again = false;
    const Vector<Vector<int>> children = tree.children();
    for (const int i : tree.nodes.index_range()) {
      const Node &node = tree.nodes[i];
      if (!node.alive || !parts[node.part].plain_empty || children[i].size() != 1) {
        continue;
      }
      const int child = children[i][0];
      if (math::distance(parts[node.part].pivot, parts[tree.nodes[child].part].pivot) > SAME_POINT)
      {
        continue;
      }
      tree.merge(i, child);
      merged++;
      again = true;
      break;
    }
  }
  return merged;
}

/** Volume of every node's subtree. */
static float subtree_volume(const Tree &tree,
                            const Span<Part> parts,
                            const Span<Vector<int>> children,
                            const int node)
{
  float sum = parts[tree.nodes[node].part].volume;
  for (const int child : children[node]) {
    sum += subtree_volume(tree, parts, children, child);
  }
  return sum;
}

static void subtree(const Span<Vector<int>> children, const int node, Vector<int> &r_nodes)
{
  r_nodes.append(node);
  for (const int child : children[node]) {
    subtree(children, child, r_nodes);
  }
}

/**
 * The trunk: the root of the object hierarchy when the selection has one (the largest, when there
 * are several), else the largest part.
 */
static int find_trunk(const Tree &tree, const Span<Part> parts)
{
  const Vector<Vector<int>> children = tree.children();
  int best = -1;
  float best_volume = -1.0f;
  for (const bool with_children : {true, false}) {
    for (const int i : tree.nodes.index_range()) {
      const Node &node = tree.nodes[i];
      if (!node.alive || (with_children && (node.parent >= 0 || children[i].is_empty()))) {
        continue;
      }
      const float volume = with_children ? subtree_volume(tree, parts, children, i) :
                                           parts[node.part].volume;
      if (volume > best_volume) {
        best = i;
        best_volume = volume;
      }
    }
    if (best >= 0) {
      break;
    }
  }
  return best;
}

/**
 * Hang every node of \a pending (roots of subtrees) on the nearest node of the tree. Nearest
 * first, so a loose part next to another loose part that sits on the body joins through it. Among
 * equally near places the larger part wins, and the larger loose part joins first.
 */
static void attach_nearest(Tree &tree,
                           const Span<Part> parts,
                           Distances &distance,
                           Vector<int> in_tree,
                           Vector<int> pending)
{
  auto volume = [&](const int node) { return parts[tree.nodes[node].part].volume; };
  /* Best place found so far for every pending node. */
  struct Best {
    float distance = std::numeric_limits<float>::max();
    int node = -1;
  };
  Vector<Best> best(tree.nodes.size());
  auto offer = [&](const int loose, const int target) {
    /* A part without a shape (an empty) is only a place when the tree has nothing else. */
    const bool shaped = parts[tree.nodes[target].part].has_shape();
    const float d = distance(tree.nodes[loose].part, tree.nodes[target].part) +
                    (shaped ? 0.0f : 1e3f);
    Best &b = best[loose];
    if (b.node < 0 || d < b.distance - TOUCH_TIE ||
        (d <= b.distance + TOUCH_TIE && volume(target) > volume(b.node)))
    {
      b.distance = b.node < 0 ? d : std::min(d, b.distance);
      b.node = target;
    }
  };
  for (const int loose : pending) {
    for (const int target : in_tree) {
      offer(loose, target);
    }
  }
  const Vector<Vector<int>> children = tree.children();
  while (!pending.is_empty()) {
    float nearest = std::numeric_limits<float>::max();
    for (const int loose : pending) {
      nearest = std::min(nearest, best[loose].distance);
    }
    int pick = -1;
    for (const int loose : pending) {
      if (best[loose].distance <= nearest + TOUCH_TIE &&
          (pick < 0 || volume(loose) > volume(pick)))
      {
        pick = loose;
      }
    }
    tree.nodes[pick].parent = best[pick].node;
    pending.remove_first_occurrence_and_reorder(pick);
    /* Keep the order by name, it decides ties. */
    std::sort(pending.begin(), pending.end());
    Vector<int> joined;
    subtree(children, pick, joined);
    for (const int target : joined) {
      for (const int loose : pending) {
        offer(loose, target);
      }
    }
  }
}

/**
 * From Parts: large to small over what touches what (#from_mesh::attach_parts, as Armature from
 * Mesh does it). Groups that touch nothing of the trunk's group hang on the nearest part.
 */
static void build_from_parts(Tree &tree, const Span<Part> parts, Distances &distance)
{
  Vector<int> alive;
  for (const int i : tree.nodes.index_range()) {
    if (tree.nodes[i].alive) {
      alive.append(i);
    }
  }
  const int trunk = find_trunk(tree, parts);
  for (const int i : alive) {
    tree.nodes[i].parent = -1;
  }

  const int n = tree.nodes.size();
  Vector<float> volume(n, 0.0f);
  for (const int i : alive) {
    volume[i] = parts[tree.nodes[i].part].volume;
  }
  Vector<float> closest(n, std::numeric_limits<float>::max());
  Vector<std::pair<int, int>> touching;
  for (const int x : alive.index_range()) {
    for (int y = x + 1; y < alive.size(); y++) {
      const int i = alive[x], j = alive[y];
      const float d = distance(tree.nodes[i].part, tree.nodes[j].part);
      if (d <= TOUCH) {
        touching.append({i, j});
        closest[i] = std::min(closest[i], d);
        closest[j] = std::min(closest[j], d);
      }
    }
  }
  /* Real contact counts before "almost": a forearm that hangs a little off the chest and sits on
   * the upper arm belongs to the upper arm. */
  Vector<Vector<int>> adjacent(n);
  for (const auto &[i, j] : touching) {
    const float d = distance(tree.nodes[i].part, tree.nodes[j].part);
    if (d <= closest[i] + TOUCH_TIE || d <= closest[j] + TOUCH_TIE) {
      adjacent[i].append(j);
      adjacent[j].append(i);
    }
  }

  Vector<bool> in_tree(n, false);
  /* The nearest place in the tree for every node that is not in it yet, kept up to date as nodes
   * join: many scattered objects would need every pair again for every group otherwise. */
  struct Place {
    float distance = std::numeric_limits<float>::max();
    int target = -1;
  };
  Vector<Place> places(n);
  auto add_group = [&](const int root) {
    Vector<int> group = {root};
    Set<int> seen = {root};
    for (int i = 0; i < group.size(); i++) {
      for (const int other : adjacent[group[i]]) {
        if (!in_tree[other] && seen.add(other)) {
          group.append(other);
        }
      }
    }
    std::sort(group.begin(), group.end());
    Vector<int> order;
    Vector<int> parent_of(n, -1);
    from_mesh::attach_parts(group, root, volume, adjacent, order, parent_of);
    for (const int node : order) {
      if (node != root) {
        tree.nodes[node].parent = parent_of[node];
      }
      in_tree[node] = true;
    }
    for (const int i : alive) {
      if (in_tree[i]) {
        continue;
      }
      Place &place = places[i];
      for (const int target : order) {
        const float d = distance(tree.nodes[i].part, tree.nodes[target].part);
        if (place.target < 0 || d < place.distance - TOUCH_TIE ||
            (d <= place.distance + TOUCH_TIE && volume[target] > volume[place.target]))
        {
          place.distance = std::min(d, place.distance);
          place.target = target;
        }
      }
    }
  };
  add_group(trunk);
  while (true) {
    /* Nearest first; among equally near ones the larger place, then the larger part. */
    int pick = -1;
    for (const int i : alive) {
      if (in_tree[i]) {
        continue;
      }
      if (pick < 0 || places[i].distance < places[pick].distance - TOUCH_TIE) {
        pick = i;
        continue;
      }
      const float place_volume = volume[places[i].target];
      const float pick_volume = volume[places[pick].target];
      if (places[i].distance <= places[pick].distance + TOUCH_TIE &&
          (place_volume > pick_volume ||
           (place_volume == pick_volume && volume[i] > volume[pick])))
      {
        pick = i;
      }
    }
    if (pick < 0) {
      break;
    }
    tree.nodes[pick].parent = places[pick].target;
    add_group(pick);
  }
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Bone placement
 * \{ */

/**
 * BFA - review 20 (#7381): the origin of a long part lies in its middle, and the part turns at one
 * of its ends. Bones from the middle of a thigh to the middle of a shin cut the corner at the
 * knee. A part that hangs at its middle (a seesaw, a blade, an axle) keeps its origin.
 */
static bool origin_in_middle(const Tree &tree,
                             const Span<Part> parts,
                             const Span<Vector<int>> children,
                             const int i)
{
  const Part &part = parts[tree.nodes[i].part];
  const OrientedBox &box = part.box;
  const bool standing_root = tree.nodes[i].parent < 0 && !children[i].is_empty() &&
                             std::abs(box.axis[0].z) > -BELOW;
  if (box.disc || box.ball ||
      box.extent.x < (standing_root ? LONG_TORSO : LONG_PART) * box.extent.y ||
      math::distance(part.pivot, box.centre) > IN_THE_MIDDLE * half(box, 0))
  {
    return false;
  }
  /* A torso without a parent stands on its lower end. A lying one (a car body, a hip) stays. */
  if (standing_root) {
    return true;
  }
  if (tree.nodes[i].parent >= 0) {
    const Part &parent = parts[tree.nodes[tree.nodes[i].parent].part];
    if (!parent.has_shape()) {
      return false;
    }
    /* The point of the parent nearest to the middle of this part: in its box, for a long parent
     * on its center line (the ankle is the end of the shin, not its front). */
    const bool line = parent.box.extent.x >= LONG_PART * parent.box.extent.y;
    float3 near = parent.box.centre;
    for (int k = 0; k < (line ? 1 : 3); k++) {
      const float along = math::dot(box.centre - parent.box.centre, parent.box.axis[k]);
      near += parent.box.axis[k] * std::clamp(along, -half(parent.box, k), half(parent.box, k));
    }
    if (std::abs(math::dot(near - box.centre, box.axis[0])) > TOWARD_END * half(box, 0)) {
      return true;
    }
  }
  /* An arm that hangs beside the chest: its middle is as near as its end, but the forearm goes on
   * from one end. All children have to sit past the same end. */
  if (children[i].is_empty()) {
    return false;
  }
  float lowest = std::numeric_limits<float>::max();
  float highest = -lowest;
  for (const int c : children[i]) {
    const float along = math::dot(center_of(parts[tree.nodes[c].part]) - box.centre, box.axis[0]) /
                        half(box, 0);
    lowest = std::min(lowest, along);
    highest = std::max(highest, along);
  }
  return lowest > 1.0f || highest < -1.0f;
}

/** Parts whose origin cannot be the joint: far outside their own shape, a shared point, or the
 * middle of a long part that turns at its end. */
static Set<int> find_bad_origins(const Tree &tree,
                                 const Span<Part> parts,
                                 const Span<Vector<int>> children)
{
  Set<int> bad;
  Vector<Vector<int>> groups;
  for (const int i : tree.nodes.index_range()) {
    const Node &node = tree.nodes[i];
    if (!node.alive || !parts[node.part].has_shape()) {
      continue;
    }
    const Part &part = parts[node.part];
    if (outside(part, part.pivot) > max_half(part.box) ||
        origin_in_middle(tree, parts, children, i))
    {
      bad.add(node.part);
    }
    bool found = false;
    for (Vector<int> &group : groups) {
      if (math::distance(parts[group[0]].pivot, part.pivot) <= SAME_POINT) {
        group.append(node.part);
        found = true;
        break;
      }
    }
    if (!found) {
      groups.append({node.part});
    }
  }
  for (const Vector<int> &group : groups) {
    /* Three or more parts on one point is a leftover (origins at world zero). Two can be a hinge,
     * so there only the part that does not reach the point counts. */
    for (const int p : group) {
      if (group.size() >= 3 ||
          (group.size() == 2 && outside(parts[p], parts[p].pivot) > max_half(parts[p].box) * 0.2f))
      {
        bad.add(p);
      }
    }
  }
  return bad;
}

/** Head of a bone that lies on the center line of its part. */
static float3 center_head(const Part &part,
                          const Part *parent,
                          const Span<float3> child_centers,
                          const Joints joints)
{
  const OrientedBox &box = part.box;
  if (box.disc) {
    return box.centre;
  }
  const float3 away = box.centre -
                      (parent ? center_of(*parent) : box.centre - float3(0.0f, 0.0f, 1.0f));
  /* #own_axis gives the direction of the line, the end that is the joint is picked here: two parts
   * side by side (an arm beside a chest) have no single contact that tells it. */
  /* BFA - diagonal bones (#7381): a part on its own (one mesh selected) lies along its longest
   * side, a horse along its back; there is no parent that would make another long side the better
   * one. Not when its two longest sides are alike (a square table): then it stands up as before.
   * Only with Joints at Part Centers, see #plan_rig. */
  const bool alone = joints == Joints::Centers && parent == nullptr && child_centers.is_empty() &&
                     box.extent.y < ALONE_LONG_SIDE * box.extent.x;
  const float3 axis = own_axis(box,
                               away,
                               parent != nullptr,
                               !child_centers.is_empty(),
                               alone ? ALONE_LONG_SIDE : LONG_SIDE);
  const float length = half_along(box, axis);
  const float3 ends[2] = {box.centre - axis * length, box.centre + axis * length};
  if (parent) {
    const float distance[2] = {outside(*parent, ends[0]), outside(*parent, ends[1])};
    const float nearest = std::min(distance[0], distance[1]);
    if (std::max(distance[0], distance[1]) <= nearest + 0.02f) {
      /* Both ends are about as near: the end away from the children is the joint. */
      if (!child_centers.is_empty()) {
        float3 middle(0.0f);
        for (const float3 &c : child_centers) {
          middle += c;
        }
        middle /= float(child_centers.size());
        return math::distance(ends[0], middle) > math::distance(ends[1], middle) ? ends[0] :
                                                                                   ends[1];
      }
      return math::distance(ends[0], center_of(*parent)) <=
                     math::distance(ends[1], center_of(*parent)) ?
                 ends[0] :
                 ends[1];
    }
    return distance[0] <= distance[1] ? ends[0] : ends[1];
  }
  const float3 d = ends[0] - ends[1];
  /* A lying root part that carries others (a hip, a car body): start in the middle when they sit
   * about there, else at the end away from them. Starting at one end anyway would make a bone
   * that lies across the part. */
  if (!child_centers.is_empty() && std::abs(d.z) <= 0.5f * math::length(d)) {
    float3 middle(0.0f);
    for (const float3 &c : child_centers) {
      middle += c;
    }
    middle /= float(child_centers.size());
    const float along = math::dot(middle - box.centre, axis) / std::max(length, 1e-9f);
    return std::abs(along) < 0.5f ? box.centre : (along > 0.0f ? ends[0] : ends[1]);
  }
  /* Any other root part starts at its lower end. */
  if (std::abs(d.z) > 1e-5f) {
    return d.z < 0.0f ? ends[0] : ends[1];
  }
  if (std::abs(d.y) > 1e-5f) {
    return d.y < 0.0f ? ends[0] : ends[1];
  }
  return d.x < 0.0f ? ends[0] : ends[1];
}

/** \a children and \a heads are indexed by node. */
static float3 place_tail(const Tree &tree,
                         const Span<Part> parts,
                         const Span<Vector<int>> children,
                         const Span<float3> heads,
                         const Joints joints,
                         const int i)
{
  const Part &part = parts[tree.nodes[i].part];
  const float3 head = heads[i];
  const int parent = tree.nodes[i].parent;
  const float3 away = parent >= 0 ? head - heads[parent] : float3(0.0f);
  auto distinct = [&](const int c) { return math::distance(heads[c], head) > MIN_LENGTH; };

  /* The trunk has children above and below, and none of them to point at. */
  bool going_up = false;

  /* The bone points at its child, with several children at the LARGEST one. Twins (four legs,
   * two wheels) have no largest one: then the part's own long axis is used, so the bone does not
   * point at one of them by chance.
   *
   * Two exceptions, both because the bone would look wrong to an animator:
   * - A trunk goes up the body: a child below it (the pelvis under a chest, the car under its cab)
   *   only counts when all children are below.
   * - A stick keeps its bone on its long side when the child sits beside it (a chair post with
   *   the backrest between two posts, a car body with the cab on top). */
  if (!children[i].is_empty()) {
    Vector<int> candidates;
    if (parent < 0) {
      for (const int c : children[i]) {
        const float3 way = heads[c] - head;
        if (way.z >= BELOW * math::length(way)) {
          candidates.append(c);
        }
      }
    }
    if (candidates.is_empty()) {
      candidates = children[i];
    }
    int largest = candidates[0];
    for (const int c : candidates) {
      if (parts[tree.nodes[c].part].volume > parts[tree.nodes[largest].part].volume) {
        largest = c;
      }
    }
    bool twin = false;
    const float volume = parts[tree.nodes[largest].part].volume;
    for (const int c : candidates) {
      twin |= c != largest && volume > 0.0f &&
              parts[tree.nodes[c].part].volume >= TWIN_VOLUME * volume;
    }
    bool beside = false;
    if (part.has_shape() && !part.box.disc && !part.box.ball && distinct(largest)) {
      const float3 way = math::normalize(heads[largest] - head);
      beside = part.box.extent.x >= STICK * part.box.extent.y &&
               std::abs(math::dot(way, part.box.axis[0])) < ON_THE_WAY;
    }
    if (!twin && !beside && distinct(largest)) {
      /* BFA - polish round 13 (#7373): hands-on test, a segmented character got bones at an angle
       * through its parts, from the origin of one part to the joint of the next. When that leaves
       * the long side of a long part clearly, the bone runs along the long side; the joint (the
       * head) stays where Joints At puts it. Not the trunk (no end near a parent) and not a
       * stocky part (a pelvis, a lamp base: their long side lies across the body).
       *
       * BFA - diagonal bones (#7381): with Joints at Part Centers the trunk keeps to its own
       * middle line as well, it pointed from the body of a horse at its mane, or from a head at
       * one eye. A stocky trunk only when the child is an accessory: a pelvis still points at the
       * chest it carries. */
      const bool stocky = part.box.extent.x < LONG_PART * part.box.extent.y;
      const bool straight_trunk = parent < 0 && joints == Joints::Centers &&
                                  (!stocky || volume < ACCESSORY_VOLUME * part.volume);
      if (!part.has_shape() || part.box.disc || part.box.ball ||
          (!straight_trunk && (parent < 0 || stocky)))
      {
        return heads[largest];
      }
      const float3 way = math::normalize(heads[largest] - head);
      float3 direction = part.box.axis[0];
      if (straight_trunk) {
        /* The side #center_head has put the joint on. */
        const float3 up(0.0f, 0.0f, 1.0f);
        const float3 offset = part.box.centre - head;
        direction = own_axis(part.box,
                             math::length(offset) > MIN_LENGTH ? math::normalize(offset) : up,
                             false,
                             true);
      }
      if (std::abs(math::dot(way, direction)) >= CROOKED) {
        return heads[largest];
      }
      /* Into the part from a joint at one of its ends, else (a joint in the middle) to the side
       * of the child. */
      float sign = math::dot(part.box.centre - head, direction);
      const float length = straight_trunk ? half_along(part.box, direction) : half(part.box, 0);
      if (std::abs(sign) <= length * 0.2f) {
        sign = math::dot(way, direction);
      }
      direction = sign < 0.0f ? -direction : direction;
      return head + direction * std::max(reach(part, head, direction), MIN_LENGTH);
    }
    going_up = parent < 0 && candidates.size() < children[i].size();
  }

  if (!part.has_shape()) {
    /* An empty or light: point to the next pivot further down, else go on from the parent. */
    Vector<int> queue(children[i].as_span());
    for (int q = 0; q < queue.size(); q++) {
      if (distinct(queue[q])) {
        return head + (heads[queue[q]] - head) * 0.25f;
      }
      queue.extend(children[queue[q]]);
    }
    const float3 direction = math::length(away) > MIN_LENGTH ? math::normalize(away) :
                                                               float3(0.0f, 0.0f, 1.0f);
    return head + direction * 0.05f;
  }

  const OrientedBox &box = part.box;
  if (box.disc) {
    /* A wheel has no long axis: its bone runs along the axle, away from where it hangs. */
    float3 side = parent >= 0 ? head - center_of(parts[tree.nodes[parent].part]) :
                                float3(0.0f, 0.0f, 1.0f);
    float3 direction = box.axis[2];
    /* An origin at one end of the axle (a lamp shade hanging from its top): into the part. */
    const float inward = math::dot(box.centre - head, direction);
    if (std::abs(inward) > max_half(box) * 0.2f) {
      side = direction * inward;
    }
    if (math::dot(direction, side) < 0.0f) {
      direction = -direction;
    }
    /* As long as the radius at least: a bone that hides inside the wheel cannot be grabbed. */
    const float width = reach(part, head, direction);
    return head + direction * std::max({width * 1.5f, max_half(box), MIN_LENGTH});
  }

  float3 toward = away;
  float3 sum(0.0f);
  int count = 0;
  for (const int c : children[i]) {
    if (distinct(c)) {
      sum += heads[c];
      count++;
    }
  }
  if (count > 0) {
    toward = sum / float(count) - head;
  }
  const float3 offset = box.centre - head;
  float3 aim = float3(0.0f, 0.0f, 1.0f);
  if (math::length(offset) > max_half(box) * 0.2f) {
    aim = offset;
  }
  else if (!going_up && math::length(toward) > MIN_LENGTH) {
    aim = toward;
  }
  aim = math::normalize(aim);
  /* A ball has no axis of its own, its box turns with float noise. */
  float3 direction = box.ball ? aim : own_axis(box, aim, parent >= 0, !children[i].is_empty());
  float length = reach(part, head, direction);
  if (length < MIN_LENGTH || reach(part, head, -direction) > length * 3.0f) {
    direction = -direction;
    length = reach(part, head, direction);
  }
  return head + direction * std::max(length, MIN_LENGTH);
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Names
 * \{ */

/** The side suffix of a name (".L", "_r", ...), with a trailing number like ".001". */
static std::string side_suffix(const std::string &name)
{
  std::string base = name;
  std::string number;
  const size_t n = base.size();
  if (n > 4 && base[n - 4] == '.' && std::isdigit(uchar(base[n - 3])) &&
      std::isdigit(uchar(base[n - 2])) && std::isdigit(uchar(base[n - 1])))
  {
    number = base.substr(n - 4);
    base = base.substr(0, n - 4);
  }
  if (base.size() >= 2) {
    const std::string end = base.substr(base.size() - 2);
    if ((end[0] == '.' || end[0] == '_') && ELEM(end[1], 'L', 'R', 'l', 'r')) {
      return end + number;
    }
  }
  return "";
}

/** Cut to a byte length without splitting a UTF-8 character. */
static std::string cut_utf8(const std::string &text, const int bytes)
{
  char buffer[BONE_NAME_BYTES + 1];
  BLI_strncpy_utf8(buffer, text.c_str(), std::min(bytes, BONE_NAME_BYTES) + 1);
  return buffer;
}

/** Object name as bone name: 63 bytes at most, .L and .R kept at the end, clashes numbered. */
static std::string unique_bone_name(const std::string &name, Set<std::string> &used)
{
  const std::string suffix = side_suffix(name);
  const std::string stem = name.substr(0, name.size() - suffix.size());
  std::string result = cut_utf8(stem, BONE_NAME_BYTES - int(suffix.size())) + suffix;
  for (int number = 1; used.contains(result); number++) {
    const std::string tail = suffix + "." + (number < 10 ? "00" : (number < 100 ? "0" : "")) +
                             std::to_string(number);
    result = cut_utf8(stem, BONE_NAME_BYTES - int(tail.size())) + tail;
  }
  used.add(result);
  return result;
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Straight boxes
 * \{ */

/** The box around the points along `axes`: with the object's own ones that is the bounding box the
 * user sees. A sheared object has no such axes, it gets the box along the world axes. */
static OrientedBox bounding_box(const Part &part, std::array<float3, 3> axes)
{
  bool square = true;
  for (float3 &axis : axes) {
    const float length = math::length(axis);
    square &= length > 1e-9f;
    axis = length > 1e-9f ? axis / length : axis;
  }
  for (int i = 0; i < 3; i++) {
    square &= std::abs(math::dot(axes[i], axes[(i + 1) % 3])) < 0.01f;
  }
  if (!square) {
    axes[0] = float3(1, 0, 0);
    axes[1] = float3(0, 1, 0);
    axes[2] = float3(0, 0, 1);
  }
  float3 lo(std::numeric_limits<float>::max()), hi(std::numeric_limits<float>::lowest());
  for (const float3 &p : part.points) {
    const float3 q(math::dot(p, axes[0]), math::dot(p, axes[1]), math::dot(p, axes[2]));
    lo = math::min(lo, q);
    hi = math::max(hi, q);
  }
  const float3 size = hi - lo, middle = 0.5f * (lo + hi);
  int order[3] = {0, 1, 2};
  std::stable_sort(order, order + 3, [&](const int a, const int b) { return size[a] > size[b]; });
  OrientedBox box;
  for (int i = 0; i < 3; i++) {
    box.axis[i] = axes[order[i]];
    box.extent[i] = size[order[i]];
    box.centre += axes[i] * middle[i];
  }
  return box;
}

/** Is the part its own mirror image about the plane through the middle of the box, across its side
 * \a side? */
static bool is_mirrored(const Part &part,
                        const SurfaceBVH &bvh,
                        const OrientedBox &box,
                        const int side)
{
  const float3 &normal = box.axis[side];
  const float reach = MIRROR_OFF * math::length(box.extent);
  const int64_t step = std::max<int64_t>(1, part.points.size() / MIRROR_SAMPLES);
  int count = 0, hits = 0;
  for (int64_t i = 0; i < part.points.size(); i += step) {
    const float3 &p = part.points[i];
    const float3 mirrored = p - normal * (2.0f * math::dot(p - box.centre, normal));
    count++;
    hits += bvh.nearest(mirrored, reach).tri >= 0;
  }
  return float(hits) >= MIRROR_SHARE * float(count);
}

/**
 * The box the bone of the part is placed in.
 *
 * BFA - diagonal bones (#7381): hands-on test, one human body got a bone from beside a foot to
 * above the other shoulder. The fitted box is the smallest one, and one of its sides always lies
 * on the outline of the shape. The outline of a body with its arms out is a kite, so that side
 * runs from a foot to a hand, and the box is a few percent smaller than the upright one for it.
 * The same happens to animals (from a hoof to the nose).
 *
 * So the box the user sees, along the object's own axes, is used instead, unless the fitted one
 * tells more about the shape:
 * - The fitted box has more mirror planes than the bounding box: a sword, a barrel or a table that
 *   leans in its mesh. Or as many, and it is much smaller (a square table turned by 45 degrees).
 * - It is much smaller, or clearly smaller on a long part that lies clearly tilted.
 * It never runs at an angle through a plane the shape is symmetric about: a bone does not go from
 * the left side of a body to its right one.
 *
 * Wheels and balls keep the fitted box, their bone does not follow the longest side.
 */
static OrientedBox straight_box(const Part &part)
{
  const OrientedBox &fitted = part.box;
  if (fitted.disc || fitted.ball || part.tris.is_empty()) {
    return fitted;
  }
  OrientedBox box = bounding_box(part,
                                 {part.axes.x_axis(), part.axes.y_axis(), part.axes.z_axis()});
  /* How close the longest side is to a side of the bounding box, and the worst one of the three.
   */
  float nearest = 0.0f, worst = 1.0f;
  for (int i = 0; i < 3; i++) {
    float best = 0.0f;
    for (const float3 &axis : box.axis) {
      best = std::max(best, std::abs(math::dot(fitted.axis[i], axis)));
    }
    nearest = i == 0 ? best : nearest;
    worst = std::min(worst, best);
  }
  if (worst >= SAME_AXIS) {
    return fitted;
  }
  const SurfaceBVH bvh(part.points, part.tris);
  int planes = 0, planes_fitted = 0;
  bool crosses_plane = false;
  bool mirrored[3];
  auto find_planes = [&](const OrientedBox &of) {
    for (int i = 0; i < 3; i++) {
      mirrored[i] = is_mirrored(part, bvh, of, i);
    }
    return mirrored[0] || mirrored[1] || mirrored[2];
  };
  /* The box is replaced by a turned one, and so is the angle between it and the fitted one. */
  auto use_box = [&](const OrientedBox &turned) {
    box = turned;
    nearest = 0.0f;
    for (const float3 &axis : box.axis) {
      nearest = std::max(nearest, std::abs(math::dot(fitted.axis[0], axis)));
    }
  };
  if (!find_planes(box)) {
    /* A body that was turned about one axis in its mesh (Apply Rotation) still stands upright on
     * that axis: the box around it that is turned with the body shows its mirror plane. */
    const float3 spins[3] = {box.axis[0], box.axis[1], box.axis[2]};
    bool found = false;
    for (int i = 0; i < 3 && !found; i++) {
      OrientedBox turned = from_mesh::box_around_points(part.points, spins[i]);
      from_mesh::sort_by_extent(turned);
      found = find_planes(turned);
      if (found) {
        use_box(turned);
        if (int(mirrored[0]) + int(mirrored[1]) + int(mirrored[2]) == 1) {
          /* It can lean in that plane as well: the box around it that leans with it. */
          const int side = mirrored[0] ? 0 : (mirrored[1] ? 1 : 2);
          OrientedBox leaning = from_mesh::box_around_points(part.points, box.axis[side]);
          if (leaning.volume() < TIGHTER * box.volume()) {
            from_mesh::sort_by_extent(leaning);
            use_box(leaning);
            find_planes(box);
          }
        }
      }
    }
    /* Turned about two axes: none of its sides is left, but a mirror plane is always square to a
     * principal axis of the surface. Only when the box gets much smaller, that is what tells a
     * turned mesh from an upright one in a pose. */
    const float upright_volume = box.volume();
    for (int i = 0; i < 3 && !found; i++) {
      const float3 &normal = fitted.principal[i];
      if (math::length_squared(normal) < 0.5f) {
        continue;
      }
      OrientedBox turned = from_mesh::box_around_points(part.points, normal);
      if (turned.volume() > TIGHTER * upright_volume) {
        continue;
      }
      /* In the mirror plane the smallest box may lie along an outline from foot to hand again: the
       * one along the other two principal axes when it is about as small. */
      const OrientedBox straight = bounding_box(
          part, {fitted.principal[0], fitted.principal[1], fitted.principal[2]});
      if (straight.volume() <= ABOUT_AS_SMALL * turned.volume()) {
        turned = straight;
      }
      from_mesh::sort_by_extent(turned);
      find_planes(turned);
      for (int k = 0; k < 3; k++) {
        found |= mirrored[k] && std::abs(math::dot(turned.axis[k], normal)) > SAME_PLANE;
      }
      if (found) {
        use_box(turned);
      }
    }
    if (!found) {
      std::fill_n(mirrored, 3, false);
    }
  }
  for (int i = 0; i < 3; i++) {
    if (is_mirrored(part, bvh, fitted, i)) {
      planes_fitted++;
      /* The same plane in both boxes, only their middles differ (an antler that sticks out). */
      for (int k = 0; k < 3; k++) {
        mirrored[k] |= std::abs(math::dot(fitted.axis[i], box.axis[k])) > SAME_PLANE;
      }
    }
  }
  for (int i = 0; i < 3; i++) {
    if (mirrored[i]) {
      planes++;
      const float across = std::abs(math::dot(fitted.axis[0], box.axis[i]));
      /* 5 degrees away from lying in the plane and from standing on it. */
      crosses_plane |= across > 0.087f && across < 0.996f;
    }
  }
  const float share = fitted.volume() / std::max(box.volume(), 1e-20f);
  const float slender = fitted.extent.x / std::max(fitted.extent.y, 1e-9f);
  if (planes_fitted > planes || (planes_fitted == planes && share < MUCH_TIGHTER)) {
    return fitted;
  }
  if (crosses_plane) {
    return box;
  }
  if ((slender >= VERY_LONG && nearest < SMALL_TILT) ||
      (slender >= LONG_PART && share < MUCH_TIGHTER))
  {
    return fitted;
  }
  if (planes > 0) {
    return slender >= STICK && share < TIGHTER && nearest < LARGE_TILT ? fitted : box;
  }
  return share >= NOT_TIGHTER || nearest >= SMALL_TILT || slender < LONG_PART ? box : fitted;
}

/** \} */

}  // namespace

void prepare_parts(MutableSpan<Part> parts)
{
  for (Part &part : parts) {
    if (!part.has_shape()) {
      part.lo = part.hi = part.pivot;
      part.box = OrientedBox();
      part.box.centre = part.pivot;
      part.bone_box = part.box;
      part.volume = 0.0f;
      continue;
    }
    part.lo = part.hi = part.points[0];
    for (const float3 &p : part.points) {
      part.lo = math::min(part.lo, p);
      part.hi = math::max(part.hi, p);
    }
    Vector<int> tri_ids(part.tris.size());
    for (const int i : tri_ids.index_range()) {
      tri_ids[i] = i;
    }
    part.box = from_mesh::fit_oriented_box(TriMeshRef{part.points, part.tris}, tri_ids);
    /* Without faces (wire, lattice) or with degenerate ones the fit returns nothing: take the
     * box of the object's bounds then. */
    if (math::reduce_max(part.box.extent) <= 0.0f) {
      const float3 size = part.hi - part.lo;
      int order[3] = {0, 1, 2};
      std::stable_sort(
          order, order + 3, [&](const int a, const int b) { return size[a] > size[b]; });
      part.box = OrientedBox();
      part.box.centre = 0.5f * (part.lo + part.hi);
      for (int i = 0; i < 3; i++) {
        part.box.axis[i] = float3(0.0f);
        part.box.axis[i][order[i]] = 1.0f;
        part.box.extent[i] = size[order[i]];
      }
    }
    const float3 sides = math::max(part.box.extent, float3(0.001f));
    part.volume = sides.x * sides.y * sides.z;
    part.bone_box = straight_box(part);
  }
}

Plan plan_rig(Span<Part> parts_in, const Hierarchy hierarchy, const Joints joints)
{
  /* The distances build the surface trees lazily, nothing else of a part changes. */
  MutableSpan<Part> parts(const_cast<Part *>(parts_in.data()), parts_in.size());
  Plan plan;
  Distances distance(parts);

  Tree tree;
  for (const int i : parts.index_range()) {
    tree.nodes.append({i, parts[i].ancestor, true});
    tree.node_of.append(i);
  }
  bool has_hierarchy = false;
  for (const Part &part : parts) {
    has_hierarchy |= part.ancestor >= 0;
  }
  plan.has_hierarchy = has_hierarchy;
  plan.merged_empties = merge_empties(tree, parts);

  int alive = 0;
  for (const Node &node : tree.nodes) {
    alive += node.alive;
  }
  const bool from_parts = hierarchy == Hierarchy::Parts ||
                          (hierarchy == Hierarchy::Auto && !has_hierarchy && alive > 1);
  plan.used = from_parts ? Hierarchy::Parts : Hierarchy::Objects;
  if (from_parts) {
    build_from_parts(tree, parts, distance);
  }
  else if (hierarchy == Hierarchy::Auto && has_hierarchy) {
    /* BFA - a partly parented selection: what has no selected parent joins the nearest part
     * instead of hanging on the root. Only the trunk hangs on the root. */
    const Vector<Vector<int>> children = tree.children();
    const int trunk = find_trunk(tree, parts);
    Vector<int> in_tree, loose;
    subtree(children, trunk, in_tree);
    for (const int i : tree.nodes.index_range()) {
      if (i != trunk && tree.nodes[i].alive && tree.nodes[i].parent < 0) {
        loose.append(i);
      }
    }
    plan.loose_attached = loose.size();
    attach_nearest(tree, parts, distance, in_tree, loose);
  }
  plan.merged_empties += merge_empties(tree, parts);

  /* BFA - diagonal bones (#7381): the tree above asks what the parts fill and touch, that is the
   * fitted box. From here on the bones are placed, with Joints at Part Centers in the straight
   * one. With Joints at Object Origins the bone runs from the origin through the part, which may
   * lie beside it: nothing is changed there. */
  auto swap_boxes = [&]() {
    if (joints != Joints::Centers) {
      return;
    }
    for (Part &part : parts) {
      std::swap(part.box, part.bone_box);
    }
  };
  swap_boxes();

  /* Parents first, siblings by name. */
  const Vector<Vector<int>> children = tree.children();
  Vector<int> order;
  for (const int i : tree.nodes.index_range()) {
    if (tree.nodes[i].alive && tree.nodes[i].parent < 0) {
      order.append(i);
    }
  }
  for (int i = 0; i < order.size(); i++) {
    order.extend(children[order[i]]);
  }

  Set<int> bad;
  if (joints == Joints::Origins) {
    bad = find_bad_origins(tree, parts, children);
  }
  Vector<float3> heads(tree.nodes.size(), float3(0.0f));
  for (const int i : order) {
    const Part &part = parts[tree.nodes[i].part];
    const bool use_center = joints == Joints::Centers || bad.contains(tree.nodes[i].part);
    if (bad.contains(tree.nodes[i].part)) {
      plan.bad_origins.append(tree.nodes[i].part);
    }
    if (!use_center || !part.has_shape()) {
      heads[i] = part.pivot;
      continue;
    }
    const int parent = tree.nodes[i].parent;
    Vector<float3> child_centers;
    for (const int c : children[i]) {
      child_centers.append(center_of(parts[tree.nodes[c].part]));
    }
    heads[i] = center_head(
        part, parent >= 0 ? &parts[tree.nodes[parent].part] : nullptr, child_centers, joints);
  }

  /* Bone names follow the order by name, not the tree order, so that a clash is numbered the same
   * way for every hierarchy choice. */
  Set<std::string> used = {"root"};
  Vector<std::string> names(tree.nodes.size());
  for (const int i : tree.nodes.index_range()) {
    if (tree.nodes[i].alive) {
      names[i] = unique_bone_name(parts[tree.nodes[i].part].name, used);
    }
  }

  Vector<int> bone_of_node(tree.nodes.size(), -1);
  for (const int i : order) {
    const Part &part = parts[tree.nodes[i].part];
    PlanBone bone;
    bone.name = names[i];
    bone.head = heads[i];
    bone.tail = place_tail(tree, parts, children, heads, joints, i);
    if (math::distance(bone.head, bone.tail) < MIN_LENGTH) {
      bone.tail = bone.head + float3(0.0f, 0.0f, MIN_LENGTH);
    }
    /* Roll from the object's own axes: the bone's Z looks to the object's front, else its top. */
    const float3 direction = math::normalize(bone.tail - bone.head);
    float3 front = -part.axes.y_axis();
    if (math::length(front) < 1e-9f ||
        std::abs(math::dot(math::normalize(front), direction)) > 0.85f)
    {
      front = part.axes.z_axis();
    }
    bone.roll = math::length(front) > 1e-9f ? math::normalize(front) : float3(0.0f);
    /* Thickness of the two shorter sides, for the envelope and B-Bone display. */
    const float thickness = part.has_shape() ? 0.25f * (part.box.extent.y + part.box.extent.z) :
                                               0.01f;
    bone.radius = std::clamp(thickness, 0.002f, 0.3f * math::distance(bone.head, bone.tail));
    bone.parent = tree.nodes[i].parent >= 0 ? bone_of_node[tree.nodes[i].parent] : -1;
    bone_of_node[i] = plan.bones.size();
    plan.bones.append(bone);
  }
  for (const int node : tree.node_of) {
    plan.bone_of_part.append(bone_of_node[node]);
  }
  swap_boxes();
  return plan;
}

}  // namespace blender::ed::armature::from_selection
