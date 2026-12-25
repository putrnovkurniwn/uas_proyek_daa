"""Sweep banyak ukuran, bandingkan dengan kurva teoretis, cari batas layak.

Jalankan: python -m proyek2.grafik   (perlu matplotlib)
"""
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from . import data, knapsack, routing
from .benchmark import OUT, measure


def main():
    OUT.mkdir(exist_ok=True)
    x, adj = data.load_graph()
    all_items = data.load_items()
    lines = []

    def sweep(label, sizes, make):
        pts = []
        for n in sizes:
            ms, mb, _ = measure(make(n), repeat=3)
            pts.append((n, ms, mb))
            lines.append(f"{label},{n},{ms:.3f},{mb:.4f}")
            print(lines[-1], flush=True)
        return pts

    route = {"Divide and Conquer": [], "Greedy": []}
    sizes = [50, 100, 250, 500, 1000, 2000, 3000, 4000, 5000]
    subs = {n: data.subgraph(x, adj, n) for n in sizes}

    def dnc(n):
        sx, sadj, t = subs[n]
        return lambda: routing.divide_and_conquer(sx, sadj, 0, t)

    def greedy(n):
        sadj, t = subs[n][1:]
        return lambda: routing.greedy_dijkstra(sadj, 0, t)

    route["Divide and Conquer"] = sweep("dnc", sizes, dnc)
    route["Greedy"] = sweep("greedy", sizes, greedy)

    # Barang: W = 10N, sama seperti skenario uji.
    def knap(fn):
        return lambda n: (lambda items=all_items[:n]: fn(items, 10 * len(items)))

    dp_sizes = [50, 100, 200, 300, 400, 500, 600, 800, 1000, 1500, 2000]
    full = sweep("dp_tabel", dp_sizes, knap(knapsack.dp_table))
    compact = sweep("dp_hemat", dp_sizes, knap(knapsack.dp_compact))
    bt = sweep("backtracking", list(range(10, 25, 2)), knap(knapsack.backtracking))

    def rest(n, edges):
        return (n + edges) * math.log2(n)

    def panel(ax, title, xs, series, theory, label, unit="ms", column=1):
        for name, pts in series:
            ax.plot([p[0] for p in pts], [p[column] for p in pts], "o-", label=name)
        ref = series[0][1]
        scale = ref[-1][column] / theory(ref[-1][0])
        ax.plot(xs, [scale * theory(v) for v in xs], "k--", label=f"teori {label}")
        ax.set(title=title, ylabel=unit, yscale="log", xscale="linear")
        ax.grid(alpha=.3)
        ax.legend()

    edges = {n: sum(map(len, subs[n][1].values())) for n in sizes}
    fig, axes = plt.subplots(2, 2, figsize=(11, 8))
    panel(axes[0][0], "Rute: waktu vs jumlah node", sizes, list(route.items()),
          lambda n: rest(n, edges[n]), "(V+E) log V")
    panel(axes[0][1], "DP: waktu vs jumlah barang (W=10N)", dp_sizes,
          [("DP tabel", full), ("DP hemat", compact)], lambda n: n * n, "N·W")
    panel(axes[1][0], "DP: memori vs jumlah barang (W=10N)", dp_sizes,
          [("DP tabel", full), ("DP hemat", compact)], lambda n: n * n, "N·W", "MB", 2)
    panel(axes[1][1], "Backtracking: waktu vs jumlah barang", [p[0] for p in bt],
          [("Backtracking", bt)], lambda n: 2 ** n, "2^N")
    fig.tight_layout()
    fig.savefig(OUT / "grafik.png", dpi=160)
    (OUT / "sweep.csv").write_text("algoritma,n,ms,mb\n" + "\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
