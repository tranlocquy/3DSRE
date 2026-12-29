#pragma once

#include "flow.hpp"
#include <algorithm>
#include <climits>
#include <deque>
#include <vector>

namespace qflow {

// Two-tree Boykov–Kolmogorov max flow. Preserve insertion order at every
// vertex. Equal paths can otherwise give the same max flow but different grids.
class BKMaxFlowHelper final : public MaxFlowHelper {
    struct Edge {
        int to, capacity, flow, variable, direction, rev;
        int residual() const { return capacity - flow; }
    };
    enum { free_node = -1, root = -2, orphan = -3 };
    enum { source = 1, sink = 2 };

    std::vector<std::vector<Edge>> graph;
    std::vector<unsigned char> tree, queued;
    std::vector<int> parent, edge, stamp, depth, orphans;
    std::deque<int> active;
    int epoch = 0;

    Edge &reverse(const Edge &e) { return graph[e.to][e.rev]; }
    Edge &towardsSink(int v) {
        return graph[tree[v] == source ? parent[v] : v][edge[v]];
    }
    void push(Edge &e, int flow) {
        e.flow += flow;
        reverse(e).flow -= flow;
    }
    void activate(int v) {
        if (!queued[v]) active.push_back(v);
        queued[v] = true;
    }
    void detach(int v) {
        parent[v] = orphan;
        orphans.push_back(v);
    }

    // A candidate parent must still have a path to its own root. Cache the
    // path depth only for this adoption pass. No recursion on large meshes.
    int distance(int v) {
        int d = 0, u = v;
        while (stamp[u] != epoch && parent[u] != root) {
            if (parent[u] < 0) return INT_MAX;
            u = parent[u];
            ++d;
        }
        d += depth[u];
        for (int x = v, k = d; stamp[x] != epoch; x = parent[x], --k) {
            stamp[x] = epoch;
            depth[x] = k;
            if (parent[x] == root) break;
        }
        return d;
    }

    void adopt() {
        ++epoch;
        while (!orphans.empty()) {
            int v = orphans.back();
            orphans.pop_back();
            int best = INT_MAX, next = -1;
            for (int i = 0; i < graph[v].size(); ++i) {
                Edge &e = graph[v][i];
                if (e.to == v || tree[e.to] != tree[v]) continue;
                if ((tree[v] == source ? reverse(e) : e).residual() <= 0) continue;
                int d = distance(e.to);
                if (d < best) {
                    best = d;
                    next = i;
                }
            }
            if (next >= 0) {
                const Edge &e = graph[v][next];
                parent[v] = e.to;
                edge[v] = tree[v] == source ? e.rev : next;
                stamp[v] = epoch;
                depth[v] = best + 1;
                continue;
            }
            for (Edge &e : graph[v]) {
                if (e.to == v || tree[e.to] != tree[v]) continue;
                if ((tree[v] == source ? reverse(e) : e).residual() > 0) activate(e.to);
                if (parent[e.to] == v) detach(e.to);
            }
            tree[v] = 0;
            parent[v] = free_node;
        }
    }

    int augment(int a, Edge &bridge) {
        int flow = bridge.residual();
        for (int start : {a, bridge.to}) {
            for (int v = start; parent[v] != root; v = parent[v]) {
                flow = std::min(flow, towardsSink(v).residual());
            }
        }
        push(bridge, flow);
        for (int start : {a, bridge.to}) {
            for (int v = start; parent[v] != root;) {
                int p = parent[v];
                Edge &e = towardsSink(v);
                push(e, flow);
                if (!e.residual()) detach(v);
                v = p;
            }
        }
        adopt();
        return flow;
    }

public:
    void resize(int n, int) override {
        graph.assign(n, {});
    }
    void addEdge(int x, int y, int c, int rc, int v, int cost = 1) override {
        if (x == y) return;
        int i = graph[x].size(), j = graph[y].size();
        graph[x].push_back({y, c, 0, v, -1, j});
        graph[y].push_back({x, rc, 0, v, 1, i});
    }
    int compute() override {
        int n = graph.size(), flow = 0;
        if (n < 2) return 0;
        tree.assign(n, 0);
        queued.assign(n, 0);
        parent.assign(n, free_node);
        edge.assign(n, -1);
        stamp.assign(n, 0);
        depth.assign(n, 0);
        parent[0] = parent[n-1] = root;
        tree[0] = source;
        tree[n-1] = sink;
        activate(0);
        activate(n-1);
        while (!active.empty()) {
            int v = active.front();
            bool connected = false;
            if (tree[v]) {
                for (int i = 0; i < graph[v].size(); ++i) {
                    Edge &e = graph[v][i];
                    int w = e.to;
                    Edge &forward = tree[v] == source ? e : reverse(e);
                    if (tree[v] == tree[w] || forward.residual() <= 0) continue;
                    if (tree[w]) {
                        flow += augment(tree[v] == source ? v : w, forward);
                        connected = true;
                        break;
                    }
                    tree[w] = tree[v];
                    parent[w] = v;
                    edge[w] = tree[v] == source ? i : e.rev;
                    depth[w] = depth[v] + 1;
                    stamp[w] = stamp[v];
                    activate(w);
                }
            }
            if (!connected) {
                queued[v] = false;
                active.pop_front();
            }
        }
        return flow;
    }
    void applyTo(std::vector<Vector2i> &diff) override {
        for (const auto &neighbors : graph) {
            for (const Edge &e : neighbors) {
                if (e.variable >= 0 && e.flow > 0) {
                    diff[e.variable / 2][e.variable % 2] += e.direction * e.flow;
                }
            }
        }
    }
};

} // namespace qflow
