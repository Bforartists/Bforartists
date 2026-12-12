// SPDX-FileCopyrightText: 2026 Bforartists Authors
//
// SPDX-License-Identifier: GPL-2.0-or-later
// C++17 port of PuppetSolver.solve (solver/solve_puppet.py, kit v6.1), step for step. No algorithm change. STEP 1 version: the builder's port + the review's grab point (skin drag) + the
// review's tuned linear solve (LDLT + symmetric product; compile with -DPUPPET_LU=1 for the plain partial pivot LU build), a solver object that owns its skeleton / settings and keeps its workspaces
// between calls, an iteration budget (input) instead of the wall clock, and the result also carries L (local rotations). Exceptions: puppet::Unsupported (a feature that is not ported),
// std::invalid_argument (bad input).
// Scope (see REPORT): the inner damped least squares solve with: task rows (pins, along-bone pins, soft fading pins, drag), orientation tasks (pin rotation, soft rotation, pelvis hold,
// dragged joint hold), share rule, mass springs (rigid carry, frame carry, hang mode), root_k, swivel (finite differences), posture prior with twist ease and bend stiffening,
// hard widened stops (lim_mode "stops") with the active set passes, Nielsen damping. Not ported (the loader refuses such a call): grab point drag, straight/soft reach, dir/ori/held priors,
// soft limit cost modes ("hinge", "soft", "v53"), prior_to, wall clock deadline (a deadline-cut call is replayed with its iteration count).
#pragma once
#include <Eigen/Dense>
#include <algorithm>
#include <array>
#include <cmath>
#include <set>
#include <stdexcept>
#include <vector>

#ifndef PUPPET_LU
#define PUPPET_LU 0
#endif

namespace puppet {

struct Unsupported : std::runtime_error { using std::runtime_error::runtime_error; };

template <class T>
struct Types {
  using V3 = Eigen::Matrix<T, 3, 1>;
  using M3 = Eigen::Matrix<T, 3, 3>;
  using VX = Eigen::Matrix<T, Eigen::Dynamic, 1>;
  using MX = Eigen::Matrix<T, Eigen::Dynamic, Eigen::Dynamic>;
};

template <class T>
struct Rule {
  int j;
  typename Types<T>::M3 A;
  typename Types<T>::V3 lo, hi, act;
};

template <class T>
struct Skel {
  using V3 = typename Types<T>::V3;
  using M3 = typename Types<T>::M3;
  int N = 0;
  std::vector<int> parent;
  std::vector<M3> Q;
  std::vector<V3> off, P0, hax, lo, hi;
  std::vector<T> hlo, hhi, rest_len;
  std::vector<char> is_hinge, kind_ball, is_end, dof_mask, anc;  // anc[t * N + p] = p is an ancestor of t
  std::vector<int> dof_joints;
  std::vector<std::vector<int>> levels;
  std::vector<Rule<T>> rules;
  std::vector<int> rule_of;  // joint -> index in rules or -1
  bool is_anc(int t, int p) const { return anc[(size_t)t * N + p] != 0; }
};

template <class T>
struct Cfg {
  using V3 = typename Types<T>::V3;
  using VX = typename Types<T>::VX;
  T w_pin, w_drag, orient_w, mu, lam_min, lam_max, drag_clamp, hold_w, share_w, swivel_w, root_w, limit_w, limit_w_hinge;
  int max_iter;
  bool prior_press, orient_ref_press, hinge_prior, use_rules, use_stiff, hold_dragged, hold_when_dragged, hold_when_pinned, use_share, use_swivel, swivel_constrained_only, soft, cost_clamped;
  int lim_mode;  // 0 v53, 1 stops, 2 stopsc, 3 stopsr, 4 hinge, 5 soft
  bool has_pos_spring;
  VX pos_spring, k_all, kcol, twist_k;
  std::vector<int> orient_joints, hold_joints, tw_joints;
  std::vector<std::vector<int>> share_groups;
  std::vector<std::array<int, 3>> swivel_chains;
};

// module level switches of solve_puppet.py (values at record time)
template <class T>
struct Globals {
  int NPASS = 2;
  bool STOP_KEEP = true, HOLD_SKIP_SHARED = false, CHEST_SHARE = true, EXPAND = false;
  double STOP_ABS = 2e-8, STOP_ROW_W = 1e4, HOLD_DRAGGED_W = 0.0, CHEST_HOLD_W = 0.0, STOP_REL = 1e-3, DCOST_TOL = 1e-7;
  int SHARED_DRAG = 0;  // 0 noshare, 1 nohold, 2 off
  int SW_SKIP_PINNED = 1;
  // STEP 1: tie rule at the first iteration (see the report, "determinism"). Python accepts a first step whose cost is equal to the start cost up to rounding and then leaves through STOP_KEEP (the start pose
  // is kept); the C++ port computes the costs in another summation order and, 98 % of the time such a tie is decided the other way, rejects the step, damps and goes on (a different, lower cost pose in a flat
  // valley, up to 26 mm away in the sessions). TIE_EPS > 0: at iteration 1 with STOP_KEEP a step whose cost differs from the start cost by at most TIE_EPS * (1 + cost) (and never more than STOP_ABS / 2) is
  // treated like Python's accepted tie. 0 = the literal port.
  double TIE_EPS = 0.0;
};

template <class T>
struct Reference {
  using V3 = typename Types<T>::V3;
  using M3 = typename Types<T>::M3;
  std::vector<V3> rv, P;
  std::vector<M3> W;
};

template <class T>
struct Call {
  using V3 = typename Types<T>::V3;
  using M3 = typename Types<T>::M3;
  using VX = typename Types<T>::VX;
  V3 root;
  std::vector<V3> rv;
  Reference<T> ref;
  struct Pin { int j; V3 xyz; bool hasc; int c; T t; };
  std::vector<Pin> pins;
  bool has_drag = false;
  int drag_j = -1;
  V3 drag_xyz;
  bool has_grab = false;  // REVIEW (grab point): drag[2], the offset of the dragged point in the bone's own frame
  V3 grab = V3::Zero();
  std::vector<int> pin_rot;
  std::vector<int> prw_j;
  std::vector<M3> prw_W;
  std::vector<int> frozen;
  bool frozen_root = false, carry = false;
  bool has_tol = false, has_lam0 = false, has_max_iter = false, has_stop_rel = false, has_dcost = false, has_kscale = false, has_bend_k = false;
  T tol = 0, lam0 = 0, stop_rel = 0, dcost = 0, root_k = 0;
  int max_iter_arg = 0;
  int budget = -1;  // STEP 1: iteration budget of this call (the caller's stand in for a wall clock deadline); < 0 = none. Never the clock.
  VX kscale, bend_k;
  bool no_share = false, chest_free = false;
  std::vector<int> fc_j, fc_c;
  int carry_mode = 0;  // 0 rigid, 1 hang, 2 room
  std::vector<int> arm_roots;
  struct SPin { int j; V3 pt; bool hasc; int c; T t; T s; };
  std::vector<SPin> soft_pins;
  struct SRot { int j; M3 W; T s; };
  std::vector<SRot> soft_rot;
};

template <class T>
struct Result {
  using V3 = typename Types<T>::V3;
  using M3 = typename Types<T>::M3;
  V3 root;
  std::vector<V3> rv, P;
  std::vector<M3> W, L;
  int iters = 0, rejected = 0, active_set_passes = 0;
  bool capped = true, deadline_hit = false;
  T cost = 0, lam = 0;
};

// ---------------------------------------------------------------------------------------------------------------------------------- rotation helpers
template <class T>
inline Eigen::Matrix<T, 3, 3> skew(const Eigen::Matrix<T, 3, 1> &v) {
  Eigen::Matrix<T, 3, 3> s;
  s << 0, -v[2], v[1], v[2], 0, -v[0], -v[1], v[0], 0;
  return s;
}

template <class T>
inline Eigen::Matrix<T, 3, 3> exp_b(const Eigen::Matrix<T, 3, 1> &v) {
  using std::cos; using std::sin; using std::sqrt;
  T t2 = v.dot(v), th = sqrt(t2);
  bool small = th < T(1e-4);
  T ths = small ? T(1) : th;
  T a = small ? T(1) - t2 / T(6) : sin(ths) / ths;
  T b = small ? T(0.5) - t2 / T(24) : (T(1) - cos(ths)) / (ths * ths);
  Eigen::Matrix<T, 3, 3> R = b * (v * v.transpose()) + a * skew<T>(v);
  T c = T(1) - b * t2;
  R(0, 0) += c; R(1, 1) += c; R(2, 2) += c;
  return R;
}

template <class T>
inline Eigen::Matrix<T, 3, 1> log_b(const Eigen::Matrix<T, 3, 3> &R) {
  using std::acos; using std::sin;
  T tr = R(0, 0) + R(1, 1) + R(2, 2);
  T cc = (tr - T(1)) / T(2);
  cc = std::min(std::max(cc, T(-1)), T(1));
  T th = acos(cc);
  Eigen::Matrix<T, 3, 1> w((R(2, 1) - R(1, 2)) / T(2), (R(0, 2) - R(2, 0)) / T(2), (R(1, 0) - R(0, 1)) / T(2));
  T s = sin(th);
  T f = th < T(1e-7) ? T(1) : th / (s < T(1e-9) ? T(1) : s);
  return w * f;
}

// ---------------------------------------------------------------------------------------------------------------------------------- the solver
template <class T>
class Solver {
 public:
  using V3 = typename Types<T>::V3;
  using M3 = typename Types<T>::M3;
  using VX = typename Types<T>::VX;
  using MX = typename Types<T>::MX;

  Solver(const Skel<T> &S, const Cfg<T> &cfg, const Globals<T> &g) : S_(S), c_(cfg), g_(g) {
    const int N = S.N;
    ndof_ = 3;
    jcol_.assign(N, -1);
    jk_.assign(N, 0);
    for (int j : S.dof_joints) {
      int kk = S.is_hinge[j] ? 1 : 3;
      jcol_[j] = ndof_;
      jk_[j] = kk;
      ndof_ += kk;
    }
    for (int j : S.dof_joints) (S.is_hinge[j] ? hinges_ : balls_).push_back(j);
    stop_b_ = c_.lim_mode == 1 || c_.lim_mode == 2 || c_.lim_mode == 3;
    stop_h_ = c_.lim_mode >= 1 && c_.lim_mode <= 4;
    for (auto &c : c_.share_groups) (void)c;
  }

  int ndof() const { return ndof_; }
  const Skel<T> &skel() const { return S_; }

  // the parts of the skeleton that can change between calls (bone lengths re-measured by the rig): offsets of the joints from their parents and the rest lengths
  void set_geometry(const std::vector<V3> &off, const std::vector<T> &rest_len) {
    S_.off = off;
    S_.rest_len = rest_len;
    rest_ptr_ = nullptr;
  }
  size_t workspace_bytes() const { return (size_t)(Jw_.size() + A_.size() + Jf_.size() + ew_.size()) * sizeof(T); }

  // returns false (and a reason) when the call needs a feature that is not ported
  Result<T> solve(const Call<T> &cl) {
    const Skel<T> &S = S_;
    const int N = S.N;
    nd_ = ndof_;
    ref_ = &cl.ref;
    wref_ = &cl.ref.rv;
    bk_ = cl.has_bend_k ? &cl.bend_k : nullptr;
    if (c_.lim_mode != 1) throw Unsupported("limit mode other than 'stops'");
    if (!c_.soft) throw Unsupported("hard clamp (soft_limits off)");
    Reference<T> rest_ref_store;
    const Reference<T> &ref = cl.ref;
    const Reference<T> *prior_ref = &ref;
    const Reference<T> *or_ref = &ref;
    rest_ptr_ = nullptr;
    if (!c_.prior_press) prior_ref = &rest_ref();
    if (!c_.orient_ref_press) or_ref = &rest_ref();
    prior_ref_ = prior_ref;
    const T pk = 1;
    // ---- tasks
    struct Task { int j; V3 p; T w; };
    std::vector<Task> tasks;
    std::vector<int> TcI;
    std::vector<T> TfV;
    std::vector<std::pair<int, T>> soft_s;  // soft_s[j] = max scale
    auto soft_get = [&](int j) -> T {
      for (auto &p : soft_s) if (p.first == j) return p.second;
      return T(0);
    };
    auto soft_has = [&](int j) {
      for (auto &p : soft_s) if (p.first == j) return true;
      return false;
    };
    auto soft_set_max = [&](int j, T s) {
      for (auto &p : soft_s) if (p.first == j) { p.second = std::max(p.second, s); return; }
      soft_s.push_back({j, std::max(T(0), s)});
    };
    for (auto &pn : cl.pins) {
      tasks.push_back({pn.j, pn.xyz, c_.w_pin});
      TcI.push_back(pn.hasc ? pn.c : pn.j);
      TfV.push_back(pn.hasc ? pn.t : T(0));
    }
    for (auto &sp : cl.soft_pins) {
      tasks.push_back({sp.j, sp.pt, c_.w_pin * sp.s});
      TcI.push_back(sp.hasc ? sp.c : sp.j);
      TfV.push_back(sp.hasc ? sp.t : T(0));
      soft_set_max(sp.j, sp.s);
    }
    const bool has_drag = cl.has_drag;
    const int dj_drag = has_drag ? cl.drag_j : -1;
    if (has_drag) {
      tasks.push_back({dj_drag, cl.drag_xyz, c_.w_drag});
      TcI.push_back(dj_drag);
      TfV.push_back(T(0));
    }
    const bool grab = has_drag && cl.has_grab;                                  // REVIEW (grab point)
    const V3 goff = grab ? V3(S.Q[dj_drag] * cl.grab) : V3(V3::Zero());       // REVIEW (grab point): offset in the joint's world frame = W[dj] goff
    const int nT = (int)tasks.size();
    std::vector<int> Tj(nT), Tc(nT);
    std::vector<V3> Tt(nT);
    VX Tw(nT), Tf(nT);
    for (int i = 0; i < nT; i++) {
      Tj[i] = tasks[i].j; Tt[i] = tasks[i].p; Tw[i] = std::sqrt(tasks[i].w); Tc[i] = TcI[i]; Tf[i] = TfV[i];
    }
    bool along = false;
    for (int i = 0; i < nT; i++) if (Tf[i] != T(0)) along = true;
    // ---- orientation tasks
    struct OTask { int j; M3 W; T w; };
    std::vector<OTask> otasks;
    std::set<int> pinned_j;
    for (auto &pn : cl.pins) pinned_j.insert(pn.j);
    auto o_has = [&](int j) {
      for (auto &o : otasks) if (o.j == j) return true;
      return false;
    };
    {
      for (int j : pinned_j) {
        bool in_or = std::find(c_.orient_joints.begin(), c_.orient_joints.end(), j) != c_.orient_joints.end();
        if (in_or) otasks.push_back({j, or_ref->W[j], c_.orient_w});
      }
      for (int j : cl.pin_rot) {
        if (!o_has(j)) {
          M3 Wj = ref.W[j];
          for (size_t q = 0; q < cl.prw_j.size(); q++) if (cl.prw_j[q] == j) Wj = cl.prw_W[q];
          otasks.push_back({j, Wj, c_.orient_w});
        }
      }
      for (auto &sr : cl.soft_rot) {
        if (!o_has(sr.j)) { otasks.push_back({sr.j, sr.W, c_.orient_w * sr.s}); soft_set_max(sr.j, sr.s); }
      }
      if (c_.use_rules) {
        for (int j : c_.hold_joints) {
          if ((pinned_j.count(j) && !c_.hold_when_pinned) || o_has(j)) continue;
          if (j == dj_drag && !c_.hold_when_dragged) continue;
          otasks.push_back({j, ref.W[j], c_.hold_w});
        }
      }
      if (c_.hold_dragged && has_drag) {
        if (S.kind_ball[dj_drag] && !o_has(dj_drag) && !grab) {  // REVIEW (grab point): a grabbed point turns the bone, no hold
          bool in_group = false;
          for (auto &g : c_.share_groups) if (std::find(g.begin(), g.end(), dj_drag) != g.end()) in_group = true;
          if (g_.HOLD_SKIP_SHARED && in_group) {
            if (g_.HOLD_DRAGGED_W > 0) otasks.push_back({dj_drag, ref.W[dj_drag], T(g_.HOLD_DRAGGED_W)});
          } else {
            T w_h = (cl.chest_free && g_.CHEST_HOLD_W >= 0) ? T(g_.CHEST_HOLD_W) : c_.hold_w;
            if (w_h > 0) otasks.push_back({dj_drag, ref.W[dj_drag], w_h});
          }
        }
      }
    }
    const int nO = (int)otasks.size();
    std::vector<int> oj(nO);
    std::vector<M3> oW(nO);
    VX ow(nO);
    for (int k = 0; k < nO; k++) { oj[k] = otasks[k].j; oW[k] = otasks[k].W; ow[k] = std::sqrt(otasks[k].w); }
    // ---- share rule
    bool use_share = c_.use_rules && c_.use_share && !c_.share_groups.empty();
    sg_ = c_.share_groups;
    if (use_share && cl.no_share) use_share = false;
    if (use_share && g_.SHARED_DRAG == 0 && has_drag && !grab) {  // REVIEW (grab point): a grab keeps the share rule
      bool in_group = false;
      for (auto &g : c_.share_groups) if (std::find(g.begin(), g.end(), dj_drag) != g.end()) in_group = true;
      if (in_group) {
        use_share = false;
        if (g_.CHEST_SHARE && cl.chest_free) {
          std::vector<std::vector<int>> ng;
          for (auto &g : c_.share_groups) {
            if (std::find(g.begin(), g.end(), dj_drag) == g.end()) continue;
            std::vector<int> q;
            for (int j : g) if (S.is_anc(dj_drag, j)) q.push_back(j);
            if (q.size() >= 2) ng.push_back(q);
          }
          sg_ = ng;
          use_share = !sg_.empty();
        }
      }
    }
    // ---- prior column weights
    VX kvec = c_.use_stiff ? c_.kcol : VX::Ones(nd_ - 3);
    if (cl.has_kscale) {
      for (int j : S.dof_joints) {
        int c0 = jcol_[j], kk = jk_[j];
        for (int q = 0; q < kk; q++) kvec[c0 - 3 + q] *= cl.kscale[j];
      }
    }
    const VX *kscale_ptr = cl.has_kscale ? &cl.kscale : nullptr;
    // ---- swivel
    struct Sw { int r, m, e; V3 ul; T l1, l2; };
    std::vector<Sw> swc;
    if (c_.use_swivel && !c_.swivel_chains.empty()) {
      for (auto &ch : c_.swivel_chains) {
        int r = ch[0], m = ch[1], e_ = ch[2];
        if (m == dj_drag) continue;
        if (g_.SW_SKIP_PINNED && (pinned_j.count(m) || soft_has(m))) continue;
        if (c_.swivel_constrained_only) {
          bool ok = pinned_j.count(e_) || soft_has(e_);
          if (!ok) { for (int q : pinned_j) if (S.is_anc(e_, q)) { ok = true; break; } }
          if (!ok) { for (auto &p : soft_s) if (S.is_anc(e_, p.first)) { ok = true; break; } }
          if (!ok && has_drag && (dj_drag == e_ || S.is_anc(e_, dj_drag))) ok = true;
          if (!ok) continue;
        }
        int par = S.parent[r];
        const Reference<T> *src = &ref;
        V3 a0 = ref.P[e_] - ref.P[r], v0 = ref.P[m] - ref.P[r];
        a0 = a0 / std::max(a0.norm(), T(1e-9));
        V3 pp = v0 - (v0.dot(a0)) * a0;
        M3 Wp0 = par >= 0 ? ref.W[par] : M3::Identity();
        if (pp.norm() < T(0.01) * std::max(v0.norm(), T(1e-9))) {
          src = &rest_ref();
          a0 = src->P[e_] - src->P[r];
          a0 = a0 / a0.norm();
          v0 = src->P[m] - src->P[r];
          pp = v0 - (v0.dot(a0)) * a0;
          Wp0 = par >= 0 ? src->W[par] : M3::Identity();
        }
        T l1 = S.rest_len[m], l2 = S.rest_len[e_];
        swc.push_back({r, m, e_, Wp0.transpose() * (pp / pp.norm()), l1, l2});
      }
    }
    // ---- springs
    std::vector<int> sidx;
    std::vector<T> swv;
    if (c_.has_pos_spring) {
      for (int j = 0; j < N; j++) if (c_.pos_spring[j] > 0 && !pinned_j.count(j) && j != dj_drag) { sidx.push_back(j); swv.push_back(c_.pos_spring[j]); }
    }
    const int nS = (int)sidx.size();
    if (!soft_s.empty() && nS) for (int q = 0; q < nS; q++) swv[q] *= T(1) - std::min(soft_get(sidx[q]), T(1));
    std::vector<T> car(nS, T(0));
    bool car_any = false;
    if (cl.carry && has_drag && nS) for (int q = 0; q < nS; q++) car[q] = S.is_anc(sidx[q], dj_drag) ? T(1) : T(0);
    std::vector<int> fc_keys;           // carrier joints in insertion order
    std::vector<std::vector<int>> fc_p;  // positions in sidx
    if (!cl.fc_j.empty() && nS) {
      for (int k = 0; k < nS; k++) {
        int j_ = sidx[k], c_idx = -1;
        for (size_t q = 0; q < cl.fc_j.size(); q++) if (cl.fc_j[q] == j_) c_idx = cl.fc_c[q];
        if (c_idx >= 0 && c_idx != j_) {
          size_t pos = 0;
          for (; pos < fc_keys.size(); pos++) if (fc_keys[pos] == c_idx) break;
          if (pos == fc_keys.size()) { fc_keys.push_back(c_idx); fc_p.emplace_back(); }
          fc_p[pos].push_back(k);
          car[k] = T(0);
        }
      }
    }
    for (int q = 0; q < nS; q++) if (car[q] != T(0)) car_any = true;
    const bool fc_on = !fc_keys.empty();
    std::vector<std::vector<V3>> fc_v(fc_keys.size()), fc_b(fc_keys.size());
    std::vector<char> fc_hasb(fc_keys.size(), 0);
    for (size_t c = 0; c < fc_keys.size(); c++)
      for (int p : fc_p[c]) fc_v[c].push_back(ref.P[sidx[p]] - ref.P[fc_keys[c]]);
    if (cl.carry_mode == 1 && !cl.arm_roots.empty()) {
      for (size_t c = 0; c < fc_keys.size(); c++) {
        std::vector<V3> a_ = fc_v[c], b_(fc_v[c].size(), V3::Zero());
        for (size_t q = 0; q < fc_p[c].size(); q++) {
          int j_ = sidx[fc_p[c][q]];
          for (int r_ : cl.arm_roots) {
            if (j_ == r_ || S.is_anc(j_, r_)) { V3 v_ = ref.P[j_] - ref.P[r_]; a_[q] = ref.P[r_] - ref.P[fc_keys[c]]; b_[q] = v_; break; }
          }
        }
        fc_v[c] = a_; fc_b[c] = b_; fc_hasb[c] = 1;
      }
    }
    auto spring_tgt = [&](const std::vector<V3> &P, const std::vector<M3> &W_, std::vector<V3> &T_) {
      T_.resize(nS);
      for (int q = 0; q < nS; q++) T_[q] = ref.P[sidx[q]];
      if (car_any) for (int q = 0; q < nS; q++) T_[q] += car[q] * (P[dj_drag] - ref.P[dj_drag]);
      for (size_t c = 0; c < fc_keys.size(); c++) {
        int cj = fc_keys[c];
        M3 M = W_[cj] * ref.W[cj].transpose();
        for (size_t q = 0; q < fc_p[c].size(); q++) {
          V3 v = P[cj] + M * fc_v[c][q];
          if (fc_hasb[c]) v += fc_b[c][q];
          T_[fc_p[c][q]] = v;
        }
      }
    };
    const bool use_root = c_.root_w > 0 && dj_drag != 0;
    const T tol_ = cl.has_tol ? cl.tol : T(1e-4);  // self.tol default only if tol is None (not in the staged path)
    if (!cl.has_tol) throw Unsupported("tol=None (the v3 stop rules)");
    T nu = 2;
    // oj Jacobian blocks that do not change between iterations (ball columns), hinge columns follow the parent frame
    struct Hing { int j, c0; std::vector<char> msk; };
    std::vector<Hing> hing;
    MX Jr_c;
    if (nO) {
      Jr_c = MX::Zero(3 * nO, nd_);
      for (int j_ : S.dof_joints) {
        std::vector<char> msk(nO, 0);
        bool any = false;
        for (int k = 0; k < nO; k++) { msk[k] = (oj[k] == j_) || S.is_anc(oj[k], j_); any = any || msk[k]; }
        if (!any) continue;
        int c0 = jcol_[j_];
        if (S.is_hinge[j_]) hing.push_back({j_, c0, msk});
        else for (int k = 0; k < nO; k++) if (msk[k]) for (int a = 0; a < 3; a++) Jr_c(3 * k + a, c0 + a) = 1;
      }
    }
    // ---- bookkeeping
    T lam = cl.has_lam0 ? std::min(std::max(cl.lam0, c_.lam_min), c_.lam_max) : c_.lam_min;
    std::vector<V3> rv = cl.rv;
    V3 root = cl.root;
    std::vector<V3> P, P2;
    std::vector<M3> W, W2, L, L2;
    fk(root, rv, P, W, L);
    // cost closure
    auto cost = [&](const std::vector<V3> &P_, const std::vector<V3> &rv_, const std::vector<M3> &W_) -> T {
      T c = 0;
      for (int i = 0; i < nT; i++) {
        V3 pt = P_[Tj[i]];
        if (along) pt = P_[Tj[i]] + Tf[i] * (P_[Tc[i]] - P_[Tj[i]]);
        if (grab && i == nT - 1) pt += W_[dj_drag] * goff;  // REVIEW (grab point)
        V3 e = Tt[i] - pt;
        if (c_.cost_clamped && has_drag && i == nT - 1) { T n_ = e.norm(); if (c_.drag_clamp != 0 && n_ > c_.drag_clamp) e *= c_.drag_clamp / n_; }
        V3 ew = e * Tw[i];
        c += ew.squaredNorm();
      }
      c += pk * prior_cost(rv_, *prior_ref, kscale_ptr);
      for (int k = 0; k < nO; k++) c += (log_b<T>(oW[k] * W_[oj[k]].transpose()) * ow[k]).squaredNorm();
      if (use_share) c += share_cost(rv_, ref);
      if (use_root) c += c_.root_w * (P_[0] - ref.P[0]).squaredNorm();
      if (cl.root_k > 0 && dj_drag != 0) c += cl.root_k * (P_[0] - ref.P[0]).squaredNorm();
      if (nS) {
        if (fc_on) {
          std::vector<V3> Tg; spring_tgt(P_, W_, Tg);
          for (int q = 0; q < nS; q++) c += swv[q] * (Tg[q] - P_[sidx[q]]).squaredNorm();
        } else {
          for (int q = 0; q < nS; q++) c += swv[q] * (P_[sidx[q]] - ref.P[sidx[q]] - car[q] * (P_[dj_drag] - ref.P[dj_drag])).squaredNorm();
        }
      }
      if (!swc.empty()) {
        T s = 0;
        for (auto &w : swc) { int par = S.parent[w.r]; M3 Wp = par >= 0 ? W_[par] : M3::Identity(); s += sw_fn(P_[w.r], P_[w.e], P_[w.m], Wp, w.ul, w.l1, w.l2).squaredNorm(); }
        c += c_.swivel_w * s;
      }
      return c;  // soft limit cost is 0 in lim_mode "stops" (hard stops)
    };
    T c0 = cost(P, rv, W);
    int it = 0, rejected = 0, n_as = 0;
    bool capped = true;
    const int max_iter_user = cl.has_max_iter ? cl.max_iter_arg : c_.max_iter;
    const bool budget_cut = cl.budget >= 0 && std::max(cl.budget, 1) < max_iter_user;  // the budget replaces the wall clock deadline (Python checks it only from the 2nd iteration on: at least 1 iteration)
    const int max_iter_ = budget_cut ? std::max(cl.budget, 1) : max_iter_user;
    // workspace
    int maxRows = 3 * nT + 3 * nO + 3 * 8 * 4 + 3 * nS + 6 + 3 * (int)swc.size() + 64;
    for (auto &g : sg_) maxRows += 3 * (int)g.size();
    if (Jw_.rows() < maxRows || Jw_.cols() != nd_) { Jw_.resize(maxRows, nd_); ew_.resize(maxRows); }
    std::vector<char> free_(nd_);
    MX &A = A_, &Jf = Jf_;  // STEP 1: workspaces kept between calls
    A.resize(nd_, nd_);
    VX b(nd_), d(nd_), pr(nd_ - 3);
    for (it = 1; it <= max_iter_; it++) {
      // ---- iteration state shared by the Jacobians: axis of hinge joints in world
      prep_axes(W);
      int r = 0;
      // task rows
      {
        Jw_.topRows(3 * nT).setZero();
        jac(P, Tj.data(), nT, r, nullptr);
        if (along) {
          MX Jc(3 * nT, nd_);
          jac_into(Jc, P, Tc.data(), nT);
          for (int i = 0; i < nT; i++)
            for (int a = 0; a < 3; a++) Jw_.row(r + 3 * i + a) += (Jc.row(3 * i + a) - Jw_.row(r + 3 * i + a)) * Tf[i];
        }
        if (grab) {  // REVIEW (grab point): rows of the last task = Jacobian of the point P[dj] + W[dj] goff; the dragged joint's own rotation moves it too
          const int r0 = r + 3 * (nT - 1);
          const V3 pg = P[dj_drag] + W[dj_drag] * goff;
          Jw_.block(r0, 0, 3, nd_).setZero();
          for (int a = 0; a < 3; a++) Jw_(r0 + a, a) = 1;
          for (int j : S.dof_joints) {
            if (!(S.is_anc(dj_drag, j) || j == dj_drag)) continue;
            M3 Sk = -skew<T>(V3(pg - P[j]));
            int c0 = jcol_[j];
            if (S.is_hinge[j]) { V3 col = Sk * axw_[j]; for (int a = 0; a < 3; a++) Jw_(r0 + a, c0) = col[a]; }
            else for (int a = 0; a < 3; a++) for (int c = 0; c < 3; c++) Jw_(r0 + a, c0 + c) = Sk(a, c);
          }
        }
        for (int i = 0; i < nT; i++) {
          V3 pt = P[Tj[i]];
          if (along) pt = P[Tj[i]] + Tf[i] * (P[Tc[i]] - P[Tj[i]]);
          if (grab && i == nT - 1) pt += W[dj_drag] * goff;  // REVIEW (grab point)
          V3 e = Tt[i] - pt;
          if (has_drag && c_.drag_clamp != 0 && i == nT - 1) { T n_ = e.norm(); if (n_ > c_.drag_clamp) e *= c_.drag_clamp / n_; }
          for (int a = 0; a < 3; a++) { Jw_.row(r + 3 * i + a) *= Tw[i]; ew_[r + 3 * i + a] = e[a] * Tw[i]; }
        }
        r += 3 * nT;
      }
      // pr (posture prior vector)
      prior_vec(W, rv, *prior_ref, pr);
      // orientation rows
      if (nO) {
        MX Jr3 = Jr_c;
        for (auto &h : hing)
          for (int k = 0; k < nO; k++) if (h.msk[k]) { V3 ax = axis_w(W, h.j); for (int a = 0; a < 3; a++) Jr3(3 * k + a, h.c0) = ax[a]; }
        for (int k = 0; k < nO; k++) {
          V3 er = log_b<T>(oW[k] * W[oj[k]].transpose()) * ow[k];
          for (int a = 0; a < 3; a++) { Jw_.row(r + 3 * k + a) = Jr3.row(3 * k + a) * ow[k]; ew_[r + 3 * k + a] = er[a]; }
        }
        r += 3 * nO;
      }
      if (use_share) r = share_rows(W, rv, ref, r);
      // springs
      if (nS) {
        T_springs_ = nS;
        if (fc_on) {
          MX Js(3 * nS, nd_);
          jac_into(Js, P, sidx.data(), nS);
          if (car_any) {
            MX Jd(3, nd_);
            int dd = dj_drag;
            jac_into(Jd, P, &dd, 1);
            for (int q = 0; q < nS; q++) for (int a = 0; a < 3; a++) Js.row(3 * q + a) -= car[q] * Jd.row(a);
          }
          for (size_t c = 0; c < fc_keys.size(); c++) {
            int cj = fc_keys[c];
            MX Jc(3, nd_);
            jac_into(Jc, P, &cj, 1);
            MX Jwc = MX::Zero(3, nd_);
            for (int j_ : S.dof_joints) {
              if (j_ == cj || S.is_anc(cj, j_)) {
                int c0_ = jcol_[j_];
                if (S.is_hinge[j_]) { V3 ax = axis_w(W, j_); Jwc.col(c0_) = ax; }
                else Jwc.block(0, c0_, 3, 3) = M3::Identity();
              }
            }
            M3 M = W[cj] * ref.W[cj].transpose();
            for (size_t q = 0; q < fc_p[c].size(); q++) {
              V3 U = M * fc_v[c][q];
              int k_ = fc_p[c][q];
              Js.middleRows(3 * k_, 3) += -Jc + skew<T>(U) * Jwc;
            }
          }
          std::vector<V3> Tg; spring_tgt(P, W, Tg);
          for (int q = 0; q < nS; q++) {
            T sq = std::sqrt(swv[q]);
            V3 e = (Tg[q] - P[sidx[q]]) * sq;
            for (int a = 0; a < 3; a++) { Jw_.row(r + 3 * q + a) = Js.row(3 * q + a) * sq; ew_[r + 3 * q + a] = e[a]; }
          }
        } else {
          MX Js(3 * nS, nd_);
          jac_into(Js, P, sidx.data(), nS);
          if (car_any) {
            MX Jd(3, nd_);
            int dd = dj_drag;
            jac_into(Jd, P, &dd, 1);
            for (int q = 0; q < nS; q++) for (int a = 0; a < 3; a++) Js.row(3 * q + a) -= car[q] * Jd.row(a);
          }
          for (int q = 0; q < nS; q++) {
            T sq = std::sqrt(swv[q]);
            V3 e = (ref.P[sidx[q]] - P[sidx[q]] + car[q] * (P[dj_drag] - ref.P[dj_drag])) * sq;
            for (int a = 0; a < 3; a++) { Jw_.row(r + 3 * q + a) = Js.row(3 * q + a) * sq; ew_[r + 3 * q + a] = e[a]; }
          }
        }
        r += 3 * nS;
      }
      if (use_root) {
        T sr = std::sqrt(c_.root_w);
        for (int a = 0; a < 3; a++) { Jw_.row(r + a).setZero(); Jw_(r + a, a) = sr; ew_[r + a] = (ref.P[0][a] - P[0][a]) * sr; }
        r += 3;
      }
      if (cl.root_k > 0 && dj_drag != 0) {
        T sr = std::sqrt(cl.root_k);
        for (int a = 0; a < 3; a++) { Jw_.row(r + a).setZero(); Jw_(r + a, a) = sr; ew_[r + a] = (ref.P[0][a] - P[0][a]) * sr; }
        r += 3;
      }
      if (!swc.empty()) r = sw_rows(swc, P, W, r);
      // ---- active set passes
      std::fill(free_.begin(), free_.end(), 1);
      if (cl.frozen_root) for (int a = 0; a < 3; a++) free_[a] = 0;
      for (int jf : cl.frozen) if (jcol_[jf] >= 0) for (int q = 0; q < jk_[jf]; q++) free_[jcol_[jf] + q] = 0;
      bool have_pre = false;
      V3 pre_root;
      std::vector<V3> pre_rv;
      int n_pass = g_.NPASS;  // soft limits with hard stops: NPASS when tol is given
      if (c_.lim_mode == 2 || c_.lim_mode == 3) throw Unsupported("limit mode stopsc/stopsr");
      for (int attempt = 0; attempt < n_pass; attempt++) {
        Jf = Jw_.topRows(r);
        for (int q = 0; q < nd_; q++) if (!free_[q]) Jf.col(q).setZero();
        if (r == 0) { A.setZero(); b.setZero(); }  // RVS1 (finding 4): no task row at all (no drag, no pin, no hold, no spring): Eigen's rank update with depth 0 divides by zero (integer) for 48 or more columns: crash 0xC0000094. Python: J^T J = 0
        else {
#if PUPPET_LU
        A.noalias() = Jf.transpose() * Jf;
#else
        A.setZero(); A.template selfadjointView<Eigen::Lower>().rankUpdate(Jf.transpose()); A.template triangularView<Eigen::StrictlyUpper>() = A.transpose();  // REVIEW (fast): symmetric product
#endif
        b.noalias() = Jf.transpose() * ew_.head(r);
        }  // RVS1 (finding 4)
        for (int q = 0; q < nd_; q++) A(q, q) += lam;
        for (int q = 3; q < nd_; q++) {
          A(q, q) += c_.mu * pk * kvec[q - 3];
          b[q] += c_.mu * pk * kvec[q - 3] * pr[q - 3] * (free_[q] ? T(1) : T(0));
        }
        for (int j_ : c_.tw_joints) {
          if (free_[jcol_[j_]]) {
            T bkj = bk_ ? (*bk_)[j_] : T(1);
            int c0_ = jcol_[j_], p_ = S.parent[j_];
            M3 Wp_ = p_ >= 0 ? W[p_] : M3::Identity();
            M3 WQ = Wp_ * S.Q[j_];
            M3 Dg = M3::Zero(); Dg(0, 0) = bkj; Dg(1, 1) = c_.twist_k[j_]; Dg(2, 2) = bkj;
            M3 Mb = WQ * Dg * WQ.transpose() - M3::Identity();
            T kj = c_.mu * pk * kvec[c0_ - 3];
            A.block(c0_, c0_, 3, 3) += kj * Mb;
            V3 prv(pr[c0_ - 3], pr[c0_ - 2], pr[c0_ - 1]);
            b.segment(c0_, 3) += kj * (Mb * prv);
          }
        }
        lu_.compute(A);
        d = lu_.solve(b);
        for (int q = 0; q < nd_; q++) if (!free_[q]) d[q] = 0;
        if (attempt == n_pass - 1) break;
        T mm = 0;
        for (int q = 3; q < nd_; q++) mm = std::max(mm, std::abs(d[q]));
        VX dd_ = d * (mm > T(0.35) ? T(0.35) / mm : T(1));
        V3 root_raw; std::vector<V3> raw, cl_rv;
        apply(root, rv, W, dd_, root_raw, raw, false);
        clampw(raw, cl_rv);
        std::vector<int> hit;
        for (int j : S.dof_joints) {
          T m = 0;
          for (int a = 0; a < 3; a++) m = std::max(m, std::abs(cl_rv[j][a] - raw[j][a]));
          if (m > T(1e-9)) hit.push_back(j);
        }
        if (hit.empty()) {
          if (mm <= T(0.35)) { have_pre = true; pre_root = root + d.head(3); pre_rv = cl_rv; }
          break;
        }
        for (int j : hit) for (int q = 0; q < jk_[j]; q++) free_[jcol_[j] + q] = 0;
        n_as++;
      }
      T m = nd_ > 3 ? T(d.cwiseAbs().tail(nd_ - 3).maxCoeff()) : T(0);  // RVS1 (finding 3): maxCoeff of an empty block read past the end of d (Eigen assert in the checked build); the loader refuses such a skeleton too
      if (m > T(0.35)) d *= T(0.35) / m;
      V3 root2; std::vector<V3> rv2;
      if (have_pre && m <= T(0.35)) { root2 = pre_root; rv2 = pre_rv; }
      else { std::vector<V3> tmp; apply(root, rv, W, d, root2, tmp, true); rv2 = tmp; }
      fk(root2, rv2, P2, W2, L2);
      T c2 = cost(P2, rv2, W2);
      // Nielsen damping update
      T pred = T(2) * d.dot(b) - d.dot(A * d) + lam * d.dot(d);
      T rho = pred > T(1e-30) ? (c0 - c2) / pred : (c2 <= c0 ? T(1) : T(-1));
      const T tie = (it == 1 && g_.STOP_KEEP && g_.TIE_EPS > 0) ? std::min(T(g_.TIE_EPS) * (T(1) + std::abs(c0)), T(0.5 * g_.STOP_ABS)) : T(0);
      const bool tie_case = tie > 0 && std::abs(c0 - c2) <= tie;
      if (!((c2 <= c0 && rho > 0) || tie_case)) {
        rejected++;
        lam = std::min(lam * nu, c_.lam_max);
        nu *= 2;
        if (lam >= c_.lam_max && rejected > 3) { capped = false; break; }
        continue;
      }
      {
        T t3 = T(2) * rho - T(1);
        lam = std::max(lam * std::max(T(1.0) / T(3.0), T(1) - t3 * t3 * t3), c_.lam_min);
      }
      nu = 2;
      T dc = c0 - c2;
      if (it == 1 && g_.STOP_KEEP && dc < T(g_.STOP_ABS)) { capped = false; break; }
      c0 = c2;
      root = root2; rv = rv2; P = P2; W = W2; L = L2;
      T dmax = d.cwiseAbs().maxCoeff();
      T dcost_ = cl.has_dcost ? cl.dcost : T(g_.DCOST_TOL);
      T srel_ = cl.has_stop_rel ? cl.stop_rel : T(g_.STOP_REL);
      if ((dmax < tol_ || dc < dcost_ + srel_ * c0) && it > 1 && lam <= T(1)) { capped = false; break; }
    }
    if (it > max_iter_) it = max_iter_;  // python's loop variable after exhausting range(1, max+1)
    const bool deadline_hit = budget_cut && capped;  // the loop ran out of the budget (not of the user's max_iter, not converged): Python's deadline exit: capped False, deadline_hit True
    if (deadline_hit) capped = false;
    Result<T> out;
    out.root = root; out.rv = rv; out.P = P; out.W = W; out.L = L; out.deadline_hit = deadline_hit;
    out.iters = it; out.rejected = rejected; out.active_set_passes = n_as; out.capped = capped; out.cost = c0; out.lam = lam;
    return out;
  }

 private:
  Skel<T> S_;
  Cfg<T> c_;
  Globals<T> g_;
  int ndof_ = 0, nd_ = 0;
  std::vector<int> jcol_, jk_, balls_, hinges_;
  bool stop_b_ = false, stop_h_ = false;
  const Reference<T> *ref_ = nullptr, *prior_ref_ = nullptr;
  const std::vector<V3> *wref_ = nullptr;
  const VX *bk_ = nullptr;
  std::vector<std::vector<int>> sg_;
  Reference<T> rest_store_;
  const Reference<T> *rest_ptr_ = nullptr;
  MX Jw_, A_, Jf_;
  VX ew_;
#if PUPPET_LU
  Eigen::PartialPivLU<MX> lu_;
#else
  Eigen::LDLT<MX> lu_;  // REVIEW (fast): A is symmetric positive definite, Cholesky instead of LU
#endif
  std::vector<V3> axw_;  // world hinge axis of every joint (valid for hinge dof joints) for the current W
  int T_springs_ = 0;

  const Reference<T> &rest_ref() {
    if (!rest_ptr_) {
      std::vector<V3> rv(S_.N, V3::Zero()), P;
      std::vector<M3> W, L;
      fk(S_.P0[0], rv, P, W, L);
      rest_store_.rv = rv; rest_store_.P = P; rest_store_.W = W;
      rest_ptr_ = &rest_store_;
    }
    return *rest_ptr_;
  }

  void fk(const V3 &root, const std::vector<V3> &rv, std::vector<V3> &P, std::vector<M3> &W, std::vector<M3> &L) const {
    const int N = S_.N;
    P.resize(N); W.resize(N); L.resize(N);
    for (int i = 0; i < N; i++) L[i] = S_.Q[i] * exp_b<T>(rv[i]) * S_.Q[i].transpose();
    W[0] = L[0]; P[0] = root;
    for (size_t lv = 1; lv < S_.levels.size(); lv++)
      for (int j : S_.levels[lv]) {
        int pa = S_.parent[j];
        W[j] = W[pa] * L[j];
        P[j] = P[pa] + W[pa] * S_.off[j];
      }
  }

  V3 axis_w(const std::vector<M3> &W, int j) const {
    int p = S_.parent[j];
    M3 Wp = p >= 0 ? W[p] : M3::Identity();
    return Wp * (S_.Q[j] * S_.hax[j]);
  }

  void prep_axes(const std::vector<M3> &W) {
    axw_.resize(S_.N);
    for (int j : S_.dof_joints) if (S_.is_hinge[j]) axw_[j] = axis_w(W, j);
  }

  // Jacobian rows of the points P[Tj[t]] (3T x nd), written into J (3T rows from row0 of Jw_ when J == nullptr)
  void jac(const std::vector<V3> &P, const int *Tj, int Tn, int row0, MX *J) { jac_core(P, Tj, Tn, J ? *J : Jw_, J ? 0 : row0); }
  void jac_into(MX &J, const std::vector<V3> &P, const int *Tj, int Tn) { jac_core(P, Tj, Tn, J, 0); }
  void jac_core(const std::vector<V3> &P, const int *Tj, int Tn, MX &J, int row0) {
    J.block(row0, 0, 3 * Tn, nd_).setZero();
    for (int t = 0; t < Tn; t++) {
      int tj = Tj[t];
      for (int a = 0; a < 3; a++) J(row0 + 3 * t + a, a) = 1;
      for (int j : S_.dof_joints) {
        if (!S_.is_anc(tj, j)) continue;
        V3 D = P[tj] - P[j];
        M3 Sk = -skew<T>(D);
        int c0 = jcol_[j];
        if (S_.is_hinge[j]) {
          V3 col = Sk * axw_[j];
          for (int a = 0; a < 3; a++) J(row0 + 3 * t + a, c0) = col[a];
        } else {
          for (int a = 0; a < 3; a++) for (int c = 0; c < 3; c++) J(row0 + 3 * t + a, c0 + c) = Sk(a, c);
        }
      }
    }
  }

  void prior_vec(const std::vector<M3> &W, const std::vector<V3> &rv, const Reference<T> &ref, VX &out) const {
    out.setZero(nd_ - 3);
    for (int j : balls_) {
      V3 r = log_b<T>(exp_b<T>(ref.rv[j]) * exp_b<T>(rv[j]).transpose());
      int p = S_.parent[j];
      M3 Wp = p >= 0 ? W[p] : M3::Identity();
      V3 v = Wp * (S_.Q[j] * r);
      for (int k = 0; k < 3; k++) out[jcol_[j] - 3 + k] = v[k];
    }
    if (c_.hinge_prior)
      for (int j : hinges_) out[jcol_[j] - 3] = ref.rv[j].dot(S_.hax[j]) - rv[j].dot(S_.hax[j]);
  }

  T prior_cost(const std::vector<V3> &rv, const Reference<T> &ref, const VX *ks) const {
    T c = 0;
    for (int j : balls_) {
      T kk = c_.use_stiff ? c_.k_all[j] : T(1);
      if (ks) kk = kk * (*ks)[j];
      V3 d = log_b<T>(exp_b<T>(ref.rv[j]).transpose() * exp_b<T>(rv[j]));
      T tk = c_.twist_k[j], bk = bk_ ? (*bk_)[j] : T(1);
      c += kk * (bk * d[0] * d[0] + tk * d[1] * d[1] + bk * d[2] * d[2]);
    }
    for (int j : hinges_) {
      T kk = c_.use_stiff ? c_.k_all[j] : T(1);
      if (ks) kk = kk * (*ks)[j];
      c += kk * (rv[j] - ref.rv[j]).squaredNorm();
    }
    return c_.mu * c;
  }

  T share_cost(const std::vector<V3> &rv, const Reference<T> &ref) const {
    T c = 0;
    for (auto &g : sg_) {
      int k = (int)g.size();
      std::vector<V3> s(k);
      V3 mean = V3::Zero();
      for (int a = 0; a < k; a++) { s[a] = S_.Q[g[a]] * (rv[g[a]] - ref.rv[g[a]]); mean += s[a]; }
      mean /= T(k);
      for (int a = 0; a < k; a++) c += (s[a] - mean).squaredNorm();
    }
    return c_.share_w * c;
  }

  int share_rows(const std::vector<M3> &W, const std::vector<V3> &rv, const Reference<T> &ref, int r) {
    T sw = std::sqrt(c_.share_w);
    for (auto &g : sg_) {
      int k = (int)g.size();
      std::vector<V3> s(k);
      V3 mean = V3::Zero();
      for (int a = 0; a < k; a++) { s[a] = S_.Q[g[a]] * (rv[g[a]] - ref.rv[g[a]]); mean += s[a]; }
      mean /= T(k);
      MX B = MX::Zero(3 * k, nd_);
      for (int a = 0; a < k; a++)
        for (int bb = 0; bb < k; bb++) {
          T coef = (a == bb ? T(1) : T(0)) - T(1) / T(k);
          int jb = g[bb], pb = S_.parent[jb];
          M3 Wpb = pb >= 0 ? W[pb] : M3::Identity();
          int cb = jcol_[jb];
          B.block(3 * a, cb, 3, 3) += coef * Wpb.transpose();
        }
      for (int a = 0; a < k; a++) {
        V3 e = (mean - s[a]) * sw;
        for (int q = 0; q < 3; q++) { Jw_.row(r + 3 * a + q) = B.row(3 * a + q) * sw; ew_[r + 3 * a + q] = e[q]; }
      }
      r += 3 * k;
    }
    return r;
  }

  static V3 sw_fn(const V3 &Pr, const V3 &Pe, const V3 &Pm, const M3 &Wp, const V3 &ul, T l1, T l2) {
    V3 ax = Pe - Pr;
    T L_ = ax.norm();
    if (L_ < T(1e-6)) return V3::Zero();
    V3 a = ax / L_;
    T x = (L_ * L_ + l1 * l1 - l2 * l2) / (T(2) * L_);
    T rho2 = l1 * l1 - x * x;
    if (rho2 <= T(1e-10)) return V3::Zero();
    V3 u = Wp * ul;
    u = u - (u.dot(a)) * a;
    T nu = u.norm();
    if (nu < T(1e-4)) return V3::Zero();
    T f = std::min(nu / T(0.3), T(1));
    f = f * f;
    return std::sqrt(f) * (Pr + x * a + std::sqrt(rho2) * u / nu - Pm);
  }

  template <class SwT>
  int sw_rows(const std::vector<SwT> &swc, const std::vector<V3> &P, const std::vector<M3> &W, int r) {
    const int K = (int)swc.size();
    MX Jall(9 * K, nd_);
    std::vector<int> tj;
    for (auto &w : swc) { tj.push_back(w.r); tj.push_back(w.e); tj.push_back(w.m); }
    jac_into(Jall, P, tj.data(), 3 * K);
    const T eps = T(1e-6);
    for (int k = 0; k < K; k++) {
      auto &w = swc[k];
      int par = S_.parent[w.r];
      M3 Wp = par >= 0 ? W[par] : M3::Identity();
      V3 base = sw_fn(P[w.r], P[w.e], P[w.m], Wp, w.ul, w.l1, w.l2);
      for (int a = 0; a < 3; a++) ew_[r + 3 * k + a] = base[a];
      MX Jo = MX::Zero(3, nd_);
      if (base.squaredNorm() != T(0) || base[0] != T(0) || base[1] != T(0) || base[2] != T(0)) {
        MX Jr_ = Jall.middleRows(9 * k, 3), Je_ = Jall.middleRows(9 * k + 3, 3), Jm_ = Jall.middleRows(9 * k + 6, 3);
        MX Jw_p = MX::Zero(3, nd_);
        if (par >= 0) {
          for (int j_ : S_.dof_joints) {
            if (j_ == par || S_.is_anc(par, j_)) {
              int c0_ = jcol_[j_];
              if (S_.is_hinge[j_]) Jw_p.col(c0_) = axis_w(W, j_);
              else Jw_p.block(0, c0_, 3, 3) = M3::Identity();
            }
          }
        }
        for (int a = 0; a < 3; a++) {
          V3 dd = V3::Zero(); dd[a] = eps;
          V3 dr = (sw_fn(P[w.r] + dd, P[w.e], P[w.m], Wp, w.ul, w.l1, w.l2) - base) / eps;
          V3 de = (sw_fn(P[w.r], P[w.e] + dd, P[w.m], Wp, w.ul, w.l1, w.l2) - base) / eps;
          V3 dm = (sw_fn(P[w.r], P[w.e], P[w.m] + dd, Wp, w.ul, w.l1, w.l2) - base) / eps;
          V3 dw = (sw_fn(P[w.r], P[w.e], P[w.m], exp_b<T>(dd) * Wp, w.ul, w.l1, w.l2) - base) / eps;
          Jo += dr * Jr_.row(a) + de * Je_.row(a) + dm * Jm_.row(a) + dw * Jw_p.row(a);
        }
      }
      T ssw = std::sqrt(c_.swivel_w);
      for (int a = 0; a < 3; a++) { Jw_.row(r + 3 * k + a) = -Jo.row(a) * ssw; ew_[r + 3 * k + a] = base[a] * ssw; }
    }
    return r + 3 * K;
  }

  // _apply: returns the new root and rotation vectors; clamp = apply the widened stops
  void apply(const V3 &root, const std::vector<V3> &rv, const std::vector<M3> &W, const VX &d, V3 &root_out, std::vector<V3> &rv_out, bool clamp) const {
    root_out = root + d.head(3);
    std::vector<V3> out = rv;
    for (int j : S_.dof_joints) {
      int c0 = jcol_[j];
      if (S_.is_hinge[j]) {
        out[j] = log_b<T>(exp_b<T>(V3(d[c0] * S_.hax[j])) * exp_b<T>(rv[j]));
      } else {
        V3 w(d[c0], d[std::min(c0 + 1, nd_ - 1)], d[std::min(c0 + 2, nd_ - 1)]);
        int p = S_.parent[j];
        M3 Wp = p >= 0 ? W[p] : M3::Identity();
        const M3 &Q = S_.Q[j];
        M3 Lj = Q * exp_b<T>(rv[j]) * Q.transpose();
        V3 wl = Wp.transpose() * w;
        M3 Ln = exp_b<T>(wl) * Lj;
        out[j] = log_b<T>(Q.transpose() * Ln * Q);
      }
    }
    if (clamp) clampw(out, rv_out); else rv_out = out;
  }

  void clampw(const std::vector<V3> &rv_in, std::vector<V3> &rv) const {
    rv = rv_in;
    const std::vector<V3> &r0 = *wref_;
    if (stop_b_)
      for (int j : balls_)
        for (int a = 0; a < 3; a++) rv[j][a] = std::min(std::max(rv[j][a], std::min(S_.lo[j][a], r0[j][a])), std::max(S_.hi[j][a], r0[j][a]));
    if (stop_h_)
      for (int j : hinges_) {
        const V3 &ax = S_.hax[j];
        T a = rv[j].dot(ax), a0 = r0[j].dot(ax);
        T ac = std::min(std::max(a, std::min(S_.hlo[j], a0)), std::max(S_.hhi[j], a0));
        rv[j] = rv[j] + (ac - a) * ax;
      }
    if (stop_b_)
      for (auto &ru : S_.rules) {
        int j = ru.j;
        if (!is_dof(j) || S_.is_hinge[j]) continue;
        V3 rw = S_.Q[j] * rv[j];
        V3 comp = ru.A * rw;
        V3 c0 = ru.A * (S_.Q[j] * r0[j]);
        V3 c2;
        for (int a = 0; a < 3; a++) c2[a] = std::min(std::max(comp[a], std::min(ru.lo[a], c0[a])), std::max(ru.hi[a], c0[a]));
        V3 dlt = (c2 - comp).cwiseProduct(ru.act);
        rv[j] = S_.Q[j].transpose() * (rw + ru.A.transpose() * dlt);
      }
    for (int j = 0; j < S_.N; j++) if (!S_.dof_mask[j]) rv[j].setZero();
  }
  bool is_dof(int j) const { return jcol_[j] >= 0; }
};

}  // namespace puppet
