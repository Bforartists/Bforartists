/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373), polish round 13: a bone much longer than the others of its rig
 * (a tail, a long neck or spine in one piece) is divided evenly at Medium and High detail. Only
 * Low keeps the large long bones.
 *
 * Invariants and limits:
 * - Never divided: the root, the bones of recognized parts (hands, feet, fingers, toes, jaw,
 *   clavicles, head, neck), and every bone of an arm or leg that ends in a hand or foot (those
 *   have their elbow or knee rule), recognized or not: see #limbs_without_part. Rigid pieces and
 *   Blocks have their own analysis and do not get here.
 * - A new joint goes to the middle of the cross section of the mesh at that place when this is
 *   close by, else it stays on the straight bone.
 * - In a symmetric rig the .R bones get the mirror image of the .L joints.
 * - The division never takes the rig over Max Bones: the longest bones are divided first.
 */

#include <algorithm>
#include <cmath>
#include <optional>

#include "BLI_map.hh"
#include "BLI_math_vector.hh"
#include "BLI_set.hh"

#include "from_mesh_parts.hh"
#include "from_mesh_section.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/* A bone is long when it is both longer than this many median bones of its rig ... */
constexpr float LONG_BONE_MEDIAN = 2.2f;
/* ... and longer than this share of the box diagonal. Test meshes at Medium: the longest bone of a
 * rig is 0.19 of the diagonal in the median case and 0.24 at three quarters, a shin about 0.18. */
constexpr float LONG_BONE_SIZE = 0.2f;
/* ... and, in a chain of three bones or more, longer than this many median bones of its chain:
 * equally long bones are a chain that is divided already (a digitigrade leg of five bones over
 * tiny toes would become ten). */
constexpr float LONG_BONE_CHAIN = 1.3f;
/** No bone is divided into more than this many. */
constexpr int LONG_BONE_MAX_PARTS = 4;
/* An arm or a leg whose hand or foot was not recognized: thigh and shin, upper arm and forearm
 * stay whole. Own values, checked on the test units. */
/** This many chains leave the end of the limb: fingers or toes ... */
constexpr int FINGERS_MIN = 3;
/** ... from its last part (share of its length), each shorter than this share of the limb. */
constexpr float FINGERS_FROM = 0.7f, FINGER_LENGTH_MAX = 0.8f;
/** A limb of this many bones and more has its elbow. */
constexpr int JOINTED_ARM = 3;
/** Two chains that both come down to the lowest point of the mesh (within this share of the
 * diagonal) from at least this high are a pair of legs, when the higher one is at most this many
 * times as high as the other. */
constexpr float LEG_ON_GROUND = 0.06f, LEG_RISE_MIN = 0.3f, LEG_PAIR = 1.4f;
/** A new joint leaves the straight line by at most this share of the diagonal (farther away the
 * cross section belongs to another part of the shape). */
constexpr float CENTRE_MOVE_MAX = 0.05f;
/** A joint this close to the surface counts as inside (an open sheet has no inside), as in the
 * Blob pass. */
constexpr float ON_SURFACE = 0.002f;

/** A bone name taken apart: `limb.A.003.L` is base `limb.A`, number 3, side `L`. */
struct NameParts {
  std::string base;
  int number = 0;
  char side = 0;
};

static NameParts name_parts(const std::string &name)
{
  NameParts out;
  out.base = name;
  const int64_t size = out.base.size();
  if (size > 2 && out.base[size - 2] == '.' && (out.base.back() == 'L' || out.base.back() == 'R'))
  {
    out.side = out.base.back();
    out.base.resize(size - 2);
  }
  const size_t dot = out.base.rfind('.');
  if (dot != std::string::npos && out.base.size() - dot == 4 &&
      std::all_of(out.base.begin() + dot + 1,
                  out.base.end(),
                  [](const char c) { return c >= '0' && c <= '9'; }))
  {
    out.number = std::stoi(out.base.substr(dot + 1));
    out.base.resize(dot);
  }
  return out;
}

/** The name without the letter of a separate piece in front (`A.spine` is `spine`). */
static std::string without_piece_prefix(const std::string &base)
{
  size_t i = 0;
  while (i < base.size() && base[i] >= 'A' && base[i] <= 'Z') {
    i++;
  }
  return i > 0 && i < base.size() && base[i] == '.' ? base.substr(i + 1) : base;
}

static bool starts_with_any(const std::string &name, std::initializer_list<const char *> prefixes)
{
  return std::any_of(prefixes.begin(), prefixes.end(), [&](const char *prefix) {
    return name.rfind(prefix, 0) == 0;
  });
}

static bool is_finger_name(const std::string &name)
{
  return starts_with_any(name, {"palm", "thumb", "f_", "toe"});
}

/** One named chain of the rig, its bones in order. */
struct ChainInfo {
  Vector<int> bones;
  float length = 0.0f;
};

/**
 * The chains that are an arm or a leg although no hand or foot was recognized at their end:
 * fingers or toes leave the end, or two of them stand on the ground.
 */
static Set<std::string> limbs_without_part(const PartsContext &ctx,
                                           const Vector<BoneSpec> &bones,
                                           const Map<std::string, ChainInfo> &chains,
                                           Span<std::string> key)
{
  Set<std::string> out;
  /* A chain in the middle of a symmetric shape is a neck, a back or a tail, also when ears, eyes
   * and a jaw leave its end. */
  auto in_the_middle = [&](const std::string &chain) {
    return ctx.symmetric && chain.back() == '|';
  };
  /* How far along its chain every bone ends. */
  Vector<float> along(bones.size(), 0.0f);
  for (const ChainInfo &chain : chains.values()) {
    float sum = 0.0f;
    for (const int i : chain.bones) {
      sum += math::distance(bones[i].head, bones[i].tail);
      along[i] = sum;
    }
  }
  Map<std::string, int> fingers;
  for (const ChainInfo &chain : chains.values()) {
    const int parent = bones[chain.bones.first()].parent;
    if (parent < 0) {
      continue;
    }
    const ChainInfo *limb = chains.lookup_ptr(key[parent]);
    if (limb && along[parent] >= FINGERS_FROM * limb->length &&
        chain.length <= FINGER_LENGTH_MAX * limb->length)
    {
      fingers.lookup_or_add(key[parent], 0)++;
    }
  }
  for (const auto item : fingers.items()) {
    if (item.value >= FINGERS_MIN && !in_the_middle(item.key) &&
        chains.lookup(item.key).bones.size() >= JOINTED_ARM)
    {
      out.add(item.key);
    }
  }

  float ground = ctx.positions.is_empty() ? 0.0f : ctx.positions[0].z;
  for (const float3 &p : ctx.positions) {
    ground = std::min(ground, p.z);
  }
  Vector<std::pair<float, std::string>> legs;
  for (const auto item : chains.items()) {
    const float top = bones[item.value.bones.first()].head.z - ground;
    const float end = bones[item.value.bones.last()].tail.z - ground;
    if (item.value.bones.size() > 1 && !in_the_middle(item.key) &&
        end < LEG_ON_GROUND * ctx.diagonal && top > LEG_RISE_MIN * ctx.diagonal)
    {
      legs.append({top, item.key});
    }
  }
  if (legs.size() == 2 &&
      std::max(legs[0].first, legs[1].first) <= LEG_PAIR * std::min(legs[0].first, legs[1].first))
  {
    out.add(legs[0].second);
    out.add(legs[1].second);
  }
  return out;
}

}  // namespace

bool is_digit_bone(const std::string &name)
{
  return is_finger_name(without_piece_prefix(name));
}

void split_long_bones(const PartsContext &ctx,
                      const SurfaceBVH &bvh,
                      Vector<BoneSpec> &bones,
                      JointIds &joints,
                      const int max_bones)
{
  const int n = bones.size();
  Vector<NameParts> names(n);
  Vector<float> lengths;
  for (const int i : bones.index_range()) {
    names[i] = name_parts(bones[i].name);
    if (!bones[i].no_deform && !is_finger_name(without_piece_prefix(names[i].base))) {
      lengths.append(math::distance(bones[i].head, bones[i].tail));
    }
  }
  if (lengths.size() < 2) {
    return;
  }
  std::sort(lengths.begin(), lengths.end());
  const int64_t m = lengths.size();
  const float median = m % 2 ? lengths[m / 2] : 0.5f * (lengths[m / 2 - 1] + lengths[m / 2]);
  const float limit = std::max(LONG_BONE_MEDIAN * median, LONG_BONE_SIZE * ctx.diagonal);

  /* The arms and legs: every bone of the chain that carries a hand or a foot. */
  auto key_of = [&](const int i) {
    return names[i].side ? names[i].base + "|" + names[i].side : names[i].base + "|";
  };
  Map<std::string, int> limbs;
  for (const int i : bones.index_range()) {
    const int p = bones[i].parent;
    if (p >= 0 && starts_with_any(without_piece_prefix(names[i].base), {"hand", "foot"})) {
      limbs.add(key_of(p), 1);
    }
  }
  Map<std::string, int> index_of_name;
  for (const int i : bones.index_range()) {
    index_of_name.add(bones[i].name, i);
  }
  auto twin_of = [&](const int i) {
    std::string name = bones[i].name;
    if (!ctx.symmetric || names[i].side == 0) {
      return -1;
    }
    name.back() = names[i].side == 'L' ? 'R' : 'L';
    return index_of_name.lookup_default(name, -1);
  };

  /* Arms and legs that have no recognized hand or foot. */
  Vector<std::string> keys;
  Map<std::string, ChainInfo> chains;
  for (const int i : bones.index_range()) {
    keys.append(key_of(i));
    if (!bones[i].no_deform) {
      ChainInfo &chain = chains.lookup_or_add_default(keys[i]);
      chain.bones.append(i);
      chain.length += math::distance(bones[i].head, bones[i].tail);
    }
  }
  const Set<std::string> plain_limbs = limbs_without_part(ctx, bones, chains, keys);

  auto stands_out = [&](const int i) {
    Vector<float> chain;
    for (const int k : chains.lookup(keys[i]).bones) {
      chain.append(math::distance(bones[k].head, bones[k].tail));
    }
    if (chain.size() < 3) {
      return true;
    }
    std::sort(chain.begin(), chain.end());
    const int64_t c = chain.size();
    const float typical = c % 2 ? chain[c / 2] : 0.5f * (chain[c / 2 - 1] + chain[c / 2]);
    return math::distance(bones[i].head, bones[i].tail) > LONG_BONE_CHAIN * typical;
  };

  /* The new joints of one bone divided into `count`, from the head to the tail. Nothing when one
   * of them would not be inside the mesh (a bone across a gap): such a bone stays whole. */
  auto inner_joints = [&](const int i, const int count) -> std::optional<Vector<float3>> {
    const BoneSpec &b = bones[i];
    const float3 axis = math::normalize(b.tail - b.head);
    const bool on_plane = ctx.symmetric && names[i].side == 0 &&
                          std::abs(b.head.x - b.tail.x) <= TWIN_BONE_FLOOR * ctx.diagonal;
    Vector<float3> points;
    for (int k = 1; k < count; k++) {
      const float3 p = math::interpolate(b.head, b.tail, float(k) / float(count));
      const Section section = section_mesh(ctx.positions, ctx.tris, p, axis);
      const std::optional<int> loop = section.loop_at(p, p);
      float3 centre = p;
      bool centred = false;
      if (loop) {
        centre = section.loops[*loop].centroid;
        if (on_plane) {
          centre.x = p.x;
        }
        centred = section.contains(section.loops[*loop], centre) &&
                  math::distance(p, centre) <= CENTRE_MOVE_MAX * ctx.diagonal;
      }
      if (centred) {
        points.append(centre);
      }
      else if ((loop && section.contains(section.loops[*loop], p)) ||
               bvh.nearest(p).distance <= ON_SURFACE * ctx.diagonal)
      {
        points.append(p);
      }
      else {
        return std::nullopt;
      }
    }
    return points;
  };

  Vector<int> parts(n, 1);
  Vector<Vector<float3>> points(n);
  Vector<int> order;
  for (const int i : bones.index_range()) {
    const BoneSpec &b = bones[i];
    const std::string name = without_piece_prefix(names[i].base);
    if (b.no_deform || names[i].number == 0 || limbs.contains(keys[i]) ||
        plain_limbs.contains(keys[i]) || is_finger_name(name) ||
        starts_with_any(name, {"hand", "foot", "jaw", "shoulder", "head", "neck", "arm", "leg"}) ||
        math::distance(b.head, b.tail) <= limit || !stands_out(i))
    {
      continue;
    }
    order.append(i);
  }
  std::stable_sort(order.begin(), order.end(), [&](const int a, const int b) {
    return math::distance(bones[a].head, bones[a].tail) >
           math::distance(bones[b].head, bones[b].tail);
  });
  int total = n;
  for (int i : order) {
    int twin = twin_of(i);
    if (twin >= 0 && names[i].side == 'R') {
      std::swap(i, twin);
    }
    if (parts[i] > 1) {
      continue; /* Done with its twin. */
    }
    int count = std::min(int(std::ceil(math::distance(bones[i].head, bones[i].tail) / limit)),
                         LONG_BONE_MAX_PARTS);
    const int pair = twin >= 0 ? 2 : 1;
    if (max_bones > 0) {
      count = std::min(count, 1 + std::max(max_bones - total, 0) / pair);
    }
    if (count < 2) {
      continue;
    }
    std::optional<Vector<float3>> found = inner_joints(i, count);
    if (!found) {
      continue;
    }
    parts[i] = count;
    points[i] = std::move(*found);
    if (twin >= 0) {
      parts[twin] = count;
      for (const float3 &p : points[i]) {
        points[twin].append(float3(2.0f * ctx.x0 - p.x, p.y, p.z));
      }
    }
    total += (count - 1) * pair;
  }
  if (total == n) {
    return;
  }

  /* The new list: a divided bone becomes a connected chain, its children hang on the last part. */
  Vector<BoneSpec> out;
  Vector<NameParts> out_names;
  Vector<int> last_of(n, -1);
  int new_joint = 0;
  for (const int i : bones.index_range()) {
    const BoneSpec &source = bones[i];
    for (int k = 0; k < parts[i]; k++) {
      BoneSpec b = source;
      const float from = float(k) / float(parts[i]);
      const float to = float(k + 1) / float(parts[i]);
      b.radius_head = math::interpolate(source.radius_head, source.radius_tail, from);
      b.radius_tail = math::interpolate(source.radius_head, source.radius_tail, to);
      if (k > 0) {
        b.head = points[i][k - 1];
        b.weight_radius_head = b.radius_head;
        b.parent = int(out.size()) - 1;
        b.connect = true;
        b.joint_head = out.last().joint_tail;
      }
      else {
        b.parent = source.parent >= 0 ? last_of[source.parent] : -1;
      }
      if (k + 1 < parts[i]) {
        b.tail = points[i][k];
        b.joint_tail = joints
                           .emplace(std::array<int, 4>{-1, 4, new_joint++, 0}, int(joints.size()))
                           .first->second;
      }
      out.append(std::move(b));
      out_names.append(names[i]);
    }
    last_of[i] = int(out.size()) - 1;
  }
  /* The bones of a divided chain are numbered again, in their order. */
  Map<std::string, int> next_number;
  for (const int i : out.index_range()) {
    const NameParts &name = out_names[i];
    if (name.number == 0) {
      continue;
    }
    const std::string key = name.base + "|" + name.side;
    const int number = next_number.lookup_default(key, name.number);
    next_number.add_overwrite(key, number + 1);
    char digits[16];
    std::snprintf(digits, sizeof(digits), ".%03d", number);
    out[i].name = name.base + digits + (name.side ? std::string(".") + name.side : std::string());
  }
  bones = std::move(out);
}

}  // namespace blender::ed::armature::from_mesh
