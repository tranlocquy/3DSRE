// Compare the reconstructed BK solver against upstream QuadriFlow's small-graph
// solver on directed networks, including reverse capacity and parallel edges.
#include <array>
#include <cassert>
#include <iostream>
#include <random>
#include "bk.hpp"

int main() {
    using namespace qflow;
    std::mt19937 rng(137);
    for (int trial = 0; trial < 500; ++trial) {
        int n = 2 + rng() % 90, m = n + rng() % (n * 6);
        ECMaxFlowHelper oracle;
        BKMaxFlowHelper actual;
        oracle.resize(n, m);
        actual.resize(n, m);
        std::vector<std::array<int, 4>> edges;
        for (int j = 0; j < m; ++j) {
            int x = rng() % n, y = rng() % n, cap = rng() % 6, rc = rng() % 6;
            edges.push_back({x, y, cap, rc});
            oracle.addEdge(x, y, cap, rc, j);
            actual.addEdge(x, y, cap, rc, j);
        }
        int expected = oracle.compute(), observed = actual.compute();
        assert(expected == observed);

        std::vector<int> balance(n, 0);
        std::vector<Vector2i> diff((m + 1) / 2, Vector2i::Zero());
        actual.applyTo(diff);
        for (int j = 0; j < m; ++j) {
            auto [x, y, cap, rc] = edges[j];
            int flow = -diff[j / 2][j % 2];
            assert(flow >= -rc && flow <= cap);
            balance[x] += flow;
            balance[y] -= flow;
        }
        assert(balance[0] == expected && balance[n - 1] == -expected);
        for (int j = 1; j < n - 1; ++j) assert(balance[j] == 0);
    }
    std::cout << "500/500 max-flow and residual checks passed\n";
}
