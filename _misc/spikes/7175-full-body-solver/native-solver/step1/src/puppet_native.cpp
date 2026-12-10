// SPDX-FileCopyrightText: 2026 Bforartists Authors
//
// SPDX-License-Identifier: GPL-2.0-or-later
// puppet_native: CPython extension module (C API + buffer protocol, no numpy C API) holding the C++ port of the "puppet" full body IK inner solve (PuppetSolver.solve of the kit v6.1).
//
//   puppet_native.NativePuppetSolver(skeleton, settings, globals)      created once, holds its workspaces
//   solver.solve(root, rv, ref_rv, ref_W, ref_P, pins=(), drag=None, *, <the keyword arguments of PuppetSolver.solve>, budget=None)
//   solver.set_geometry(off, rest_len)                                  the two parts of the skeleton that the rig can re-measure between calls
//   solver.stats()                                                      counters + workspace bytes
//
// Marshalling schema = nspack.pack_call (the names of the dict entries are the same without the "s." / "g." prefix). Arrays come through the buffer protocol (float64 / float32 / ints /
// bool, any strides) or, as a slow fallback, nested sequences. solve() returns (buffer, iters, rejected, active_set_passes, capped, deadline_hit, cost, lam); buffer is a bytearray holding
// float64: root[3], rv[N*3], P[N*3], W[N*9], L[N*9].
//
// Rules: double precision only; no global state (every object owns everything; several solver objects may exist and may be used from several threads, ONE call at a time per object: a second
// concurrent call on the same object raises RuntimeError); the GIL is released during the solve; the clock is never read (the iteration budget is an input); anything that is not ported raises
// NotImplementedError, bad shapes / sizes / indices / non finite numbers raise ValueError / TypeError, a non finite result raises FloatingPointError. Never a silent wrong result.
#define PY_SSIZE_T_CLEAN
#include <Python.h>

#include <atomic>
#include <cmath>
#include <cstdint>  // RVS1 (finding 5)
#include <cstring>
#include <memory>
#include <string>
#include <vector>

#include "puppet_solver.hpp"

#ifndef PUPPET_NATIVE_BUILD
#define PUPPET_NATIVE_BUILD "default"
#endif
#define PUPPET_NATIVE_VERSION "1.0-step1"

using puppet::Unsupported;
using D = double;
using V3 = Eigen::Matrix<D, 3, 1>;
using M3 = Eigen::Matrix<D, 3, 3>;
using VX = Eigen::Matrix<D, Eigen::Dynamic, 1>;

namespace {

constexpr int kMaxJoints = 4096;
constexpr int kMaxIter = 100000;

// ------------------------------------------------------------------------------------------------------------------------------- errors
struct PyFail {};  // a Python exception is already set

[[noreturn]] void fail(PyObject *type, const std::string &msg) {
  PyErr_SetString(type, msg.c_str());
  throw PyFail();
}
[[noreturn]] void bad(const std::string &msg) { fail(PyExc_ValueError, msg); }

// ------------------------------------------------------------------------------------------------------------------------------- number / array parsing
double to_double(PyObject *o, const char *name) {
  if (PyUnicode_Check(o) || PyBytes_Check(o)) fail(PyExc_TypeError, std::string(name) + ": expected a number");
  double v = PyFloat_AsDouble(o);
  if (v == -1.0 && PyErr_Occurred()) throw PyFail();
  return v;
}

double finite_double(PyObject *o, const char *name) {
  double v = to_double(o, name);
  if (!std::isfinite(v)) bad(std::string(name) + ": not finite");
  return v;
}

long long to_ll(PyObject *o, const char *name) {
  if (PyFloat_Check(o) || PyUnicode_Check(o)) fail(PyExc_TypeError, std::string(name) + ": expected an integer");
  PyObject *ix = PyNumber_Index(o);
  if (!ix) throw PyFail();
  long long v = PyLong_AsLongLong(ix);
  Py_DECREF(ix);
  if (v == -1 && PyErr_Occurred()) throw PyFail();
  return v;
}

int to_index(PyObject *o, const char *name, int lo, int hi) {  // lo <= value < hi
  long long v = to_ll(o, name);
  if (v < lo || v >= hi) bad(std::string(name) + ": index " + std::to_string(v) + " out of range [" + std::to_string(lo) + ", " + std::to_string(hi) + ")");
  return (int)v;
}

bool to_bool(PyObject *o, const char *name) {
  int r = PyObject_IsTrue(o);
  if (r < 0) throw PyFail();
  (void)name;
  return r != 0;
}

// RVS1 (finding 5): an element is read with the size the buffer reports (itemsize), never more. The old reader took the size from the format letter only: an exporter whose itemsize is smaller
// read past the end of its buffer, and 'l' / 'L' were a fixed 4 bytes (8 on Linux / macOS). A size that does not fit the letter is refused.
bool elem_size_ok(char f, Py_ssize_t sz) {
  switch (f) {
    case 'd': return sz == 8;
    case 'f': return sz == 4;
    case 'q': case 'Q': case 'l': case 'L': case 'i': case 'I': case 'h': case 'H': case 'b': case 'B': return sz == 1 || sz == 2 || sz == 4 || sz == 8;
    case '?': return sz == 1;
    default: return false;
  }
}

double read_elem(const char *p, char f, Py_ssize_t sz) {  // RVS1 (finding 5): sz checked by elem_size_ok before the first read
  const bool is_signed = f == 'q' || f == 'l' || f == 'i' || f == 'h' || f == 'b';
  switch (f) {
    case 'd': { double v; memcpy(&v, p, 8); return v; }
    case 'f': { float v; memcpy(&v, p, 4); return v; }
    case '?': { unsigned char v; memcpy(&v, p, 1); return v ? 1.0 : 0.0; }
    default: break;
  }
  switch (sz) {
    case 1: if (is_signed) { int8_t v; memcpy(&v, p, 1); return (double)v; } else { uint8_t v; memcpy(&v, p, 1); return (double)v; }
    case 2: if (is_signed) { int16_t v; memcpy(&v, p, 2); return (double)v; } else { uint16_t v; memcpy(&v, p, 2); return (double)v; }
    case 4: if (is_signed) { int32_t v; memcpy(&v, p, 4); return (double)v; } else { uint32_t v; memcpy(&v, p, 4); return (double)v; }
    default: if (is_signed) { int64_t v; memcpy(&v, p, 8); return (double)v; } else { uint64_t v; memcpy(&v, p, 8); return (double)v; }
  }
}

// RVS1 (finding 1): every sequence handed in is read from an immutable SNAPSHOT (a new tuple that owns references to its items). PySequence_Fast returned a list itself; reading an item can run Python
// code (__float__ / __index__) that empties or shrinks that list, and the stale size / borrowed items then read freed memory (access violation, proven in review/scripts/boundary_poc.py).
struct Ref {  // RVS1 (finding 1): owned reference, released on every path (also when a C++ exception unwinds)
  PyObject *o;
  explicit Ref(PyObject *p) : o(p) {}
  ~Ref() { Py_XDECREF(o); }
  Ref(const Ref &) = delete;
  Ref &operator=(const Ref &) = delete;
};

PyObject *snapshot(PyObject *o, const std::string &msg) {  // RVS1 (finding 1): new reference to a tuple holding the items of o, or throws
  PyObject *t = PySequence_Tuple(o);
  if (!t) {
    if (PyErr_ExceptionMatches(PyExc_TypeError)) { PyErr_Clear(); fail(PyExc_TypeError, msg); }
    throw PyFail();
  }
  return t;
}

PyObject *dict_items(PyObject *d) {  // RVS1 (finding 1): new reference to a private list of (key, value) tuples. PyDict_Next handed out a borrowed key / value that a key's __index__ could free by deleting the entry
  PyObject *l = PyDict_Items(d);
  if (!l) throw PyFail();
  return l;
}

void flatten(PyObject *o, std::vector<double> &out, const char *name, int depth) {
  if (depth > 4) bad(std::string(name) + ": nesting too deep");
  if (PyUnicode_Check(o) || PyBytes_Check(o) || PyByteArray_Check(o)) fail(PyExc_TypeError, std::string(name) + ": expected numbers");
  if (PyFloat_Check(o) || PyLong_Check(o) || (PyNumber_Check(o) && !PySequence_Check(o))) { out.push_back(to_double(o, name)); return; }
  Ref seq(snapshot(o, std::string(name) + ": expected a number or a sequence of numbers"));  // RVS1 (finding 1): immutable snapshot
  const Py_ssize_t n = PyTuple_GET_SIZE(seq.o);
  for (Py_ssize_t i = 0; i < n; i++) flatten(PyTuple_GET_ITEM(seq.o, i), out, name, depth + 1);  // RVS1 (finding 1): the tuple owns its items, user code cannot change it
}

std::string shape_str(const std::vector<Py_ssize_t> &d) {
  std::string s = "(";
  for (size_t i = 0; i < d.size(); i++) s += (i ? ", " : "") + (d[i] < 0 ? std::string("n") : std::to_string((long long)d[i]));
  return s + (d.size() == 1 ? ",)" : ")");
}

// reads an array of the expected shape (entries < 0 = any length) into a flat vector of doubles. Buffer protocol first (any strides), nested sequences as the slow fallback.
void get_array(PyObject *o, const char *name, const std::vector<Py_ssize_t> &dims, std::vector<double> &out, bool finite = true) {
  out.clear();
  bool done = false;
  if (PyObject_CheckBuffer(o) && !PyBytes_Check(o) && !PyByteArray_Check(o)) {
    Py_buffer v;
    if (PyObject_GetBuffer(o, &v, PyBUF_STRIDES | PyBUF_FORMAT) == 0) {
      struct Rel { Py_buffer *b; ~Rel() { PyBuffer_Release(b); } } rel{&v};
      if (v.ndim != (int)dims.size() && !(v.ndim == 0 && dims.size() == 0)) bad(std::string(name) + ": expected " + std::to_string(dims.size()) + " dimension(s) " + shape_str(dims) + ", got " + std::to_string(v.ndim));
      for (int i = 0; i < v.ndim; i++)
        if (dims[i] >= 0 && v.shape[i] != dims[i]) {
          std::vector<Py_ssize_t> got(v.shape, v.shape + v.ndim);
          bad(std::string(name) + ": expected shape " + shape_str(dims) + ", got " + shape_str(got));
        }
      char f = v.format ? v.format[0] : 'B';
      if (f == '<' || f == '=' || f == '@' || f == '!' || f == '>') {
        if (f == '>' || f == '!') bad(std::string(name) + ": big endian arrays are not supported");
        f = v.format[1];
      }
      if (v.itemsize <= 0) bad(std::string(name) + ": bad item size");
      if (!elem_size_ok(f, v.itemsize)) bad(std::string(name) + ": unsupported array element type '" + std::string(v.format ? v.format : "?") + "' (item size " + std::to_string((long long)v.itemsize) + ")");  // RVS1 (finding 5)
      size_t total = 1;
      for (int i = 0; i < v.ndim; i++) {  // RVS1 (finding 5): checked before each product (no wrap around)
        if (v.shape[i] < 0) bad(std::string(name) + ": bad shape");
        if (v.shape[i] > 0 && total > ((size_t)1 << 26) / (size_t)v.shape[i]) bad(std::string(name) + ": array too large");
        total *= (size_t)v.shape[i];
      }
      out.reserve(total);
      std::vector<Py_ssize_t> idx(v.ndim, 0);
      for (size_t k = 0; k < total; k++) {
        const char *p = (const char *)v.buf;
        for (int i = 0; i < v.ndim; i++) p += idx[i] * v.strides[i];
        out.push_back(read_elem(p, f, v.itemsize));  // RVS1 (finding 5)
        for (int i = v.ndim - 1; i >= 0; i--) { if (++idx[i] < v.shape[i]) break; idx[i] = 0; }
      }
      done = true;
    } else PyErr_Clear();
  }
  if (!done) {
    flatten(o, out, name, 0);
    // flattened sequence: only the total can be checked
    bool any_free = false;
    size_t want = 1;
    for (auto d : dims) { if (d < 0) any_free = true; else want *= (size_t)d; }
    if (!any_free && out.size() != want) bad(std::string(name) + ": expected " + std::to_string(want) + " numbers for shape " + shape_str(dims) + ", got " + std::to_string(out.size()));
    if (any_free && want && out.size() % want != 0) bad(std::string(name) + ": length " + std::to_string(out.size()) + " does not fit shape " + shape_str(dims));
  }
  if (finite)
    for (double x : out) if (!std::isfinite(x)) bad(std::string(name) + ": contains NaN or inf");
}

void get_ints(PyObject *o, const char *name, std::vector<Py_ssize_t> dims, std::vector<int> &out, int lo, int hi) {  // lo <= each < hi
  std::vector<double> t;
  get_array(o, name, dims, t, true);
  out.resize(t.size());
  for (size_t i = 0; i < t.size(); i++) {
    double x = t[i];
    if (x != std::floor(x) || x < lo || x >= hi) bad(std::string(name) + ": index " + std::to_string(x) + " out of range [" + std::to_string(lo) + ", " + std::to_string(hi) + ") or not an integer");
    out[i] = (int)x;
  }
}

PyObject *dget(PyObject *d, const char *key, bool required = true) {
  PyObject *v = PyDict_GetItemString(d, key);  // borrowed
  if (!v && required) bad(std::string("missing entry '") + key + "'");
  return v;
}

// ------------------------------------------------------------------------------------------------------------------------------- solver object
struct Impl {
  std::unique_ptr<puppet::Solver<D>> sv;
  int N = 0;
  std::atomic_flag busy = ATOMIC_FLAG_INIT;
  long long n_calls = 0, n_iters = 0, n_errors = 0, n_budget_cut = 0;
};

struct SolverObject {
  PyObject_HEAD
  Impl *impl;
};

V3 v3_of(const std::vector<double> &v, size_t i = 0) { return V3(v[3 * i], v[3 * i + 1], v[3 * i + 2]); }
M3 m3_of(const std::vector<double> &v, size_t i = 0) {
  M3 m;
  for (int a = 0; a < 3; a++) for (int b = 0; b < 3; b++) m(a, b) = v[9 * i + 3 * a + b];
  return m;
}

void build(Impl *im, PyObject *skel, PyObject *set, PyObject *glob) {
  if (!PyDict_Check(skel) || !PyDict_Check(set) || !PyDict_Check(glob)) fail(PyExc_TypeError, "skeleton, settings and globals must be dicts");
  std::vector<double> t;
  puppet::Skel<D> S;
  {
    PyObject *o = dget(skel, "N");
    long long n = to_ll(o, "N");
    if (n < 1 || n > kMaxJoints) bad("N: need 1 <= N <= " + std::to_string(kMaxJoints));
    S.N = (int)n;
  }
  const int N = S.N;
  std::vector<int> iv;
  get_ints(dget(skel, "parent"), "parent", {N}, iv, -1, N);
  S.parent = iv;
  if (S.parent[0] != -1) bad("parent[0] must be -1 (joint 0 is the root)");
  for (int i = 1; i < N; i++) if (S.parent[i] < 0 || S.parent[i] >= i) bad("parent[" + std::to_string(i) + "] must be a joint with a smaller index (parents before children)");
  get_ints(dget(skel, "kind"), "kind", {N}, iv, 0, 4);
  std::vector<int> kind = iv;
  S.Q.resize(N); S.off.resize(N); S.P0.resize(N); S.hax.resize(N); S.lo.resize(N); S.hi.resize(N); S.hlo.resize(N); S.hhi.resize(N); S.rest_len.resize(N);
  S.is_hinge.assign(N, 0); S.kind_ball.assign(N, 0); S.is_end.assign(N, 0); S.dof_mask.assign(N, 0);
  get_array(dget(skel, "Q"), "Q", {N, 3, 3}, t);  for (int i = 0; i < N; i++) S.Q[i] = m3_of(t, i);
  get_array(dget(skel, "P0"), "P0", {N, 3}, t);   for (int i = 0; i < N; i++) S.P0[i] = v3_of(t, i);
  get_array(dget(skel, "hinge_axis_loc"), "hinge_axis_loc", {N, 3}, t); for (int i = 0; i < N; i++) S.hax[i] = v3_of(t, i);
  get_array(dget(skel, "lo"), "lo", {N, 3}, t);   for (int i = 0; i < N; i++) S.lo[i] = v3_of(t, i);
  get_array(dget(skel, "hi"), "hi", {N, 3}, t);   for (int i = 0; i < N; i++) S.hi[i] = v3_of(t, i);
  get_array(dget(skel, "hlo"), "hlo", {N}, t);    for (int i = 0; i < N; i++) S.hlo[i] = t[i];
  get_array(dget(skel, "hhi"), "hhi", {N}, t);    for (int i = 0; i < N; i++) S.hhi[i] = t[i];
  get_array(dget(skel, "off"), "off", {N, 3}, t); for (int i = 0; i < N; i++) S.off[i] = v3_of(t, i);
  get_array(dget(skel, "rest_len"), "rest_len", {N}, t); for (int i = 0; i < N; i++) S.rest_len[i] = t[i];
  for (int i = 0; i < N; i++) {
    int k = kind[i];
    S.kind_ball[i] = k == 0; S.is_hinge[i] = k == 1; S.is_end[i] = k == 3; S.dof_mask[i] = (k == 0 || k == 1);
    if (S.dof_mask[i]) S.dof_joints.push_back(i);
  }
  if (S.dof_joints.empty()) bad("the skeleton has no ball or hinge joint (Python's solve fails on it too)");  // RVS1 (finding 3): such a skeleton reached an empty maxCoeff (read past the end)
  // ancestors: strict ancestors from the parent array, checked against the given matrix
  std::vector<int> depth(N, 0);
  int maxd = 0;
  for (int i = 1; i < N; i++) { depth[i] = depth[S.parent[i]] + 1; maxd = std::max(maxd, depth[i]); }
  S.levels.assign(maxd + 1, {});
  for (int i = 0; i < N; i++) S.levels[depth[i]].push_back(i);
  S.anc.assign((size_t)N * N, 0);
  for (int i = 1; i < N; i++) for (int p = S.parent[i]; p >= 0; p = S.parent[p]) S.anc[(size_t)i * N + p] = 1;
  get_array(dget(skel, "anc"), "anc", {N, N}, t);
  for (size_t i = 0; i < t.size(); i++) if ((t[i] != 0.0) != (S.anc[i] != 0)) bad("anc is not the ancestor matrix of parent (anc[t, p] = p is a strict ancestor of t)");
  // rules (anatomical component limits of ball joints)
  get_ints(dget(skel, "rules_j"), "rules_j", {-1}, iv, 0, N);
  const int nr = (int)iv.size();
  std::vector<int> rj = iv;
  std::vector<double> rA, rlo, rhi, ract;
  get_array(dget(skel, "rules_A"), "rules_A", {nr, 3, 3}, rA);
  get_array(dget(skel, "rules_lo"), "rules_lo", {nr, 3}, rlo);
  get_array(dget(skel, "rules_hi"), "rules_hi", {nr, 3}, rhi);
  get_array(dget(skel, "rules_act"), "rules_act", {nr, 3}, ract);
  S.rule_of.assign(N, -1);
  for (int q = 0; q < nr; q++) {
    puppet::Rule<D> ru;
    ru.j = rj[q];
    ru.A = m3_of(rA, q); ru.lo = v3_of(rlo, q); ru.hi = v3_of(rhi, q); ru.act = v3_of(ract, q);
    S.rule_of[ru.j] = q;
    S.rules.push_back(ru);
  }
  // ---- settings
  puppet::Cfg<D> c;
  auto sf = [&](const char *k) { return finite_double(dget(set, k), k); };
  auto sb = [&](const char *k) { return to_bool(dget(set, k), k); };
  c.w_pin = sf("w_pin"); c.w_drag = sf("w_drag"); c.orient_w = sf("orient_w"); c.mu = sf("mu"); c.lam_min = sf("lam_min"); c.lam_max = sf("lam_max"); c.drag_clamp = sf("drag_clamp");
  c.hold_w = sf("hold_w"); c.share_w = sf("share_w"); c.swivel_w = sf("swivel_w"); c.root_w = sf("root_w"); c.limit_w = sf("limit_w"); c.limit_w_hinge = sf("limit_w_hinge");
  double mi = sf("max_iter");
  if (mi < 0 || mi > kMaxIter || mi != std::floor(mi)) bad("max_iter: need an integer in [0, " + std::to_string(kMaxIter) + "]");
  c.max_iter = (int)mi;
  if (!(c.lam_min > 0) || !(c.lam_max >= c.lam_min)) bad("need 0 < lam_min <= lam_max");
  c.prior_press = sb("prior_press"); c.orient_ref_press = sb("orient_ref_press"); c.hinge_prior = sb("hinge_prior"); c.use_rules = sb("use_rules"); c.use_stiff = sb("use_stiff");
  c.hold_dragged = sb("hold_dragged"); c.hold_when_dragged = sb("hold_when_dragged"); c.hold_when_pinned = sb("hold_when_pinned"); c.use_share = sb("use_share"); c.use_swivel = sb("use_swivel");
  c.swivel_constrained_only = sb("swivel_constrained_only"); c.soft = sb("soft"); c.cost_clamped = sb("cost_clamped");
  c.lim_mode = (int)to_ll(dget(set, "lim_mode"), "lim_mode");
  if (c.lim_mode != 1) throw Unsupported("limit mode other than 'stops' (v53 / stopsc / stopsr / hinge / soft)");
  if (!c.soft) throw Unsupported("soft_limits off (the V5.3 hard clamp)");
  if (sf("dir_w") > 0 || sf("ori_w") > 0 || sf("hpos_w") > 0 || sf("reach_margin") > 0) throw Unsupported("dir / ori / held position priors and the reach rule are not ported");
  c.has_pos_spring = sb("has_pos_spring");
  get_array(dget(set, "pos_spring"), "pos_spring", {N}, t); c.pos_spring = Eigen::Map<VX>(t.data(), N);
  get_array(dget(set, "k_all"), "k_all", {N}, t); c.k_all = Eigen::Map<VX>(t.data(), N);
  get_array(dget(set, "twist_k"), "twist_k", {N}, t); c.twist_k = Eigen::Map<VX>(t.data(), N);
  int ndof = 3;
  for (int j : S.dof_joints) ndof += S.is_hinge[j] ? 1 : 3;
  get_array(dget(set, "kcol"), "kcol", {ndof - 3}, t); c.kcol = Eigen::Map<VX>(t.data(), ndof - 3);
  get_ints(dget(set, "orient_joints"), "orient_joints", {-1}, iv, 0, N); c.orient_joints = iv;
  get_ints(dget(set, "hold_joints"), "hold_joints", {-1}, iv, 0, N); c.hold_joints = iv;
  get_ints(dget(set, "tw_joints"), "tw_joints", {-1}, iv, 0, N); c.tw_joints = iv;
  for (int j : c.tw_joints) if (!S.kind_ball[j]) bad("tw_joints: joint " + std::to_string(j) + " is not a ball joint");
  std::vector<int> goff, gflat;
  get_ints(dget(set, "share_groups_off"), "share_groups_off", {-1}, goff, 0, 1 << 26);
  get_ints(dget(set, "share_groups_flat"), "share_groups_flat", {-1}, gflat, 0, N);
  if (goff.empty() || goff[0] != 0 || goff.back() != (int)gflat.size()) bad("share_groups: offsets do not fit the flat list");
  for (size_t k = 0; k + 1 < goff.size(); k++) {
    if (goff[k + 1] < goff[k]) bad("share_groups: offsets must not decrease");
    std::vector<int> g(gflat.begin() + goff[k], gflat.begin() + goff[k + 1]);
    for (int j : g) if (!S.kind_ball[j]) bad("share_groups: joint " + std::to_string(j) + " is not a ball joint");
    c.share_groups.push_back(g);
  }
  get_ints(dget(set, "swivel_chains"), "swivel_chains", {-1, 3}, iv, 0, N);
  for (size_t k = 0; k + 2 < iv.size() + 0; k += 3) c.swivel_chains.push_back({iv[k], iv[k + 1], iv[k + 2]});
  // ---- globals
  puppet::Globals<D> g;
  auto gf = [&](const char *k) { return finite_double(dget(glob, k), k); };
  auto gi = [&](const char *k, double lo, double hi) {  // RVS1 (finding 4): an integer switch is range checked BEFORE the cast (a double outside int range cast to int is undefined behaviour)
    double x = gf(k);
    if (x != std::floor(x) || x < lo || x > hi) bad(std::string(k) + ": need an integer in [" + std::to_string((long long)lo) + ", " + std::to_string((long long)hi) + "]");
    return (int)x;
  };
  g.NPASS = gi("NPASS", 1, 16);  // RVS1 (finding 4)
  g.STOP_KEEP = to_bool(dget(glob, "STOP_KEEP"), "STOP_KEEP"); g.STOP_ABS = gf("STOP_ABS"); g.EXPAND = to_bool(dget(glob, "EXPAND"), "EXPAND"); g.STOP_ROW_W = gf("STOP_ROW_W");
  g.HOLD_SKIP_SHARED = to_bool(dget(glob, "HOLD_SKIP_SHARED"), "HOLD_SKIP_SHARED"); g.HOLD_DRAGGED_W = gf("HOLD_DRAGGED_W"); g.SHARED_DRAG = gi("SHARED_DRAG", 0, 2); g.CHEST_HOLD_W = gf("CHEST_HOLD_W");  // RVS1 (finding 4)
  g.CHEST_SHARE = to_bool(dget(glob, "CHEST_SHARE"), "CHEST_SHARE"); g.STOP_REL = gf("STOP_REL"); g.DCOST_TOL = gf("DCOST_TOL"); g.SW_SKIP_PINNED = gi("SW_SKIP_PINNED", -1000000, 1000000);  // RVS1 (finding 4)
  if (PyObject *te = dget(glob, "TIE_EPS", false)) {   // optional (not in the recorded instances): see Globals::TIE_EPS
    g.TIE_EPS = finite_double(te, "TIE_EPS");
    if (g.TIE_EPS < 0 || g.TIE_EPS > 1e-6) bad("TIE_EPS: need 0 <= TIE_EPS <= 1e-6");
  }
  if (g.EXPAND) throw Unsupported("EXPAND (step expansion) is not ported");
  im->N = N;
  im->sv.reset(new puppet::Solver<D>(S, c, g));
}

// ------------------------------------------------------------------------------------------------------------------------------- the call
void parse_call(const Impl *im, PyObject *args_root, PyObject *args_rv, PyObject *args_refrv, PyObject *args_refW, PyObject *args_refP, PyObject *pins, PyObject *drag, PyObject **kw, puppet::Call<D> &cl);

PyObject *solver_solve(PyObject *self_, PyObject *args, PyObject *kwds) {
  SolverObject *self = (SolverObject *)self_;
  Impl *im = self->impl;
  if (!im || !im->sv) { PyErr_SetString(PyExc_RuntimeError, "solver is not initialised"); return nullptr; }
  static const char *kwlist[] = {"root", "rv", "ref_rv", "ref_W", "ref_P", "pins", "drag",
                                 "pin_rot", "frozen", "frozen_root", "pin_rot_w", "carry", "tol", "lam0", "max_iter", "stop_rel", "dcost", "kscale", "root_k", "frame_carry", "carry_mode", "arm_roots", "soft_pins", "soft_rot", "bend_k",
                                 "no_share", "chest_free", "budget", "prior_to", "prior_w", "soft_reach", "reach_k", "reach_chain", "straight_chains", "straight_k", "straight_e0", "deadline", nullptr};
  enum { NK = 30 };
  PyObject *a[5] = {nullptr, nullptr, nullptr, nullptr, nullptr}, *pins = nullptr, *drag = nullptr, *kw[NK];
  for (int i = 0; i < NK; i++) kw[i] = nullptr;
  const std::string fmt = "OOOOO|OO$" + std::string(NK, 'O');
  if (!PyArg_ParseTupleAndKeywords(args, kwds, fmt.c_str(), (char **)kwlist, &a[0], &a[1], &a[2], &a[3], &a[4], &pins, &drag,
                                   &kw[0], &kw[1], &kw[2], &kw[3], &kw[4], &kw[5], &kw[6], &kw[7], &kw[8], &kw[9], &kw[10], &kw[11], &kw[12], &kw[13], &kw[14], &kw[15], &kw[16], &kw[17], &kw[18], &kw[19], &kw[20], &kw[21],
                                   &kw[22], &kw[23], &kw[24], &kw[25], &kw[26], &kw[27], &kw[28], &kw[29]))
    return nullptr;
  if (im->busy.test_and_set()) { PyErr_SetString(PyExc_RuntimeError, "this NativePuppetSolver is already running a solve in another thread"); return nullptr; }
  struct Release { Impl *im; ~Release() { im->busy.clear(); } } release{im};
  puppet::Call<D> cl;
  puppet::Result<D> res;
  std::string err, errtype;
  int status = 0;  // 0 ok, 1 unsupported, 2 value error, 3 floating point, 4 memory, 5 runtime
  try {
    parse_call(im, a[0], a[1], a[2], a[3], a[4], pins, drag, kw, cl);
  } catch (PyFail &) { im->n_errors++; return nullptr; }
  catch (Unsupported &e) { im->n_errors++; PyErr_SetString(PyExc_NotImplementedError, e.what()); return nullptr; }
  catch (std::bad_alloc &) { im->n_errors++; return PyErr_NoMemory(); }
  catch (std::exception &e) { im->n_errors++; PyErr_SetString(PyExc_ValueError, e.what()); return nullptr; }
  catch (...) { im->n_errors++; PyErr_SetString(PyExc_RuntimeError, "unknown C++ exception"); return nullptr; }  // RVS1 (finding 2): nothing may cross the C boundary
  Py_BEGIN_ALLOW_THREADS
  try {
    res = im->sv->solve(cl);
  } catch (Unsupported &e) { status = 1; err = e.what(); }
  catch (std::invalid_argument &e) { status = 2; err = e.what(); }
  catch (std::bad_alloc &) { status = 4; err = "out of memory"; }
  catch (std::exception &e) { status = 5; err = e.what(); }
  catch (...) { status = 5; err = "unknown C++ exception"; }
  Py_END_ALLOW_THREADS
  if (status) {
    im->n_errors++;
    PyObject *t = status == 1 ? PyExc_NotImplementedError : status == 2 ? PyExc_ValueError : status == 4 ? PyExc_MemoryError : PyExc_RuntimeError;
    PyErr_SetString(t, err.c_str());
    return nullptr;
  }
  const int N = im->N;
  const size_t nd = 3 + 24 * (size_t)N;
  PyObject *buf = PyByteArray_FromStringAndSize(nullptr, (Py_ssize_t)(nd * sizeof(double)));
  if (!buf) { im->n_errors++; return nullptr; }
  double *w = (double *)PyByteArray_AS_STRING(buf);
  size_t k = 0;
  bool finite = std::isfinite(res.cost) && std::isfinite(res.lam);
  auto put3 = [&](const V3 &v) { for (int a2 = 0; a2 < 3; a2++) { w[k++] = v[a2]; finite = finite && std::isfinite(v[a2]); } };
  auto put9 = [&](const M3 &m) { for (int a2 = 0; a2 < 3; a2++) for (int b = 0; b < 3; b++) { w[k++] = m(a2, b); finite = finite && std::isfinite(m(a2, b)); } };
  put3(res.root);
  for (int i = 0; i < N; i++) put3(res.rv[i]);
  for (int i = 0; i < N; i++) put3(res.P[i]);
  for (int i = 0; i < N; i++) put9(res.W[i]);
  for (int i = 0; i < N; i++) put9(res.L[i]);
  if (!finite) { Py_DECREF(buf); im->n_errors++; PyErr_SetString(PyExc_FloatingPointError, "the solve produced a non finite result (degenerate input)"); return nullptr; }
  im->n_calls++; im->n_iters += res.iters; im->n_budget_cut += res.deadline_hit ? 1 : 0;
  PyObject *r = Py_BuildValue("(NiiiOOdd)", buf, res.iters, res.rejected, res.active_set_passes, res.capped ? Py_True : Py_False, res.deadline_hit ? Py_True : Py_False, (double)res.cost, (double)res.lam);
  return r;
}

void parse_call(const Impl *im, PyObject *o_root, PyObject *o_rv, PyObject *o_refrv, PyObject *o_refW, PyObject *o_refP, PyObject *pins, PyObject *drag, PyObject **kw, puppet::Call<D> &cl) {
  const int N = im->N;
  const auto &S = im->sv->skel();
  auto K = [&](int i) { return (kw[i] && kw[i] != Py_None) ? kw[i] : (PyObject *)nullptr; };  // keyword i given and not None
  enum { PIN_ROT, FROZEN, FROZEN_ROOT, PIN_ROT_W, CARRY, TOL, LAM0, MAX_ITER, STOP_REL, DCOST, KSCALE, ROOT_K, FRAME_CARRY, CARRY_MODE, ARM_ROOTS, SOFT_PINS, SOFT_ROT, BEND_K, NO_SHARE, CHEST_FREE, BUDGET, PRIOR_TO, PRIOR_W,
         SOFT_REACH, REACH_K, REACH_CHAIN, STRAIGHT_CHAINS, STRAIGHT_K, STRAIGHT_E0, DEADLINE };
  std::vector<double> t;
  if (K(PRIOR_TO)) throw Unsupported("prior_to (the polish after a blend) is not ported");
  if (K(SOFT_REACH) && to_double(K(SOFT_REACH), "soft_reach") > 0) throw Unsupported("soft_reach is not ported");
  if (K(STRAIGHT_K) && to_double(K(STRAIGHT_K), "straight_k") > 0) throw Unsupported("straight_k is not ported");
  if (K(DEADLINE)) bad("deadline: the native solver never reads the clock, pass an iteration budget (budget=)");
  get_array(o_root, "root", {3}, t); cl.root = v3_of(t);
  get_array(o_rv, "rv", {N, 3}, t); cl.rv.resize(N); for (int i = 0; i < N; i++) cl.rv[i] = v3_of(t, i);
  cl.ref.rv.resize(N); cl.ref.P.resize(N); cl.ref.W.resize(N);
  get_array(o_refrv, "ref_rv", {N, 3}, t); for (int i = 0; i < N; i++) cl.ref.rv[i] = v3_of(t, i);
  get_array(o_refW, "ref_W", {N, 3, 3}, t); for (int i = 0; i < N; i++) cl.ref.W[i] = m3_of(t, i);
  get_array(o_refP, "ref_P", {N, 3}, t); for (int i = 0; i < N; i++) cl.ref.P[i] = v3_of(t, i);
  // pins: [(joint, xyz) | (joint, xyz, (child, t) | None)]
  if (pins && pins != Py_None) {
    Ref seq(snapshot(pins, "pins: expected a sequence of (joint, xyz[, (child, t)])"));  // RVS1 (finding 1): snapshots (was PySequence_Fast: the list itself)
    for (Py_ssize_t i = 0; i < PyTuple_GET_SIZE(seq.o); i++) {
      Ref p(snapshot(PyTuple_GET_ITEM(seq.o, i), "pins: each pin is a tuple (joint, xyz[, (child, t)])"));  // RVS1 (finding 1)
      Py_ssize_t n = PyTuple_GET_SIZE(p.o);
      if (n < 2 || n > 3) bad("pins: each pin needs 2 or 3 entries");
      puppet::Call<D>::Pin pn;
      pn.j = to_index(PyTuple_GET_ITEM(p.o, 0), "pin joint", 0, N);
      get_array(PyTuple_GET_ITEM(p.o, 1), "pin xyz", {3}, t); pn.xyz = v3_of(t);
      pn.hasc = false; pn.c = pn.j; pn.t = 0;
      if (n == 3 && PyTuple_GET_ITEM(p.o, 2) != Py_None) {
        get_array(PyTuple_GET_ITEM(p.o, 2), "pin along", {2}, t);
        double cc = t[0];
        if (cc != std::floor(cc) || cc < 0 || cc >= N) bad("pin along: child joint out of range");
        pn.hasc = true; pn.c = (int)cc; pn.t = t[1];
      }
      cl.pins.push_back(pn);
    }
  }
  // drag: (joint, xyz) | (joint, xyz, grab | None)
  if (drag && drag != Py_None) {
    Ref p(snapshot(drag, "drag: expected (joint, xyz[, grab])"));  // RVS1 (finding 1): snapshot
    Py_ssize_t n = PyTuple_GET_SIZE(p.o);
    if (n < 2 || n > 3) bad("drag: needs 2 or 3 entries");
    cl.has_drag = true;
    cl.drag_j = to_index(PyTuple_GET_ITEM(p.o, 0), "drag joint", 0, N);
    get_array(PyTuple_GET_ITEM(p.o, 1), "drag xyz", {3}, t); cl.drag_xyz = v3_of(t);
    if (n == 3 && PyTuple_GET_ITEM(p.o, 2) != Py_None) { get_array(PyTuple_GET_ITEM(p.o, 2), "drag grab", {3}, t); cl.has_grab = true; cl.grab = v3_of(t); }
  }
  std::vector<int> iv;
  if (K(PIN_ROT)) { get_ints(K(PIN_ROT), "pin_rot", {-1}, iv, 0, N); cl.pin_rot = iv; }
  if (K(PIN_ROT_W)) {
    PyObject *d = K(PIN_ROT_W);
    if (!PyDict_Check(d)) fail(PyExc_TypeError, "pin_rot_w: expected a dict {joint: 3x3 matrix}");
    Ref items(dict_items(d));  // RVS1 (finding 1): private (key, value) list instead of PyDict_Next's borrowed references
    for (Py_ssize_t i = 0; i < PyList_GET_SIZE(items.o); i++) {
      PyObject *kv = PyList_GET_ITEM(items.o, i);
      cl.prw_j.push_back(to_index(PyTuple_GET_ITEM(kv, 0), "pin_rot_w joint", 0, N));
      get_array(PyTuple_GET_ITEM(kv, 1), "pin_rot_w matrix", {3, 3}, t); cl.prw_W.push_back(m3_of(t));
    }
  }
  if (K(FROZEN)) { get_ints(K(FROZEN), "frozen", {-1}, iv, 0, N); cl.frozen = iv; }
  if (K(FROZEN_ROOT)) cl.frozen_root = to_bool(K(FROZEN_ROOT), "frozen_root");
  if (K(CARRY)) cl.carry = to_bool(K(CARRY), "carry");
  if (K(TOL)) { cl.has_tol = true; cl.tol = finite_double(K(TOL), "tol"); }
  if (K(LAM0)) { cl.has_lam0 = true; cl.lam0 = finite_double(K(LAM0), "lam0"); }
  if (K(MAX_ITER)) {
    long long m = to_ll(K(MAX_ITER), "max_iter");
    if (m < 0 || m > kMaxIter) bad("max_iter: need 0 <= max_iter <= " + std::to_string(kMaxIter));
    cl.has_max_iter = true; cl.max_iter_arg = (int)m;
  }
  if (K(STOP_REL)) { cl.has_stop_rel = true; cl.stop_rel = finite_double(K(STOP_REL), "stop_rel"); }
  if (K(DCOST)) { cl.has_dcost = true; cl.dcost = finite_double(K(DCOST), "dcost"); }
  cl.kscale = VX::Ones(N);
  if (K(KSCALE)) { get_array(K(KSCALE), "kscale", {N}, t); cl.has_kscale = true; cl.kscale = Eigen::Map<VX>(t.data(), N); }
  cl.bend_k = VX::Ones(N);
  if (K(BEND_K)) { get_array(K(BEND_K), "bend_k", {N}, t); cl.has_bend_k = true; cl.bend_k = Eigen::Map<VX>(t.data(), N); }
  if (K(ROOT_K)) cl.root_k = finite_double(K(ROOT_K), "root_k");
  if (K(NO_SHARE)) cl.no_share = to_bool(K(NO_SHARE), "no_share");
  if (K(CHEST_FREE)) cl.chest_free = to_bool(K(CHEST_FREE), "chest_free");
  if (K(FRAME_CARRY)) {
    PyObject *d = K(FRAME_CARRY);
    if (!PyDict_Check(d)) fail(PyExc_TypeError, "frame_carry: expected a dict {joint: carrier joint}");
    Ref items(dict_items(d));  // RVS1 (finding 1): private (key, value) list (a key's __index__ freed the borrowed value: access violation)
    for (Py_ssize_t i = 0; i < PyList_GET_SIZE(items.o); i++) {
      PyObject *kv = PyList_GET_ITEM(items.o, i);
      cl.fc_j.push_back(to_index(PyTuple_GET_ITEM(kv, 0), "frame_carry joint", 0, N)); cl.fc_c.push_back(to_index(PyTuple_GET_ITEM(kv, 1), "frame_carry carrier", 0, N));
    }
  }
  if (K(CARRY_MODE)) {
    PyObject *s = K(CARRY_MODE);
    const char *cs = PyUnicode_Check(s) ? PyUnicode_AsUTF8(s) : nullptr;
    if (!cs) fail(PyExc_TypeError, "carry_mode: expected 'rigid', 'hang' or 'room'");
    std::string m(cs);
    if (m == "rigid") cl.carry_mode = 0; else if (m == "hang") cl.carry_mode = 1; else if (m == "room") cl.carry_mode = 2; else bad("carry_mode: expected 'rigid', 'hang' or 'room'");
  }
  if (K(ARM_ROOTS)) { get_ints(K(ARM_ROOTS), "arm_roots", {-1}, iv, 0, N); cl.arm_roots = iv; }
  if (K(SOFT_PINS)) {
    Ref seq(snapshot(K(SOFT_PINS), "soft_pins: expected a sequence of (joint, point, along | None, scale)"));  // RVS1 (finding 1): snapshots
    for (Py_ssize_t i = 0; i < PyTuple_GET_SIZE(seq.o); i++) {
      Ref p(snapshot(PyTuple_GET_ITEM(seq.o, i), "soft_pins: each entry is (joint, point, along | None, scale)"));  // RVS1 (finding 1)
      if (PyTuple_GET_SIZE(p.o) != 4) bad("soft_pins: each entry needs 4 items");
      puppet::Call<D>::SPin sp;
      sp.j = to_index(PyTuple_GET_ITEM(p.o, 0), "soft pin joint", 0, N);
      get_array(PyTuple_GET_ITEM(p.o, 1), "soft pin point", {3}, t); sp.pt = v3_of(t);
      sp.hasc = false; sp.c = sp.j; sp.t = 0;
      if (PyTuple_GET_ITEM(p.o, 2) != Py_None) {
        get_array(PyTuple_GET_ITEM(p.o, 2), "soft pin along", {2}, t);
        double cc = t[0];
        if (cc != std::floor(cc) || cc < 0 || cc >= N) bad("soft pin along: child joint out of range");
        sp.hasc = true; sp.c = (int)cc; sp.t = t[1];
      }
      sp.s = finite_double(PyTuple_GET_ITEM(p.o, 3), "soft pin scale");
      cl.soft_pins.push_back(sp);
    }
  }
  if (K(SOFT_ROT)) {
    PyObject *d = K(SOFT_ROT);
    if (!PyDict_Check(d)) fail(PyExc_TypeError, "soft_rot: expected a dict {joint: (3x3 matrix, scale)}");
    Ref items(dict_items(d));  // RVS1 (finding 1): private (key, value) list
    for (Py_ssize_t i = 0; i < PyList_GET_SIZE(items.o); i++) {
      PyObject *kv = PyList_GET_ITEM(items.o, i);
      Ref p(snapshot(PyTuple_GET_ITEM(kv, 1), "soft_rot: each value is (matrix, scale)"));  // RVS1 (finding 1)
      if (PyTuple_GET_SIZE(p.o) != 2) bad("soft_rot: each value needs (matrix, scale)");
      puppet::Call<D>::SRot sr;
      sr.j = to_index(PyTuple_GET_ITEM(kv, 0), "soft_rot joint", 0, N);
      get_array(PyTuple_GET_ITEM(p.o, 0), "soft_rot matrix", {3, 3}, t); sr.W = m3_of(t);
      sr.s = finite_double(PyTuple_GET_ITEM(p.o, 1), "soft_rot scale");
      cl.soft_rot.push_back(sr);
    }
  }
  if (K(BUDGET)) {
    long long b = to_ll(K(BUDGET), "budget");
    if (b < 0 || b > kMaxIter) bad("budget: need 0 <= budget <= " + std::to_string(kMaxIter));
    cl.budget = (int)b;
  }
  (void)S;
}

// ------------------------------------------------------------------------------------------------------------------------------- Python type
int solver_init(PyObject *self_, PyObject *args, PyObject *kwds) {
  SolverObject *self = (SolverObject *)self_;
  static const char *kwlist[] = {"skeleton", "settings", "globals", nullptr};
  PyObject *skel, *set, *glob;
  if (!PyArg_ParseTupleAndKeywords(args, kwds, "OOO", (char **)kwlist, &skel, &set, &glob)) return -1;
  // RVS1 (finding 2): __init__ on an object that is solving (another thread with the GIL released, or Python code run while solve() parses its arguments) deleted the Impl under the running call:
  // use after free (access violation in review/scripts/boundary_poc.py). The object is claimed for the whole rebuild; a busy object refuses.
  Impl *old = self->impl;
  if (old && old->busy.test_and_set()) { PyErr_SetString(PyExc_RuntimeError, "this NativePuppetSolver is running a solve: it cannot be re-initialised now"); return -1; }
  struct Release { Impl *im; ~Release() { if (im) im->busy.clear(); } } release{old};  // RVS1 (finding 2)
  std::unique_ptr<Impl> im(new Impl());
  im->busy.clear();
  try {
    build(im.get(), skel, set, glob);
  } catch (PyFail &) { return -1; }
  catch (Unsupported &e) { PyErr_SetString(PyExc_NotImplementedError, e.what()); return -1; }
  catch (std::bad_alloc &) { PyErr_NoMemory(); return -1; }
  catch (std::exception &e) { PyErr_SetString(PyExc_ValueError, e.what()); return -1; }
  catch (...) { PyErr_SetString(PyExc_RuntimeError, "unknown C++ exception"); return -1; }  // RVS1 (finding 2): nothing may cross the C boundary
  if (self->impl != old) { PyErr_SetString(PyExc_RuntimeError, "NativePuppetSolver was re-initialised during its own __init__"); return -1; }  // RVS1 (finding 2): build() ran Python code
  release.im = nullptr;  // RVS1 (finding 2): old is deleted now, never touched again
  self->impl = im.release();
  delete old;
  return 0;
}

void solver_dealloc(PyObject *self_) {
  SolverObject *self = (SolverObject *)self_;
  PyTypeObject *tp = Py_TYPE(self_);
  delete self->impl;
  self->impl = nullptr;
  tp->tp_free(self_);
  Py_DECREF(tp);
}

PyObject *solver_set_geometry(PyObject *self_, PyObject *args, PyObject *kwds) {
  SolverObject *self = (SolverObject *)self_;
  if (!self->impl || !self->impl->sv) { PyErr_SetString(PyExc_RuntimeError, "solver is not initialised"); return nullptr; }
  static const char *kwlist[] = {"off", "rest_len", nullptr};
  PyObject *po, *pr;
  if (!PyArg_ParseTupleAndKeywords(args, kwds, "OO", (char **)kwlist, &po, &pr)) return nullptr;
  Impl *im = self->impl;
  if (im->busy.test_and_set()) { PyErr_SetString(PyExc_RuntimeError, "this NativePuppetSolver is running a solve in another thread"); return nullptr; }
  struct Release { Impl *im; ~Release() { im->busy.clear(); } } release{im};
  try {
    std::vector<double> t, u;
    get_array(po, "off", {im->N, 3}, t);
    get_array(pr, "rest_len", {im->N}, u);
    std::vector<V3> off(im->N);
    for (int i = 0; i < im->N; i++) off[i] = v3_of(t, i);
    im->sv->set_geometry(off, u);
  } catch (PyFail &) { return nullptr; }
  catch (std::exception &e) { PyErr_SetString(PyExc_ValueError, e.what()); return nullptr; }
  catch (...) { PyErr_SetString(PyExc_RuntimeError, "unknown C++ exception"); return nullptr; }  // RVS1 (finding 2)
  Py_RETURN_NONE;
}

PyObject *solver_stats(PyObject *self_, PyObject *) {
  SolverObject *self = (SolverObject *)self_;
  if (!self->impl || !self->impl->sv) { PyErr_SetString(PyExc_RuntimeError, "solver is not initialised"); return nullptr; }
  Impl *im = self->impl;
  // RVS1 (finding 2): the workspaces are resized by a running solve (another thread, GIL released): reading their sizes then is a data race. Only an idle object reports them (-1 while busy).
  Py_ssize_t ws = -1;
  if (!im->busy.test_and_set()) { ws = (Py_ssize_t)im->sv->workspace_bytes(); im->busy.clear(); }
  return Py_BuildValue("{s:i,s:i,s:L,s:L,s:L,s:L,s:n}", "N", im->N, "ndof", im->sv->ndof(), "calls", im->n_calls, "iterations", im->n_iters, "errors", im->n_errors, "budget_cuts", im->n_budget_cut,
                       "workspace_bytes", ws);
}

PyMethodDef solver_methods[] = {
    {"solve", (PyCFunction)(void (*)(void))solver_solve, METH_VARARGS | METH_KEYWORDS, "solve(root, rv, ref_rv, ref_W, ref_P, pins=(), drag=None, *, ...) -> (buffer, iters, rejected, active_set_passes, capped, deadline_hit, cost, lam)"},
    {"set_geometry", (PyCFunction)(void (*)(void))solver_set_geometry, METH_VARARGS | METH_KEYWORDS, "set_geometry(off, rest_len): the joint offsets and rest lengths after the rig re-measured its bones"},
    {"stats", solver_stats, METH_NOARGS, "counters and the size of the workspaces"},
    {nullptr, nullptr, 0, nullptr}};

PyType_Slot solver_slots[] = {
    {Py_tp_doc, (void *)"NativePuppetSolver(skeleton, settings, globals): C++ port of PuppetSolver.solve (double precision, GIL released, no clock)"},
    {Py_tp_new, (void *)PyType_GenericNew},
    {Py_tp_init, (void *)solver_init},
    {Py_tp_dealloc, (void *)solver_dealloc},
    {Py_tp_methods, (void *)solver_methods},
    {0, nullptr}};

PyType_Spec solver_spec = {"puppet_native.NativePuppetSolver", (int)sizeof(SolverObject), 0, Py_TPFLAGS_DEFAULT | Py_TPFLAGS_IMMUTABLETYPE, solver_slots};

int module_exec(PyObject *m) {
  PyObject *tp = PyType_FromModuleAndSpec(m, &solver_spec, nullptr);
  if (!tp) return -1;
  if (PyModule_AddObject(m, "NativePuppetSolver", tp) < 0) { Py_DECREF(tp); return -1; }
  if (PyModule_AddStringConstant(m, "__version__", PUPPET_NATIVE_VERSION) < 0) return -1;
  if (PyModule_AddStringConstant(m, "BUILD", PUPPET_NATIVE_BUILD) < 0) return -1;
  if (PyModule_AddStringConstant(m, "LINEAR_SOLVE", PUPPET_LU ? "partial pivot LU, full product" : "LDLT, symmetric product") < 0) return -1;
#if defined(__AVX2__)
  if (PyModule_AddIntConstant(m, "AVX2", 1) < 0) return -1;
#else
  if (PyModule_AddIntConstant(m, "AVX2", 0) < 0) return -1;
#endif
  return 0;
}

PyModuleDef_Slot module_slots[] = {{Py_mod_exec, (void *)module_exec}, {Py_mod_multiple_interpreters, Py_MOD_PER_INTERPRETER_GIL_SUPPORTED}, {0, nullptr}};

PyModuleDef module_def = {PyModuleDef_HEAD_INIT, "puppet_native", "C++ port of the puppet full body IK inner solve (step 1)", 0, nullptr, module_slots, nullptr, nullptr, nullptr};

}  // namespace

PyMODINIT_FUNC PyInit_puppet_native(void) { return PyModuleDef_Init(&module_def); }
