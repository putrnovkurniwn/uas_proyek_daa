"""Pembacaan CSV dan pembuatan subset data uji."""
import csv
from collections import deque
from pathlib import Path
from typing import NamedTuple

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
NODES = "disaster_routing_nodes_L5_5000.csv"
EDGES = "disaster_routing_edges_L5_50000.csv"
ITEMS = "disaster_allocation_items_S5_2000.csv"


class Item(NamedTuple):
    id: int
    weight: int
    value: int
    mandatory: int  # 0 = tidak ada
    forbidden: int  # 0 = tidak ada


def _rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        yield from csv.DictReader(f)


def load_graph(data_dir=DATA_DIR):
    """Kembalikan (koordinat x per node, adjacency list berarah u -> v)."""
    x = {int(r["node_id"]): float(r["x"]) for r in _rows(Path(data_dir) / NODES)}
    adj = {u: [] for u in x}
    for r in _rows(Path(data_dir) / EDGES):
        adj[int(r["u"])].append((int(r["v"]), int(r["cost"])))
    return x, adj


def subgraph(x, adj, n, source=0):
    """Ambil n node pertama yang dijumpai BFS dari source (pasti terjangkau).

    Mengambil node_id < n menghasilkan graf terputus untuk n = 50 dan 250.
    Tujuan = node terakhir yang dijumpai BFS (paling jauh menurut jumlah langkah).
    """
    order, seen, queue = [source], {source}, deque([source])
    while queue and len(order) < n:
        for v, _ in adj[queue.popleft()]:
            if v not in seen and len(order) < n:
                seen.add(v)
                order.append(v)
                queue.append(v)
    sub = {u: [(v, w) for v, w in adj[u] if v in seen] for u in order}
    return {u: x[u] for u in order}, sub, order[-1]


def load_items(n=None, data_dir=DATA_DIR):
    items = [
        Item(int(r["item_id"]), int(r["weight_kg"]), int(r["urgency_value"]),
             int(r["mandatory_partner_id"]), int(r["forbidden_partner_id"]))
        for r in _rows(Path(data_dir) / ITEMS)
    ]
    return items[:n]
