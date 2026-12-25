"""Program bantu petugas: python -m proyek2 {rute,muatan}"""
import argparse

from . import data, knapsack, routing


def main():
    p = argparse.ArgumentParser(prog="proyek2")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("rute", help="rute termurah dari node 0")
    r.add_argument("tujuan", type=int)
    r.add_argument("--metode", choices=["greedy", "dnc"], default="greedy")
    m = sub.add_parser("muatan", help="pilih barang bantuan")
    m.add_argument("kapasitas", type=int)
    m.add_argument("-n", type=int, help="pakai n barang pertama")
    m.add_argument("--metode", choices=["dp", "dp-hemat", "backtracking", "bnb"], default="dp-hemat")
    m.add_argument("--aturan", action="store_true", help="cek mandatory/forbidden (backtracking)")
    a = p.parse_args()

    if a.cmd == "rute":
        x, adj = data.load_graph()
        if a.tujuan not in adj:
            p.error(f"node {a.tujuan} tidak ada")
        cost, path = (routing.greedy_dijkstra(adj, 0, a.tujuan) if a.metode == "greedy"
                      else routing.divide_and_conquer(x, adj, 0, a.tujuan))
        print(f"Biaya: {cost}\nRute : {' -> '.join(map(str, path)) or 'tidak ada'}")
        return
    if a.kapasitas < 0:
        p.error("kapasitas tidak boleh negatif")
    if a.aturan and a.metode != "backtracking":
        p.error("--aturan hanya untuk --metode backtracking")
    items = data.load_items(a.n)
    try:
        if a.metode == "backtracking":
            res = knapsack.backtracking(items, a.kapasitas, time_limit=10, rules=a.aturan)
        elif a.metode == "bnb":
            res = knapsack.branch_and_bound(items, a.kapasitas, time_limit=10)
        else:
            fn = knapsack.dp_table if a.metode == "dp" else knapsack.dp_compact
            res = fn(items, a.kapasitas)
    except RecursionError:
        p.error("rekursi terlalu dalam; pakai dp-hemat atau bnb")
    total = sum(it.weight for it in items if it.id in set(res.ids))
    print(f"Nilai: {res.value}{'' if res.proven else ' (belum terbukti optimal)'}")
    print(f"Berat: {total}/{a.kapasitas} kg, {len(res.ids)} barang")
    print("ID   :", ", ".join(map(str, res.ids)))


if __name__ == "__main__":
    main()
