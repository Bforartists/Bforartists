/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373), models made of many objects: the bones of a figure are fitted
 * to its parts.
 *
 * The analysis sees the parts as one surface. It cannot know that a thigh is an object of its own
 * that does not bend, nor that the small bones it finds where the parts sit in each other hold
 * nothing. The objects tell both:
 * - A joint of an arm or leg in the middle of a long stiff part moves to the end of the part when
 *   the chain has no joint there. Else it goes, the two bones become one: the part hung on the
 *   lower of the two before and swung about its own middle.
 * - A limb without a role (`limb.C`) that no part hangs on and that does not reach out of the
 *   shape around it goes. The realistic figure of the test set had ten of them in the chest, the
 *   hips and the shins.
 *
 * Invariants:
 * - Parents stay before their children, the bones of a chain stay numbered without a gap.
 * - A `.L` bone goes only together with its `.R` twin.
 * - The spine, the neck and the head are never touched.
 * - An end of a stiff part gets its joint before the joints that are left over go.
 */

#include <algorithm>
#include <cmath>
#include <limits>
#include <optional>

#include "BLI_map.hh"
#include "BLI_math_geom_c.hh"
#include "BLI_math_solvers.hh"
#include "BLI_math_vector.hh"
#include "BLI_set.hh"
#include "BLI_string_utf8.hh"
#include "BLI_task.hh"

#include "from_mesh_part_bones.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/** A joint further than this from both ends of a stiff part, as a share of its length, is in its
 * middle. The true hips, knees, ankles, elbows and wrists of the figures of the test set are
 * within 0.22, the joints that split a thigh, a shin or an upper arm at 0.44 to 0.50. */
constexpr float MIDDLE_FROM = 0.25f;
/** Only a part this much longer than wide (standard deviations) has ends to turn about. A hand
 * (1.4) or the ball of a shoulder (1.5) has not, a foot (2.2), a thigh (3.1) or a shin has. */
constexpr float LONG_PART = 2.0f;
/** Length of a limb over the mean distance of the vertices next to it. Below: it lies inside the
 * shape. On the figures of the test set with arms or legs the limbs that hold no part are at 1.9
 * and less, or at 2.4 and more, and the latter reach out of the body. */
constexpr float LIMB_REACH = 2.0f;

/** `A.leg.003.L`: stem `A.leg`, number 3, side `.L`. */
struct ChainName {
  std::string stem;
  int number = 0;
  std::string side;

  bool same_chain(const ChainName &other) const
  {
    return stem == other.stem && side == other.side;
  }
};

static std::optional<ChainName> chain_name(const std::string &name)
{
  ChainName out;
  std::string rest = name;
  if (rest.ends_with(".L") || rest.ends_with(".R")) {
    out.side = rest.substr(rest.size() - 2);
    rest.resize(rest.size() - 2);
  }
  const size_t dot = rest.rfind('.');
  if (dot == std::string::npos || dot == 0 || dot + 1 == rest.size() ||
      rest.find_first_not_of("0123456789", dot + 1) != std::string::npos)
  {
    return std::nullopt;
  }
  out.stem = rest.substr(0, dot);
  out.number = std::stoi(rest.substr(dot + 1));
  return out;
}

/** Is \a word one of the words of the stem (`limb` in `B.limb.C`)? */
static bool has_word(const ChainName &name, const char *word)
{
  const std::string padded = "." + name.stem + ".";
  return padded.find("." + std::string(word) + ".") != std::string::npos;
}

/** The long axis of a stiff part. */
struct PartAxis {
  float3 centre = float3(0.0f), direction = float3(0.0f, 0.0f, 1.0f);
  /** The ends along the axis, and the largest distance from it. */
  float from = 0.0f, to = 0.0f, width = 0.0f;
  /** Standard deviation along the axis over the next one. */
  float slenderness = 1.0f;

  bool is_long() const
  {
    return slenderness >= LONG_PART;
  }
};

static PartAxis part_axis(const Span<float3> points)
{
  PartAxis out;
  double3 mean(0.0);
  for (const float3 &p : points) {
    mean += double3(p);
  }
  out.centre = float3(mean / double(std::max<int64_t>(points.size(), 1)));
  float covariance[3][3] = {}, values[3], vectors[3][3];
  for (const float3 &p : points) {
    const float3 d = p - out.centre;
    for (const int i : IndexRange(3)) {
      for (const int j : IndexRange(3)) {
        covariance[i][j] += d[i] * d[j];
      }
    }
  }
  if (BLI_eigen_solve_selfadjoint_m3(covariance, values, vectors)) {
    out.direction = math::normalize(float3(vectors[2]));
    out.slenderness = std::sqrt(values[2] / std::max(values[1], 1e-6f * values[2]));
  }
  for (const float3 &p : points) {
    const float along = math::dot(p - out.centre, out.direction);
    out.from = std::min(out.from, along);
    out.to = std::max(out.to, along);
    out.width = std::max(out.width, math::distance(p, out.centre + out.direction * along));
  }
  return out;
}

/** The way along the axis from \a p to the nearer end, as a share of the length of the part. */
static float share_to_end(const PartAxis &part, const float3 &p)
{
  const float along = math::dot(p - part.centre, part.direction);
  return std::min(along - part.from, part.to - along) / std::max(part.to - part.from, 1e-9f);
}

static bool in_middle(const PartAxis &part, const float3 &p)
{
  const float along = math::dot(p - part.centre, part.direction);
  return share_to_end(part, p) > MIDDLE_FROM &&
         math::distance(p, part.centre + part.direction * along) < part.width;
}

/** The bones of a rig with what is asked about them here. */
class Fitter {
 public:
  Fitter(Vector<BoneSpec> &bones, const Span<ModelPart> parts) : bones_(bones), parts_(parts)
  {
    this->read_names();
  }

  /** Joints of arms, legs and limbs in the middle of a long stiff part. */
  void fit_joints_to_stiff_parts()
  {
    Vector<PartAxis> stiff;
    for (const ModelPart &part : parts_) {
      if (part.stiff) {
        const PartAxis axis = part_axis(part.points);
        if (axis.is_long()) {
          stiff.append(axis);
        }
      }
    }
    if (stiff.is_empty()) {
      return;
    }
    /* One joint at a time, and first those that belong to an end of a part: an elbow between two
     * joints, one in the upper arm and one in the forearm, keeps one of them. Every joint is moved
     * once or goes, the limit is for parts that lie in each other. */
    for ([[maybe_unused]] const int step : IndexRange(2 * bones_.size())) {
      if (!this->move_joint_to_end(stiff) && !this->merge_most_central(stiff)) {
        break;
      }
    }
  }

 private:
  /** The joints of the chain of bone \a i without its own: the heads, and the tail of the last. */
  Vector<float3> other_joints(const int i) const
  {
    Vector<float3> out;
    int last = i;
    for (const int k : bones_.index_range()) {
      if (names_[k] && names_[k]->same_chain(*names_[i])) {
        last = k;
        if (k != i) {
          out.append(bones_[k].head);
        }
      }
    }
    out.append(bones_[last].tail);
    return out;
  }

  /** Where the joint at the head of bone \a i should be: the end of the stiff part it is in the
   * middle of, when no other joint of the chain is at that end and none is nearer to it. */
  std::optional<float3> wanted_end(const int i, const Span<PartAxis> stiff) const
  {
    if (!this->continues_limb(i)) {
      return std::nullopt;
    }
    std::optional<float3> best;
    for (const PartAxis &part : stiff) {
      if (!in_middle(part, bones_[i].head)) {
        continue;
      }
      const float edge = MIDDLE_FROM * (part.to - part.from);
      for (const float along : {part.from, part.to}) {
        const float3 end = part.centre + part.direction * along;
        const float own = math::distance(end, bones_[i].head);
        const Vector<float3> others = this->other_joints(i);
        const bool taken = std::any_of(others.begin(), others.end(), [&](const float3 &p) {
          return math::distance(end, p) <= std::max(edge, own);
        });
        if (!taken && (!best || own < math::distance(*best, bones_[i].head))) {
          best = end;
        }
      }
    }
    return best;
  }

  /** Move the joint that is nearest to the end it belongs to, with its twin. */
  bool move_joint_to_end(const Span<PartAxis> stiff)
  {
    int nearest = -1;
    float shortest = std::numeric_limits<float>::max();
    for (const int i : bones_.index_range()) {
      const std::optional<float3> end = this->wanted_end(i, stiff);
      const int twin = this->twin_of(i);
      if (!end || (twin >= 0 && !this->wanted_end(twin, stiff))) {
        continue;
      }
      const float way = math::distance(*end, bones_[i].head);
      if (way < shortest) {
        shortest = way;
        nearest = i;
      }
    }
    if (nearest < 0) {
      return false;
    }
    const int twin = this->twin_of(nearest);
    const float3 end = *this->wanted_end(nearest, stiff);
    if (twin >= 0) {
      this->move_joint(twin, *this->wanted_end(twin, stiff));
    }
    this->move_joint(nearest, end);
    return true;
  }

  /** Move the head of bone \a i, the tail it is connected to and all that starts there. */
  void move_joint(const int i, const float3 &to)
  {
    const int parent = bones_[i].parent;
    for (BoneSpec &bone : bones_) {
      if (bone.parent == parent && bone.connect) {
        bone.head = to;
      }
    }
    bones_[i].head = to;
    bones_[parent].tail = to;
  }

  /** Take away the joint that is most in the middle of a stiff part, with its twin. */
  bool merge_most_central(const Span<PartAxis> stiff)
  {
    Vector<float> depth(bones_.size(), 0.0f);
    for (const int i : bones_.index_range()) {
      if (this->continues_limb(i)) {
        for (const PartAxis &part : stiff) {
          if (in_middle(part, bones_[i].head)) {
            depth[i] = std::max(depth[i], share_to_end(part, bones_[i].head));
          }
        }
      }
    }
    int most = -1;
    for (const int i : bones_.index_range()) {
      const int twin = this->twin_of(i);
      if (depth[i] > (most >= 0 ? depth[most] : 0.0f) && (twin < 0 || depth[twin] > 0.0f)) {
        most = i;
      }
    }
    if (most < 0) {
      return false;
    }
    Vector<bool> gone(bones_.size(), false);
    const int twin = this->twin_of(most);
    for (const int i : {most, twin}) {
      if (i >= 0) {
        this->join_with_parent(i);
        gone[i] = true;
      }
    }
    this->remove(gone);
    return true;
  }

  /** The parent of bone \a i takes over its length. */
  void join_with_parent(const int i)
  {
    const BoneSpec &lower = bones_[i];
    for (BoneSpec &child : bones_) {
      /* What hung on the joint between the two hangs on the middle of one bone now. */
      child.connect &= child.parent != lower.parent;
    }
    BoneSpec &upper = bones_[lower.parent];
    upper.tail = lower.tail;
    upper.radius_tail = lower.radius_tail;
    upper.joint_tail = lower.joint_tail;
  }

 public:
  /** Limbs without a role that hold nothing. */
  void remove_idle_limbs()
  {
    /* Without a leg or an arm the body plan was not found, and `limb` says nothing: the horns of a
     * box-like bison are limbs, and so are its legs. */
    if (std::none_of(names_.begin(),
                     names_.end(),
                     [](const std::optional<ChainName> &name) {
                       return name && (has_word(*name, "leg") || has_word(*name, "arm"));
                     }))
    {
      return;
    }
    const Vector<int> chain_of = this->limb_chains();
    const int chains_num = chain_of.is_empty() ?
                               0 :
                               1 + *std::max_element(chain_of.begin(), chain_of.end());
    if (chains_num == 0) {
      return;
    }
    Vector<double> distance(chains_num, 0.0), length(chains_num, 0.0);
    Vector<int> count(chains_num, 0);
    Vector<bool> needed(chains_num, false);
    for (const ModelPart &part : parts_) {
      Vector<int> votes(chains_num, 0);
      const Array<std::pair<int, float>> nearest = this->nearest_bones(part.points);
      for (const auto &[bone, d] : nearest) {
        const int chain = bone >= 0 ? chain_of[bone] : -1;
        if (chain >= 0) {
          votes[chain]++;
          count[chain]++;
          distance[chain] += double(d);
        }
      }
      for (const int c : IndexRange(chains_num)) {
        needed[c] = needed[c] || 2 * votes[c] > part.points.size();
      }
    }
    for (const int i : bones_.index_range()) {
      if (chain_of[i] >= 0) {
        length[chain_of[i]] += double(math::distance(bones_[i].head, bones_[i].tail));
      }
    }
    Vector<bool> idle(bones_.size(), false);
    for (const int i : bones_.index_range()) {
      const int c = chain_of[i];
      if (c >= 0) {
        idle[i] = !needed[c] && length[c] * count[c] < double(LIMB_REACH) * distance[c];
      }
    }
    this->only_pairs(idle);
    /* A limb that carries one that stays is needed. */
    for (int i = bones_.size() - 1; i >= 0; i--) {
      if (!idle[i] && bones_[i].parent >= 0) {
        idle[bones_[i].parent] = false;
      }
    }
    this->only_pairs(idle);
    this->remove(idle);
  }

 private:
  Vector<BoneSpec> &bones_;
  const Span<ModelPart> parts_;
  Vector<std::optional<ChainName>> names_;
  Map<std::string, int> index_of_;

  void read_names()
  {
    names_.clear();
    index_of_.clear();
    for (const int i : bones_.index_range()) {
      names_.append(bones_[i].no_deform ? std::nullopt : chain_name(bones_[i].name));
      index_of_.add(bones_[i].name, i);
    }
  }

  /** Is bone \a i the next one of the arm, the leg or the limb its parent belongs to? */
  bool continues_limb(const int i) const
  {
    const int parent = bones_[i].parent;
    if (parent < 0 || !names_[i] || !names_[parent] || !names_[i]->same_chain(*names_[parent])) {
      return false;
    }
    return (has_word(*names_[i], "arm") || has_word(*names_[i], "leg") ||
            has_word(*names_[i], "limb")) &&
           math::distance(bones_[i].head, bones_[parent].tail) <=
               0.01f * math::distance(bones_[parent].head, bones_[parent].tail);
  }

  /** The chain of every bone of a `limb`, -1 for the others. */
  Vector<int> limb_chains() const
  {
    Vector<int> out(bones_.size(), -1);
    Map<std::string, int> number;
    for (const int i : bones_.index_range()) {
      if (names_[i] && has_word(*names_[i], "limb")) {
        out[i] = number.lookup_or_add(names_[i]->stem + names_[i]->side, int(number.size()));
      }
    }
    return out;
  }

  /** The bone of the other side, -1 for none. */
  int twin_of(const int i) const
  {
    std::string twin = bones_[i].name;
    if (!twin.ends_with(".L") && !twin.ends_with(".R")) {
      return -1;
    }
    twin.back() = twin.back() == 'L' ? 'R' : 'L';
    return index_of_.lookup_default(twin, -1);
  }

  /** Clear the flag of a bone whose twin does not have it. */
  void only_pairs(Vector<bool> &flags) const
  {
    const Vector<bool> asked = flags;
    for (const int i : bones_.index_range()) {
      const int twin = this->twin_of(i);
      flags[i] = asked[i] && (twin < 0 || asked[twin]);
    }
  }

  /** The nearest deforming bone of every point and its distance. */
  Array<std::pair<int, float>> nearest_bones(const Span<float3> points) const
  {
    Array<std::pair<int, float>> out(points.size());
    threading::parallel_for(points.index_range(), 256, [&](const IndexRange range) {
      for (const int p : range) {
        std::pair<int, float> best = {-1, std::numeric_limits<float>::max()};
        for (const int i : bones_.index_range()) {
          if (bones_[i].no_deform || bones_[i].face) {
            continue;
          }
          const float d = dist_squared_to_line_segment_v3(
              points[p], bones_[i].head, bones_[i].tail);
          if (d < best.second) {
            best = {i, d};
          }
        }
        out[p] = {best.first, std::sqrt(best.second)};
      }
    });
    return out;
  }

  /** Remove the bones; what hung on one hangs on the bone above it. A chain that lost one is
   * numbered anew. */
  void remove(const Span<bool> gone)
  {
    Set<std::string> shorter;
    for (const int i : bones_.index_range()) {
      if (gone[i]) {
        shorter.add(names_[i]->stem + names_[i]->side);
      }
    }
    Vector<int> new_index(bones_.size(), -1);
    Vector<BoneSpec> kept;
    Map<std::string, int> count;
    for (const int i : bones_.index_range()) {
      int parent = bones_[i].parent;
      while (parent >= 0 && gone[parent]) {
        parent = bones_[parent].parent;
      }
      if (gone[i]) {
        continue;
      }
      BoneSpec bone = bones_[i];
      bone.parent = parent >= 0 ? new_index[parent] : -1;
      if (names_[i] && shorter.contains(names_[i]->stem + names_[i]->side)) {
        const int number = ++count.lookup_or_add(names_[i]->stem + names_[i]->side, 0);
        char digits[16];
        SNPRINTF_UTF8(digits, ".%03d", number);
        bone.name = names_[i]->stem + digits + names_[i]->side;
      }
      new_index[i] = kept.size();
      kept.append(std::move(bone));
    }
    bones_ = std::move(kept);
    this->read_names();
  }
};

}  // namespace

int fit_bones_to_parts(Vector<BoneSpec> &bones, const Span<ModelPart> parts)
{
  const int before = bones.size();
  Fitter fitter(bones, parts);
  fitter.fit_joints_to_stiff_parts();
  fitter.remove_idle_limbs();
  return before - int(bones.size());
}

}  // namespace blender::ed::armature::from_mesh
