/* SPDX-FileCopyrightText: 2026 Bforartists Contributors
 *
 * SPDX-License-Identifier: GPL-2.0-or-later */

/** \file
 * \ingroup edarmature
 *
 * Puppet pose tool (BFA), slice 2a (#7368): the skin table and the pick under the mouse.
 *
 * Part 2b-1 adds to the table the hand clusters (#PuppetCluster, from the shape of the deform-bone
 * tree) and to the pick the skin point (the vertex the control scan is read at), and starts the
 * control scan (`puppet_scan.cc`) from the pick. The skin table is the input of the scan (which
 * vertices belong to a hand), so the scan is only started once the table exists.
 *
 * What a "section" is: one deforming bone that owns vertices through a vertex group of the same
 * name (Rigify: the DEF- bones). Controls, face and fingers are not mapped here: that is part 2b.
 *
 * The table is built from the EVALUATED mesh's deform weights, so a modifier after the Armature
 * modifier (Subdivision Surface, ...) is handled when the evaluated mesh still carries them. The
 * group names come from the same evaluated mesh (the weight indices refer to ITS group list, which
 * a modifier such as Geometry Nodes or Data Transfer may have changed).
 *
 * Storage: a static map keyed by the `session_uid` of the armature object. Only names, indices and
 * numbers are kept, no pointers into Blender data, so undo (which replaces the data) cannot leave
 * a dangling pointer. The table is rebuilt when its fingerprint changes. The fingerprint hashes
 * what the table is made of: per mesh the vertex count, the vertex group names, which of them are
 * deform bones, the modifier stack and every deform weight. Hashing the weights is the part that
 * scales with the mesh, and it is what makes weight painting show up without any notifier. So it
 * only runs when the evaluation produced something new: per mesh a #PuppetMeshStamp (depsgraph,
 * evaluated mesh, geometry update count) is compared first, and while all stamps match (the normal
 * mouse move) the stored table is reused without touching the weights. Invariant: every edit that
 * can change a weight, a group or a bone flag re-evaluates the mesh object and bumps the stamp.
 */

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>

#include "MEM_guardedalloc.h"

#include "BLI_kdopbvh.hh"
#include "BLI_listbase.hh"
#include "BLI_map.hh"
#include "BLI_math_geom.hh"
#include "BLI_math_matrix.hh"
#include "BLI_math_vector.hh"
#include "BLI_time.hh"

#include "DNA_armature_types.h"
#include "DNA_mesh_types.h"
#include "DNA_meshdata_types.h"
#include "DNA_modifier_types.h"
#include "DNA_object_types.h"
#include "DNA_scene_types.h"
#include "DNA_screen_types.h"
#include "DNA_view3d_types.h"

#include "BKE_armature.hh"
#include "BKE_bvhutils.hh"
#include "BKE_callbacks.hh"
#include "BKE_context.hh"
#include "BKE_deform.hh"
#include "BKE_layer.hh"
#include "BKE_object.hh"
#include "BKE_object_types.hh"

#include "DEG_depsgraph.hh"
#include "DEG_depsgraph_query.hh"

#include "ED_view3d.hh"

#include "puppet_hud.hh" /* BFA - feedback panels (#7368) */
#include "puppet_pick.hh"
#include "puppet_scan.hh"

namespace blender {

/* -------------------------------------------------------------------- */
/** \name Runtime Storage
 * \{ */

/** Armatures kept: the least recently used one goes first (same number as the prototype). */
static constexpr int PUPPET_SKIN_CACHE_MAX = 4;

/** Sections whose combined weight at the hit is below this are not picked (same as the prototype).
 */
static constexpr float PUPPET_PICK_MIN_WEIGHT = 0.05f;

struct PuppetStorage {
  Map<uint, PuppetSkin> skins;
  PuppetHover hover;
  uint64_t use_counter = 0;
  uint64_t version_counter = 0;
};

/* Created on first use and freed by #puppet_pick_exit: nothing is left when Blender exits (the
 * memory leak check at exit stays quiet). */
static PuppetStorage *g_storage = nullptr;

static PuppetStorage &storage()
{
  if (g_storage == nullptr) {
    g_storage = MEM_new<PuppetStorage>(__func__);
  }
  return *g_storage;
}

PuppetHover &puppet_hover()
{
  return storage().hover;
}

void puppet_hover_clear()
{
  /* Unlike #puppet_hover this never creates the storage: it runs from the gizmo group free
   * callback, which can come after #puppet_pick_exit. */
  if (g_storage != nullptr) {
    g_storage->hover = PuppetHover();
  }
}

bool puppet_debug_enabled()
{
  static const bool enabled = (std::getenv("BFA_PUPPET_DEBUG") != nullptr);
  return enabled;
}

void puppet_pick_free_all()
{
  PuppetStorage &s = storage();
  s.skins.clear();
  s.hover = PuppetHover();
  /* Part 2b-1: the control scans and the cache go with the skin tables. */
  puppet_scan_free_all();
  puppet_hud_free_all(); /* BFA - the feedback panels and their cursor overlay (#7368) */
}

void puppet_pick_exit()
{
  MEM_delete(g_storage);
  g_storage = nullptr;
  puppet_scan_free_all();
  puppet_hud_free_all(); /* BFA - the feedback panels and their cursor overlay (#7368) */
}

static bCallbackFuncStore puppet_cb_load_pre = {};
static bCallbackFuncStore puppet_cb_undo_post = {};
static bCallbackFuncStore puppet_cb_redo_post = {};
static bool puppet_cb_registered = false;

static void puppet_cb_free_all(Main * /*bmain*/,
                               PointerRNA ** /*pointers*/,
                               int /*pointers_num*/,
                               void * /*arg*/)
{
  /* A file load replaces every object: the tables are of no use any more. */
  puppet_pick_free_all();
}

static void puppet_cb_clear_hover(Main * /*bmain*/,
                                  PointerRNA ** /*pointers*/,
                                  int /*pointers_num*/,
                                  void * /*arg*/)
{
  /* Undo and redo swap the data of the objects. The tables are only names and numbers and are
   * checked by their fingerprint on the next pick, but the hovered section may not exist any more:
   * the next mouse move finds it again. */
  storage().hover = PuppetHover();
  /* An undo that killed a running scan looks like the user pressing stop: let it start again. */
  puppet_scan_clear_cancelled();
}

void puppet_pick_callbacks_register()
{
  if (puppet_cb_registered) {
    return;
  }
  puppet_cb_registered = true;
  puppet_cb_load_pre.func = puppet_cb_free_all;
  puppet_cb_load_pre.alloc = false;
  BKE_callback_add(&puppet_cb_load_pre, BKE_CB_EVT_LOAD_PRE);
  puppet_cb_undo_post.func = puppet_cb_clear_hover;
  puppet_cb_undo_post.alloc = false;
  BKE_callback_add(&puppet_cb_undo_post, BKE_CB_EVT_UNDO_POST);
  puppet_cb_redo_post.func = puppet_cb_clear_hover;
  puppet_cb_redo_post.alloc = false;
  BKE_callback_add(&puppet_cb_redo_post, BKE_CB_EVT_REDO_POST);
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Table
 * \{ */

float PuppetSkinMesh::weight_at(const int v, const int section) const
{
  for (int i = offsets[v]; i < offsets[v + 1]; i++) {
    if (sections[i] == section) {
      return weights[i];
    }
  }
  return 0.0f;
}

Object *puppet_active_pose_armature(const bContext *C)
{
  Object *ob = CTX_data_active_object(C);
  if (ob == nullptr || ob->type != OB_ARMATURE || (ob->mode & OB_MODE_POSE) == 0) {
    return nullptr;
  }
  return ob;
}

Vector<PuppetRigMesh> puppet_rig_meshes(Depsgraph *depsgraph, const View3D *v3d, Object *ob_arm)
{
  Vector<PuppetRigMesh> result;
  DEGObjectIterSettings settings = {nullptr};
  settings.depsgraph = depsgraph;
  settings.flags = DEG_ITER_OBJECT_FLAG_LINKED_DIRECTLY | DEG_ITER_OBJECT_FLAG_VISIBLE;
  DEG_OBJECT_ITER_BEGIN (&settings, ob_eval) {
    if (ob_eval->type != OB_MESH) {
      continue;
    }
    bool deformed_by_rig = false;
    for (ModifierData &md : ob_eval->modifiers) {
      if (md.type != eModifierType_Armature || (md.mode & eModifierMode_Realtime) == 0) {
        continue;
      }
      const ArmatureModifierData *amd = reinterpret_cast<const ArmatureModifierData *>(&md);
      /* Envelope-only deformation has no weights to read. */
      if (amd->object != nullptr && DEG_get_original(amd->object) == ob_arm &&
          (amd->deformflag & ARM_DEF_VGROUP))
      {
        deformed_by_rig = true;
        break;
      }
    }
    if (!deformed_by_rig) {
      continue;
    }
    if (v3d != nullptr && !BKE_object_is_visible_in_viewport(v3d, ob_eval)) {
      continue;
    }
    const Mesh *mesh_eval = BKE_object_get_evaluated_mesh(ob_eval);
    if (mesh_eval == nullptr || mesh_eval->verts_num == 0) {
      continue;
    }
    PuppetMeshStamp stamp;
    stamp.depsgraph = depsgraph;
    stamp.mesh = mesh_eval;
    stamp.update = ob_eval->runtime->last_update_geometry;
    result.append({ob_eval, mesh_eval, DEG_get_original(ob_eval), stamp});
  }
  DEG_OBJECT_ITER_END;
  return result;
}

static inline void hash_mix(uint64_t &h, const uint64_t v)
{
  h ^= v + 0x9e3779b97f4a7c15ull + (h << 6) + (h >> 2);
}

static uint64_t hash_string(const char *str)
{
  uint64_t h = 1469598103934665603ull;
  for (; *str; str++) {
    h = (h ^ uint8_t(*str)) * 1099511628211ull;
  }
  return h;
}

/** Is the vertex group of this name a deforming bone of this armature. */
static bool group_is_deform_bone(bArmature *arm, const char *name)
{
  const Bone *bone = BKE_armature_find_bone_name(arm, name);
  return bone != nullptr && (bone->flag & BONE_NO_DEFORM) == 0;
}

static uint64_t puppet_skin_fingerprint(Object *ob_arm, Span<PuppetRigMesh> meshes)
{
  bArmature *arm = id_cast<bArmature *>(ob_arm->data);
  uint64_t h = 0;
  hash_mix(h, uint64_t(meshes.size()));
  for (const PuppetRigMesh &rm : meshes) {
    hash_mix(h, rm.ob_orig->id.session_uid);
    hash_mix(h, uint64_t(rm.mesh_eval->verts_num));
    /* Modifier stack: a change of type, order, name or visibility can change the evaluated
     * vertex count or what the weights mean. */
    for (const ModifierData &md : rm.ob_eval->modifiers) {
      hash_mix(h, uint64_t(md.type));
      hash_mix(h, uint64_t(md.mode));
      hash_mix(h, hash_string(md.name));
    }
    /* Vertex group names, and whether each is a deform bone of this armature. The names of the
     * evaluated mesh: the weights below index into that list. */
    if (const ListBaseT<bDeformGroup> *groups = BKE_id_defgroup_list_get(&rm.mesh_eval->id)) {
      for (const bDeformGroup &dg : *groups) {
        hash_mix(h, hash_string(dg.name));
        hash_mix(h, group_is_deform_bone(arm, dg.name) ? 1 : 0);
        /* The deform-bone tree decides the clusters (part 2b-1): the parent is part of the key. */
        if (const Bone *bone = BKE_armature_find_bone_name(arm, dg.name)) {
          if (bone->parent) {
            hash_mix(h, hash_string(bone->parent->name));
          }
        }
      }
    }
    /* Every deform weight. */
    for (const MDeformVert &dvert : rm.mesh_eval->deform_verts()) {
      hash_mix(h, uint64_t(dvert.totweight));
      for (int i = 0; i < dvert.totweight; i++) {
        const MDeformWeight &dw = dvert.dw[i];
        uint32_t w_bits;
        std::memcpy(&w_bits, &dw.weight, sizeof(w_bits));
        hash_mix(h, (uint64_t(dw.def_nr) << 32) | w_bits);
      }
    }
  }
  return h;
}

/**
 * Find the hands (see #PuppetCluster) from the shape of the deform-bone tree: a section whose
 * nearest ancestor with a section is its parent; a cluster root has at least four child chains
 * of at least three sections that end in a leaf, and its subtree is small (at most six levels, 40
 * sections), so a trunk or a limb is never one. No name is read.
 */
static void puppet_skin_build_clusters(bArmature *arm, PuppetSkin &skin)
{
  const int sections_num = int(skin.section_names.size());
  skin.clusters.clear();
  skin.section_cluster = Vector<int>(sections_num, -1);
  skin.section_ray = Vector<int>(sections_num, -1);

  Map<std::string, int> section_of_name;
  for (const int s : IndexRange(sections_num)) {
    section_of_name.add(skin.section_names[s], s);
  }
  Array<int> parent(sections_num, -1);
  Array<Vector<int>> children(sections_num);
  for (const int s : IndexRange(sections_num)) {
    const Bone *bone = BKE_armature_find_bone_name(arm, skin.section_names[s].c_str());
    for (const Bone *p = bone ? bone->parent : nullptr; p != nullptr; p = p->parent) {
      if (const int *ps = section_of_name.lookup_ptr(p->name)) {
        parent[s] = *ps;
        children[*ps].append(s);
        break;
      }
    }
  }

  /* Subtree height and size, children first (the tree is small, recursion depth is the height of
   * the skeleton). */
  Array<int> height(sections_num, 0), size(sections_num, 0);
  std::function<void(int)> measure = [&](const int s) {
    height[s] = 1;
    size[s] = 1;
    for (const int c : children[s]) {
      measure(c);
      height[s] = std::max(height[s], height[c] + 1);
      size[s] += size[c];
    }
  };
  for (const int s : IndexRange(sections_num)) {
    if (parent[s] < 0) {
      measure(s);
    }
  }

  /* The sections of a pure chain that ends in a leaf, empty when it branches. */
  auto chain_of = [&](const int first, Vector<int> &r_chain) {
    int s = first;
    while (true) {
      r_chain.append(s);
      if (children[s].is_empty()) {
        return true;
      }
      if (children[s].size() > 1) {
        return false;
      }
      s = children[s][0];
    }
  };

  for (const int root : IndexRange(sections_num)) {
    if (children[root].size() < 4 || height[root] > 6 || size[root] > 40) {
      continue;
    }
    PuppetCluster cl;
    cl.root = root;
    cl.sections.append(root);
    int long_rays = 0;
    for (const int child : children[root]) {
      Vector<int> chain;
      if (chain_of(child, chain)) {
        long_rays += chain.size() >= 3 ? 1 : 0;
        cl.rays.append(std::move(chain));
      }
      else {
        /* A child that branches is not a finger: it belongs to the group, without a ray. */
        std::function<void(int)> add = [&](const int s) {
          cl.sections.append(s);
          for (const int c : children[s]) {
            add(c);
          }
        };
        add(child);
      }
    }
    if (long_rays < 4) {
      continue;
    }
    for (const Vector<int> &ray : cl.rays) {
      for (const int s : ray) {
        cl.sections.append(s);
      }
    }
    const int index = int(skin.clusters.size());
    for (const int s : cl.sections) {
      if (skin.section_cluster[s] < 0) {
        skin.section_cluster[s] = index;
      }
    }
    for (const int r : cl.rays.index_range()) {
      for (const int s : cl.rays[r]) {
        skin.section_ray[s] = r;
      }
    }
    skin.clusters.append(std::move(cl));
  }
}

static void puppet_skin_build(Object *ob_arm, Span<PuppetRigMesh> meshes, PuppetSkin &skin)
{
  bArmature *arm = id_cast<bArmature *>(ob_arm->data);
  Map<std::string, int> section_of_name;
  skin.section_names.clear();
  skin.meshes.clear();

  for (const PuppetRigMesh &rm : meshes) {
    const Span<MDeformVert> dverts = rm.mesh_eval->deform_verts();
    if (dverts.is_empty()) {
      /* The evaluated mesh lost its weights (a modifier that does not keep them): nothing to read
       * for this mesh, it gets no section and is not highlighted. */
      continue;
    }
    /* Same list as in the fingerprint: the evaluated mesh's own (see the file header). */
    const ListBaseT<bDeformGroup> *groups = BKE_id_defgroup_list_get(&rm.mesh_eval->id);
    if (groups == nullptr) {
      continue;
    }
    Vector<int> group_to_section;
    for (const bDeformGroup &dg : *groups) {
      if (!group_is_deform_bone(arm, dg.name)) {
        group_to_section.append(-1);
        continue;
      }
      const int next = int(section_of_name.size());
      const int section = section_of_name.lookup_or_add(dg.name, next);
      if (section == next) {
        skin.section_names.append(dg.name);
      }
      group_to_section.append(section);
    }

    PuppetSkinMesh sm;
    sm.ob_uid = rm.ob_orig->id.session_uid;
    sm.verts_num = rm.mesh_eval->verts_num;
    sm.offsets = Array<int>(sm.verts_num + 1, 0);
    sm.owner = Array<int>(sm.verts_num, -1);
    for (const int v : IndexRange(sm.verts_num)) {
      sm.offsets[v] = sm.sections.size();
      const MDeformVert &dvert = dverts[v];
      float best = 0.0f;
      for (int i = 0; i < dvert.totweight; i++) {
        const MDeformWeight &dw = dvert.dw[i];
        if (dw.def_nr < 0 || dw.def_nr >= group_to_section.size() || dw.weight <= 0.0f) {
          continue;
        }
        const int section = group_to_section[dw.def_nr];
        if (section < 0) {
          continue;
        }
        sm.sections.append(section);
        sm.weights.append(dw.weight);
        if (dw.weight > best) {
          best = dw.weight;
          sm.owner[v] = section;
        }
      }
    }
    sm.offsets[sm.verts_num] = sm.sections.size();
    skin.meshes.append(std::move(sm));
  }
  puppet_skin_build_clusters(arm, skin);
}

const PuppetSkin *puppet_skin_ensure(Object *ob_arm,
                                     Span<PuppetRigMesh> meshes,
                                     double *r_build_ms)
{
  if (r_build_ms) {
    *r_build_ms = 0.0;
  }
  PuppetStorage &s = storage();
  const uint key = ob_arm->id.session_uid;

  Vector<PuppetMeshStamp> stamps;
  for (const PuppetRigMesh &rm : meshes) {
    stamps.append(rm.stamp);
  }

  PuppetSkin *skin = s.skins.lookup_ptr(key);
  /* Fast path (every mouse move): no mesh was re-evaluated since the last check, so the table
   * cannot be out of date. No weight is read. */
  if (skin != nullptr && skin->stamps.as_span() == stamps.as_span()) {
    skin->last_use = ++s.use_counter;
    return skin->meshes.is_empty() ? nullptr : skin;
  }

  /* Something was re-evaluated (posing counts): compare what the table is made of. */
  const double tf0 = BLI_time_now_seconds();
  const uint64_t fingerprint = puppet_skin_fingerprint(ob_arm, meshes);
  const double fingerprint_ms = (BLI_time_now_seconds() - tf0) * 1000.0;
  if (skin != nullptr && skin->fingerprint == fingerprint) {
    skin->stamps = std::move(stamps);
    skin->last_use = ++s.use_counter;
    return skin->meshes.is_empty() ? nullptr : skin;
  }

  const double t0 = BLI_time_now_seconds();
  if (skin == nullptr) {
    if (s.skins.size() >= PUPPET_SKIN_CACHE_MAX) {
      /* Drop the least recently used armature. */
      uint oldest_key = 0;
      uint64_t oldest_use = UINT64_MAX;
      for (const auto item : s.skins.items()) {
        if (item.value.last_use < oldest_use) {
          oldest_use = item.value.last_use;
          oldest_key = item.key;
        }
      }
      s.skins.remove(oldest_key);
    }
    skin = &s.skins.lookup_or_add_default(key);
  }
  puppet_skin_build(ob_arm, meshes, *skin);
  skin->fingerprint = fingerprint;
  skin->stamps = std::move(stamps);
  skin->version = ++s.version_counter;
  skin->last_use = ++s.use_counter;
  skin->build_ms = (BLI_time_now_seconds() - t0) * 1000.0;
  if (r_build_ms) {
    *r_build_ms = skin->build_ms;
  }
  if (puppet_debug_enabled()) {
    /* For tests only (env var BFA_PUPPET_DEBUG). */
    std::printf("PUPPET_BUILD|build_ms=%.3f|fingerprint_ms=%.3f|meshes=%d|sections=%d\n",
                skin->build_ms,
                fingerprint_ms,
                int(skin->meshes.size()),
                int(skin->section_names.size()));
    std::fflush(stdout);
  }
  return skin->meshes.is_empty() ? nullptr : skin;
}

const PuppetSkin *puppet_skin_find(const Object *ob_arm)
{
  return storage().skins.lookup_ptr(ob_arm->id.session_uid);
}

/** \} */

/* -------------------------------------------------------------------- */
/** \name Pick
 * \{ */

bool puppet_pick(const bContext *C, ARegion *region, const int mval[2], PuppetHit &r_hit)
{
  Object *ob_arm = puppet_active_pose_armature(C);
  View3D *v3d = CTX_wm_view3d(C);
  if (ob_arm == nullptr || v3d == nullptr || region == nullptr || region->regiondata == nullptr) {
    return false;
  }
  Depsgraph *depsgraph = CTX_data_ensure_evaluated_depsgraph(C);
  const Vector<PuppetRigMesh> meshes = puppet_rig_meshes(depsgraph, v3d, ob_arm);
  if (meshes.is_empty()) {
    return false;
  }

  double build_ms = 0.0;
  const PuppetSkin *skin = puppet_skin_ensure(ob_arm, meshes, &build_ms);
  if (skin == nullptr) {
    return false;
  }
  /* Part 2b-1: keep the control scan of this rig up to date (cheap while nothing changed, starts
   * the "Building Puppet" job when it is missing). */
  puppet_scan_ensure(C, ob_arm, meshes, *skin);

  /* The ray of the mouse, perspective or orthographic. */
  const float mval_f[2] = {float(mval[0]), float(mval[1])};
  float3 ray_start, ray_dir;
  /* The clipped version, not #ED_view3d_win_to_ray: in an orthographic view that one starts on the
   * plane through the view target, which cuts through the middle of the character and would only
   * find its far side. This one starts at the clip start (perspective) or the back end of the clip
   * range (orthographic). */
  /* TODO (#7368 part 2b): honour the clipping region (Alt+B). `do_clip_planes` is false, so parts
   * that the clipping region cuts away can still be picked (and the tint draws on them). Pass true
   * and use the return value, and clip the tint with the clipped shader config. */
  ED_view3d_win_to_ray_clipped(depsgraph, region, v3d, mval_f, ray_start, ray_dir, false);

  /* Nearest hit over the meshes of this rig only. The BVH belongs to the evaluated mesh (cached in
   * its runtime data), so it is rebuilt exactly when the evaluation produced a new mesh and not on
   * every mouse move. */
  /* TODO (#7368 part 2b): objects that do not belong to the rig (a prop or another character in
   * front) are not tested, so the pick can return a body part that is hidden behind them. The
   * depth test hides the tint there, but slice 3 would grab the hidden part. Also test the nearest
   * non-rig hit (or read the depth buffer) and stop when something else is closer. */
  bool found = false;
  float best_dist = FLT_MAX;
  for (const PuppetRigMesh &rm : meshes) {
    const PuppetSkinMesh *sm = nullptr;
    for (const PuppetSkinMesh &candidate : skin->meshes) {
      if (candidate.ob_uid == rm.ob_orig->id.session_uid) {
        sm = &candidate;
        break;
      }
    }
    if (sm == nullptr || sm->verts_num != rm.mesh_eval->verts_num) {
      continue;
    }
    const float4x4 obmat = rm.ob_eval->object_to_world();
    const float4x4 imat = math::invert(obmat);
    const float3 co_local = math::transform_point(imat, ray_start);
    const float3 dir_local = math::normalize(math::transform_direction(imat, ray_dir));

    const bke::BVHTreeFromMesh bvh = rm.mesh_eval->bvh_corner_tris();
    if (bvh.tree == nullptr) {
      continue;
    }
    BVHTreeRayHit hit;
    hit.index = -1;
    hit.dist = BVH_RAYCAST_DIST_MAX;
    BLI_bvhtree_ray_cast(
        bvh.tree, co_local, dir_local, 0.0f, &hit, bvh.raycast_callback, (void *)&bvh);
    if (hit.index == -1) {
      continue;
    }
    const float3 hit_local = hit.co;
    const float3 hit_world = math::transform_point(obmat, hit_local);
    const float dist = math::distance(hit_world, ray_start);
    if (dist >= best_dist) {
      continue;
    }

    /* Weights of the three corners, barycentric, summed per section. */
    const int3 tri_verts_idx = rm.mesh_eval->corner_tris()[hit.index];
    const Span<int> corner_verts = rm.mesh_eval->corner_verts();
    const Span<float3> positions = rm.mesh_eval->vert_positions();
    const int3 tv(corner_verts[tri_verts_idx.x],
                  corner_verts[tri_verts_idx.y],
                  corner_verts[tri_verts_idx.z]);
    float3 bary;
    interp_weights_tri_v3(bary, positions[tv.x], positions[tv.y], positions[tv.z], hit_local);

    int sections[32];
    float sums[32];
    int sections_num = 0;
    for (int c = 0; c < 3; c++) {
      const int v = tv[c];
      for (int i = sm->offsets[v]; i < sm->offsets[v + 1]; i++) {
        int k = 0;
        while (k < sections_num && sections[k] != sm->sections[i]) {
          k++;
        }
        if (k == sections_num) {
          if (sections_num == 32) {
            continue;
          }
          sections[sections_num] = sm->sections[i];
          sums[sections_num] = 0.0f;
          sections_num++;
        }
        sums[k] += sm->weights[i] * bary[c];
      }
    }
    int best_section = -1;
    float best_weight = PUPPET_PICK_MIN_WEIGHT;
    for (int k = 0; k < sections_num; k++) {
      if (sums[k] > best_weight) {
        best_weight = sums[k];
        best_section = sections[k];
      }
    }

    best_dist = dist;
    found = true;
    r_hit.ob_orig = rm.ob_orig;
    r_hit.ob_eval = rm.ob_eval;
    r_hit.tri = hit.index;
    r_hit.co_world = hit_world;
    r_hit.co_local = hit_local;
    r_hit.bary = bary;
    r_hit.section = best_section;
    /* The skin point of the control scan: the corner of the triangle the hit is nearest to. */
    r_hit.vertex = tv[bary.x >= bary.y && bary.x >= bary.z ? 0 : (bary.y >= bary.z ? 1 : 2)];
    r_hit.mesh_uid = rm.ob_orig->id.session_uid;
    r_hit.bone = best_section >= 0 ? skin->section_names[best_section] : std::string();
    r_hit.dist = dist;
    r_hit.build_ms = build_ms;
  }
  return found;
}

/** \} */

}  // namespace blender
