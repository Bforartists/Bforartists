/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373), the Blocks shape: bones from the box-like parts of
 * from_mesh_blocks.cc. C++ port of `rig.py` and `final.py` of the design study 11, whose
 * thresholds are kept.
 *
 * - The parts that touch make a tree from the large to the small ones, hung from the part that
 *   touches the most others. The part's box gives the bone: along its longest side, starting where
 *   it touches its parent (the middle of the contact moved onto the limb's middle line).
 * - On a symmetric shape the parts are paired by their mirrored box; bones are made for the middle
 *   and the left side and the right side is their mirror image.
 * - Side parts that reach the ground are legs, side parts of the head ears, the others arms. The
 *   heaviest middle branch is the spine line, its first part past the arms or front legs that is
 * no neck is the head (#Builder::find_line).
 * - A limb of one long block gets an elbow or knee.
 * - The gate at the end refuses shapes that are not made of blocks: the caller then makes the rig
 *   that Shape Auto makes.
 *
 * Every vertex gets the bone of the block it belongs to (#RigResult::vertex_bone); a vertex on a
 * seam between two blocks stays with the block nearer the root, so the parent stays rigid.
 */

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <limits>
#include <map>

#include "BLI_array.hh"
#include "BLI_kdtree_new.hh"
#include "BLI_map.hh"
#include "BLI_math_vector.hh"
#include "BLI_set.hh"

#include "from_mesh_blocks.hh"
#include "from_mesh_intern.hh"
#include "from_mesh_parts.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/* Thresholds of the design study 11 (`rig.py`, `final.py`) unless a comment says otherwise. */

/** Mirrored boxes this far apart (voxels, or this share of the part's second side) are a pair. */
constexpr float PAIR_VOXELS = 5.0f;
constexpr float PAIR_SIDE = 0.15f;
/** Share of the volume that has to be paired for a symmetric rig. */
constexpr float PAIRED_SHARE = 0.95f;
/* Share of the way out of a block that runs left to right below which a left-right side is across
 * it. */
constexpr float ACROSS = 0.3f;

/** A part without a twin this near to the mirror plane (share of the shape's width) is a middle
 * part, else it is carried by its parent (a tool in one hand): a symmetric rig stays symmetric. */
constexpr float MIDDLE_BAND = 0.25f;
/** A small leaf part (eye, button): below this share of the volume and this share of the size from
 * its contact it gets no bone. Parts that stand on the ground (this share above it) stay. */
constexpr float TINY_VOLUME = 0.03f;
constexpr float TINY_REACH = 0.08f;
/* Own values: a block modeled on its own below this share of the volume has no bone either way,
 * unless it is this long (a thin tail). */
constexpr float CRUMB_VOLUME = 0.004f;
constexpr float LONG_PART = 0.12f;
constexpr float GROUND = 0.04f;
/** Parts that nothing touches hang on the nearest part at most this many voxels away. */
constexpr int GAP_VOXELS = 7;
/** A contact longer than this many limb widths along the limb is a side contact (an arm lying
 * along the body). */
constexpr float SIDE_CONTACT = 1.5f;
/** A limb of one block longer than this many widths gets an elbow or knee, where an edge loop near
 * the middle is (within these shares of its length). */
constexpr float SPLIT_WIDTHS = 2.2f;
constexpr float SEAM_FROM = 0.3f, SEAM_TO = 0.7f;
/** The last part of the spine line under this share of the one before it is a neck (the one
 * before). */
constexpr float NECK_SHARE = 0.5f;
/** Own values: a block of the spine line this much longer than wide is a neck too (a horse), when
 * the block on it has at least this share of its volume. */
constexpr float NECK_LONG = 1.5f;
constexpr float NECK_HOLDS = 0.3f;
/** Own value: side parts of an upper block with less than this share of the volume of the arms
 * below are ears or a tuft of hair, no arms. */
constexpr float EARS_SHARE = 0.35f;
/*
 * The next three are not from the study: its report names the snout taken for the head.
 * A smaller last part of the spine line that sticks out level from a part without limbs is a
 * snout; a flat one on top of it (a hat) is carried by the head; a flat block lying on the back
 * of a middle part (a backpack) is carried by that part.
 */
constexpr float LEVEL_Z = 0.7f;
/** A limb of the part is a side part this long, in sides of a cube of the part's volume (ears are
 * shorter). */
constexpr float LIMB_REACH = 1.0f;
constexpr float HAT_FLAT = 0.6f;
constexpr float PACK_FLAT = 0.75f;
/** A plate between body and arm, thinner than this many of its second sides on the way out, only
 * holds the arm (not from the study). */
constexpr float HOLDER_FLAT = 0.6f;
/** A block at the end of an arm, this much shorter than the block above it and not longer than
 * this many of its own second sides, is a hand (not from the study). */
constexpr float HAND_LENGTH = 0.6f;
constexpr float HAND_STUBBY = 1.8f;
/** The block of a vertex is looked up this many voxels away from it on every face around it. */
constexpr float PROBE_STEP = 2.0f;
/* What is a figure (own values, see #Builder::is_figure): a box this thin (third side over second)
 * is a plate; a wheel is this thin (width over height) and as long as it is high within this. */
constexpr float PLATE = 0.3f;
constexpr float WHEEL_FLAT = 0.7f;
constexpr float WHEEL_ROUND = 0.15f;
/** A body this much longer than high lies, see #Builder::is_clear_figure. */
constexpr float LYING = 1.5f;
/* The gate: parts fill their boxes to FILL_FULL, or FILL_ROUNDED for a clear biped whose parts
 * are not sticks (median length below STICK widths). */
constexpr float FILL_FULL = 0.85f;
constexpr float FILL_ROUNDED = 0.75f;
constexpr float STICK = 4.0f;
/* A clear biped with longer limbs needs this much (own value: turned limbs of normal length
 * measure 0.849, the study's rule asked for 0.85). */
constexpr float FILL_STICKS = 0.80f;
constexpr float LOST = 0.05f;
constexpr int MIN_PARTS = 3;
constexpr int MIN_PARTS_ONE_SHELL = 5;

/** `Top`: what sits on the head at the end of the spine line, a tuft, a crown, a bun of hair. */
enum class Line : int8_t { None, Spine, Neck, Head, Top, Snout };

struct Contact {
  Vector<float3> points;
  /** The two parts share voxels. */
  bool overlap = false;
  float3 centre() const
  {
    double3 sum(0.0);
    for (const float3 &p : points) {
      sum += double3(p);
    }
    return float3(sum / double(std::max<int64_t>(points.size(), 1)));
  }
};

/** One bone before it has its name (the number depends on all chains). */
struct Draft {
  float3 head = float3(0.0f), tail = float3(0.0f);
  float radius = 0.0f;
  int parent = -1;
  int part = -1;
  /** "spine", "arm", "hand" ... */
  std::string base;
  /** Limb chain the bone belongs to (-1: none) and its place in it (0: no number). */
  int chain = -1;
  int segment = 0;
};

struct LimbChain {
  std::string base;
  /** Front to back order: larger is further in front. */
  float front = 0.0f;
  int parts = 0;
};

class Builder {
 public:
  const BlockCut &cut;
  const Span<float3> V;
  const float h;
  int n = 0;
  float x0 = 0.0f;
  float detail = 0.6f;
  float diag = 1.0f;
  float zlo = 0.0f;
  float width_x = 1.0f;
  bool sym = false;

  Vector<int> mir;
  Vector<bool> paired, centre, right, kept, folded;
  std::map<std::pair<int, int>, Contact> contacts;
  Vector<Vector<int3>> surface;
  Vector<int> parent;
  Vector<Line> line;
  Vector<int> spine_line;
  int root = -1;
  int leg_pairs = 0;
  /** Not a head but a belt at the end of the line: the figure ends at the neck (#find_line). */
  bool head_apart = false;
  Vector<int> order;

  Builder(const BlockCut &cut, const Span<float3> V) : cut(cut), V(V), h(float(cut.grid.h))
  {
    n = cut.parts.size();
  }

  const BlockPart &part(const int i) const
  {
    return cut.parts[i];
  }
  const OrientedBox &box(const int i) const
  {
    return cut.parts[i].box;
  }
  float vol(const int i) const
  {
    return cut.parts[i].volume;
  }

  /** Extent of the box of a part along the unit vector `a`. */
  float extent_along(const int i, const float3 &a) const
  {
    float sum = 0.0f;
    for (int k = 0; k < 3; k++) {
      sum += std::abs(math::dot(box(i).axis[k], a)) * box(i).extent[k];
    }
    return sum;
  }

  bool has_cell(const int i, const int64_t cell) const
  {
    return std::binary_search(part(i).cells.begin(), part(i).cells.end(), cell);
  }

  /* -------------------------------------------------------------------- */

  /** Mirror pairs, and whether the rig is symmetric. */
  void pair_parts(const bool want_symmetry)
  {
    mir = Vector<int>(n, -1);
    for (const int i : IndexRange(n)) {
      float3 c = box(i).centre;
      c.x = 2.0f * x0 - c.x;
      int best = -1;
      float best_d = std::numeric_limits<float>::max();
      for (const int j : IndexRange(n)) {
        float3 ei = box(i).extent, ej = box(j).extent;
        std::sort(&ei[0], &ei[0] + 3);
        std::sort(&ej[0], &ej[0] + 3);
        const float d = math::distance(box(j).centre, c) + math::reduce_max(math::abs(ej - ei));
        if (d < best_d) {
          best_d = d;
          best = j;
        }
      }
      if (best_d < std::max(PAIR_VOXELS * h, PAIR_SIDE * box(i).extent[1])) {
        mir[i] = best;
      }
    }
    paired = Vector<bool>(n, false);
    float shared = 0.0f, total = 0.0f;
    for (const int i : IndexRange(n)) {
      paired[i] = mir[i] >= 0 && mir[mir[i]] == i;
      shared += paired[i] ? vol(i) : 0.0f;
      total += vol(i);
    }
    sym = want_symmetry && total > 0.0f && shared / total > PAIRED_SHARE;
    centre = Vector<bool>(n, false);
    right = Vector<bool>(n, false);
    folded = Vector<bool>(n, false);
    for (const int i : IndexRange(n)) {
      if (!sym) {
        continue;
      }
      const float off = box(i).centre.x - x0;
      if (paired[i] && mir[i] != i) {
        if ((box(mir[i]).centre.x - x0) * off < 0.0f) {
          right[i] = off < 0.0f;
        }
        else {
          centre[i] = true;
        }
      }
      else if (paired[i] || std::abs(off) < MIDDLE_BAND * width_x) {
        centre[i] = true;
      }
      else {
        folded[i] = true;
      }
    }
  }

  /* -------------------------------------------------------------------- */

  void find_surfaces()
  {
    const Grid &grid = cut.grid;
    surface.resize(n);
    for (const int i : IndexRange(n)) {
      for (const int64_t c : part(i).cells) {
        bool inner = true;
        for_neighbours(grid, c, true, [&](const int64_t next, const float /*step*/) {
          inner = inner && has_cell(i, next);
        });
        if (!inner) {
          surface[i].append(grid.cell(c));
        }
      }
    }
  }

  void bounds(const int i, int3 &r_lo, int3 &r_hi) const
  {
    r_lo = int3(std::numeric_limits<int>::max());
    r_hi = int3(std::numeric_limits<int>::min());
    for (const int3 &c : surface[i]) {
      r_lo = math::min(r_lo, c);
      r_hi = math::max(r_hi, c);
    }
  }

  /** Voxels where two parts overlap or touch (within one voxel). */
  void find_contacts()
  {
    const Grid &grid = cut.grid;
    Vector<int3> lo(n), hi(n);
    for (const int i : IndexRange(n)) {
      bounds(i, lo[i], hi[i]);
    }
    for (const int i : IndexRange(n)) {
      for (const int j : IndexRange(n)) {
        if (j <= i) {
          continue;
        }
        if (lo[i].x > hi[j].x + 2 || lo[i].y > hi[j].y + 2 || lo[i].z > hi[j].z + 2 ||
            lo[j].x > hi[i].x + 2 || lo[j].y > hi[i].y + 2 || lo[j].z > hi[i].z + 2)
        {
          continue;
        }
        Vector<int64_t> both;
        for (const int64_t cell : part(i).cells) {
          if (has_cell(j, cell)) {
            both.append(cell);
          }
        }
        Contact contact;
        contact.overlap = !both.is_empty();
        if (both.size() < 4) {
          auto beside = [&](const int a, const int b) {
            for (const int3 &c : surface[b]) {
              const int64_t cell = grid.index(c);
              bool near = has_cell(a, cell);
              for_neighbours(grid, cell, true, [&](const int64_t next, const float /*step*/) {
                near = near || has_cell(a, next);
              });
              if (near) {
                both.append(cell);
              }
            }
          };
          both.clear();
          beside(i, j);
          if (both.size() < 4) {
            both.clear();
            beside(j, i);
          }
        }
        if (both.size() >= 4) {
          for (const int64_t cell : both) {
            contact.points.append(grid.centre(cell));
          }
          contacts.emplace(std::pair(i, j), std::move(contact));
        }
      }
    }
  }

  const Contact *contact(const int i, const int j) const
  {
    const auto it = contacts.find(std::pair(std::min(i, j), std::max(i, j)));
    return it == contacts.end() ? nullptr : &it->second;
  }

  /** How large a contact is (an overlap counts its area, not its volume). */
  float contact_size(const Contact &c) const
  {
    const float count = float(c.points.size());
    return c.overlap ? std::pow(count, 2.0f / 3.0f) * 2.0f : count;
  }

  Vector<int> neighbours(const int i) const
  {
    Vector<int> out;
    for (const int j : IndexRange(n)) {
      if (j != i && kept[j] && contact(i, j)) {
        out.append(j);
      }
    }
    return out;
  }

  /** A part without a bone may be all that holds a limb (the thin stub between body and arm): its
   * contacts go to the largest of its neighbors. */
  void bridge(const int i)
  {
    const Vector<int> near = neighbours(i);
    int hub = -1;
    for (const int j : near) {
      if (hub < 0 || vol(j) > vol(hub)) {
        hub = j;
      }
    }
    for (const int j : near) {
      if (j != hub && !contact(hub, j)) {
        contacts.emplace(std::pair(std::min(hub, j), std::max(hub, j)), *contact(i, j));
      }
    }
  }

  /** Eyes and buttons get no bone. */
  void drop_tiny()
  {
    kept = Vector<bool>(n, true);
    float total = 0.0f;
    Vector<int> by_volume(n);
    for (const int i : IndexRange(n)) {
      total += vol(i);
      by_volume[i] = i;
    }
    std::stable_sort(by_volume.begin(), by_volume.end(), [&](const int a, const int b) {
      return vol(a) < vol(b);
    });
    for (const int i : by_volume) {
      /* A crumb modeled on its own (a whisker, a grip) is carried, only a thin tail stays. */
      const bool long_part = box(i).extent[0] >= LONG_PART * diag;
      if (vol(i) < CRUMB_VOLUME * total && !(centre[i] && long_part)) {
        kept[i] = false;
        bridge(i);
        continue;
      }
      const Vector<int> near = neighbours(i);
      if (vol(i) >= TINY_VOLUME * total || near.size() > 1) {
        continue;
      }
      /* A thin arm a hair beside the body touches nothing yet, #join_gaps hangs it on. */
      if (near.is_empty() && long_part) {
        continue;
      }
      if (!near.is_empty()) {
        const float3 c = contact(i, near[0])->centre();
        float reach = 0.0f;
        for (const int3 &v : surface[i]) {
          reach = std::max(reach, math::distance(cut.grid.centre(cut.grid.index(v)), c));
        }
        if (reach >= TINY_REACH * diag || (sym && !centre[near[0]])) {
          continue;
        }
      }
      if (box(i).centre.z - box(i).extent[0] / 2.0f > zlo + GROUND * diag) {
        kept[i] = false;
      }
    }
  }

  /** Parts that nothing touches (legs a hair below the body) hang on the nearest part. */
  void join_gaps()
  {
    for ([[maybe_unused]] const int round : IndexRange(n)) {
      Vector<int> group(n);
      for (const int i : IndexRange(n)) {
        group[i] = i;
      }
      for (bool changed = true; changed;) {
        changed = false;
        for (const auto &item : contacts) {
          const int a = item.first.first, b = item.first.second;
          if (!kept[a] || !kept[b]) {
            continue; /* a part without a bone holds nothing */
          }
          const int g = std::min(group[a], group[b]);
          changed |= group[a] != g || group[b] != g;
          group[a] = group[b] = g;
        }
      }
      int groups = 0;
      Vector<int> seen;
      for (const int i : IndexRange(n)) {
        if (kept[i] && !seen.contains(group[i])) {
          seen.append(group[i]);
          groups++;
        }
      }
      if (groups <= 1) {
        return;
      }
      float best_distance = 1e30f, best_volume = 0.0f;
      int bi = -1, bj = -1;
      Vector<float3> best_points;
      for (const int i : IndexRange(n)) {
        for (const int j : IndexRange(n)) {
          if (!kept[i] || !kept[j] || group[i] >= group[j]) {
            continue;
          }
          int3 ai, bi_, aj, bj_;
          bounds(i, ai, bi_);
          bounds(j, aj, bj_);
          if (math::reduce_max(math::max(ai - bj_, aj - bi_)) > GAP_VOXELS) {
            continue;
          }
          Vector<float3> to;
          for (const int3 &c : surface[j]) {
            to.append(float3(c));
          }
          const KDTree<float3> tree(to);
          Vector<std::pair<float, int>> nearest;
          float least = 1e30f;
          for (const int3 &c : surface[i]) {
            float d_sq = 0.0f;
            const int k = tree.find_nearest(float3(c), std::numeric_limits<float>::max(), &d_sq);
            nearest.append({std::sqrt(d_sq), k});
            least = std::min(least, nearest.last().first);
          }
          const float distance = std::round(least * 1000.0f) / 1000.0f;
          const float volume = vol(i) + vol(j);
          if (least > float(GAP_VOXELS) ||
              !(distance < best_distance || (distance == best_distance && volume > best_volume)))
          {
            continue;
          }
          best_distance = distance;
          best_volume = volume;
          bi = i;
          bj = j;
          best_points.clear();
          for (const int k : nearest.index_range()) {
            if (nearest[k].first <= least + 1.0f) {
              const float3 mid = (float3(surface[i][k]) + to[nearest[k].second]) * 0.5f;
              best_points.append(float3((double3(mid) + 0.5) * cut.grid.h + cut.grid.origin));
            }
          }
        }
      }
      if (bi < 0) {
        return;
      }
      Contact c;
      c.points = std::move(best_points);
      contacts.emplace(std::pair(std::min(bi, bj), std::max(bi, bj)), std::move(c));
    }
  }

  /* -------------------------------------------------------------------- */

  /** Hang every part on the neighbor with the largest contact: middle parts first. \a restart
   * false: go on from the parts that have a place. */
  void grow_tree(const bool restart = true)
  {
    if (restart) {
      parent = Vector<int>(n, -2);
      parent[root] = -1;
    }
    for (const bool middle_only : {true, false}) {
      while (true) {
        std::array<double, 3> best{-1.0, 0.0, 0.0};
        int from = -1, to = -1;
        for (const int i : IndexRange(n)) {
          if (parent[i] == -2) {
            continue;
          }
          for (const int j : IndexRange(n)) {
            if (parent[j] != -2 || !kept[j] || right[j] || folded[j] ||
                (sym && middle_only != bool(centre[j])))
            {
              continue;
            }
            const Contact *c = contact(i, j);
            if (c == nullptr) {
              continue;
            }
            const std::array<double, 3> key{
                std::round(double(contact_size(*c)) * 10.0) / 10.0, double(vol(i)), double(-i)};
            if (from < 0 || key >= best) {
              best = key;
              from = i;
              to = j;
            }
          }
        }
        if (from < 0) {
          break;
        }
        parent[to] = from;
      }
      if (!sym) {
        break;
      }
    }
    if (sym && hang_between_sides()) {
      grow_tree(false);
    }
  }

  /**
   * A middle part that only side parts hold (the back of a chair between its posts, the load of a
   * truck on its wheels) hangs on the middle part those come from. Own rule: the study lost such
   * parts, and the whole mesh with them. True when a part got its place.
   */
  bool hang_between_sides()
  {
    for (const int j : IndexRange(n)) {
      if (parent[j] != -2 || !kept[j] || !centre[j]) {
        continue;
      }
      for (const int i : IndexRange(n)) {
        const Contact *c = parent[i] >= 0 && !centre[i] ? contact(i, j) : nullptr;
        if (c == nullptr) {
          continue;
        }
        int middle = i;
        while (parent[middle] >= 0 && !centre[middle]) {
          middle = parent[middle];
        }
        if (!centre[middle]) {
          continue;
        }
        Contact held;
        held.points = c->points;
        for (const float3 &p : c->points) {
          held.points.append(float3(2.0f * x0 - p.x, p.y, p.z));
        }
        contacts.insert_or_assign(std::pair(std::min(middle, j), std::max(middle, j)),
                                  std::move(held));
        parent[j] = middle;
        return true;
      }
    }
    return false;
  }

  Vector<int> children(const int i) const
  {
    Vector<int> out;
    for (const int j : IndexRange(n)) {
      if (parent[j] == i && !folded[j]) {
        out.append(j);
      }
    }
    return out;
  }

  bool low(const int i) const
  {
    int z = std::numeric_limits<int>::max();
    for (const int3 &c : surface[i]) {
      z = std::min(z, c.z);
    }
    const float lowest = float((z + 0.5) * cut.grid.h + cut.grid.origin.z);
    return lowest - h / 2.0f <= zlo + GROUND * diag;
  }

  /** The part or one that hangs on it reaches the ground. */
  bool ground(const int i) const
  {
    if (low(i)) {
      return true;
    }
    for (const int j : children(i)) {
      if (ground(j)) {
        return true;
      }
    }
    return false;
  }

  /** Volume of the part with everything on it; a side part stands for its twin too. */
  float heavy(const int i) const
  {
    float sum = vol(i) * (sym && !centre[i] ? 2.0f : 1.0f);
    for (const int j : children(i)) {
      sum += heavy(j);
    }
    return sum;
  }

  void choose_root()
  {
    bool any_centre = false;
    for (const int i : IndexRange(n)) {
      any_centre |= kept[i] && centre[i];
    }
    auto best_of = [&](const Span<int> pool) {
      int best = -1;
      for (const int i : pool) {
        if (best < 0 || neighbours(i).size() > neighbours(best).size() ||
            (neighbours(i).size() == neighbours(best).size() && vol(i) > vol(best)))
        {
          best = i;
        }
      }
      return best;
    };
    Vector<int> pool;
    for (const int i : IndexRange(n)) {
      if (kept[i] && !folded[i] && !right[i] && (centre[i] || !any_centre)) {
        pool.append(i);
      }
    }
    root = best_of(pool);
    if (root < 0) {
      return;
    }
    grow_tree();
    auto legs = [&]() {
      Vector<int> out;
      for (const int i : IndexRange(n)) {
        if (sym && parent[i] >= 0 && !centre[i] && centre[parent[i]] && ground(i)) {
          out.append(i);
        }
      }
      return out;
    };
    Vector<int> found = legs();
    Vector<int> hips;
    for (const int i : found) {
      hips.append_non_duplicates(parent[i]);
    }
    if (!found.is_empty() && !hips.contains(root)) {
      std::sort(hips.begin(), hips.end());
      root = best_of(hips);
      grow_tree();
      found = legs();
    }
    leg_pairs = found.size();
    order = {root};
    for (int read = 0; read < order.size(); read++) {
      Vector<int> kids = children(order[read]);
      std::stable_sort(kids.begin(), kids.end(), [&](const int a, const int b) {
        if (centre[a] != centre[b]) {
          return bool(centre[a]);
        }
        if (vol(a) != vol(b)) {
          return vol(a) > vol(b);
        }
        return box(a).centre.x > box(b).centre.x;
      });
      order.extend(kids);
    }
  }

  /** A side part long enough to be an arm or leg hangs on the part. */
  bool carries_limbs(const int i) const
  {
    const float side = std::cbrt(vol(i));
    Vector<int> todo;
    for (const int j : children(i)) {
      if (!centre[j]) {
        todo.append(j);
      }
    }
    while (!todo.is_empty()) {
      const int j = todo.pop_last();
      if (low(j) || box(j).extent[0] > LIMB_REACH * side) {
        return true;
      }
      todo.extend(children(j));
    }
    return false;
  }

  /** A side part that does not reach the ground hangs on the part. */
  bool has_arms(const int i) const
  {
    for (const int j : children(i)) {
      if (!centre[j] && !folded[j] && !ground(j)) {
        return true;
      }
    }
    return false;
  }

  /** The volume of the side parts that do not reach the ground, with all that hangs on them. */
  float arms_volume(const int i) const
  {
    float sum = 0.0f;
    for (const int j : children(i)) {
      sum += centre[j] || folded[j] || ground(j) ? 0.0f : heavy(j);
    }
    return sum;
  }

  /** The direction from the contact with the parent into the part. */
  float3 away_from_parent(const int i) const
  {
    const Contact *c = contact(i, parent[i]);
    float3 away = box(i).centre - c->centre();
    if (math::length(away) < 0.15f * box(i).extent[2]) {
      away = box(i).centre - box(parent[i]).centre;
    }
    return away;
  }

  void fold_tree(const int i)
  {
    folded[i] = true;
    for (const int j : IndexRange(n)) {
      if (parent[j] == i && !folded[j]) {
        fold_tree(j);
      }
    }
  }

  /** A flat block on top of a middle part without limbs (a hat, a tuft) is carried by it. It must
   * not take the head's place at the end of the spine line. */
  void fold_hats()
  {
    /* From the tips down: the crown of a hat goes first, then its brim is the last block. */
    for (int k = order.size() - 1; k >= 0; k--) {
      const int i = order[k];
      const int P = parent[i];
      if (i == root || folded[i] || !centre[i] || P == root || !centre[P] ||
          !children(i).is_empty() || vol(i) >= vol(P) || carries_limbs(P))
      {
        continue;
      }
      const float3 dir = math::normalize(box(i).centre - box(P).centre);
      const float up = extent_along(i, float3(0, 0, 1));
      const float across = std::min(extent_along(i, float3(1, 0, 0)),
                                    extent_along(i, float3(0, 1, 0)));
      if (dir.z >= LEVEL_Z && up < HAT_FLAT * across) {
        fold_tree(i);
      }
    }
  }

  /** The spine line: the heaviest middle branch from the root; its end is the head. */
  void find_line()
  {
    line = Vector<Line>(n, Line::None);
    if (!sym) {
      return;
    }
    fold_hats();
    spine_line.clear();
    int k = root;
    while (true) {
      int best = -1;
      float best_weight = 0.0f;
      for (const int j : children(k)) {
        if (centre[j] && (best < 0 || heavy(j) > best_weight)) {
          best = j;
          best_weight = heavy(j);
        }
      }
      if (best < 0) {
        break;
      }
      spine_line.append(best);
      k = best;
    }
    for (const int i : spine_line) {
      line[i] = Line::Spine;
    }
    /* A nose, a muzzle in front of it: each one smaller than the one behind it. */
    int head_at = spine_line.size() - 1;
    while (head_at >= 1) {
      const int last = spine_line[head_at], before = spine_line[head_at - 1];
      const float3 dir = math::normalize(box(last).centre - box(before).centre);
      if (vol(last) >= vol(before) || carries_limbs(before)) {
        break;
      }
      if (std::abs(dir.z) >= LEVEL_Z) {
        break;
      }
      line[last] = Line::Snout;
      head_at--;
    }
    /* BFA - Auto picks Blocks (#7373): the head is the first block past the one with the arms or
     * front legs that is no neck. The end of the line may be a tuft, a crown or a bun of hair: the
     * bone called head turned that alone and the face stayed. Ears and locks of hair do not make
     * a block a body: they are small next to the arms below. Without arms and front legs nothing
     * tells a belly from a head, then it is the end of the line. */
    int body_end = -1;
    float most_arms = arms_volume(root);
    for (const int k : IndexRange(std::max(head_at + 1, 0))) {
      const int i = spine_line[k];
      const float arms = arms_volume(i);
      const bool has_limbs = carries_limbs(i) || (leg_pairs < 2 && arms > 0.0f);
      body_end = has_limbs && arms >= EARS_SHARE * most_arms ? k : body_end;
      most_arms = std::max(most_arms, arms);
    }
    if (leg_pairs >= 2 || body_end >= 0 || has_arms(root)) {
      for (int k = body_end + 1; k < head_at; k++) {
        const int i = spine_line[k], next = spine_line[k + 1];
        const float share = vol(next) / vol(i);
        const bool neck = share > 1.0f / NECK_SHARE ||
                          (box(i).extent[0] > NECK_LONG * box(i).extent[1] && share > NECK_HOLDS);
        if (neck) {
          continue;
        }
        for (int above = k + 1; above <= head_at; above++) {
          line[spine_line[above]] = Line::Top;
        }
        head_at = k;
        break;
      }
    }
    /* A belt or a skirt on a body without a head (the head is an object of its own) is no head. */
    if (head_at >= 0 && leg_pairs == 1 && box(spine_line[head_at]).centre.z <= box(root).centre.z)
    {
      for (const int i : spine_line) {
        line[i] = Line::None;
      }
      head_apart = true;
      head_at = -1;
    }
    if (head_at >= 0) {
      line[spine_line[head_at]] = Line::Head;
      if (head_at >= 1 && vol(spine_line[head_at - 1]) < NECK_SHARE * vol(spine_line[head_at]) &&
          !has_arms(spine_line[head_at - 1]))
      {
        line[spine_line[head_at - 1]] = Line::Neck;
      }
    }
    /* A pack lies flat against the back of a middle part: it is not a tail. */
    for (const int i : order) {
      if (i == root || folded[i] || !centre[i] || line[i] != Line::None || !children(i).is_empty())
      {
        continue;
      }
      const float3 away = math::normalize(away_from_parent(i));
      if (std::abs(away.z) >= LEVEL_Z) {
        continue;
      }
      const float along = extent_along(i, away);
      const float3 side = math::normalize(math::cross(away, float3(0, 0, 1)));
      const float cross = std::min(extent_along(i, side),
                                   extent_along(i, math::cross(away, side)));
      if (along < PACK_FLAT * cross) {
        fold_tree(i);
      }
    }
  }

  /** The part belongs to the head, or hangs on a middle part that does. */
  bool on_head(int i) const
  {
    while (i >= 0 && line[i] == Line::None) {
      i = parent[i];
    }
    return i >= 0 && (line[i] == Line::Head || line[i] == Line::Top || line[i] == Line::Snout);
  }

  /** The box of a part is a plate: the back of a chair, a shelf. */
  bool is_plate(const int i) const
  {
    return box(i).extent[2] < PLATE * box(i).extent[1];
  }

  /**
   * Is the shape a figure, whose parts are called spine, head, arm and leg? The cut takes tables,
   * cars and lamps too; their bones get plain names, no elbows and no knees. Own rule: the study
   * looked at figures only.
   */
  bool is_figure() const
  {
    if (!sym) {
      return false;
    }
    int head = -1;
    for (const int i : spine_line) {
      head = !folded[i] && line[i] == Line::Head ? i : head;
    }
    const bool good_head = head >= 0 && !is_plate(head);
    bool arms = false, all_wheels = leg_pairs > 0;
    float legs_from = std::numeric_limits<float>::max(), legs_to = -legs_from;
    for (const int i : order) {
      if (i == root || folded[i] || centre[i] || !centre[parent[i]]) {
        continue;
      }
      if (!ground(i)) {
        arms = true;
        continue;
      }
      /* A wheel: as long as it is high and thin from left to right. */
      const float across = extent_along(i, float3(1, 0, 0));
      const float deep = extent_along(i, float3(0, 1, 0));
      const float high = extent_along(i, float3(0, 0, 1));
      all_wheels = all_wheels && children(i).is_empty() && across < WHEEL_FLAT * high &&
                   std::abs(deep - high) < WHEEL_ROUND * high;
      legs_from = std::min(legs_from, box(i).centre.y);
      legs_to = std::max(legs_to, box(i).centre.y);
    }
    if (all_wheels) {
      return false;
    }
    if (leg_pairs >= 2 && is_plate(root)) {
      return false; /* a table top on its legs */
    }
    if (leg_pairs == 1) {
      return arms || good_head;
    }
    if (!good_head) {
      return false;
    }
    if (arms) {
      return true; /* a bust, a centaur */
    }
    /* An animal has its head before its front legs; the cabin of a car sits between the wheels. */
    return leg_pairs >= 2 && (box(head).centre.y < legs_from || box(head).centre.y > legs_to);
  }

  /**
   * BFA - Auto picks Blocks (#7373): stricter than #is_figure, for Shape Auto, where nobody said
   * that the mesh is a figure. A gate, a clock on two feet, a tank and a grave cross pass that
   * test. Here a head has to be there (or a body with a belt, whose head is an object of its own),
   * and with one pair of legs also arms on the body below it; without legs it is no figure.
   */
  bool is_clear_figure() const
  {
    if (!is_figure() || leg_pairs == 0) {
      return false;
    }
    int head = -1;
    for (const int i : spine_line) {
      head = !folded[i] && line[i] == Line::Head ? i : head;
    }
    if (head >= 0 ? is_plate(head) : !head_apart) {
      return false;
    }
    if (leg_pairs >= 2) {
      return true; /* #is_figure looked at the place of the head. */
    }
    /* A lying body with wings out to the sides is an airplane on its landing gear. */
    const float3 x(1, 0, 0), y(0, 1, 0), z(0, 0, 1);
    bool arms = false;
    for (const int i : order) {
      if (i == root || folded[i] || centre[i] || ground(i)) {
        continue;
      }
      const int P = parent[i];
      if (!centre[P] || (P != root && line[P] != Line::Spine)) {
        continue;
      }
      const bool lying = extent_along(P, y) > LYING * extent_along(P, z);
      if (lying && extent_along(i, x) > std::max(extent_along(i, y), extent_along(i, z))) {
        return false;
      }
      arms = true;
    }
    return arms;
  }

  /* -------------------------------------------------------------------- */

  /** An axis a bone of the part may follow: a middle bone lies in the mirror plane, never across
   * it (it would end up without a length). */
  bool usable(const int i, const int k) const
  {
    return !centre[i] || std::abs(box(i).axis[k].x) < 0.7f;
  }

  /** The usable axis of the box that points most along `direction`. */
  int axis_along(const int i, const float3 &direction) const
  {
    int pick = -1;
    for (int k = 0; k < 3; k++) {
      if (usable(i, k) && (pick < 0 || std::abs(math::dot(box(i).axis[k], direction)) >
                                           std::abs(math::dot(box(i).axis[pick], direction))))
      {
        pick = k;
      }
    }
    return std::max(pick, 0);
  }

  /** The axis of the box that the bone follows, turned toward `away`, and the box along it: the
   * longest side of a long box, else the side nearest to `away`. */
  float3 bone_axis(const int i, const float3 &away, float &r_length) const
  {
    const OrientedBox &b = box(i);
    int first = 0, second = -1;
    while (first < 2 && !usable(i, first)) {
      first++;
    }
    for (int k = first + 1; k < 3 && second < 0; k++) {
      second = usable(i, k) ? k : -1;
    }
    /* A longest side that runs left to right while the way out does not is not followed (a wide
     * toe block): the bone would point sideways, to the side picked by rounding. Own rule. */
    const bool across = std::abs(b.axis[first].x) > 0.7f &&
                        std::abs(math::normalize(away).x) < ACROSS;
    const int pick = (second >= 0 && !across && b.extent[first] >= 1.25f * b.extent[second]) ?
                         first :
                         axis_along(i, away);
    r_length = b.extent[pick];
    return b.axis[pick] * (math::dot(b.axis[pick], away) >= 0.0f ? 1.0f : -1.0f);
  }

  /** The block at the end of a limb called \a base is a hand or a foot. */
  bool ends_limb(const int i, const std::string &base, const float3 &front) const
  {
    const int P = parent[i];
    if (!children(i).is_empty()) {
      return false;
    }
    if (base == "leg") {
      return extent_along(i, float3(0, 0, 1)) < extent_along(i, front);
    }
    return base == "arm" && box(i).extent[0] < HAND_STUBBY * box(i).extent[1] &&
           box(i).extent[0] < HAND_LENGTH * box(P).extent[0];
  }

  /** Where an edge loop runs around the limb near its middle, else the middle. */
  float seam(const float3 &p, const float3 &a, const float length, const float w) const
  {
    float3 u = math::cross(a, std::abs(a.x) < 0.7f ? float3(1, 0, 0) : float3(0, 1, 0));
    u = math::normalize(u);
    const float3 v = math::cross(a, u);
    struct Near {
      float t;
      int quarter;
    };
    Vector<Near> near;
    for (const float3 &co : V) {
      const float t = math::dot(co - p, a);
      const float3 off = co - p - a * t;
      if (math::length(off) < 0.75f * w * 1.42f && t > SEAM_FROM * length && t < SEAM_TO * length)
      {
        near.append({t, (math::dot(off, u) > 0.0f ? 1 : 0) + (math::dot(off, v) > 0.0f ? 2 : 0)});
      }
    }
    Vector<int> slots;
    for (const Near &q : near) {
      slots.append(int(std::lround(q.t / (0.5f * h))));
    }
    std::sort(slots.begin(), slots.end());
    slots.resize(std::unique(slots.begin(), slots.end()) - slots.begin());
    float best = 0.5f * length;
    bool found = false;
    for (const int slot : slots) {
      const float s = float(slot) * 0.5f * h;
      int quarters = 0;
      for (const Near &q : near) {
        if (std::abs(q.t - s) < 0.6f * h) {
          quarters |= 1 << q.quarter;
        }
      }
      if (quarters == 15 &&
          (!found || std::abs(s - 0.5f * length) < std::abs(best - 0.5f * length)))
      {
        best = s;
        found = true;
      }
    }
    return best;
  }

  /* -------------------------------------------------------------------- */

  Vector<Draft> drafts;
  Vector<LimbChain> chains;
  /** Bones of every part, in chain order. */
  Vector<Vector<int>> bones_of;

  void make_bones()
  {
    bones_of.resize(n);
    Vector<int> chain_of(n, -1);
    Vector<bool> shoulder(n, false), holder(n, false);
    Vector<float3> block_centre(n, float3(0.0f));
    Vector<int> segments(n, 0);

    /* The front: the snout or head of an animal, else the front of the object (-Y). Feet that
     * stick out tell it for a biped. */
    float3 front(0.0f, -1.0f, 0.0f);
    if (leg_pairs >= 2) {
      int head = -1;
      for (const int i : spine_line) {
        head = !folded[i] && (line[i] == Line::Head || line[i] == Line::Snout) ? i : head;
      }
      if (head >= 0 && std::abs(box(head).centre.y - box(root).centre.y) > h) {
        front.y = box(head).centre.y > box(root).centre.y ? 1.0f : -1.0f;
      }
    }
    else {
      float ahead = 0.0f;
      for (const int i : order) {
        if (i != root && !folded[i] && !centre[i] && parent[parent[i]] >= 0 && low(i) &&
            children(i).is_empty())
        {
          const float3 d = box(i).centre - contact(i, parent[i])->centre();
          ahead += std::abs(d.y) > 2.0f * h ? (d.y > 0.0f ? 1.0f : -1.0f) : 0.0f;
        }
      }
      if (ahead > 0.0f) {
        front.y = 1.0f;
      }
    }
    float leg_middle = 0.0f;
    int leg_count = 0;
    for (const int i : order) {
      if (i != root && !folded[i] && !centre[i] && centre[parent[i]] && ground(i)) {
        leg_middle += math::dot(box(i).centre, front);
        leg_count++;
      }
    }
    leg_middle /= float(std::max(leg_count, 1));

    const bool medium = detail >= HAND_DEPTH_MEDIUM_FROM;
    const bool high = detail >= HAND_DEPTH_HIGH_FROM;
    const bool figure = is_figure();
    const bool biped = figure && leg_pairs == 1;
    int spine_count = 0, snout_count = 0, head_parts = 0, tail_branches = 0;
    Vector<int> tail_branch(n, -1), tail_count;
    int snouts = 0;
    for (const int i : spine_line) {
      snouts += line[i] == Line::Snout;
    }

    for (const int i : order) {
      if (folded[i]) {
        continue;
      }
      const float w_root = std::sqrt(std::max(vol(i), 1e-12f) / box(i).extent[0]);
      if (i == root) {
        float3 a;
        const int main = spine_line.is_empty() ? -1 : spine_line[0];
        if (main >= 0 && !folded[main]) {
          /* A body whose head is an object of its own points up at it, not down at the belt. */
          const float3 away = head_apart ? float3(0.0f, 0.0f, 1.0f) :
                                           contact(i, main)->centre() - box(i).centre;
          const float3 axis = box(i).axis[axis_along(i, away)];
          a = axis * (math::dot(axis, away) >= 0.0f ? 1.0f : -1.0f);
        }
        else {
          int pick = 0;
          while (pick < 2 && !usable(i, pick)) {
            pick++;
          }
          a = box(i).axis[pick] * (box(i).axis[pick].z >= -1e-6f ? 1.0f : -1.0f);
        }
        const float length = extent_along(i, a);
        Draft d;
        d.head = box(i).centre - a * (length / 2.0f);
        d.tail = box(i).centre + a * (length / 2.0f);
        if (sym) {
          d.head.x = d.tail.x = x0;
        }
        d.base = figure ? "spine" : "main";
        d.segment = ++spine_count;
        d.part = i;
        d.radius = 0.5f * w_root;
        bones_of[i].append(drafts.size());
        drafts.append(std::move(d));
        continue;
      }

      const int P = parent[i];
      const Contact &cp = *contact(i, P);
      const float3 c = cp.centre();
      const float3 cen = box(i).centre;
      float L;
      float3 a = bone_axis(i, away_from_parent(i), L);
      const float w = std::sqrt(std::max(vol(i), 1e-12f) / L);
      float lo = 1e30f, hi = -1e30f;
      for (const float3 &p : cp.points) {
        const float t = math::dot(p - cen, a);
        lo = std::min(lo, t);
        hi = std::max(hi, t);
      }
      const float ext = hi - lo + h;
      float s;
      if (ext > SIDE_CONTACT * w && ext > 0.3f * L && L > 1.25f * w) {
        /* The part lies along its parent: the joint sits inside the end that is flush with the
         * contact, the upper end when both are. */
        if (std::abs(a.z) > 0.7f) {
          const float3 up = a * (a.z > 0.0f ? 1.0f : -1.0f);
          float top = -1e30f, bottom = 1e30f;
          for (const float3 &p : cp.points) {
            const float t = math::dot(p - cen, up);
            top = std::max(top, t);
            bottom = std::min(bottom, t);
          }
          a = (L / 2.0f - top <= L / 2.0f + bottom + 2.0f * h) ? -up : up;
        }
        else {
          a = (L / 2.0f + lo <= L / 2.0f - hi) ? a : -a;
        }
        s = -L / 2.0f + w / 2.0f;
      }
      else {
        s = std::clamp(math::dot(c - cen, a), -L / 2.0f, L / 2.0f);
        s = s < -L / 2.0f + 1.5f * h ? -L / 2.0f : s;
      }
      if (s > 0.0f) {
        a = -a;
        s = -s;
      }
      float3 p = cen + a * s;
      float3 q = cen + a * (L / 2.0f);
      if (shoulder[P]) {
        /* The limb starts in the middle of its shoulder block. */
        p += a * math::dot(block_centre[P] - p, a);
      }
      const float length = math::distance(p, q);
      Draft d;
      d.head = p;
      d.tail = q;
      d.part = i;
      d.radius = 0.5f * w;
      d.parent = bones_of[holder[P] ? parent[P] : P].last();

      if (centre[i]) {
        d.head.x = d.tail.x = x0;
        /* Without a figure all of the middle line is "main" and what branches off it "part". */
        switch (figure || line[i] == Line::None ? line[i] : Line::Spine) {
          case Line::Spine:
            d.base = figure ? "spine" : "main";
            d.segment = ++spine_count;
            break;
          case Line::Neck:
            d.base = "neck";
            break;
          case Line::Head:
            d.base = "head";
            break;
          case Line::Top:
            d.base = "part";
            d.segment = ++head_parts;
            break;
          case Line::Snout:
            d.base = "snout";
            d.segment = snouts > 1 ? ++snout_count : 0;
            break;
          case Line::None:
            if (figure && on_head(P)) {
              d.base = "part"; /* A face plate, a brim. */
              d.segment = ++head_parts;
              break;
            }
            d.base = figure ? "tail" : "part";
            if (tail_branch[P] >= 0) {
              tail_branch[i] = tail_branch[P];
            }
            else {
              tail_branch[i] = tail_branches++;
              tail_count.append(0);
            }
            if (tail_branch[i] > 0) {
              d.base += "." + letters(tail_branch[i]);
            }
            d.segment = ++tail_count[tail_branch[i]];
            break;
        }
        bones_of[i].append(drafts.size());
        drafts.append(std::move(d));
        continue;
      }

      std::string base = figure ? (ground(i) ? "leg" : "arm") : "limb";
      int z = P;
      while (parent[z] >= 0 && !centre[z]) {
        z = parent[z];
      }
      /* An ear stays up at the head: a thin arm that touches the head block hangs far below it. */
      if (figure && centre[z] && on_head(z) &&
          box(i).centre.z > box(z).centre.z - 0.5f * extent_along(z, float3(0, 0, 1)))
      {
        base = "ear";
      }
      else if (figure && parent[P] >= 0 && centre[z] && line[z] == Line::None && z != root) {
        base = "limb";
      }
      const Vector<int> kids = children(i);
      int depth = 0;
      for (int k = i; parent[k] >= 0 && !centre[parent[k]]; k = parent[k]) {
        depth++;
      }
      /* A compact block between body and arm is a shoulder, the arm starts at its middle. */
      bool big_kid = false;
      for (const int j : kids) {
        big_kid |= box(j).extent[0] > 1.4f * box(i).extent[0];
      }
      /* A thin plate between the body and the arm only holds the arm on: no bone (it would take
       * the place of the upper arm), the block with the largest contact carries it. Own rule. */
      if (centre[P] && big_kid && kids.size() == 1 &&
          extent_along(i, math::normalize(away_from_parent(i))) < HOLDER_FLAT * box(i).extent[1])
      {
        holder[i] = true;
        continue;
      }
      if (figure && centre[P] && !ground(i) && big_kid &&
          box(i).extent[0] < 1.8f * box(i).extent[2])
      {
        shoulder[i] = true;
        block_centre[i] = cen;
        d.head = c;
        d.tail = cen;
        d.base = "shoulder";
        bones_of[i].append(drafts.size());
        drafts.append(std::move(d));
        continue;
      }
      if (shoulder[P] || holder[P]) {
        depth--;
      }
      bool long_kid = false;
      int heaviest = -1;
      for (const int j : children(P)) {
        if (!centre[j] && (heaviest < 0 || heavy(j) > heavy(heaviest))) {
          heaviest = j;
        }
      }
      for (const int j : kids) {
        /* The forearm or shin is a block of its own; a hand or a shoe is not. */
        long_kid |= box(j).extent[0] > 0.5f * L && !ends_limb(j, base, front);
      }
      /* The chain: it continues from a side part into its heaviest child. */
      const bool continues = !centre[P] && !shoulder[P] && heaviest == i && chain_of[P] >= 0;
      if (continues) {
        chain_of[i] = chain_of[P];
      }
      else {
        chain_of[i] = chains.size();
        chains.append({base, math::dot(cen, front), 0});
      }
      LimbChain &chain = chains[chain_of[i]];
      chain.parts++;
      d.base = chain.base;
      d.chain = chain_of[i];

      if (continues && ends_limb(i, chain.base, front)) {
        d.base = chain.base == "leg" ? "foot" : "hand";
        d.segment = 0;
        bones_of[i].append(drafts.size());
        drafts.append(std::move(d));
        continue;
      }
      const int segments_here = 1 + depth + (long_kid ? 1 : 0);
      const bool may_bend = (biped && medium && (chain.base == "leg" || chain.base == "arm")) ||
                            (figure && leg_pairs >= 2 && high && chain.base == "leg");
      if (may_bend && segments_here == 1 && length > SPLIT_WIDTHS * w) {
        const float at = seam(p, a, length, w);
        float3 m = p + a * at;
        /* A knee bends forward, an elbow and the front leg of an animal backward. */
        const bool backward = chain.base == "arm" ||
                              (leg_pairs >= 2 && math::dot(cen, front) > leg_middle);
        const float2 toward = float2(front.x, front.y) * (backward ? -1.0f : 1.0f);
        m += knee_forward_move(p, q, m, d.radius, toward);
        Draft upper = d;
        upper.tail = m;
        upper.segment = ++segments[chain_of[i]];
        bones_of[i].append(drafts.size());
        drafts.append(std::move(upper));
        d.head = m;
        d.parent = drafts.size() - 1;
      }
      d.segment = ++segments[chain_of[i]];
      bones_of[i].append(drafts.size());
      drafts.append(std::move(d));
    }
  }

  /** Two limb parts at an angle: the joint is where their middle lines come closest. */
  void meet_joints()
  {
    for (const int bi : drafts.index_range()) {
      Draft &b = drafts[bi];
      if (b.parent < 0) {
        continue;
      }
      Draft &q = drafts[b.parent];
      if (b.part == q.part || centre[b.part] || centre[q.part] || q.base == "shoulder") {
        continue;
      }
      float largest = 0.0f;
      for (const Draft &other : drafts) {
        if (other.parent == b.parent) {
          largest = std::max(largest, vol(other.part));
        }
      }
      if (vol(b.part) < largest) {
        continue;
      }
      float3 u = q.tail - q.head, v = b.tail - b.head;
      const float lu = math::length(u), lv = math::length(v);
      if (std::min(lu, lv) < 1e-6f) {
        continue;
      }
      u /= lu;
      v /= lv;
      const float k = math::dot(u, v);
      const float w = std::sqrt(vol(q.part) / box(q.part).extent[0]);
      float3 joint;
      if (k > 0.966f) {
        joint = (q.tail + b.head) * 0.5f;
      }
      else if (k < -0.966f) {
        continue;
      }
      else {
        const float3 d0 = b.head - q.head;
        const float s = (math::dot(d0, u) - k * math::dot(d0, v)) / (1.0f - k * k);
        const float t = (k * math::dot(d0, u) - math::dot(d0, v)) / (1.0f - k * k);
        joint = ((q.head + u * s) + (b.head + v * t)) * 0.5f;
      }
      const Contact *c = contact(b.part, q.part);
      const float3 at = c ? c->centre() : b.head;
      if (math::distance(joint, at) < w && math::distance(joint, q.head) > 0.3f * lu) {
        q.tail = joint;
        b.head = joint;
      }
    }
  }
};

/** Distance of a point to a segment. */
float segment_distance(const float3 &p, const float3 &a, const float3 &b)
{
  const float3 ab = b - a;
  const float t = std::clamp(
      math::dot(p - a, ab) / std::max(math::length_squared(ab), 1e-20f), 0.0f, 1.0f);
  return math::distance(p, a + ab * t);
}

/** A bone at the end of a chain that got no vertices (its block lies inside another one) would do
 * nothing: it goes, on both sides or not at all. */
void drop_idle_ends(Vector<BoneSpec> &bones, MutableSpan<int> vertex_bone)
{
  while (true) {
    Set<std::string> needed;
    for (const int b : vertex_bone) {
      if (b >= 0) {
        needed.add(bones[b].name);
      }
    }
    for (const BoneSpec &b : bones) {
      if (b.parent >= 0) {
        needed.add(bones[b.parent].name);
      }
    }
    auto idle = [&](const BoneSpec &b) {
      std::string twin = b.name;
      if (b.group == BoneGroup::Left || b.group == BoneGroup::Right) {
        twin.back() = b.group == BoneGroup::Left ? 'R' : 'L';
      }
      return !needed.contains(b.name) && !needed.contains(twin);
    };
    Vector<int> place(bones.size(), -1);
    Vector<BoneSpec> kept;
    for (const int i : bones.index_range()) {
      if (!idle(bones[i])) {
        place[i] = kept.size();
        kept.append(bones[i]);
      }
    }
    if (kept.size() == bones.size() || kept.is_empty()) {
      return;
    }
    for (BoneSpec &b : kept) {
      b.parent = b.parent >= 0 ? place[b.parent] : -1;
    }
    for (int &b : vertex_bone) {
      b = b >= 0 ? place[b] : -1;
    }
    bones = std::move(kept);
  }
}

/**
 * One bone per vertex: the bone of the block the faces around it belong to. \a bones_of has the
 * bones of every part (empty for a part without bones: its nearest part in the tree carries it).
 */
Vector<int> vertex_bones(const TriMeshRef &mesh,
                         const Builder &rig,
                         Span<Vector<int>> bones_of,
                         Span<int> depth,
                         Span<BoneSpec> bones)
{
  const Grid &grid = rig.cut.grid;
  const int shells = rig.cut.shell_of_tri.is_empty() ?
                         0 :
                         *std::max_element(rig.cut.shell_of_tri.begin(),
                                           rig.cut.shell_of_tri.end()) +
                             1;
  Array<double> volume(shells, 0.0);
  for (const int f : mesh.tris.index_range()) {
    const int3 &t = mesh.tris[f];
    volume[rig.cut.shell_of_tri[f]] += double(
        math::dot(mesh.positions[t[0]], math::cross(mesh.positions[t[1]], mesh.positions[t[2]])));
  }
  /* The part at a point just under the surface: the own shell first, then any part, in growing
   * distance. -1 when nothing is near. */
  auto part_at = [&](const float3 &point, const int shell) {
    const int3 at = grid.cell_at(point);
    for (const bool own : {true, false}) {
      for (int radius = 0; radius <= 3; radius++) {
        int found = -1;
        int best = std::numeric_limits<int>::max();
        for (int x = -radius; x <= radius; x++) {
          for (int y = -radius; y <= radius; y++) {
            for (int z = -radius; z <= radius; z++) {
              const int3 c = at + int3(x, y, z);
              const int d = x * x + y * y + z * z;
              if (std::max({std::abs(x), std::abs(y), std::abs(z)}) != radius || !grid.has(c) ||
                  d >= best)
              {
                continue;
              }
              for (const int i : IndexRange(rig.n)) {
                if ((!own || rig.part(i).shell == shell) && rig.has_cell(i, grid.index(c))) {
                  found = i;
                  best = d;
                  break;
                }
              }
            }
          }
        }
        if (found >= 0) {
          return found;
        }
      }
    }
    return -1;
  };
  Vector<Vector<std::pair<int, float>>> parts_of_vertex(mesh.positions.size());
  for (const int f : mesh.tris.index_range()) {
    const int3 &t = mesh.tris[f];
    const float3 cross = math::cross(mesh.positions[t[1]] - mesh.positions[t[0]],
                                     mesh.positions[t[2]] - mesh.positions[t[0]]);
    const float len = math::length(cross);
    if (len <= 1e-14f) {
      continue;
    }
    const int shell = rig.cut.shell_of_tri[f];
    const float h = float(grid.h);
    const float3 inward = cross / len * (volume[shell] > 0.0 ? -1.0f : 1.0f) * (1.2f * h);
    const float3 middle = (mesh.positions[t[0]] + mesh.positions[t[1]] + mesh.positions[t[2]]) /
                          3.0f;
    for (int k = 0; k < 3; k++) {
      /* Asked close to the corner, not at the middle of the face: one flat face can run over
       * several blocks (the front of a body and its legs) and its middle says nothing about the
       * sole of the foot. */
      const float3 corner = mesh.positions[t[k]];
      const float reach = math::distance(corner, middle);
      const float3 near = math::interpolate(
          corner, middle, std::min(1.0f, PROBE_STEP * h / std::max(reach, 1e-12f)));
      const int found = part_at(near + inward, shell);
      if (found < 0) {
        continue;
      }
      Vector<std::pair<int, float>> &list = parts_of_vertex[t[k]];
      bool known = false;
      for (std::pair<int, float> &item : list) {
        if (item.first == found) {
          item.second += 0.5f * len;
          known = true;
        }
      }
      if (!known) {
        list.append({found, 0.5f * len});
      }
    }
  }
  Vector<int> out(mesh.positions.size(), -1);
  for (const int v : mesh.positions.index_range()) {
    int part = -1;
    float area = 0.0f;
    for (const std::pair<int, float> &item : parts_of_vertex[v]) {
      if (part < 0 || depth[item.first] < depth[part] ||
          (depth[item.first] == depth[part] && item.second > area))
      {
        part = item.first;
        area = item.second;
      }
    }
    float best = 1e30f;
    auto consider = [&](const int b) {
      const float d = segment_distance(mesh.positions[v], bones[b].head, bones[b].tail);
      if (d < best) {
        best = d;
        out[v] = b;
      }
    };
    if (part >= 0) {
      for (const int b : bones_of[part]) {
        consider(b);
      }
    }
    if (out[v] < 0) {
      for (const int b : bones.index_range()) {
        consider(b);
      }
    }
  }
  return out;
}

/** True when the blocks of the two sides of \a plane are mostly pairs, at least one of them made
 * of two blocks (a figure seen across its front and back has only blocks that are their own twin).
 */
bool blocks_pair_across(const TriMeshRef &mesh, const MirrorPlane &plane, ProgressFn progress)
{
  const Frame frame(plane.normal);
  Vector<float3> V(mesh.positions.size());
  float3 flo(1e30f), fhi(-1e30f);
  for (const int i : mesh.positions.index_range()) {
    V[i] = frame.to_frame(mesh.positions[i]);
    flo = math::min(flo, V[i]);
    fhi = math::max(fhi, V[i]);
  }
  const BlockCut cut = cut_into_blocks({V, mesh.tris}, plane.d, true, progress);
  if (!cut.finished || cut.refusal != BlocksRefusal::None || cut.parts.size() < MIN_PARTS) {
    return false;
  }
  Builder rig(cut, V);
  rig.x0 = plane.d;
  rig.width_x = fhi.x - flo.x;
  rig.pair_parts(true);
  bool two = false;
  for (const int i : IndexRange(rig.n)) {
    two |= rig.paired[i] && rig.mir[i] != i && !rig.centre[i];
  }
  return rig.sym && two;
}

}  // namespace

RigResult build_blocks_rig(const AnalysisInput &in, const RigOptions &opts, ProgressFn progress)
{
  RigResult R;
  R.method = "BLOCKS";
  const double t_start = now_seconds();
  const TriMeshRef &mesh = in.mesh;
  auto refuse = [&](const BlocksRefusal reason) {
    R.blocks_refusal = reason;
    R.bones.clear();
    return R;
  };
  float3 lo = mesh.positions[0], hi = mesh.positions[0];
  for (const float3 &p : mesh.positions) {
    lo = math::min(lo, p);
    hi = math::max(hi, p);
  }

  /* The mirror plane, as for every shape; without one the rig is turned like the object. */
  std::optional<MirrorPlane> plane;
  if (opts.symmetry) {
    const SurfaceBVH bvh(mesh.positions, mesh.tris);
    Vector<PlaneCandidate> candidates;
    candidates.append({in.local_x, in.object_origin, PlaneNormalSource::LocalX});
    candidates.append({in.world_x, in.world_origin, PlaneNormalSource::WorldX});
    const float diag = math::distance(lo, hi);
    const Vector<MirrorPlane> planes = find_planes(
        mesh, bvh, diag, opts.symmetry_tolerance * diag, candidates);
    if (!planes.is_empty()) {
      plane = planes[0];
    }
    /* A tool in one hand can leave the surface of the own X plane less than symmetric while the
     * front and the back of a figure of boxes match: the blocks tell which plane is the body's. */
    if (!plane || (plane->normal_source != PlaneNormalSource::LocalX &&
                   plane->normal_source != PlaneNormalSource::WorldX))
    {
      if (std::abs(in.local_x.z) < 1e-3f) {
        MirrorPlane own;
        own.normal = math::normalize(float3(in.local_x.x, in.local_x.y, 0.0f));
        own.d = math::dot(own.normal, in.object_origin);
        own.normal_source = PlaneNormalSource::LocalX;
        own.tolerance = opts.symmetry_tolerance * diag;
        if (blocks_pair_across(mesh, own, progress)) {
          plane = own;
        }
      }
    }
  }
  const Frame frame(plane ? plane->normal : in.local_x);
  Vector<float3> V(mesh.positions.size());
  float3 flo(1e30f), fhi(-1e30f);
  for (const int i : mesh.positions.index_range()) {
    V[i] = frame.to_frame(mesh.positions[i]);
    flo = math::min(flo, V[i]);
    fhi = math::max(fhi, V[i]);
  }
  const TriMeshRef turned{V, mesh.tris};
  const float x0 = plane ? plane->d : 0.5f * (flo.x + fhi.x);

  const BlockCut cut = cut_into_blocks(turned, x0, plane.has_value(), progress);
  if (!cut.finished) {
    R.finished = false;
    return R;
  }
  R.timing.append({"blocks", now_seconds() - t_start});
  R.info.append({"blocks_parts", double(cut.parts.size())});
  R.info.append({"blocks_fill", double(cut.fill)});
  if (cut.refusal != BlocksRefusal::None) {
    return refuse(cut.refusal);
  }
  if (cut.parts.size() < MIN_PARTS) {
    return refuse(BlocksRefusal::TooFewParts);
  }

  Builder rig(cut, V);
  rig.x0 = x0;
  rig.detail = opts.detail;
  rig.diag = math::distance(flo, fhi);
  rig.zlo = flo.z;
  rig.width_x = fhi.x - flo.x;
  rig.pair_parts(plane.has_value());
  rig.find_surfaces();
  rig.find_contacts();
  rig.drop_tiny();
  rig.join_gaps();
  rig.choose_root();
  if (rig.root < 0) {
    return refuse(BlocksRefusal::TooFewParts);
  }
  rig.find_line();
  /* The gate: every part that matters got a place in the tree. */
  float total = 0.0f, placed = 0.0f;
  for (const int i : IndexRange(rig.n)) {
    total += rig.vol(i);
    const bool in_tree = rig.parent[i] != -2 || (rig.right[i] && rig.parent[rig.mir[i]] != -2) ||
                         (rig.folded[i] && rig.kept[i]);
    placed += in_tree ? rig.vol(i) : 0.0f;
  }
  if (1.0f - placed / std::max(total, 1e-30f) > LOST) {
    /* A round body with loose eyes lost its limbs in the cut: the round parts are the reason. */
    return refuse(cut.fill < FILL_ROUNDED ? BlocksRefusal::TooRound : BlocksRefusal::Apart);
  }
  if (cut.shells == 1 && cut.parts.size() < MIN_PARTS_ONE_SHELL) {
    return refuse(BlocksRefusal::Flush);
  }

  rig.make_bones();
  rig.meet_joints();

  /* Blocks that were folded away have no bone: a rig of one or two blocks is no block rig. */
  Set<int> with_bones;
  for (const Draft &d : rig.drafts) {
    with_bones.add(d.part);
    if (rig.sym && !rig.centre[d.part]) {
      with_bones.add(rig.mir[d.part]);
    }
  }
  if (with_bones.size() < MIN_PARTS) {
    return refuse(BlocksRefusal::Flush);
  }

  if (cut.fill < FILL_FULL) {
    int largest = 0;
    for (const int i : IndexRange(rig.n)) {
      largest = rig.vol(i) > rig.vol(largest) ? i : largest;
    }
    Vector<float> stick;
    for (const int i : IndexRange(rig.n)) {
      if (i != largest) {
        const float3 &e = rig.box(i).extent;
        stick.append(e.x / std::sqrt(e.y * e.z));
      }
    }
    std::sort(stick.begin(), stick.end());
    bool arms = false, head = false;
    for (const Draft &d : rig.drafts) {
      arms |= d.base.rfind("arm", 0) == 0;
      head |= d.base == "head";
    }
    const float least = stick[stick.size() / 2] < STICK ? FILL_ROUNDED : FILL_STICKS;
    if (!(cut.fill >= least && rig.sym && rig.leg_pairs == 1 && arms && (head || rig.head_apart)))
    {
      return refuse(BlocksRefusal::TooRound);
    }
  }

  /* Names: the chains of one kind are counted from the front (front legs first). */
  Vector<std::string> letter(rig.chains.size());
  {
    Vector<int> sorted(rig.chains.size());
    for (const int i : sorted.index_range()) {
      sorted[i] = i;
    }
    std::stable_sort(sorted.begin(), sorted.end(), [&](const int a, const int b) {
      return rig.chains[a].front > rig.chains[b].front + 2.0f * float(cut.grid.h);
    });
    Map<std::string, int> used;
    for (const int i : sorted) {
      int &count = used.lookup_or_add(rig.chains[i].base, 0);
      letter[i] = count == 0 ? "" : "." + letters(count);
      count++;
    }
  }
  /* Shoulders, hands and feet have no chain number; a second one of them gets a letter. */
  Map<std::string, int> singles;
  Vector<BoneSpec> bones;
  Vector<float3> heads, tails;
  for (const int k : rig.drafts.index_range()) {
    const Draft &d = rig.drafts[k];
    const bool side = rig.sym && !rig.centre[d.part];
    BoneSpec b;
    std::string name = d.base;
    if (d.segment > 0) {
      char number[16];
      std::snprintf(number, sizeof(number), ".%03d", d.segment);
      if (d.chain >= 0) {
        name += letter[d.chain];
      }
      name += number;
    }
    else if (d.chain >= 0) {
      name += letter[d.chain];
    }
    else {
      int &count = singles.lookup_or_add(d.base, 0);
      name += count == 0 ? "" : "." + letters(count);
      count++;
    }
    if (side) {
      name += ".L";
    }
    b.name = name;
    b.head = d.head;
    b.tail = d.tail;
    b.radius_head = b.radius_tail = b.weight_radius_head = d.radius;
    b.parent = d.parent;
    b.group = side               ? BoneGroup::Left :
              rig.sym            ? BoneGroup::Center :
              d.part == rig.root ? BoneGroup::Main :
                                   BoneGroup::Limbs;
    bones.append(std::move(b));
  }
  /* The right side is the mirror image of the left one. */
  Vector<int> mirrored(bones.size(), -1);
  const int left_count = bones.size();
  for (const int k : IndexRange(left_count)) {
    if (bones[k].group != BoneGroup::Left) {
      continue;
    }
    BoneSpec b = bones[k];
    b.name.back() = 'R';
    b.group = BoneGroup::Right;
    b.head.x = 2.0f * x0 - b.head.x;
    b.tail.x = 2.0f * x0 - b.tail.x;
    if (b.parent >= 0 && mirrored[b.parent] >= 0) {
      b.parent = mirrored[b.parent];
    }
    mirrored[k] = bones.size();
    bones.append(std::move(b));
  }
  for (BoneSpec &b : bones) {
    b.connect = b.parent >= 0 && math::distance(b.head, bones[b.parent].tail) < 1e-5f;
  }

  /* Weights: parts without bones are carried by the neighbor that has some, nearest first. */
  Vector<Vector<int>> bones_of = rig.bones_of;
  Vector<int> depth(rig.n, rig.n + 1);
  for (const int i : rig.order) {
    if (!bones_of[i].is_empty()) {
      depth[i] = i == rig.root ? 0 : depth[rig.parent[i]] + 1;
    }
  }
  for (const int i : IndexRange(rig.n)) {
    if (rig.right[i] && rig.paired[i] && !bones_of[rig.mir[i]].is_empty()) {
      for (const int k : bones_of[rig.mir[i]]) {
        bones_of[i].append(mirrored[k]);
      }
      depth[i] = depth[rig.mir[i]];
    }
  }
  for (bool changed = true; changed;) {
    changed = false;
    for (const int i : IndexRange(rig.n)) {
      if (!bones_of[i].is_empty()) {
        continue;
      }
      int best = -1;
      float best_size = 0.0f;
      for (const int j : IndexRange(rig.n)) {
        const Contact *c = j == i ? nullptr : rig.contact(i, j);
        if (c && !bones_of[j].is_empty() && rig.contact_size(*c) > best_size) {
          best = j;
          best_size = rig.contact_size(*c);
        }
      }
      if (best >= 0) {
        bones_of[i] = bones_of[best];
        depth[i] = depth[best];
        changed = true;
      }
    }
  }
  /* A small part that touches nothing (a floating eye) follows the nearest block as a whole. */
  const Vector<Vector<int>> with_contact = bones_of;
  for (const int i : IndexRange(rig.n)) {
    float best = std::numeric_limits<float>::max();
    for (const int j : IndexRange(rig.n)) {
      if (!with_contact[i].is_empty() || with_contact[j].is_empty()) {
        continue;
      }
      const OrientedBox &box = rig.box(j);
      float3 outside;
      for (int k = 0; k < 3; k++) {
        outside[k] = std::max(0.0f,
                              std::abs(math::dot(rig.box(i).centre - box.centre, box.axis[k])) -
                                  0.5f * box.extent[k]);
      }
      if (math::length(outside) < best) {
        best = math::length(outside);
        bones_of[i] = with_contact[j];
        depth[i] = depth[j];
      }
    }
  }
  R.vertex_bone = vertex_bones(turned, rig, bones_of, depth, bones);
  drop_idle_ends(bones, R.vertex_bone);

  for (BoneSpec &b : bones) {
    b.head = frame.to_world(b.head);
    b.tail = frame.to_world(b.tail);
  }
  R.bones = std::move(bones);
  R.clear_figure = rig.is_clear_figure();
  R.head_apart = rig.head_apart;
  R.chains = rig.chains.size();
  R.symmetric = rig.sym;
  if (!opts.symmetry) {
    R.symmetry_status = SymmetryStatus::Off;
  }
  else if (rig.sym) {
    R.symmetry_status = SymmetryStatus::Symmetric;
    R.plane_normal = plane->normal;
    R.plane_d = plane->d;
  }
  else if (plane) {
    R.symmetry_status = SymmetryStatus::NotEnough;
    R.symmetry_refusal = SymmetryRefusal::HalfOutside;
  }
  else {
    R.symmetry_status = SymmetryStatus::Plain;
  }
  R.timing.append({"blocks_rig", now_seconds() - t_start});
  return R;
}

}  // namespace blender::ed::armature::from_mesh
