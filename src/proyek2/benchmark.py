"""Ukur waktu (perf_counter), memori puncak (tracemalloc), dan kedalaman rekursi.

Waktu dan memori diukur pada run terpisah karena tracemalloc memperlambat program.
Jalankan: python -m proyek2.benchmark
"""
import csv
import gc
import platform
import statistics
import sys
import tracemalloc
from pathlib import Path
from time import perf_counter

from . import data, knapsack, routing

OUT = Path(__file__).resolve().parents[2] / "results"
OFFICE_MS, FIELD_MS, FIELD_MB, FIELD_DEPTH = 10_000, 500, 64, 1000
ROUTE_SIZES = [50, 250, 1000, 5000]
ITEM_SIZES = [(15, 150), (100, 1000), (500, 5000), (2000, 20000)]


def measure(fn, repeat=5):
    """Kembalikan (median ms, MB puncak, hasil). Run lambat tidak diulang."""
    times = []
    while len(times) < repeat and sum(times) < 3000:
        gc.collect()
        start = perf_counter()
        result = fn()
        times.append((perf_counter() - start) * 1000)
    gc.collect()
    tracemalloc.start()
    fn()
    peak = tracemalloc.get_traced_memory()[1] / 2**20
    tracemalloc.stop()
    return statistics.median(times), peak, result


def row(task, algo, size, fn):
    try:
        ms, mb, res = measure(fn)
    except RecursionError:
        tracemalloc.stop()
        return dict(tugas=task, algoritma=algo, ukuran=size, ms="", mb="", rekursi=f">{sys.getrecursionlimit()}",
                    hasil="", kantor="Tidak (RecursionError)", lapangan="Tidak (RecursionError)")
    if task == "rute":
        value, depth, proven = res[0], res[2], True
    else:
        value, depth, proven = res.value, res.depth, res.proven
    office = "Ya" if proven and ms <= OFFICE_MS else "Tidak (waktu habis)"
    field = "Ya" if proven and ms <= FIELD_MS and mb <= FIELD_MB and depth <= FIELD_DEPTH else "Tidak"
    return dict(tugas=task, algoritma=algo, ukuran=size, ms=round(ms, 2), mb=round(mb, 3), rekursi=depth,
                hasil=value if proven else f"{value} (belum terbukti optimal)", kantor=office, lapangan=field)


def route_rows(x, adj):
    for n in ROUTE_SIZES:
        sx, sadj, target = data.subgraph(x, adj, n)

        def dnc():
            stats = {}
            cost, _ = routing.divide_and_conquer(sx, sadj, 0, target, stats=stats)
            return cost, None, stats["depth"]

        def greedy():
            cost, _ = routing.greedy_dijkstra(sadj, 0, target)
            return cost, None, 0

        size = f"{n} node, {sum(map(len, sadj.values()))} edge, tujuan {target}"
        yield row("rute", "Divide and Conquer", size, dnc)
        yield row("rute", "Greedy (Dijkstra)", size, greedy)


def item_rows():
    algos = [
        ("DP tabel penuh", lambda i, w: knapsack.dp_table(i, w)),
        ("DP hemat memori", lambda i, w: knapsack.dp_compact(i, w)),
        ("Backtracking", lambda i, w: knapsack.backtracking(i, w, time_limit=OFFICE_MS / 1000)),
        ("Branch and bound", lambda i, w: knapsack.branch_and_bound(i, w, time_limit=OFFICE_MS / 1000)),
    ]
    for n, cap in ITEM_SIZES:
        items = data.load_items(n)
        for name, fn in algos:
            yield row("barang", name, f"{n} barang, W={cap}", lambda: fn(items, cap))


def main():
    OUT.mkdir(exist_ok=True)
    gc.collect()
    tracemalloc.start()
    x, adj = data.load_graph()
    graph_mb = tracemalloc.get_traced_memory()[0] / 2**20
    items = data.load_items()
    items_mb = tracemalloc.get_traced_memory()[0] / 2**20 - graph_mb
    tracemalloc.stop()
    del items

    rows = []
    for r in (*route_rows(x, adj), *item_rows()):
        rows.append(r)
        print(" | ".join(str(v) for v in r.values()), flush=True)
    with open(OUT / "benchmark.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    env = (f"Python {platform.python_version()} on {platform.platform()}\n"
           f"Memori data termuat: graf {graph_mb:.2f} MB, barang {items_mb:.2f} MB\n")
    (OUT / "lingkungan.txt").write_text(env, encoding="utf-8")
    print(env)


if __name__ == "__main__":
    main()
