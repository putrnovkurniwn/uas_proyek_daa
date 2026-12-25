"""Pemilihan muatan truk: Dynamic Programming dan Backtracking."""
from time import perf_counter
from typing import NamedTuple


class Result(NamedTuple):
    value: int
    ids: list
    proven: bool = True  # False bila pencarian dihentikan batas waktu
    depth: int = 0       # kedalaman rekursi maksimum


def dp_table(items, capacity):
    """DP tabel penuh (N+1) x (W+1). Waktu O(NW), ruang O(NW)."""
    table = [[0] * (capacity + 1)]
    for it in items:
        prev = table[-1]
        row = prev[:]
        for w in range(it.weight, capacity + 1):
            take = prev[w - it.weight] + it.value
            if take > row[w]:
                row[w] = take
        table.append(row)
    ids, w = [], capacity
    for i in range(len(items), 0, -1):
        if table[i][w] != table[i - 1][w]:
            ids.append(items[i - 1].id)
            w -= items[i - 1].weight
    return Result(table[-1][capacity], ids[::-1])


def dp_compact(items, capacity):
    """DP hemat memori: satu baris nilai + 1 bit keputusan per sel."""
    best = [0] * (capacity + 1)
    taken = []
    for it in items:
        bits = bytearray(capacity // 8 + 1)
        for w in range(capacity, it.weight - 1, -1):
            take = best[w - it.weight] + it.value
            if take > best[w]:
                best[w] = take
                bits[w >> 3] |= 1 << (w & 7)
        taken.append(bits)
    ids, w = [], capacity
    for it, bits in zip(reversed(items), reversed(taken)):
        if bits[w >> 3] >> (w & 7) & 1:
            ids.append(it.id)
            w -= it.weight
    return Result(best[capacity], ids[::-1])


def valid_rules(chosen, items_by_id):
    """mandatory: jika i dipilih, pasangannya wajib. forbidden: tak boleh bersama."""
    for i in chosen:
        it = items_by_id[i]
        if it.mandatory and it.mandatory not in chosen:
            return False
        if it.forbidden and it.forbidden in chosen:
            return False
    return True


def backtracking(items, capacity, time_limit=None, rules=False):
    """Coba ambil / tidak ambil; cabang dipangkas bila berat melebihi W.

    Waktu terburuk O(2^N), ruang O(N). Sengaja rekursif, sesuai rancangan.
    """
    by_id = {it.id: it for it in items}
    n = len(items)
    deadline = None if time_limit is None else perf_counter() + time_limit
    best_value, best_ids, chosen = 0, [], []
    calls, depth, stopped = 0, 0, False

    def visit(i, weight, value):
        nonlocal best_value, best_ids, calls, depth, stopped
        calls += 1
        if deadline and calls & 1023 == 0 and perf_counter() > deadline:
            stopped = True
        if stopped:
            return
        depth = max(depth, i + 1)
        if i == n:
            if value > best_value and (not rules or valid_rules(set(chosen), by_id)):
                best_value, best_ids = value, chosen[:]
            return
        it = items[i]
        if weight + it.weight <= capacity:  # pruning berat
            chosen.append(it.id)
            visit(i + 1, weight + it.weight, value + it.value)
            chosen.pop()
        visit(i + 1, weight, value)

    visit(0, 0, 0)
    return Result(best_value, best_ids, not stopped, depth)


def branch_and_bound(items, capacity, time_limit=None):
    """Varian perbaikan: urut nilai/berat + batas atas pecahan, tanpa rekursi.

    Hanya kendala berat.
    """
    order = sorted(items, key=lambda it: it.value / it.weight, reverse=True)
    n = len(order)
    pw, pv = [0], [0]
    for it in order:
        pw.append(pw[-1] + it.weight)
        pv.append(pv[-1] + it.value)

    def bound(i, room, value):
        lo, hi, limit = i, n, pw[i] + room
        while lo < hi:  # item utuh terbanyak yang masih muat
            mid = (lo + hi + 1) // 2
            if pw[mid] <= limit:
                lo = mid
            else:
                hi = mid - 1
        value += pv[lo] - pv[i]
        if lo < n:
            value += (limit - pw[lo]) * order[lo].value // order[lo].weight
        return value

    deadline = None if time_limit is None else perf_counter() + time_limit
    best_value, best_chain = 0, None
    stack = [(0, capacity, 0, None)]  # pilihan disimpan sebagai rantai (id, sisa)
    steps = 0
    proven = True
    while stack:
        steps += 1
        if deadline and steps & 1023 == 0 and perf_counter() > deadline:
            proven = False
            break
        i, room, value, chain = stack.pop()
        if value > best_value:
            best_value, best_chain = value, chain
        if i == n or bound(i, room, value) <= best_value:
            continue
        it = order[i]
        stack.append((i + 1, room, value, chain))
        if it.weight <= room:  # diproses lebih dulu (LIFO)
            stack.append((i + 1, room - it.weight, value + it.value, (it.id, chain)))
    ids = []
    while best_chain:
        ids.append(best_chain[0])
        best_chain = best_chain[1]
    return Result(best_value, sorted(ids), proven)
