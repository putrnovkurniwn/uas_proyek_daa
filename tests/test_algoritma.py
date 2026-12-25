import random
from itertools import combinations

from proyek2 import data, knapsack, routing
from proyek2.data import Item


def brute(items, cap, rules=False):
    by_id = {i.id: i for i in items}
    return max(sum(i.value for i in c)
               for k in range(len(items) + 1) for c in combinations(items, k)
               if sum(i.weight for i in c) <= cap
               and (not rules or knapsack.valid_rules({i.id for i in c}, by_id)))


def test_knapsack_sama_dengan_brute_force():
    rng = random.Random(1)
    for _ in range(200):
        n = rng.randint(0, 9)
        items = [Item(i, rng.randint(1, 20), rng.randint(1, 50),
                      rng.choice([0, 0, rng.randint(1, n + 1)]),
                      rng.choice([0, 0, rng.randint(1, n + 1)])) for i in range(1, n + 1)]
        cap = rng.randint(0, 60)
        best = brute(items, cap)
        for fn in (knapsack.dp_table, knapsack.dp_compact, knapsack.backtracking,
                   knapsack.branch_and_bound):
            res = fn(items, cap)
            chosen = [i for i in items if i.id in res.ids]
            assert res.value == best == sum(i.value for i in chosen)
            assert sum(i.weight for i in chosen) <= cap
        assert knapsack.backtracking(items, cap, rules=True).value == brute(items, cap, True)


def bellman_ford(adj, s):
    dist = {s: 0}
    for _ in range(len(adj)):
        for u in adj:
            for v, w in adj[u]:
                if u in dist and dist[u] + w < dist.get(v, routing.INF):
                    dist[v] = dist[u] + w
    return dist


def check_path(adj, path, cost):
    assert cost == sum(min(w for v, w in adj[a] if v == b) for a, b in zip(path, path[1:]))


def test_rute_sama_dengan_bellman_ford():
    rng = random.Random(2)
    for _ in range(200):
        n = rng.randint(2, 30)
        x = {i: rng.random() for i in range(n)}
        adj = {i: [(rng.randrange(n), rng.randint(1, 100)) for _ in range(rng.randint(0, 4))]
               for i in range(n)}
        t = rng.randrange(n)
        want = bellman_ford(adj, 0).get(t, routing.INF)
        for cost, path in (routing.greedy_dijkstra(adj, 0, t),
                           routing.divide_and_conquer(x, adj, 0, t, leaf=3)):
            assert cost == want
            if path:
                assert path[0] == 0 and path[-1] == t
                check_path(adj, path, cost)
            else:
                assert want == routing.INF


def test_data_asli():
    x, adj = data.load_graph()
    assert len(adj) == 5000 and sum(map(len, adj.values())) == 50000
    for n in (50, 250, 1000, 5000):
        sx, sadj, t = data.subgraph(x, adj, n)
        assert len(sadj) == n
        a = routing.greedy_dijkstra(sadj, 0, t)
        assert a[0] < routing.INF
        assert routing.divide_and_conquer(sx, sadj, 0, t)[0] == a[0]
