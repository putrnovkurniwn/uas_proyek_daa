"""Rute termurah: Greedy (Dijkstra) dan Divide and Conquer."""
from heapq import heappop, heappush

INF = float("inf")


def _path(parent, source, target):
    if target != source and target not in parent:
        return []
    path = [target]
    while path[-1] != source:
        path.append(parent[path[-1]])
    return path[::-1]


def greedy_dijkstra(adj, source, target):
    """Selalu memproses node dengan biaya sementara terkecil. Tanpa rekursi."""
    dist, parent, heap = {source: 0}, {}, [(0, source)]
    while heap:
        d, u = heappop(heap)
        if d > dist[u]:
            continue
        if u == target:
            break
        for v, w in adj[u]:
            if d + w < dist.get(v, INF):
                dist[v] = d + w
                parent[v] = u
                heappush(heap, (d + w, v))
    return dist.get(target, INF), _path(parent, source, target)


def divide_and_conquer(x, adj, source, target, leaf=64, stats=None):
    """Belah wilayah menurut median x, selesaikan tiap bagian, lalu gabungkan.

    Gabung = relaksasi jalur yang menyeberang belahan, lalu sebarkan perbaikan
    biaya di dalam wilayah gabungan. Karena perbaikan disebarkan sampai habis,
    hasilnya tetap optimal (bukan sekadar menyambung satu jembatan).
    """
    dist, parent = {source: 0}, {}

    def relax(u, v, w, heap):
        if dist[u] + w < dist.get(v, INF):
            dist[v] = dist[u] + w
            parent[v] = u
            heappush(heap, (dist[v], v))

    def propagate(heap, region):
        while heap:
            d, u = heappop(heap)
            if d > dist[u]:
                continue
            for v, w in adj[u]:
                if v in region:
                    relax(u, v, w, heap)

    def solve(nodes, depth):  # nodes sudah urut menurut x
        if stats is not None:
            stats["depth"] = max(stats.get("depth", 0), depth)
        region = set(nodes)
        if len(nodes) <= leaf:
            heap = [(dist[u], u) for u in nodes if u in dist]
            heap.sort()
            propagate(heap, region)
            return
        mid = len(nodes) // 2
        left, right = nodes[:mid], nodes[mid:]
        solve(left, depth + 1)
        solve(right, depth + 1)
        heap, left_set = [], set(left)
        for u in nodes:
            if u in dist:
                u_left = u in left_set
                for v, w in adj[u]:
                    if v in region and (v in left_set) != u_left:
                        relax(u, v, w, heap)
        propagate(heap, region)

    solve(sorted(adj, key=x.__getitem__), 1)
    return dist.get(target, INF), _path(parent, source, target)
