#pragma once

#ifdef QF_THREADS
void qf_dispatch(int n, void *args, void (*op)(void *, int, int));
#endif

template <typename Op>
void qf_parallel(int n, Op op) {
#ifdef QF_THREADS
    if (n >= 4096) {
        qf_dispatch(n, &op, [](void *args, int start, int end) {
            for (int i = start; i < end; ++i) (*static_cast<Op *>(args))(i);
        });
        return;
    }
#endif
    for (int i = 0; i < n; ++i) op(i);
}
