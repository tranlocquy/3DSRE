// In-memory QuadriFlow adapter for the 3DSRE web worker.
#include "optimizer.hpp"
#include "parametrizer.hpp"
#include "parallel.hpp"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <vector>

#define EXPORT(name) extern "C" __attribute__((export_name(#name)))

#ifdef QF_THREADS
#include <condition_variable>
#include <mutex>
#include <thread>

// One WASI instance per job. Worker threads live until the hosting worker exits.
// The calling thread also processes a slice, including when nthreads == 1.
namespace {
std::mutex gate;
std::condition_variable work, complete;
int nthreads = 1, length, remaining;
unsigned generation = 0;
void *args;
void (*operation)(void *, int, int);

void slice(int id) {
    auto offset = [](int k) { return int(int64_t(length) * k / nthreads); };
    operation(args, offset(id), offset(id + 1));
}

void worker(int id) {
    std::unique_lock<std::mutex> lock(gate);
    unsigned consumed = 0;
    for (;;) {
        work.wait(lock, [&] { return generation != consumed; });
        consumed = generation;
        lock.unlock();
        slice(id);
        lock.lock();
        if (--remaining == 0) complete.notify_one();
    }
}
} // namespace

void qf_dispatch(int n, void *data, void (*op)(void *, int, int)) {
    std::unique_lock<std::mutex> lock(gate);
    length = n;
    args = data;
    operation = op;
    remaining = nthreads - 1;
    ++generation;
    work.notify_all();
    lock.unlock();
    slice(0);
    lock.lock();
    complete.wait(lock, [] { return remaining == 0; });
}
#endif

EXPORT(qf_threads) int qf_threads(int count) {
#ifdef QF_THREADS
    std::lock_guard<std::mutex> lock(gate);
    if (generation == 0) {
        while (nthreads < std::min(count, 64)) {
            std::thread(worker, nthreads++).detach();
        }
    }
    return nthreads;
#else
    return 1;
#endif
}

static std::vector<float> vertices;
static std::vector<int> quads;

EXPORT(qf_alloc) void *qf_alloc(size_t bytes) { return std::malloc(bytes); }
EXPORT(qf_free) void qf_free(void *ptr) { std::free(ptr); }
EXPORT(qf_out_nv) int qf_out_nv() { return vertices.size() / 3; }
EXPORT(qf_out_nf) int qf_out_nf() { return quads.size() / 4; }
EXPORT(qf_out_v) const float *qf_out_v() { return vertices.data(); }
EXPORT(qf_out_f) const int *qf_out_f() { return quads.data(); }

EXPORT(qf_run) int qf_run(const float *xyz, int nv, const int *indices, int nf,
                          int faces, int flags, int seed) {
    using namespace qflow;
    vertices.clear();
    quads.clear();
    if (!xyz || !indices || nv < 3 || nf < 1 ||
        nv > INT32_MAX / (3 * sizeof(double)) || nf > INT32_MAX / (3 * sizeof(int))) return 0;

    Parametrizer field;
    field.hierarchy.rng_seed = seed;
    field.flag_preserve_sharp = flags & 1;
    field.flag_preserve_boundary = (flags >> 1) & 1;
    field.flag_adaptive_scale = (flags >> 2) & 1;
    field.flag_minimum_cost_flow = (flags >> 3) & 1;
    field.flag_aggresive_sat = (flags >> 4) & 1;

    field.V = Eigen::Map<const Eigen::Matrix3Xf>(xyz, 3, nv).cast<double>();
    field.F = Eigen::Map<const Eigen::Matrix3Xi>(indices, 3, nf);
    if (!field.V.allFinite() || field.F.minCoeff() < 0 || field.F.maxCoeff() >= nv) return 0;
    field.ComputeMeshStatus();
    if (!(field.surface_area > 0)) return 0;
    field.NormalizeMesh();
#include "pipeline.inc"

    vertices.reserve(3 * field.O_compact.size());
    for (const auto &p : field.O_compact) {
        auto v = p * field.normalize_scale + field.normalize_offset;
        for (int i = 0; i < 3; ++i) vertices.push_back(float(v[i]));
    }
    quads.reserve(4 * field.F_compact.size());
    for (const auto &q : field.F_compact) {
        for (int i = 0; i < 4; ++i) quads.push_back(q[i]);
    }
    return qf_out_nf();
}
