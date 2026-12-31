/* SPDX-FileCopyrightText: 2026 Bforartists Authors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * BFA - Armature from Mesh (#7373), models made of many objects (see `from_mesh_join.hh`).
 *
 * An imported character is often dozens of objects. Its parts are analyzed together as one shape
 * and get one armature; no object is joined or changed, each keeps its own vertex groups and
 * Armature modifier.
 *
 * Which objects are parts (Automatic). The costly mistake is to take clothes or a held thing for a
 * body part (a second pair of legs, bones in a sword), the next one to give a vehicle or a piece
 * of furniture a body. So the evidence has to be clear, and it is the shape: `from_mesh_figure.cc`
 * finds a trunk with limbs, whatever the objects are called.
 *
 * Names only help, they are English or missing in most files:
 * - Against: an object named as clothes, a weapon or a detail (hat, sword, eye) is never a part.
 *   One named as the part of a made thing (wheel, seat, wall) rules parts out altogether.
 * - For: two objects or more named as parts of a body are parts without the shape of a figure (a
 *   head on a body, the segments of a worm, a fish with two fins), when they touch each other,
 *   none is worn by another one or lies around it, none is a tiny piece in another one and none
 *   is already the whole body. The one unnamed mesh they hang on (the "Turkey" of two legs) is
 *   the body.
 * - Words that all selected names share are the model's name ("treasure_chest_lid") and count for
 *   nothing.
 * With several separate figures in the selection, the one the active object reaches is taken.
 * Everything else is left to the user: "Selected Objects: Parts".
 *
 * Invariants:
 * - The result does not depend on which object is active (the active one only must belong to the
 *   figure), nor on the order of the selection.
 * - Deterministic: the surface samples are a fixed sequence, no random numbers, no threads.
 */

#include <algorithm>
#include <cctype>
#include <cmath>

#include "BLI_bounds.hh"
#include "BLI_math_vector.hh"
#include "BLI_set.hh"

#include "DNA_mesh_types.h"
#include "DNA_object_types.h"

#include "BKE_deform.hh"
#include "BKE_lib_id.hh"
#include "BKE_mesh.hh"
#include "BKE_object_deform.h"

#include "../meshlaplacian.h"

#include "from_mesh_figure.hh"
#include "from_mesh_join.hh"

namespace blender::ed::armature::from_mesh {

namespace {

/** Parts must be at most this far apart, as a share of the size of all of them. */
constexpr float TOUCH_GAP = 0.04f;
/** A named mesh with this share of its surface on another one is worn by it. In a figure more is
 * asked: half of a ball that is a shoulder or a breast is inside of the chest. */
constexpr float WORN_SHARE = 0.45f, WORN_SHARE_IN_FIGURE = 0.62f;
/** A named mesh is already the whole body, and the others are what it wears, when it has this
 * share of the length and of the surface of all of them, and thin limbs: its surface is less than
 * this many times its length squared (a ball has 3.1, a person 0.7). */
constexpr float WHOLE_BODY_SIZE = 0.9f, WHOLE_BODY_AREA = 0.7f, WHOLE_BODY_SPREAD = 1.5f;
/** A shell lies around another part when this share of its surface is this near it. */
constexpr float WRAP_SHARE = 0.6f;
/** ... as a share of its own size. */
constexpr float WRAP_DISTANCE = 0.06f;
/** A named mesh smaller than this share of the whole, near the middle of a larger one, is a detail
 * that rides on it (an eye), not a part. */
constexpr float TINY_SIZE = 0.03f;
/** More objects than this are a scene: without names that say otherwise nothing is measured. */
constexpr int MAX_MEASURED = 300;

/** Words of a name: split at everything that is not a letter and at "aB", lower case. */
Vector<std::string> words_of(const std::string &name)
{
  Vector<std::string> words;
  std::string word;
  bool lower_before = false;
  for (const char c : name) {
    const bool letter = std::isalpha(uchar(c));
    if (!letter || (lower_before && std::isupper(uchar(c)))) {
      if (!word.empty()) {
        words.append(word);
      }
      word.clear();
    }
    if (letter) {
      word += char(std::tolower(uchar(c)));
    }
    lower_before = letter && std::islower(uchar(c));
  }
  if (!word.empty()) {
    words.append(word);
  }
  return words;
}

/**
 * The words of every candidate without those all of them have: the name of the model, not of a
 * part ("treasure_chest_lid", "hand_drill_crank" are no chest and no hand). Kept when most
 * names would have nothing left ("segment_1", "segment_2"); the one object named like the model
 * itself may be left empty. \a r_shared: they were kept.
 */
Vector<Vector<std::string>> part_words(const Span<PartCandidate> candidates, bool &r_shared)
{
  Vector<Vector<std::string>> words;
  for (const PartCandidate &candidate : candidates) {
    words.append(words_of(candidate.name));
  }
  if (words.size() < 2) {
    return words;
  }
  Vector<std::string> common;
  for (const std::string &word : words[0]) {
    bool in_all = true;
    for (const Vector<std::string> &other : words) {
      in_all &= other.contains(word);
    }
    if (in_all) {
      common.append(word);
    }
  }
  Vector<Vector<std::string>> own = words;
  int emptied = 0;
  for (Vector<std::string> &name : own) {
    name.remove_if([&](const std::string &word) { return common.contains(word); });
    /* A side or a number is nothing ("Cube.L"). */
    bool something = false;
    for (const std::string &word : name) {
      something |= word.size() > 2;
    }
    emptied += something ? 0 : 1;
  }
  r_shared = 2 * emptied > own.size();
  return r_shared ? words : own;
}

bool has_word(const Span<std::string> words, const Span<const char *> list)
{
  for (const std::string &word : words) {
    for (const char *entry : list) {
      /* Also the plural ("legs"). */
      if (word == entry || word == std::string(entry) + "s") {
        return true;
      }
    }
  }
  return false;
}

/** Words that say "a part of a body". */
const char *const BODY_WORDS[] = {
    "head",     "skull",   "neck",   "torso",      "body",       "chest",    "breast",
    "belly",    "abdomen", "waist",  "hip",        "pelvis",     "thorax",   "segment",
    "spine",    "rib",     "arm",    "forearm",    "shoulder",   "clavicle", "scapula",
    "humerus",  "radius",  "ulna",   "elbow",      "wrist",      "hand",     "finger",
    "thumb",    "leg",     "thigh",  "shin",       "calf",       "knee",     "ankle",
    "foot",     "feet",    "toe",    "femur",      "tibia",      "fibula",   "patella",
    "paw",      "hoof",    "hooves", "tail",       "wing",       "jaw",      "mandible",
    "sacral",   "sacrum",  "coccyx", "coccygeal",  "ribcage",    "ripcage",  "sternum",
    "vertebra", "carpal",  "tarsal", "metacarpal", "metatarsal", "phalanx",  "proximal",
    "distal"};

/** Words that say "clothes, a thing, or a detail that rides on the body": never a part. */
const char *const OTHER_WORDS[] = {
    "eye",      "eyelid", "iris",    "sclera",   "brow",     "eyebrow",  "lash",     "eyelash",
    "tooth",    "teeth",  "tongue",  "gum",      "hair",     "beard",    "glasses",  "hat",
    "cap",      "helmet", "crown",   "mask",     "hood",     "cape",     "cloak",    "shirt",
    "jacket",   "coat",   "pants",   "trousers", "skirt",    "dress",    "robe",     "boot",
    "shoe",     "sock",   "glove",   "belt",     "armor",    "armour",   "pad",      "band",
    "strap",    "guard",  "shield",  "sword",    "axe",      "knife",    "bow",      "staff",
    "spear",    "hammer", "gun",     "weapon",   "crossbow", "bag",      "backpack", "scarf",
    "tie",      "cloth",  "clothes", "pauldron", "kneepad",  "gauntlet", "vest",     "wig",
    "mustache", "outfit", "label",   "light",    "lamp"};

/** Words that say "a part of a made thing". They are not used for body parts. */
const char *const THING_WORDS[] = {
    "wheel",  "tire",      "tyre",     "axle",    "bumper",  "windshield", "chassis",  "fuselage",
    "engine", "propeller", "rotor",    "cockpit", "hull",    "mast",       "sail",     "rudder",
    "door",   "window",    "wall",     "roof",    "floor",   "chimney",    "stair",    "drawer",
    "lid",    "seat",      "backrest", "armrest", "cushion", "pillow",     "mattress", "tabletop",
    "table",  "chair",     "sofa",     "couch",   "bed",     "desk",       "shelf"};

/** Is \a a a shell around \a b: not smaller, and most of it just next to \a b. */
bool wraps(const PartSurface &a, const PartSurface &b)
{
  const float reach = WRAP_DISTANCE * a.size;
  if (!a.bvh || !b.bvh || a.size < b.size) {
    return false;
  }
  int near = 0;
  for (const float3 &p : a.samples) {
    near += b.bvh->nearest(p, reach).tri >= 0;
  }
  return near >= WRAP_SHARE * a.samples.size();
}

/** A small mesh within the reach of another one: it sits in it or on it. */
bool is_detail(const int a,
               const Span<int> others,
               const Span<PartSurface> surfaces,
               const float total)
{
  if (surfaces[a].size >= TINY_SIZE * total) {
    return false;
  }
  for (const int b : others) {
    if (b != a && surfaces[b].size > surfaces[a].size &&
        math::distance(surfaces[a].centre, surfaces[b].centre) < 0.5f * surfaces[b].size)
    {
      return true;
    }
  }
  return false;
}

bool wraps_any(const int a, const Span<int> others, const Span<PartSurface> surfaces)
{
  for (const int b : others) {
    if (b != a && wraps(surfaces[a], surfaces[b])) {
      return true;
    }
  }
  return false;
}

/** The groups of \a members that hang together, the largest first. */
Vector<Vector<int>> groups_of(const Span<int> members,
                              const Span<PartSurface> surfaces,
                              const float gap)
{
  Vector<bool> taken(members.size(), false);
  Vector<std::pair<float, Vector<int>>> found;
  for (const int start : members.index_range()) {
    if (taken[start]) {
      continue;
    }
    Vector<int> group = {members[start]};
    taken[start] = true;
    for (int next = 0; next < group.size(); next++) {
      const int a = group[next];
      for (const int k : members.index_range()) {
        if (!taken[k] && parts_touch(surfaces[a], surfaces[members[k]], gap)) {
          taken[k] = true;
          group.append(members[k]);
        }
      }
    }
    float size = 0.0f;
    for (const int i : group) {
      size += surfaces[i].size;
    }
    found.append({size, std::move(group)});
  }
  std::stable_sort(
      found.begin(), found.end(), [](const auto &a, const auto &b) { return a.first > b.first; });
  Vector<Vector<int>> out;
  for (std::pair<float, Vector<int>> &group : found) {
    out.append(std::move(group.second));
  }
  return out;
}

/** Does \a from touch one of \a group, directly or over other selected meshes outside of
 * \a stop (the parts of other figures)? */
bool reaches(const int from,
             const Span<int> group,
             const Span<int> stop,
             const Span<PartSurface> surfaces,
             const float gap)
{
  if (group.contains(from)) {
    return true;
  }
  if (stop.contains(from)) {
    return false;
  }
  Vector<bool> reached(surfaces.size(), false);
  Vector<int> queue = {from};
  reached[from] = true;
  for (int next = 0; next < queue.size(); next++) {
    for (const int i : surfaces.index_range()) {
      if (reached[i] || !parts_touch(surfaces[queue[next]], surfaces[i], gap)) {
        continue;
      }
      if (group.contains(i)) {
        return true;
      }
      reached[i] = true;
      if (!stop.contains(i)) {
        queue.append(i);
      }
    }
  }
  return false;
}

/** How the names of the candidates speak for or against a part, see the top of the file. */
struct NameEvidence {
  Vector<bool> body, other;
  bool made_thing = false;
  /** The words are the ones all names have ("segment_1", "segment_2"). */
  bool shared = false;
};

NameEvidence read_names(const Span<PartCandidate> candidates)
{
  NameEvidence out;
  for (const Vector<std::string> &words : part_words(candidates, out.shared)) {
    const bool other = has_word(words, OTHER_WORDS);
    out.other.append(other);
    out.body.append(!other && has_word(words, BODY_WORDS));
    out.made_thing |= has_word(words, THING_WORDS);
  }
  return out;
}

/** The figure the active mesh is part of or touches. */
Figure figure_of_active(const Span<PartSurface> surfaces, Vector<int> pool, const int active)
{
  /* The parts of figures that were passed over. */
  Vector<int> seen;
  while (true) {
    Figure figure = find_figure(surfaces, pool);
    if (figure.members.is_empty()) {
      return figure;
    }
    seen.extend(figure.members);
    const float gap = TOUCH_GAP * size_of_parts(surfaces, figure.members);
    if (active < 0 || reaches(active, figure.members, seen, surfaces, gap)) {
      return figure;
    }
    pool.remove_if([&](const int i) { return figure.members.contains(i); });
  }
}

/** Is \a a a garment on one of the other meshes ("Head_3" is a cap, "Body_pauldron" a pad)? */
bool is_worn(const int a, const Span<PartSurface> surfaces, const float gap, const float share)
{
  for (const int b : surfaces.index_range()) {
    if (b != a && surfaces[b].size > surfaces[a].size &&
        parts_touch(surfaces[a], surfaces[b], gap) &&
        worn_share(surfaces[a], surfaces[b]) >= share)
    {
      return true;
    }
  }
  return false;
}

/** Is one of the \a members the whole body? */
bool has_whole_body(const Span<int> members, const Span<PartSurface> surfaces)
{
  const float size = size_of_parts(surfaces, members);
  float area = 0.0f;
  for (const int i : members) {
    area += surfaces[i].area;
  }
  return std::any_of(members.begin(), members.end(), [&](const int i) {
    const PartSurface &s = surfaces[i];
    return s.size > WHOLE_BODY_SIZE * size && s.area > WHOLE_BODY_AREA * area &&
           s.area < WHOLE_BODY_SPREAD * s.size * s.size;
  });
}

/** The meshes named as parts of a body that are no shell, no garment and no detail, and the one
 * unnamed mesh they hang on. */
Vector<int> named_parts(const Span<PartSurface> surfaces,
                        const NameEvidence &names,
                        const Span<int> wanted,
                        const float gap,
                        const float worn)
{
  const float total = size_of_parts(surfaces, wanted);
  Vector<int> members;
  float largest = 0.0f;
  for (const int i : wanted) {
    if (!is_detail(i, wanted, surfaces, total) && !wraps_any(i, wanted, surfaces) &&
        !is_worn(i, surfaces, gap, worn))
    {
      members.append(i);
      largest = std::max(largest, surfaces[i].size);
    }
  }
  int core = -1;
  for (const int i : surfaces.index_range()) {
    if (names.body[i] || names.other[i] || !surfaces[i].bvh || surfaces[i].size < largest ||
        (core >= 0 && surfaces[i].size <= surfaces[core].size))
    {
      continue;
    }
    int touched = 0;
    for (const int m : members) {
      touched += parts_touch(surfaces[i], surfaces[m], gap);
    }
    if (touched >= 2 && !wraps_any(i, members, surfaces)) {
      core = i;
    }
  }
  if (core >= 0) {
    members.append(core);
  }
  return members;
}

}  // namespace

Vector<int> part_order(const Span<PartCandidate> candidates, const Span<int> members)
{
  /* The surface and not the box, which changes when the model is turned. */
  Vector<float> size(candidates.size(), 0.0f);
  for (const int i : members) {
    const FollowShape &shape = *candidates[i].shape;
    double area = 0.0;
    for (const int3 &t : shape.tris) {
      area += math::length(math::cross(shape.points[t.y] - shape.points[t.x],
                                       shape.points[t.z] - shape.points[t.x]));
    }
    size[i] = float(area);
  }
  Vector<int> order(members);
  std::sort(order.begin(), order.end(), [&](const int a, const int b) {
    return candidates[a].name < candidates[b].name;
  });
  int main = 0;
  for (const int i : order.index_range()) {
    /* Twins (two legs) differ by rounding noise only: the first name wins. */
    if (size[order[i]] > 1.0001f * size[order[main]]) {
      main = i;
    }
  }
  if (!order.is_empty()) {
    const int first = order[main];
    order.remove(main);
    order.prepend(first);
  }
  return order;
}

Vector<int> find_body_parts(const Span<PartCandidate> candidates, const int active)
{
  constexpr int FEWEST_NAMED = 2;
  const NameEvidence names = read_names(candidates);
  const bool enough_names = std::count(names.body.begin(), names.body.end(), true) >= FEWEST_NAMED;
  /* Nothing is measured when it cannot decide anything. */
  if (names.made_thing || (candidates.size() > MAX_MEASURED && !enough_names)) {
    return {};
  }

  Vector<const FollowShape *> shapes;
  for (const PartCandidate &candidate : candidates) {
    shapes.append(candidate.shape);
  }
  const Vector<PartSurface> surfaces = measure_parts(shapes);
  Vector<int> pool, wanted;
  for (const int i : surfaces.index_range()) {
    if (surfaces[i].bvh && !names.other[i]) {
      pool.append(i);
    }
  }
  /* The same order whichever object is active; the names only decide between equals. */
  std::sort(pool.begin(), pool.end(), [&](const int a, const int b) {
    return surfaces[a].area != surfaces[b].area ? surfaces[a].area > surfaces[b].area :
                                                  candidates[a].name < candidates[b].name;
  });
  for (const int i : pool) {
    if (names.body[i]) {
      wanted.append(i);
    }
  }
  const Figure figure = figure_of_active(surfaces, pool, active);
  if (figure.made_thing) {
    return {};
  }

  Vector<int> members = figure.members;
  float gap = TOUCH_GAP * size_of_parts(surfaces, members);
  int fewest = 2;
  if (enough_names && members.is_empty()) {
    gap = TOUCH_GAP * size_of_parts(surfaces, wanted);
    members = named_parts(surfaces, names, wanted, gap, WORN_SHARE);
    if (has_whole_body(members, surfaces)) {
      return {};
    }
    /* A word that all of them have says something of the whole only (two of four "wings"). */
    fewest = names.shared ? int(candidates.size()) : fewest;
  }
  else if (enough_names) {
    for (const int i : named_parts(surfaces, names, wanted, gap, WORN_SHARE_IN_FIGURE)) {
      members.append_non_duplicates(i);
    }
  }
  /* Of several figures (two characters) the one the user clicked, else none. The active mesh may
   * reach its figure over other selected meshes (a button on a cape on a torso). */
  for (const Vector<int> &group : groups_of(members, surfaces, gap)) {
    if (group.size() >= fewest && (active < 0 || reaches(active, group, members, surfaces, gap))) {
      return part_order(candidates, group);
    }
  }
  return {};
}

std::optional<VertexWeights> heat_weights_of_parts(const GatheredMesh &gathered,
                                                   const RigResult &rig,
                                                   const Span<bool> left_out)
{
  /* The vertices that are solved: all, or those an object that is not left out has a share in. */
  const int all_num = gathered.positions.size();
  Vector<bool> wanted(all_num, left_out.is_empty());
  for (const int object : left_out.index_range()) {
    if (!left_out[object]) {
      const IndexRange sources = IndexRange::from_begin_end(gathered.source_offsets[object],
                                                            gathered.source_offsets[object + 1]);
      for (const int i : gathered.source_to_analysis.as_span().slice(sources)) {
        wanted[i] = true;
      }
    }
  }
  Vector<int> vertices, index_of(all_num, -1);
  for (const int i : IndexRange(all_num)) {
    if (wanted[i]) {
      index_of[i] = vertices.size();
      vertices.append(i);
    }
  }
  Vector<int3> tris;
  for (const int3 &tri : gathered.tris) {
    if (wanted[tri.x] && wanted[tri.y] && wanted[tri.z]) {
      tris.append(int3(index_of[tri.x], index_of[tri.y], index_of[tri.z]));
    }
  }
  const int verts_num = vertices.size();
  if (verts_num == 0 || tris.is_empty()) {
    return std::nullopt;
  }
  Array<float3> world(verts_num);
  for (const int i : IndexRange(verts_num)) {
    world[i] = gathered.frame.point_to_world(gathered.positions[vertices[i]]);
  }
  /* As #HeatNearOrigin of the single mesh: far from the origin the solver's rays fail, and a
   * small mesh has triangles it takes for empty. */
  const Bounds<float3> box = *bounds::min_max(world.as_span());
  const float size = math::length(box.size());
  float3 offset(0.0f);
  if (math::length(box.center()) > size) {
    offset = float3(box.center().x, box.center().y, box.min.z);
  }

  auto solve = [&](const float scale) -> std::optional<VertexWeights> {
    Mesh *mesh = BKE_mesh_new_nomain(verts_num, 0, tris.size(), tris.size() * 3);
    Array<float3> verts(verts_num);
    for (const int i : IndexRange(verts_num)) {
      verts[i] = (world[i] - offset) * scale;
    }
    mesh->vert_positions_for_write().copy_from(verts);
    MutableSpan<int> face_offsets = mesh->face_offsets_for_write();
    MutableSpan<int> corner_verts = mesh->corner_verts_for_write();
    for (const int f : tris.index_range()) {
      face_offsets[f] = 3 * f;
      for (int k = 0; k < 3; k++) {
        corner_verts[3 * f + k] = tris[f][k];
      }
    }
    bke::mesh_calc_edges(*mesh, false, false);
    Object *ob = BKE_id_new_nomain<Object>("AfmParts");
    ob->type = OB_MESH;
    ob->data = &mesh->id;

    Vector<bDeformGroup *> groups;
    Vector<int> bone_of_group;
    Vector<float3> roots, tips;
    for (const int b : rig.bones.index_range()) {
      const BoneSpec &bone = rig.bones[b];
      if (bone.no_deform || bone.face) {
        continue;
      }
      groups.append(BKE_object_defgroup_add_name(ob, bone.name.c_str()));
      bone_of_group.append(b);
      roots.append((bone.head - offset) * scale);
      tips.append((bone.tail - offset) * scale);
    }
    Array<bool> selected(groups.size(), true);
    std::optional<VertexWeights> out;
    const char *error = nullptr;
    if (!groups.is_empty() && BKE_object_defgroup_data_create(&mesh->id) != nullptr) {
      heat_bone_weighting(ob,
                          mesh,
                          reinterpret_cast<float (*)[3]>(verts.data()),
                          int(groups.size()),
                          groups.data(),
                          nullptr,
                          reinterpret_cast<float (*)[3]>(roots.data()),
                          reinterpret_cast<float (*)[3]>(tips.data()),
                          selected.data(),
                          &error);
      const Span<MDeformVert> solved = mesh->deform_verts();
      if (error == nullptr && solved.size() == verts_num) {
        out.emplace();
        out->bone = Array<int4>(all_num, int4(-1));
        out->weight = Array<float4>(all_num, float4(0.0f));
        for (const int i : IndexRange(verts_num)) {
          Vector<std::pair<float, int>> influences;
          for (const MDeformWeight &dw : Span(solved[i].dw, solved[i].totweight)) {
            if (dw.weight > 0.0f && int(dw.def_nr) < bone_of_group.size()) {
              influences.append({-dw.weight, bone_of_group[dw.def_nr]});
            }
          }
          std::sort(influences.begin(), influences.end());
          const int count = std::min<int>(influences.size(), MAX_INFLUENCES);
          float sum = 0.0f;
          for (const int k : IndexRange(count)) {
            sum -= influences[k].first;
          }
          if (!(sum > 1e-6f)) {
            /* As for a single mesh: a loose piece the heat did not reach means Smooth weights for
             * all. They depend on the place only, so pieces that touch stay together. */
            out.reset();
            break;
          }
          for (const int k : IndexRange(count)) {
            out->bone[vertices[i]][k] = influences[k].second;
            out->weight[vertices[i]][k] = -influences[k].first / sum;
          }
        }
      }
    }
    BKE_id_free(nullptr, ob);
    BKE_id_free(nullptr, mesh);
    return out;
  };

  std::optional<VertexWeights> weights = solve(1.0f);
  if (!weights && size > 0.0f && size < 1.0f) {
    weights = solve(10.0f / size);
  }
  return weights;
}

}  // namespace blender::ed::armature::from_mesh
