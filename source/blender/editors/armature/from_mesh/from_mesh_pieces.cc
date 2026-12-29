/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7301): rigs for assemblies of separate rigid parts (chair, lamp,
 * robot arm): one bone per part, joints at the contacts. C++ port of `pieces.py` (round 3).
 *
 * A lamp, a chair or a robot arm is not a limb shape: every part is a rigid solid and moves as a
 * whole, and the places where parts touch are the joints. The centre-line methods give these
 * shapes bones that cut across parts. Here the bones come from the parts themselves:
 * - #detect_assembly: is the selection an assembly (3 or more closed shells that touch, as one
 *   connected group)?
 * - #build_assembly_rig: one bone per shell, on the centre line of the shell's oriented box, its
 *   head on the side of the shell it hangs on (#fit_piece_bone); the parts hang on the largest
 *   part they touch (#attach_parts) below the centre of weight of the group
 *   (#choose_group_root). Of the groups that touch nothing of each other, only the one with the
 *   largest part hangs on the extra `root` bone, the others on the nearest part (#nearest_part).
 *
 * Invariants and limits:
 * - A shell is a connected piece of the mesh (shared vertices). Two objects that overlap or touch
 *   are two shells.
 * - Closed = every edge of the shell is used by two triangles. Open tubes that grow into each
 *   other (a tree made of loose tubes) are NOT an assembly.
 * - Touching = the shells' triangle boxes overlap when each is grown by 0.5 % of the size of the
 *   whole shape, or their closest vertices are nearer than #GAP_THIN of the thinner shell's
 *   smallest box side.
 * - Root of a group: the centre of weight of the group (four chair legs: the seat), or the one
 *   shell that stands on the ground alone (within 1 % of the size of the lowest point) when that
 *   one is nearly as big.
 * - At most #MAX_SHELLS shells; a shape with more is left to the centre-line methods.
 * - Auto only: not an assembly when one shell has most of the area (#DOMINANT_SHELL_SHARE) or
 *   when every other shell sinks into the core shell or covers it (#ATTACH_INSIDE): one body.
 *
 * Differences to Python: names are not made here (part 2 owns names); the root choice has only the
 * LOWEST mode (the cursor and thickest modes belong to the operator options of part 2); the
 * contact point uses an evenly spaced subset of at most 2500 vertices instead of a random one.
 */

#include <algorithm>
#include <cmath>
#include <functional>
#include <limits>
#include <memory>
#include <numeric>

#include "BLI_kdtree_new.hh"
#include "BLI_map.hh"
#include "BLI_math_vector.hh"

#include "from_mesh.hh"
#include "from_mesh_intern.hh"
#include "from_mesh_obb.hh"

namespace blender::ed::armature::from_mesh {

namespace {

constexpr int MIN_SHELLS = 3;
constexpr int MAX_SHELLS = 40;
/**
 * BFA - "Group Small Parts" (#7373): a loose part is tiny when its surface area is at most
 * #GROUP_AREA_SHARE of the largest part's. Tighter than #SMALL_AREA_SHARE of the small shell
 * rule: the wheels of a car joined to its body have 0.048 of it and must stay parts. Above
 * #MAX_GROUPED_SHELLS loose parts nothing is grouped, the pairs to compare would take too long.
 */
constexpr float GROUP_AREA_SHARE = 0.02f;
constexpr int MAX_GROUPED_SHELLS = 4000;
/** BFA - Prop (#7373): the smallest large part has this many times the surface of the largest
 * small one, and the large ones have this share of the whole surface. See #group_small_shells. */
constexpr float CLEAR_STEP = 1.5f;
constexpr float KEPT_SURFACE = 0.75f;
/**
 * BFA - review 7: more surface pieces than this merged away by the cleanup (the same number as the
 * most shells an assembly may have) mark a game model; see #detect_assembly. The animals of the
 * test sets lose 85 to 258, the desk lamp 16.
 */
constexpr int ORGANIC_PATCHES_MERGED = 40;
/** Median "longest side over the other two" of the parts of an assembly of sticks. */
constexpr float STICK_ELONGATION = 4.0f;
/**
 * BFA - hands round 2 (review 8, R6): a flat shaded hard-surface model (a robot of boxes, a chain
 * of links, every face split by the export) looks like a low-poly animal to the rule above. Its
 * parts are boxes: of the area of every part, the share of the faces that stand square on three
 * directions at right angles (the part's own, found from its biggest faces) is 1.00 for every
 * scripted box shape (robot of 12 and of 50 boxes, chain of 10 links, box dog and pig) and 0.13 to
 * 0.69 for the 9 test units this rule turns into creatures (pig 0.45, sheep 0.57, dog 0.51, wolf
 * 0.63, chicken 0.46, chick 0.44, goblin 0.69, rib cage 0.13, tree 0.15). The mean over the parts
 * (weighted by area) has to reach #BOXY_PARTS_SHARE: nothing lies between 0.69 and 1.00.
 */
constexpr float BOXY_PARTS_SHARE = 0.9f;
/** A face stands on a direction when its normal is within about 10 degrees of it. */
constexpr float BOXY_FACE_COS = 0.985f;
/**
 * Boxes that are a creature: four parts reach the ground (the legs of a box dog or pig; the box
 * robot has two feet, the chain ten links, a spider of boxes eight). A part reaches the ground
 * when its lowest point is within #BOXY_GROUND_HEIGHT of the size of the shape above the lowest
 * point.
 */
constexpr int BOXY_ANIMAL_LEGS = 4;
constexpr float BOXY_GROUND_HEIGHT = 0.04f;
/** Of the size of the shape (box diagonal). */
constexpr float TOUCH_EPS = 0.005f;
/**
 * Two shells also count as touching when their closest vertices are nearer than this share of
 * the thinner shell's smallest box side. Measured in the prototype: chair legs 0.28 of the seat's
 * thickness away from it, robot hand block 0.18 from the forearm block, the chair's back and its
 * far legs 1.25 and more; overlap-only testing left four of six chair parts and the hand loose.
 */
constexpr float GAP_THIN = 0.35f;
/**
 * BFA - real-mesh benchmark: a character with eyes (and teeth) is not an assembly. When one shell
 * has at least this share of the whole surface area, the other shells are accessories of an
 * organic body and the centre-line methods rig the whole selection; Auto no longer makes a rigid
 * statue of three bones from a body and two eye balls. Measured on the benchmark file: bodies
 * with eyes 0.99 to 1.00, heads with eyes 0.90 and 0.99; the scripted assemblies (chair, lamp,
 * robot arm) have 0.41 to 0.49. "Separate Pieces" (forced) is not affected.
 */
constexpr float DOMINANT_SHELL_SHARE = 0.85f;
/**
 * BFA - review 4 of the real-mesh benchmark: one body made of several shells. A creature or a
 * dressed character is often modelled as touching shells (wings, tail, eyes and teeth sunk into
 * the body; shirt, trousers, shoes and hair lying on it as a layer), and Auto made a rigid statue
 * of them (dragon 9 bones, bird 4, the heavy biped with clothes 6, where the body has only a third
 * of the area). The parts of a mechanical assembly only touch: they neither sink into the core
 * nor cover it. A shell counts as a part of the body when, of its vertices measured against the
 * core shell (the one with the largest volume):
 * - at least #ATTACH_INSIDE lie inside the core, deeper than #ATTACH_DEPTH of the part's
 *   thinnest box side. Measured: wings, tails, legs and eyes of the test creatures 0.09 to 0.58;
 *   clothes 0.00 to 0.01; every part of the chair, the desk lamp and the robot arm 0.00;
 * - or at least #ATTACH_LAYER lie on or just outside the core (within half the part's thinnest
 *   box side): clothes 0.99 to 1.00; chair parts 0.50, desk lamp parts at most 0.69.
 * When every shell is a part of the body, the selection is not an assembly.
 */
constexpr float ATTACH_INSIDE = 0.04f;
constexpr float ATTACH_DEPTH = 0.02f;
constexpr float ATTACH_LAYER = 0.9f;
/** At most this many vertices of a part are measured (evenly spaced). */
constexpr int ATTACH_SAMPLES = 2000;
/**
 * BFA - round 5: clothes and membranes ride on the body. They must not make a centre line of
 * their own (the dressed biped had 32 extra bones at the collar and the head top, each dragon wing
 * 2 to 4 spurs from its membrane); the weights of their vertices come from the bones of the body.
 * - #SKIN_LAYER: a shell whose vertices lie on the core shell as a layer (share of the sampled
 *   vertices within half the part's thinnest side, outside the core) and that does not sink into
 *   it. Measured in review 4: clothes 0.99 to 1.00; chair parts 0.50, desk lamp parts 0.69 at
 * most.
 * - #MEMBRANE_RHO: a closed shell that is thin for its size (2 V / A over sqrt(A / 2)) and touches
 *   at least #MEMBRANE_MIN_TOUCHES other shells (it is carried by them).
 * - #SKIN_TOUCH_DIST: of the size of the shape; two shells touch when #MEMBRANE_TOUCH_SHARE of the
 *   sampled vertices of one are that near to the other.
 */
constexpr float SKIN_LAYER = 0.97f;
/**
 * A garment is a thin wall: wall thickness over extent (see #ShellFacts::rho) of the five clothes
 * of the benchmark body 0.004 to 0.022 (shoes 0.016, hair 0.022); an eye ball, which also lies on
 * the face as a layer, is solid: 0.26. Eyes and teeth keep their handling (own bones).
 */
constexpr float SKIN_GARMENT_RHO = 0.05f;
/**
 * Dragon wing membranes 0.0104 and 0.0106, its finger and arm shells 0.018 to 0.022. Only shells
 * that are not this thin themselves count as carriers (review 5): the four wings of a butterfly,
 * fore and hind wing overlapping, each touch the body and their twin and were all left out (rig of
 * the body alone, 5 bones instead of 17).
 */
constexpr float MEMBRANE_RHO = 0.014f;
constexpr int MEMBRANE_MIN_TOUCHES = 2;
constexpr float SKIN_TOUCH_DIST = 0.005f;
constexpr float MEMBRANE_TOUCH_SHARE = 0.02f;

/**
 * BFA - cleanup (#7373): small shells that sit on a much larger one follow its bones (buttons,
 * eyes, teeth, hair tufts, armour plates, straps, pockets), so they get no centre line of their
 * own (after the merge of split seams one test character still had 64 to 98 loose shells and
 * each got a chain: a king 75 -> 240 bones, a blocky robot 60 -> 130). Measured quantities only:
 * - #SMALL_AREA_SHARE: a shell is small when its surface area is at most this share of the
 *   area of the largest shell. Shells of comparable size (the parts of a robot, a head, a tail,
 *   wings, a sword, a hat) are never small and stay in the analysis.
 * - it must sit on a large shell: its vertices (at most #SMALL_SAMPLES evenly spaced ones) come
 *   as near as #SMALL_NEAR_DIAG of the size of the shape, or half its own size
 *   (#SMALL_NEAR_SELF), to the surface of the shells that are not small, or at least
 *   #SMALL_INSIDE_SHARE of them lie inside it. A floating piece far from everything stays.
 * - it must lie on the surface and not stick out of it: its vertices outside the large shell
 *   come no farther than #SMALL_MAX_REACH of the size of the shape from it. Measured on the 1,438
 *   shells this rule set aside in the 195 test units: reach median 0.012, 90 % below 0.028 of the
 *   size (buttons, eyes, teeth, plates). The legs, wings and feet of low-poly animals are separate
 *   small shells that touch the body too, but they are what the rig is for: without this rule a
 *   pigeon went from 37 to 1 bone and a sports car lost its wheels (53 to 16 bones).
 * - #SMALL_ROUNDS: a pupil sits on an eye that sits on a face: the shells found in one round
 *   count as large ground in the next.
 */
constexpr float SMALL_AREA_SHARE = 0.05f;
constexpr float SMALL_NEAR_DIAG = 0.005f;
constexpr float SMALL_NEAR_SELF = 0.5f;
constexpr float SMALL_MAX_REACH = 0.04f;
constexpr int SMALL_SAMPLES = 48;
constexpr float SMALL_INSIDE_SHARE = 0.5f;
constexpr int SMALL_ROUNDS = 2;

/** Groups of labels connected by pairs, biggest first (ties keep the order of the first label). */
static Vector<Vector<int>> components(Span<int> labels, Span<int2> pairs)
{
  auto index_of = [&](const int label) {
    return int(std::lower_bound(labels.begin(), labels.end(), label) - labels.begin());
  };
  Vector<int> parent(labels.size());
  for (const int i : parent.index_range()) {
    parent[i] = i;
  }
  auto find = [&](int x) {
    while (parent[x] != x) {
      parent[x] = parent[parent[x]];
      x = parent[x];
    }
    return x;
  };
  for (const int2 &p : pairs) {
    const int a = index_of(p.x), b = index_of(p.y);
    if (a < labels.size() && b < labels.size() && labels[a] == p.x && labels[b] == p.y) {
      parent[find(a)] = find(b);
    }
  }
  Vector<int> root_order;
  Vector<Vector<int>> groups;
  for (const int i : labels.index_range()) {
    const int r = find(i);
    const auto it = std::find(root_order.begin(), root_order.end(), r);
    if (it == root_order.end()) {
      root_order.append(r);
      groups.append({});
      groups.last().append(labels[i]);
    }
    else {
      groups[it - root_order.begin()].append(labels[i]);
    }
  }
  std::stable_sort(groups.begin(), groups.end(), [](const Vector<int> &a, const Vector<int> &b) {
    return a.size() > b.size();
  });
  return groups;
}

/** Eigenvector of the largest eigenvalue of a symmetric 3x3 matrix (cyclic Jacobi). */
static double3 principal_axis(double m[3][3])
{
  double v[3][3] = {{1, 0, 0}, {0, 1, 0}, {0, 0, 1}};
  for (int sweep = 0; sweep < 32; sweep++) {
    double off = std::abs(m[0][1]) + std::abs(m[0][2]) + std::abs(m[1][2]);
    if (off < 1e-300) {
      break;
    }
    for (int p = 0; p < 2; p++) {
      for (int q = p + 1; q < 3; q++) {
        if (std::abs(m[p][q]) < 1e-300) {
          continue;
        }
        const double theta = (m[q][q] - m[p][p]) / (2.0 * m[p][q]);
        const double t = (theta >= 0 ? 1.0 : -1.0) /
                         (std::abs(theta) + std::sqrt(theta * theta + 1));
        const double c = 1.0 / std::sqrt(t * t + 1), s = t * c;
        for (int k = 0; k < 3; k++) {
          const double kp = m[k][p], kq = m[k][q];
          m[k][p] = c * kp - s * kq;
          m[k][q] = s * kp + c * kq;
        }
        for (int k = 0; k < 3; k++) {
          const double pk = m[p][k], qk = m[q][k];
          m[p][k] = c * pk - s * qk;
          m[q][k] = s * pk + c * qk;
        }
        for (int k = 0; k < 3; k++) {
          const double kp = v[k][p], kq = v[k][q];
          v[k][p] = c * kp - s * kq;
          v[k][q] = s * kp + c * kq;
        }
      }
    }
  }
  int best = 0;
  for (int i = 1; i < 3; i++) {
    if (m[i][i] > m[best][best]) {
      best = i;
    }
  }
  return double3(v[0][best], v[1][best], v[2][best]);
}

/**
 * Contact point of two shells (vertex lists): mean midpoint of the closest vertex pairs within
 * (smallest distance + 1 % of the size). Python: `_contact`.
 */
static float3 contact_point(Span<float3> Va, Span<float3> Vb, const float diag)
{
  const int stride = std::max(1, int((Va.size() + 2499) / 2500));
  const KDTree<float3> tree(Vb);
  struct Pair {
    float d;
    float3 mid;
  };
  Vector<Pair> near;
  for (int i = 0; i < Va.size(); i += stride) {
    float d_sq = 0.0f;
    const int j = tree.find_nearest(Va[i], std::numeric_limits<float>::max(), &d_sq);
    near.append({std::sqrt(d_sq), (Va[i] + Vb[j]) * 0.5f});
  }
  float dmin = std::numeric_limits<float>::max();
  for (const Pair &p : near) {
    dmin = std::min(dmin, p.d);
  }
  double3 sum(0.0);
  int count = 0;
  for (const Pair &p : near) {
    if (p.d <= dmin + 0.01f * diag) {
      sum += double3(p.mid);
      count++;
    }
  }
  return float3(sum / double(std::max(count, 1)));
}

/**
 * True when every shell other than the core (largest volume) sinks into the core or lies on it as
 * a layer: one body with parts, not an assembly (see #ATTACH_INSIDE).
 */
static bool parts_attached_to_core(const TriMeshRef &mesh, Span<int> face_label, Span<int> labels)
{
  const int n = labels.size();
  auto index_of = [&](const int l) {
    return int(std::lower_bound(labels.begin(), labels.end(), l) - labels.begin());
  };
  Vector<double> volume(n, 0.0);
  Vector<Vector<int>> tris_of(n);
  Vector<int> vert_shell(mesh.positions.size(), -1);
  for (const int f : mesh.tris.index_range()) {
    const int l = index_of(face_label[f]);
    const int3 &t = mesh.tris[f];
    tris_of[l].append(f);
    volume[l] += double(math::dot(mesh.positions[t[0]],
                                  math::cross(mesh.positions[t[1]], mesh.positions[t[2]]))) /
                 6.0;
    for (int k = 0; k < 3; k++) {
      vert_shell[t[k]] = l;
    }
  }
  int core = 0;
  for (int l = 1; l < n; l++) {
    if (std::abs(volume[l]) > std::abs(volume[core])) {
      core = l;
    }
  }
  Vector<Vector<int>> verts_of(n);
  for (const int v : vert_shell.index_range()) {
    if (vert_shell[v] >= 0) {
      verts_of[vert_shell[v]].append(v);
    }
  }
  const SurfaceBVH bvh(mesh.positions, mesh.tris, tris_of[core]);
  for (int l = 0; l < n; l++) {
    if (l == core || verts_of[l].is_empty()) {
      continue;
    }
    float3 lo = mesh.positions[verts_of[l][0]], hi = lo;
    for (const int v : verts_of[l]) {
      lo = math::min(lo, mesh.positions[v]);
      hi = math::max(hi, mesh.positions[v]);
    }
    const float3 side = hi - lo;
    const float thin = std::max(std::min({side.x, side.y, side.z}), 1e-9f);
    const int stride = std::max(1, int(verts_of[l].size()) / ATTACH_SAMPLES);
    int count = 0, inside = 0, layer = 0;
    for (int i = 0; i < verts_of[l].size(); i += stride) {
      const float3 &q = mesh.positions[verts_of[l][i]];
      const SurfaceBVH::Nearest hit = bvh.nearest(q);
      if (hit.tri < 0) {
        continue;
      }
      count++;
      const int3 &t = mesh.tris[hit.tri];
      const float3 normal = math::cross(mesh.positions[t[1]] - mesh.positions[t[0]],
                                        mesh.positions[t[2]] - mesh.positions[t[0]]);
      if (math::dot(q - hit.point, normal) < 0.0f && hit.distance > ATTACH_DEPTH * thin) {
        inside++;
      }
      else if (hit.distance <= 0.5f * thin) {
        layer++;
      }
    }
    if (count == 0 || (float(inside) < ATTACH_INSIDE * float(count) &&
                       float(layer) < ATTACH_LAYER * float(count)))
    {
      return false;
    }
  }
  return true;
}

/** What #extract_body_mesh measures of one shell, against the core shell. */
struct ShellFacts {
  double area = 0.0;
  double volume = 0.0;
  bool closed = true;
  /** Wall thickness over extent, 2 V / A / sqrt(A / 2); 0 for an open shell. */
  float rho = 0.0f;
  /** Share of the sampled vertices behind / on the core's surface (see #ATTACH_INSIDE). */
  float inside = 0.0f;
  float layer = 0.0f;
  /** Number of other shells that this shell touches (#MEMBRANE_TOUCH_SHARE of its vertices) and
   * that can carry a membrane (not membrane-thin themselves, see #MEMBRANE_RHO). */
  int touches = 0;
  /** The other shells it touches. */
  Vector<int> touched;
};

}  // namespace

bool extract_body_mesh(const TriMeshRef &mesh, const float diagonal, BodyMesh &r_body)
{
  r_body = BodyMesh();
  const Vector<int> face_label = face_shells(mesh);
  Vector<int> labels(face_label.as_span());
  std::sort(labels.begin(), labels.end());
  labels.resize(std::unique(labels.begin(), labels.end()) - labels.begin());
  const int n = labels.size();
  if (n < 2 || n > MAX_SHELLS) {
    return false;
  }
  auto index_of = [&](const int l) {
    return int(std::lower_bound(labels.begin(), labels.end(), l) - labels.begin());
  };
  Vector<ShellFacts> facts(n);
  Vector<Vector<int>> tris_of(n);
  Vector<int> vert_shell(mesh.positions.size(), -1);
  Vector<Vector<std::pair<int64_t, int>>> edge_keys(n);
  const int64_t nv = mesh.positions.size();
  for (const int f : mesh.tris.index_range()) {
    const int l = index_of(face_label[f]);
    const int3 &t = mesh.tris[f];
    tris_of[l].append(f);
    const float3 cross = math::cross(mesh.positions[t[1]] - mesh.positions[t[0]],
                                     mesh.positions[t[2]] - mesh.positions[t[0]]);
    facts[l].area += 0.5 * double(math::length(cross));
    facts[l].volume += double(math::dot(mesh.positions[t[0]],
                                        math::cross(mesh.positions[t[1]], mesh.positions[t[2]]))) /
                       6.0;
    for (int k = 0; k < 3; k++) {
      vert_shell[t[k]] = l;
      const int a = t[k], b = t[(k + 1) % 3];
      edge_keys[l].append({int64_t(std::min(a, b)) * nv + std::max(a, b), 0});
    }
  }
  for (const int l : IndexRange(n)) {
    /* Closed: every edge is used exactly twice. */
    std::sort(edge_keys[l].begin(), edge_keys[l].end());
    for (int s = 0; s < edge_keys[l].size();) {
      int e = s;
      while (e < edge_keys[l].size() && edge_keys[l][e].first == edge_keys[l][s].first) {
        e++;
      }
      if (e - s != 2) {
        facts[l].closed = false;
      }
      s = e;
    }
    edge_keys[l] = {};
    if (facts[l].closed && facts[l].area > 0.0) {
      facts[l].rho = float(2.0 * std::abs(facts[l].volume) / facts[l].area /
                           std::sqrt(0.5 * facts[l].area));
    }
  }
  int core = 0;
  for (int l = 1; l < n; l++) {
    if (std::abs(facts[l].volume) > std::abs(facts[core].volume)) {
      core = l;
    }
  }
  Vector<Vector<int>> verts_of(n);
  for (const int v : vert_shell.index_range()) {
    if (vert_shell[v] >= 0) {
      verts_of[vert_shell[v]].append(v);
    }
  }
  Vector<std::unique_ptr<SurfaceBVH>> bvh_of(n);
  for (const int l : IndexRange(n)) {
    bvh_of[l] = std::make_unique<SurfaceBVH>(mesh.positions, mesh.tris, tris_of[l]);
  }
  const float touch_dist = SKIN_TOUCH_DIST * diagonal;
  for (const int l : IndexRange(n)) {
    const int stride = std::max(1, int(verts_of[l].size()) / ATTACH_SAMPLES);
    float3 lo = mesh.positions[verts_of[l][0]], hi = lo;
    for (const int v : verts_of[l]) {
      lo = math::min(lo, mesh.positions[v]);
      hi = math::max(hi, mesh.positions[v]);
    }
    const float3 side = hi - lo;
    const float thin = std::max(std::min({side.x, side.y, side.z}), 1e-9f);
    int count = 0, inside = 0, layer = 0;
    Vector<int> near_count(n, 0);
    for (int i = 0; i < verts_of[l].size(); i += stride) {
      const float3 &q = mesh.positions[verts_of[l][i]];
      count++;
      for (int m = 0; m < n; m++) {
        if (m == l) {
          continue;
        }
        const SurfaceBVH::Nearest hit = bvh_of[m]->nearest(q, touch_dist);
        if (hit.tri >= 0) {
          near_count[m]++;
        }
      }
      if (l == core) {
        continue;
      }
      const SurfaceBVH::Nearest hit = bvh_of[core]->nearest(q);
      if (hit.tri < 0) {
        continue;
      }
      const int3 &t = mesh.tris[hit.tri];
      const float3 normal = math::cross(mesh.positions[t[1]] - mesh.positions[t[0]],
                                        mesh.positions[t[2]] - mesh.positions[t[0]]);
      if (math::dot(q - hit.point, normal) < 0.0f && hit.distance > ATTACH_DEPTH * thin) {
        inside++;
      }
      else if (hit.distance <= 0.5f * thin) {
        layer++;
      }
    }
    facts[l].inside = float(inside) / float(std::max(count, 1));
    facts[l].layer = float(layer) / float(std::max(count, 1));
    for (int m = 0; m < n; m++) {
      if (m != l && float(near_count[m]) >= MEMBRANE_TOUCH_SHARE * float(count)) {
        facts[l].touched.append(m);
      }
    }
  }
  /* A membrane is carried by shells that are not membrane-thin themselves (see #MEMBRANE_RHO). */
  auto membrane_thin = [&](const ShellFacts &f) {
    return f.closed && f.rho > 0.0f && f.rho <= MEMBRANE_RHO;
  };
  for (const int l : IndexRange(n)) {
    for (const int m : facts[l].touched) {
      facts[l].touches += !membrane_thin(facts[m]);
    }
  }
  Vector<bool> skin(n, false);
  int skin_count = 0;
  for (const int l : IndexRange(n)) {
    if (l == core) {
      continue;
    }
    const ShellFacts &f = facts[l];
    const bool garment = f.layer >= SKIN_LAYER && f.inside < ATTACH_INSIDE && f.closed &&
                         f.rho > 0.0f && f.rho <= SKIN_GARMENT_RHO;
    const bool membrane = f.closed && f.rho > 0.0f && f.rho <= MEMBRANE_RHO &&
                          f.touches >= MEMBRANE_MIN_TOUCHES;
    skin[l] = garment || membrane;
    skin_count += skin[l];
  }
  if (skin_count == 0) {
    return false;
  }
  /* The body is what is left; it must stay a real part of the selection. */
  int64_t kept_tris = 0;
  for (const int l : IndexRange(n)) {
    if (!skin[l]) {
      kept_tris += tris_of[l].size();
    }
  }
  if (kept_tris == 0 || skin_count >= n) {
    return false;
  }
  Vector<int> remap(mesh.positions.size(), -1);
  for (const int l : IndexRange(n)) {
    if (skin[l]) {
      continue;
    }
    for (const int f : tris_of[l]) {
      int3 t = mesh.tris[f];
      for (int k = 0; k < 3; k++) {
        if (remap[t[k]] < 0) {
          remap[t[k]] = r_body.positions.size();
          r_body.positions.append(mesh.positions[t[k]]);
          r_body.source.append(t[k]);
        }
        t[k] = remap[t[k]];
      }
      r_body.tris.append(t);
    }
  }
  r_body.skin_shells = skin_count;
  return true;
}

bool extract_small_shells(const TriMeshRef &mesh,
                          const float diagonal,
                          BodyMesh &r_body,
                          Vector<SetAsideShell> &r_set_aside)
{
  r_body = BodyMesh();
  r_set_aside.clear();
  const Vector<int> face_label = face_shells(mesh);
  Vector<int> labels(face_label.as_span());
  std::sort(labels.begin(), labels.end());
  labels.resize(std::unique(labels.begin(), labels.end()) - labels.begin());
  const int n = labels.size();
  if (n < 2) {
    return false;
  }
  auto index_of = [&](const int l) {
    return int(std::lower_bound(labels.begin(), labels.end(), l) - labels.begin());
  };
  Vector<double> area(n, 0.0);
  Vector<Vector<int>> tris_of(n);
  Vector<int> shell_of_vertex(mesh.positions.size(), -1);
  for (const int f : mesh.tris.index_range()) {
    const int l = index_of(face_label[f]);
    const int3 &t = mesh.tris[f];
    tris_of[l].append(f);
    area[l] += 0.5 *
               double(math::length(math::cross(mesh.positions[t[1]] - mesh.positions[t[0]],
                                               mesh.positions[t[2]] - mesh.positions[t[0]])));
    for (int k = 0; k < 3; k++) {
      shell_of_vertex[t[k]] = l;
    }
  }
  int largest = 0;
  for (int l = 1; l < n; l++) {
    if (area[l] > area[largest]) {
      largest = l;
    }
  }
  Vector<Vector<int>> verts_of(n);
  for (const int v : shell_of_vertex.index_range()) {
    if (shell_of_vertex[v] >= 0) {
      verts_of[shell_of_vertex[v]].append(v);
    }
  }
  /* small[l]: left out. ground[l]: counts as large ground for the test. */
  Vector<bool> small(n, false);
  Vector<float> distance(n, 0.0f);
  Vector<float> reach_of(n, 0.0f);
  Vector<int> candidates;
  for (int l = 0; l < n; l++) {
    if (l != largest && area[l] <= double(SMALL_AREA_SHARE) * area[largest]) {
      candidates.append(l);
    }
  }
  if (candidates.is_empty()) {
    return false;
  }
  for (int round = 0; round < SMALL_ROUNDS && !candidates.is_empty(); round++) {
    Vector<int> ground_tris;
    for (int l = 0; l < n; l++) {
      if (!small[l] && std::find(candidates.begin(), candidates.end(), l) == candidates.end()) {
        ground_tris.extend(tris_of[l]);
      }
    }
    if (round > 0) {
      for (int l = 0; l < n; l++) {
        if (small[l]) {
          ground_tris.extend(tris_of[l]);
        }
      }
    }
    if (ground_tris.is_empty()) {
      break;
    }
    const SurfaceBVH bvh(mesh.positions, mesh.tris, ground_tris);
    Vector<char> accepted(candidates.size(), 0);
    Vector<float> nearest(candidates.size(), 0.0f);
    Vector<float> reached(candidates.size(), 0.0f);
    threading::parallel_for(candidates.index_range(), 8, [&](const IndexRange range) {
      for (const int c : range) {
        const Vector<int> &verts = verts_of[candidates[c]];
        if (verts.is_empty()) {
          continue;
        }
        float3 lo = mesh.positions[verts[0]], hi = lo;
        for (const int v : verts) {
          lo = math::min(lo, mesh.positions[v]);
          hi = math::max(hi, mesh.positions[v]);
        }
        const float extent = math::distance(lo, hi);
        const int stride = std::max(1, int(verts.size()) / SMALL_SAMPLES);
        int count = 0, inside = 0;
        float dmin = std::numeric_limits<float>::max(), reach = 0.0f;
        for (int i = 0; i < verts.size(); i += stride) {
          const float3 &q = mesh.positions[verts[i]];
          const SurfaceBVH::Nearest hit = bvh.nearest(q);
          if (hit.tri < 0) {
            continue;
          }
          count++;
          dmin = std::min(dmin, hit.distance);
          const int3 &t = mesh.tris[hit.tri];
          const float3 normal = math::cross(mesh.positions[t[1]] - mesh.positions[t[0]],
                                            mesh.positions[t[2]] - mesh.positions[t[0]]);
          if (math::dot(q - hit.point, normal) < 0.0f) {
            inside++;
          }
          else {
            reach = std::max(reach, hit.distance);
          }
        }
        nearest[c] = dmin;
        reached[c] = reach;
        accepted[c] = count > 0 && reach <= SMALL_MAX_REACH * diagonal &&
                      (dmin <= std::max(SMALL_NEAR_DIAG * diagonal, SMALL_NEAR_SELF * extent) ||
                       float(inside) >= SMALL_INSIDE_SHARE * float(count));
      }
    });
    Vector<int> rest;
    bool any = false;
    for (const int c : candidates.index_range()) {
      if (accepted[c]) {
        small[candidates[c]] = true;
        distance[candidates[c]] = nearest[c];
        reach_of[candidates[c]] = reached[c];
        any = true;
      }
      else {
        rest.append(candidates[c]);
      }
    }
    candidates = std::move(rest);
    if (!any) {
      break;
    }
  }
  Vector<int> remap(mesh.positions.size(), -1);
  for (const int l : IndexRange(n)) {
    if (small[l]) {
      float3 lo = mesh.positions[verts_of[l][0]], hi = lo;
      for (const int v : verts_of[l]) {
        lo = math::min(lo, mesh.positions[v]);
        hi = math::max(hi, mesh.positions[v]);
      }
      SetAsideShell rec;
      rec.box_min = lo;
      rec.box_max = hi;
      rec.centre = 0.5f * (lo + hi);
      rec.area = float(area[l]);
      rec.vertices = int(verts_of[l].size());
      rec.distance = distance[l];
      rec.reach = reach_of[l];
      r_set_aside.append(rec);
      continue;
    }
    for (const int f : tris_of[l]) {
      int3 t = mesh.tris[f];
      for (int k = 0; k < 3; k++) {
        if (remap[t[k]] < 0) {
          remap[t[k]] = r_body.positions.size();
          r_body.positions.append(mesh.positions[t[k]]);
          r_body.source.append(t[k]);
        }
        t[k] = remap[t[k]];
      }
      r_body.tris.append(t);
    }
  }
  return !r_set_aside.is_empty();
}

/**
 * BFA - review 7: the median of how stick-like the parts are (longest side of the box over the
 * geometric mean of the other two), the largest part left out. Measured on the 14 test units that
 * Auto made an assembly of before this rule: the legs of the two chairs 10.6 and 12.3 (rods under
 * a seat); every other unit 1.1 to 2.5 (blocky animals: legs, ears and tails are stubby blocks).
 */
static bool parts_are_sticks(const TriMeshRef &mesh, Span<int> face_label, Span<int> labels)
{
  const int n = labels.size();
  constexpr float BIG = std::numeric_limits<float>::max();
  Vector<float3> lo(n, float3(BIG)), hi(n, float3(-BIG));
  for (const int f : mesh.tris.index_range()) {
    const int l = int(std::lower_bound(labels.begin(), labels.end(), face_label[f]) -
                      labels.begin());
    for (int k = 0; k < 3; k++) {
      lo[l] = math::min(lo[l], mesh.positions[mesh.tris[f][k]]);
      hi[l] = math::max(hi[l], mesh.positions[mesh.tris[f][k]]);
    }
  }
  int core = 0;
  auto box_volume = [&](const int l) {
    const float3 s = math::max(hi[l] - lo[l], float3(1e-9f));
    return s.x * s.y * s.z;
  };
  for (int l = 1; l < n; l++) {
    if (box_volume(l) > box_volume(core)) {
      core = l;
    }
  }
  Vector<float> elongation;
  for (int l = 0; l < n; l++) {
    if (l != core) {
      float3 s = math::max(hi[l] - lo[l], float3(1e-9f));
      std::sort(&s[0], &s[0] + 3);
      elongation.append(s[2] / std::sqrt(s[0] * s[1]));
    }
  }
  std::sort(elongation.begin(), elongation.end());
  return elongation[elongation.size() / 2] >= STICK_ELONGATION;
}

/**
 * BFA - hands round 2: true when the parts are boxes (see #BOXY_PARTS_SHARE) and the number of
 * parts that reach the ground is not four (see #BOXY_ANIMAL_LEGS): a hard-surface assembly that
 * must stay rigid pieces, however many split seams the cleanup joined.
 */
static bool parts_are_hard_boxes(const TriMeshRef &mesh,
                                 Span<int> face_label,
                                 Span<int> labels,
                                 const float diagonal)
{
  const int n = labels.size();
  Vector<Vector<int>> faces_of(n);
  for (const int f : mesh.tris.index_range()) {
    const int l = int(std::lower_bound(labels.begin(), labels.end(), face_label[f]) -
                      labels.begin());
    faces_of[l].append(f);
  }
  auto normal_area = [&](const int f, float3 &r_n) {
    const int3 &t = mesh.tris[f];
    const float3 c = math::cross(mesh.positions[t[1]] - mesh.positions[t[0]],
                                 mesh.positions[t[2]] - mesh.positions[t[0]]);
    const float len = math::length(c);
    r_n = len > 0.0f ? c / len : float3(0.0f);
    return 0.5f * len;
  };
  double boxy_area = 0.0, total_area = 0.0;
  float lowest = std::numeric_limits<float>::max();
  Vector<float> part_low(n, std::numeric_limits<float>::max());
  for (const int l : IndexRange(n)) {
    /* The directions of the part: its biggest face, and the biggest face square to it. */
    float3 n1(0.0f), n2(0.0f), nf;
    float a1 = 0.0f, a2 = 0.0f;
    for (const int f : faces_of[l]) {
      const float a = normal_area(f, nf);
      if (a > a1) {
        a1 = a;
        n1 = nf;
      }
      for (const int k : {0, 1, 2}) {
        const float z = mesh.positions[mesh.tris[f][k]].z;
        part_low[l] = std::min(part_low[l], z);
        lowest = std::min(lowest, z);
      }
    }
    for (const int f : faces_of[l]) {
      const float a = normal_area(f, nf);
      if (a > a2 && std::abs(math::dot(nf, n1)) < 0.1f) {
        a2 = a;
        n2 = nf;
      }
    }
    const float3 n3 = a2 > 0.0f ? math::normalize(math::cross(n1, n2)) : float3(0.0f);
    double aligned = 0.0, area = 0.0;
    for (const int f : faces_of[l]) {
      const float a = normal_area(f, nf);
      area += double(a);
      if (a2 > 0.0f && std::max({std::abs(math::dot(nf, n1)),
                                 std::abs(math::dot(nf, n2)),
                                 std::abs(math::dot(nf, n3))}) > BOXY_FACE_COS)
      {
        aligned += double(a);
      }
    }
    boxy_area += aligned;
    total_area += area;
  }
  if (!(total_area > 0.0) || boxy_area < double(BOXY_PARTS_SHARE) * total_area) {
    return false;
  }
  int on_ground = 0;
  for (const int l : IndexRange(n)) {
    on_ground += part_low[l] <= lowest + BOXY_GROUND_HEIGHT * diagonal;
  }
  return on_ground != BOXY_ANIMAL_LEGS;
}

/**
 * BFA - "Group Small Parts" (#7373): give every tiny loose part (screws, spokes, bolts, tread
 * blocks) the label of the larger part it sits on, so that both count as one part with one bone.
 * Only the labels change, never the mesh. A tiny part that reaches a larger one only through
 * other tiny ones (a hub behind spokes) joins it in a later round. One that touches nothing
 * stays a part of its own.
 *
 * With `most_parts` (Shape Prop, 0 = no limit) larger parts count as tiny too when more than that
 * many would be left: the posts of a cart before its wheels, the knobs of a dresser before its
 * drawers. Only where the sizes make a clear step (#CLEAR_STEP) below parts that are most of the
 * thing (#KEPT_SURFACE). A bed or a gate has parts of every size, any limit would keep some of its
 * boards and bars and not others: there only the tiny ones are grouped.
 */
static void group_small_shells(const TriMeshRef &mesh,
                               const float diagonal,
                               MutableSpan<int> face_label,
                               const int most_parts)
{
  Vector<int> labels(face_label.as_span());
  std::sort(labels.begin(), labels.end());
  labels.resize(std::unique(labels.begin(), labels.end()) - labels.begin());
  const int n = labels.size();
  if (n < 2 || n > MAX_GROUPED_SHELLS) {
    return;
  }
  auto index_of = [&](const int label) {
    return int(std::lower_bound(labels.begin(), labels.end(), label) - labels.begin());
  };
  Vector<double> area(n, 0.0);
  for (const int f : mesh.tris.index_range()) {
    const int3 &t = mesh.tris[f];
    area[index_of(face_label[f])] += 0.5 * double(math::length(math::cross(
                                               mesh.positions[t[1]] - mesh.positions[t[0]],
                                               mesh.positions[t[2]] - mesh.positions[t[0]])));
  }
  const double largest = *std::max_element(area.begin(), area.end());
  const double tiny = double(GROUP_AREA_SHARE) * largest;
  /* The areas up to which parts count as tiny, the first one that leaves few enough is taken. */
  Vector<double> limits = {tiny};
  if (most_parts > 0) {
    Vector<double> sizes(area);
    std::sort(sizes.begin(), sizes.end(), std::greater<>());
    const double total = std::accumulate(sizes.begin(), sizes.end(), 0.0);
    /* Keep the largest ones, and group the rest where the sizes make a step. */
    for (int keep = std::min(most_parts, n - 1); keep >= 2; keep--) {
      if (sizes[keep] >= tiny && sizes[keep] * double(CLEAR_STEP) <= sizes[keep - 1] &&
          std::accumulate(sizes.begin(), sizes.begin() + keep, 0.0) >=
              double(KEPT_SURFACE) * total)
      {
        limits.append(sizes[keep]);
      }
    }
    /* Too many large parts, and no step: nothing to look for. It takes long for many parts. */
    if (limits.size() == 1 && sizes[std::min(most_parts, n - 1)] > tiny && n > most_parts) {
      return;
    }
  }
  const Vector<float> eps(n, TOUCH_EPS * diagonal);
  Vector<int2> pairs;
  touching_shells(mesh, face_label, labels, eps, pairs, n);
  Vector<Vector<int>> adjacent(n);
  for (const int2 &pair : pairs) {
    const int a = index_of(pair.x), b = index_of(pair.y);
    adjacent[a].append(b);
    adjacent[b].append(a);
  }
  /* The part each one belongs to, -1 for one of at most `limit` area that reaches no larger one. */
  auto find_hosts = [&](const double limit) {
    Vector<int> host(n, -1);
    for (const int i : IndexRange(n)) {
      if (area[i] > limit) {
        host[i] = i;
      }
    }
    for (bool changed = true; changed;) {
      changed = false;
      /* Decided on the state of the round before, so the order of the parts does not matter. */
      const Vector<int> before = host;
      for (const int i : IndexRange(n)) {
        if (before[i] >= 0) {
          continue;
        }
        for (const int other : adjacent[i]) {
          const int to = before[other];
          if (to >= 0 && (host[i] < 0 || area[to] > area[host[i]] ||
                          (area[to] == area[host[i]] && to < host[i])))
          {
            host[i] = to;
            changed = true;
          }
        }
      }
    }
    return host;
  };
  auto parts_left = [&](const Span<int> host) {
    int count = 0;
    for (const int i : IndexRange(n)) {
      count += host[i] < 0 || host[i] == i;
    }
    return count;
  };
  Vector<int> host = find_hosts(tiny);
  for (int i = 1; i < limits.size() && parts_left(host) > most_parts; i++) {
    host = find_hosts(limits[i]);
  }
  for (int &label : face_label) {
    const int i = index_of(label);
    if (host[i] >= 0) {
      label = labels[host[i]];
    }
  }
}

bool detect_assembly(const TriMeshRef &mesh,
                     const float diagonal,
                     const bool forced,
                     Assembly &r_assembly,
                     const int patches_merged,
                     const bool rigid_choice,
                     const bool group_small,
                     const Span<int> whole_objects,
                     const int most_parts)
{
  Assembly &as = r_assembly;
  as = Assembly();
  as.face_label = face_shells(mesh);
  /* BFA - Prop (#7373): an object that rides on a bone as a whole is one part. */
  if (whole_objects.size() > 1) {
    Vector<int> label(whole_objects.size() - 1, -1);
    for (const int f : mesh.tris.index_range()) {
      const int v = mesh.tris[f].x;
      const int o = int(std::upper_bound(whole_objects.begin(), whole_objects.end(), v) -
                        whole_objects.begin()) -
                    1;
      if (o >= 0 && o < label.size()) {
        label[o] = label[o] < 0 ? as.face_label[f] : label[o];
        as.face_label[f] = label[o];
      }
    }
  }
  /* BFA - "Group Small Parts" (#7373): set when grouping is what brings a mesh within
   * #MAX_SHELLS, the case the option is for. */
  bool grouped_down = false;
  if (group_small) {
    Vector<int> loose(as.face_label.as_span());
    std::sort(loose.begin(), loose.end());
    grouped_down = std::unique(loose.begin(), loose.end()) - loose.begin() > MAX_SHELLS;
    group_small_shells(mesh, diagonal, as.face_label, most_parts);
  }
  Vector<int> labels(as.face_label.as_span());
  std::sort(labels.begin(), labels.end());
  labels.resize(std::unique(labels.begin(), labels.end()) - labels.begin());
  if (labels.size() > MAX_SHELLS || labels.size() < (forced || rigid_choice ? 2 : MIN_SHELLS)) {
    return false;
  }
  if (most_parts > 0 && labels.size() > most_parts) {
    return false;
  }
  as.labels = labels;
  /* BFA - review 7: a game model of a few touching shells (a low-poly pig: body, four legs, head,
   * ears) comes out of the merge as a handful of blocks that only touch, which is also what a
   * chair is, and Auto made rigid pieces of it (8 to 12 bones, no spine, no neck). Such models
   * have hundreds of surface pieces that the merge joins (every quad of the test pigs is one); a
   * mechanical assembly modelled in one piece per part loses none, however many parts it has
   * (review 8: counting the pieces before the merge made a robot of 50 separate boxes a body).
   * The parts of furniture are sticks (legs, rails), the parts of an animal are stubby blocks, so
   * sticks keep the assembly (see #parts_are_sticks). Measured on the 281 test units: G5 hits
   * 141 to 153 of 454, nothing else changed; the test pig, sheep, dogs, wolf, chicks and goblin
   * get a centre line, both chairs stay pieces. A hard-surface assembly exported flat shaded
   * (every face split) has parts that are exact boxes, which the low-poly animals are not, and
   * stays pieces too, unless four of its parts stand on the ground (see #parts_are_hard_boxes). */
  if (!forced && patches_merged > ORGANIC_PATCHES_MERGED &&
      !parts_are_sticks(mesh, as.face_label, labels) &&
      !parts_are_hard_boxes(mesh, as.face_label, labels, diagonal))
  {
    return false;
  }
  if (!forced) {
    Vector<double> area(labels.size(), 0.0);
    double total = 0.0;
    for (const int f : mesh.tris.index_range()) {
      const int3 &t = mesh.tris[f];
      const double a = 0.5 * double(math::length(
                                 math::cross(mesh.positions[t[1]] - mesh.positions[t[0]],
                                             mesh.positions[t[2]] - mesh.positions[t[0]])));
      area[int(std::lower_bound(labels.begin(), labels.end(), as.face_label[f]) -
               labels.begin())] += a;
      total += a;
    }
    if (total > 0.0 &&
        *std::max_element(area.begin(), area.end()) >= double(DOMINANT_SHELL_SHARE) * total)
    {
      return false;
    }
    if (parts_attached_to_core(mesh, as.face_label, labels)) {
      return false;
    }
  }
  auto label_index = [&](const int l) {
    return int(std::lower_bound(labels.begin(), labels.end(), l) - labels.begin());
  };
  /* Closed: every edge of the shell's triangles is used exactly twice. */
  const int nv = mesh.positions.size();
  {
    Vector<std::pair<int64_t, int>> keyed;
    for (const int f : mesh.tris.index_range()) {
      const int3 &t = mesh.tris[f];
      const int l = label_index(as.face_label[f]);
      for (int k = 0; k < 3; k++) {
        const int a = t[k], b = t[(k + 1) % 3];
        keyed.append({(int64_t(l) * nv + std::min(a, b)) * nv + std::max(a, b), l});
      }
    }
    std::sort(keyed.begin(), keyed.end());
    as.closed.resize(labels.size(), true);
    for (int s = 0; s < keyed.size();) {
      int e = s;
      while (e < keyed.size() && keyed[e].first == keyed[s].first) {
        e++;
      }
      if (e - s != 2) {
        as.closed[keyed[s].second] = false;
      }
      s = e;
    }
  }
  const Vector<float> eps(labels.size(), TOUCH_EPS * diagonal);
  if (!touching_shells(mesh, as.face_label, labels, eps, as.touch)) {
    return false;
  }
  /* Vertices per shell and the smallest box side of each shell. */
  Vector<int> vert_label(nv, -1);
  for (const int f : mesh.tris.index_range()) {
    for (int k = 0; k < 3; k++) {
      vert_label[mesh.tris[f][k]] = as.face_label[f];
    }
  }
  Vector<Vector<float3>> pts(labels.size());
  for (const int v : IndexRange(nv)) {
    if (vert_label[v] >= 0) {
      pts[label_index(vert_label[v])].append(mesh.positions[v]);
    }
  }
  Vector<float> thin(labels.size());
  for (const int l : labels.index_range()) {
    float3 lo = pts[l][0], hi = pts[l][0];
    for (const float3 &p : pts[l]) {
      lo = math::min(lo, p);
      hi = math::max(hi, p);
    }
    const float3 side = hi - lo;
    thin[l] = std::max(std::min({side.x, side.y, side.z}), 1e-6f);
  }
  /* Shells whose closest vertices are nearer than GAP_THIN x the thinner shell's smallest side. */
  {
    Vector<std::unique_ptr<KDTree<float3>>> trees;
    for (const int l : labels.index_range()) {
      trees.append(std::make_unique<KDTree<float3>>(pts[l].as_span()));
    }
    for (const int a : labels.index_range()) {
      const int stride = std::max(1, int(pts[a].size()) / 400);
      for (int b = a + 1; b < labels.size(); b++) {
        const float lim = GAP_THIN * std::min(thin[a], thin[b]);
        bool near = false;
        for (int i = 0; i < pts[a].size() && !near; i += stride) {
          near = trees[b]->find_nearest(pts[a][i], lim * lim) >= 0;
        }
        if (near) {
          const int2 pair(labels[a], labels[b]);
          if (std::find(as.touch.begin(), as.touch.end(), pair) == as.touch.end()) {
            as.touch.append(pair);
          }
        }
      }
    }
  }
  as.groups = components(labels, as.touch);
  as.group = as.groups[0];
  /* BFA - rigid parts (#7373): with Weights on Rigid, any selection of two or more parts that is
   * not a body (the guards above) is an assembly, also when the parts are open or do not touch. */
  /* The same for "Group Small Parts" on a detailed model: its parts are rarely all closed, and
   * the user asked for bones per part. The guards against bodies above still hold. */
  if (forced || rigid_choice || grouped_down) {
    return true;
  }
  if (as.group.size() < MIN_SHELLS) {
    return false;
  }
  for (const int l : as.group) {
    if (!as.closed[label_index(l)]) {
      return false;
    }
  }
  int in_group = 0;
  for (const int l : as.face_label) {
    in_group += std::find(as.group.begin(), as.group.end(), l) != as.group.end();
  }
  return float(in_group) >= 0.6f * float(as.face_label.size());
}

/**
 * BFA - pieces and presets (#7373): where the bone of a part lies in its oriented box.
 * - Sides within #TIE_SIDE of the longest are alike: the bone takes the one that points most away
 *   from the parent (up for the root), so a square beam or a cube does not get an arbitrary one.
 * - A disc (wheel, knob, round table top): the bone starts at the centre and runs along the axle,
 *   away from the parent, so rotating the bone around its own axis spins the part.
 * - A ball has no axis: the bone runs through the centre away from the parent (a root: up).
 * - A near cube (longest side under #CUBE_RATIO times the shortest): a root part gets its bone
 * from the centre to the top of the box; a part on a parent runs from the side of the parent to
 * the far side along the picked axis, with the length of that side, never the diagonal.
 * - Else the bone runs from one end of the long side to the other through the centre, the head at
 *   the end that is on the side of the parent.
 * - A part that is not a stick or a plank (longest side under #ACROSS_MAX_ELONGATION times the
 *   next) and whose picked side runs across the way to its parent (a head wider than long on a
 *   neck, an eye patch lying on a face) takes the side that points most away from the parent
 *   instead, so the head of the bone, the joint it turns around, sits at the middle of the side
 *   facing the parent and not at one end of the part. A stick keeps its length (a tripod leg, a
 *   rail under a table top).
 * - Roll: the next longest side of the box, so the local axes follow the part.
 */
constexpr float TIE_SIDE = 0.85f;
constexpr float CUBE_RATIO = 1.4f;
/** The picked side runs across the way to the parent when it is more than 60 degrees off it. */
constexpr float ACROSS_COS = 0.5f;
constexpr float ACROSS_MAX_ELONGATION = 2.0f;
/** A side within about 3 degrees of square to the way to the parent. */
constexpr float SQUARE_COS = 0.05f;
/** A disc bone is at least this share of the diameter long (a thin wheel still shows a bone). */
constexpr float DISC_BONE_SHARE = 0.3f;
/** The contact point is the better "away" hint when it is farther than this from the box centre.
 */
constexpr float AWAY_MIN_SHARE = 0.05f;

/* BFA - BoneFit and #fit_piece_bone are declared in from_mesh_obb.hh: Armature from Selection
 * (#7381) places its bones with them too. */

static float3 flipped_towards(const float3 &axis, const float3 &want)
{
  return math::dot(axis, want) < 0.0f ? -axis : axis;
}

/** A part with no parent points up; a lying one points along its dominant world axis, positive. */
static float3 upward(const float3 &axis)
{
  if (std::abs(axis.z) >= 0.3f) {
    return flipped_towards(axis, float3(0, 0, 1));
  }
  const int k = std::abs(axis.x) >= std::abs(axis.y) ? 0 : 1;
  return axis[k] < 0.0f ? -axis : axis;
}

BoneFit fit_piece_bone(const OrientedBox &box, const float3 &away, const bool has_parent)
{
  BoneFit fit;
  if (box.ball) {
    /* A ball has no axis of its own: the bone runs from the side of the parent through the centre
     * away from it (a root ball: from the centre up), so it does not turn with the object. */
    const float3 axis = has_parent && math::length_squared(away) > 0.0f ? math::normalize(away) :
                                                                          float3(0, 0, 1);
    const float half = 0.5f * box.extent.x;
    fit.head = has_parent ? box.centre - axis * half : box.centre;
    fit.tail = box.centre + axis * half;
    fit.roll = math::normalize(
        math::cross(axis, std::abs(axis.z) < 0.9f ? float3(0, 0, 1) : float3(0, 1, 0)));
    return fit;
  }
  if (box.disc) {
    const float3 axle = has_parent ? flipped_towards(box.axis[2], away) : upward(box.axis[2]);
    const float length = std::max(box.extent.z, DISC_BONE_SHARE * box.extent.x);
    fit.head = box.centre;
    fit.tail = box.centre + axle * length;
    fit.roll = box.axis[0];
    return fit;
  }
  /* Unit length, so the tie margin below does not depend on the size of the part. */
  const float3 want = has_parent && math::length_squared(away) > 0.0f ? math::normalize(away) :
                                                                        float3(0, 0, 1);
  auto most_along_want = [&](const float min_extent) {
    int pick = 0;
    float best = -1.0f;
    for (int i = 0; i < 3; i++) {
      if (box.extent[i] >= min_extent) {
        const float score = std::abs(math::dot(box.axis[i], want));
        if (score > best + 1e-4f) {
          best = score;
          pick = i;
        }
      }
    }
    return pick;
  };
  int pick = most_along_want(TIE_SIDE * box.extent[0]);
  if (has_parent && box.extent.x < ACROSS_MAX_ELONGATION * box.extent.y &&
      std::abs(math::dot(box.axis[pick], want)) < ACROSS_COS)
  {
    pick = most_along_want(0.0f);
  }
  /* A side square to the way to the parent (a visor across a face) has no side "away" from it; it
   * points along the world like a root part, so float noise does not turn it around. */
  const float3 axis = has_parent && std::abs(math::dot(box.axis[pick], want)) > SQUARE_COS ?
                          flipped_towards(box.axis[pick], away) :
                          upward(box.axis[pick]);
  const float half = 0.5f * box.extent[pick];
  const bool cube = box.extent.x < CUBE_RATIO * std::max(box.extent.z, 1e-9f);
  if (!has_parent && cube) {
    fit.head = box.centre;
    fit.tail = box.centre + axis * half;
  }
  else {
    fit.head = box.centre - axis * half;
    fit.tail = box.centre + axis * half;
  }
  fit.roll = box.axis[pick == 0 ? 1 : 0];
  return fit;
}

/**
 * BFA - pieces and presets (#7373): the part that carries the others in a group of touching parts.
 * The centre of weight of the group: the part from which the volume of all the others is the
 * fewest touching steps away (each part's box volume times its steps, summed). The body of an
 * animal, the torso of a robot, the seat of a chair; the middle part of a symmetric shape (a row
 * of equal blocks, a horseshoe), so mirrored twins hang on the same parent; a big head on a small
 * body does not carry the body. A part that stands on the ground alone (the rule of the earlier
 * rounds) is taken instead when it is nearly as big (#GROUND_ROOT_SHARE of it): a lamp's base, a
 * pedestal, the bottom of a stack.
 */
constexpr float GROUND_ROOT_SHARE = 0.6f;

/** Sum of the volume of every part of \a comp times its touching steps from \a from. */
static double steps_to_volume(const int from,
                              Span<int> comp,
                              Span<float> vol,
                              Span<Vector<int>> adj)
{
  Map<int, int> steps;
  steps.add(from, 0);
  Vector<int> queue = {from};
  for (int i = 0; i < queue.size(); i++) {
    const int u = queue[i];
    for (const int v : adj[u]) {
      if (steps.add(v, steps.lookup(u) + 1)) {
        queue.append(v);
      }
    }
  }
  double sum = 0.0;
  for (const int l : comp) {
    sum += double(vol[l]) * double(steps.lookup_default(l, comp.size()));
  }
  return sum;
}

static int choose_group_root(
    Span<int> comp, Span<float> zlow, Span<float> vol, Span<Vector<int>> adj, const float diag)
{
  Map<int, double> cost;
  for (const int l : comp) {
    cost.add(l, steps_to_volume(l, comp, vol, adj));
  }
  /* Costs within float noise of each other are equal (mirrored twins); then the larger part. */
  auto more_central = [&](const int a, const int b) {
    const double ca = cost.lookup(a), cb = cost.lookup(b);
    if (std::abs(ca - cb) > 1e-5 * std::max(ca, cb)) {
      return ca < cb;
    }
    return vol[a] > vol[b] * (1.0f + 1e-5f);
  };
  int carrier = comp[0];
  for (const int l : comp) {
    if (more_central(l, carrier)) {
      carrier = l;
    }
  }
  /* Only a part that stands on the ground alone is a base; several (chair legs, the two arms of an
   * arch) are carried by the centre part. */
  float zl = std::numeric_limits<float>::max();
  for (const int l : comp) {
    zl = std::min(zl, zlow[l]);
  }
  int ground = -1;
  for (const int l : comp) {
    if (zlow[l] <= zl + 0.01f * diag) {
      if (ground >= 0) {
        return carrier;
      }
      ground = l;
    }
  }
  return vol[ground] >= GROUND_ROOT_SHARE * vol[carrier] ? ground : carrier;
}

/** BFA - loose parts (#7373): about this many vertices of a part are measured against another. */
constexpr int GAP_SAMPLES = 400;
/** BFA - a part is clearly larger than another above this ratio of box volumes. */
constexpr float LARGER_PART = 1.2f;

/** What the distance between two parts is measured with. */
struct PartShape {
  Vector<float3> points;
  float3 lo = float3(1e30f), hi = float3(-1e30f);
  /** Null for a part without triangles. */
  std::unique_ptr<SurfaceBVH> surface;
};

/** The smallest distance of `from` to the surface of `to`, or `best` when it is not nearer. */
static float surface_gap(const PartShape &from, const PartShape &to, float best)
{
  const float3 apart = math::max(math::max(from.lo - to.hi, to.lo - from.hi), float3(0.0f));
  if (!to.surface || math::length(apart) >= best) {
    return best;
  }
  const int stride = std::max(1, int((from.points.size() + GAP_SAMPLES - 1) / GAP_SAMPLES));
  for (int i = 0; i < from.points.size(); i += stride) {
    const SurfaceBVH::Nearest hit = to.surface->nearest(from.points[i], best);
    if (hit.tri >= 0) {
      best = std::min(best, hit.distance);
    }
  }
  return best;
}

/**
 * BFA - loose parts (#7373): a group of parts that touches nothing else hangs on the nearest part
 * of the rig by surface distance (a hat on the head), not on the root. Ties go to the first of
 * `candidates`.
 */
static int nearest_part(Span<int> group, Span<int> candidates, Span<PartShape> shapes)
{
  int nearest = candidates[0];
  float best = 1e30f;
  for (const int c : candidates) {
    for (const int l : group) {
      const float gap = surface_gap(shapes[c], shapes[l], surface_gap(shapes[l], shapes[c], best));
      if (gap < best) {
        best = gap;
        nearest = c;
      }
    }
  }
  return nearest;
}

void attach_parts(Span<int> comp,
                  const int root,
                  Span<float> vol,
                  Span<Vector<int>> adj,
                  Vector<int> &r_order,
                  MutableSpan<int> r_parent)
{
  Vector<int> pending;
  for (const int l : comp) {
    if (l != root) {
      pending.append(l);
    }
  }
  std::stable_sort(
      pending.begin(), pending.end(), [&](const int a, const int b) { return vol[a] > vol[b]; });
  Vector<bool> in_tree(vol.size(), false);
  in_tree[root] = true;
  r_order = {root};
  while (!pending.is_empty()) {
    int at = -1, parent = -1;
    for (const int i : pending.index_range()) {
      for (const int u : adj[pending[i]]) {
        if (in_tree[u] && (parent < 0 || vol[u] > vol[parent])) {
          parent = u;
        }
      }
      if (parent >= 0) {
        at = i;
        break;
      }
    }
    if (at < 0) {
      break;
    }
    r_parent[pending[at]] = parent;
    in_tree[pending[at]] = true;
    r_order.append(pending[at]);
    pending.remove(at);
  }
}

AssemblyRig build_assembly_rig(const TriMeshRef &mesh, const Assembly &as, const float diag)
{
  AssemblyRig rig;
  const int nv = mesh.positions.size();
  Vector<int> vert_label(nv, -1);
  for (const int f : mesh.tris.index_range()) {
    for (int k = 0; k < 3; k++) {
      vert_label[mesh.tris[f][k]] = as.face_label[f];
    }
  }
  /* The labels of every group, in group order. */
  Vector<int> labels;
  for (const Vector<int> &g : as.groups) {
    labels.extend(g);
  }
  const int nl = labels.size();
  auto li = [&](const int l) {
    return int(std::find(labels.begin(), labels.end(), l) - labels.begin());
  };
  Vector<Vector<int>> verts(nl);
  for (const int v : IndexRange(nv)) {
    if (vert_label[v] >= 0) {
      const int i = li(vert_label[v]);
      if (i < nl) {
        verts[i].append(v);
      }
    }
  }
  Vector<float3> cen(nl);
  Vector<float> zlow(nl), vol(nl);
  Vector<Vector<float3>> pos(nl);
  for (const int l : IndexRange(nl)) {
    double3 sum(0.0);
    float3 lo(1e30f), hi(-1e30f);
    for (const int v : verts[l]) {
      pos[l].append(mesh.positions[v]);
      sum += double3(mesh.positions[v]);
      lo = math::min(lo, mesh.positions[v]);
      hi = math::max(hi, mesh.positions[v]);
    }
    cen[l] = float3(sum / double(std::max<int>(verts[l].size(), 1)));
    zlow[l] = lo.z;
    const float3 s = math::max(hi - lo, float3(1e-9f));
    vol[l] = s.x * s.y * s.z;
  }
  /* BFA - pieces and presets (#7373): the oriented box of every part gives its bone and its size
   * (the box of the world axes is much larger for a turned part). */
  Vector<Vector<int>> shell_tris(nl);
  for (const int f : mesh.tris.index_range()) {
    const int i = li(as.face_label[f]);
    if (i < nl) {
      shell_tris[i].append(f);
    }
  }
  Vector<OrientedBox> boxes(nl);
  for (const int l : IndexRange(nl)) {
    boxes[l] = fit_oriented_box(mesh, shell_tris[l]);
    vol[l] = boxes[l].volume();
  }
  Vector<Vector<int>> adj(nl);
  for (const int2 &p : as.touch) {
    const int a = li(p.x), b = li(p.y);
    if (a < nl && b < nl) {
      adj[a].append(b);
      adj[b].append(a);
    }
  }
  for (Vector<int> &a : adj) {
    std::sort(a.begin(), a.end());
    a.resize(std::unique(a.begin(), a.end()) - a.begin());
  }
  /* Connected groups of the touch graph, biggest first. */
  Vector<int> index_labels(nl);
  for (const int i : IndexRange(nl)) {
    index_labels[i] = i;
  }
  Vector<int2> index_pairs;
  for (const int a : IndexRange(nl)) {
    for (const int b : adj[a]) {
      index_pairs.append(int2(a, b));
    }
  }
  Vector<Vector<int>> comps = components(index_labels, index_pairs);
  const bool multi = comps.size() > 1;
  /* BFA - loose parts (#7373): the group of the largest part is the trunk, the only one on the
   * root; the others are hung from large to small. */
  auto largest = [&](const Vector<int> &comp) {
    float size = 0.0f;
    for (const int l : comp) {
      size = std::max(size, vol[l]);
    }
    return size;
  };
  /* Rounded, so that equal parts keep their order and not the one of float noise. */
  auto size_step = [&](const Vector<int> &comp) {
    return std::llround(std::log(std::max(largest(comp), 1e-30f)) * 1000.0f);
  };
  std::stable_sort(comps.begin(), comps.end(), [&](const Vector<int> &a, const Vector<int> &b) {
    return size_step(a) > size_step(b);
  });
  Vector<PartShape> shapes(multi ? nl : 0);
  for (const int l : shapes.index_range()) {
    shapes[l].points = pos[l];
    for (const float3 &p : pos[l]) {
      shapes[l].lo = math::min(shapes[l].lo, p);
      shapes[l].hi = math::max(shapes[l].hi, p);
    }
    /* An empty subset would mean every triangle of the mesh. */
    if (!shell_tris[l].is_empty()) {
      shapes[l].surface = std::make_unique<SurfaceBVH>(mesh.positions, mesh.tris, shell_tris[l]);
    }
  }
  float zmin = std::numeric_limits<float>::max();
  for (const float3 &p : mesh.positions) {
    zmin = std::min(zmin, p.z);
  }
  if (multi) {
    float2 c(0.0f);
    for (const int l : comps[0]) {
      c += float2(cen[l].x, cen[l].y);
    }
    c /= float(comps[0].size());
    const float r0 = 0.02f * diag;
    rig.bones.append({float3(c.x, c.y, zmin), float3(c.x, c.y, zmin + r0), r0, -1, -1});
  }
  Vector<int> bone_of(nl, -1);
  Vector<int> attached;
  for (const Vector<int> &comp : comps) {
    const int root = choose_group_root(comp, zlow, vol, adj, diag);
    Vector<int> order;
    Vector<int> parent_of(nl, -1);
    attach_parts(comp, root, vol, adj, order, parent_of);
    if (!attached.is_empty()) {
      /* Only the trunk and clearly larger parts: a pair of eyes must not hang on each other. */
      Vector<int> candidates;
      for (const int l : attached) {
        if (comps[0].contains(l) || vol[l] > LARGER_PART * largest(comp)) {
          candidates.append(l);
        }
      }
      parent_of[root] = nearest_part(comp, candidates, shapes);
    }
    attached.extend(order);
    for (const int l : order) {
      const Span<float3> X = pos[l];
      const int p = parent_of[l];
      float3 away(0, 0, 1);
      if (p >= 0) {
        const float3 contact = contact_point(pos[p], X, diag);
        away = boxes[l].centre - contact;
        if (math::length(away) < AWAY_MIN_SHARE * boxes[l].extent.x) {
          away = boxes[l].centre - boxes[p].centre;
        }
      }
      const BoneFit fit = fit_piece_bone(boxes[l], away, p >= 0);
      const float3 head = fit.head;
      const float3 direction = math::normalize(fit.tail - fit.head);
      float ext = math::distance(fit.tail, fit.head);
      ext = std::max(ext, 0.03f * diag);
      const float3 tail = head + direction * ext;
      double sq = 0.0;
      for (const float3 &x : X) {
        const float3 q = x - head;
        const float3 perp = q - direction * math::dot(q, direction);
        sq += math::dot(perp, perp);
      }
      const float rad = std::max(float(std::sqrt(sq / double(std::max<int>(X.size(), 1)))) * 0.5f,
                                 1e-4f);
      bone_of[l] = rig.bones.size();
      PieceBone bone;
      bone.head = head;
      bone.tail = tail;
      bone.radius = rad;
      bone.parent = p >= 0 ? bone_of[p] : (multi ? 0 : -1);
      bone.shell = labels[l];
      bone.roll = fit.roll;
      rig.bones.append(bone);
    }
  }
  rig.vertex_bone.resize(nv, -1);
  for (const int l : IndexRange(nl)) {
    for (const int v : verts[l]) {
      rig.vertex_bone[v] = bone_of[l];
    }
  }
  /* Vertices of shells outside the groups (or unused): the nearest bone's capsule. */
  Vector<int> left;
  for (const int v : IndexRange(nv)) {
    if (rig.vertex_bone[v] < 0) {
      left.append(v);
    }
  }
  if (!left.is_empty()) {
    Vector<WeightBone> capsules;
    Vector<int> capsule_bone;
    for (const int i : rig.bones.index_range()) {
      /* The extra root bone is a marker, not a part; it only counts when it is all there is. */
      if (rig.bones[i].shell < 0 && rig.bones.size() > 1) {
        continue;
      }
      WeightBone w;
      w.head = rig.bones[i].head;
      w.tail = rig.bones[i].tail;
      w.radius_head = w.radius_tail = rig.bones[i].radius;
      capsules.append(w);
      capsule_bone.append(i);
    }
    Array<float3> points(left.size());
    for (const int k : left.index_range()) {
      points[k] = mesh.positions[left[k]];
    }
    const Array<int> nearest = nearest_bones(points, capsules);
    for (const int k : left.index_range()) {
      rig.vertex_bone[left[k]] = capsule_bone[nearest[k]];
    }
  }
  int contacts = 0;
  for (const Vector<int> &a : adj) {
    contacts += a.size();
  }
  rig.contacts = contacts / 2;
  rig.groups = comps.size();
  return rig;
}

}  // namespace blender::ed::armature::from_mesh
