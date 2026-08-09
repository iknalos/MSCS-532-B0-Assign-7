"""Measure search cost against load factor for the three collision strategies.

Two experiments:

  1. Probes vs. load factor. For each alpha, fill a table of 8,192 slots with
     random keys and count the average number of slot inspections for a
     successful and an unsuccessful search. Measured values are printed next
     to the classical predictions so the two can be compared.

  2. Tombstone churn. Repeatedly delete and reinsert at a fixed load factor
     to show how open addressing degrades when deletions accumulate, while
     chaining does not.

Writes results_load_factor.csv and results_churn.csv.
"""

import csv
import math
import random
import time

from hash_tables import ChainedHashTable, OpenAddressingTable

M = 8192                     # table slots, fixed for every run
PROBE_QUERIES = 4000         # sampled queries per measurement
SEED = 20260808

# Load factors: open addressing cannot exceed 1, chaining can.
OA_ALPHAS = [0.10, 0.25, 0.50, 0.70, 0.80, 0.90, 0.95, 0.99]
CHAIN_ALPHAS = OA_ALPHAS + [1.50, 2.00]


# ------------------------------------------------------ theory (Cormen 2022)

def chain_successful(a):
    return 1 + a / 2


def chain_unsuccessful(a):
    return 1 + a


def uniform_successful(a):
    return (1 / a) * math.log(1 / (1 - a)) if a > 0 else 1


def uniform_unsuccessful(a):
    return 1 / (1 - a)


def linear_successful(a):
    return 0.5 * (1 + 1 / (1 - a))


def linear_unsuccessful(a):
    return 0.5 * (1 + 1 / (1 - a) ** 2)


# ----------------------------------------------------------------- measure

def build(kind, alpha, rng):
    n = int(alpha * M)
    keys = rng.sample(range(1, 10 ** 12), n)
    if kind == "chaining":
        t = ChainedHashTable(M)
    else:
        t = OpenAddressingTable(M, probe=kind)
    for k in keys:
        t.insert(k)
    return t, keys


def measure(table, present, absent):
    """Average probes and average nanoseconds per search, both cases."""
    hit_probes = 0
    t0 = time.perf_counter()
    for k in present:
        table.search(k)
        hit_probes += table.probes
    hit_ns = (time.perf_counter() - t0) / len(present) * 1e9

    miss_probes = 0
    t0 = time.perf_counter()
    for k in absent:
        table.search(k)
        miss_probes += table.probes
    miss_ns = (time.perf_counter() - t0) / len(absent) * 1e9

    return (hit_probes / len(present), miss_probes / len(absent),
            hit_ns, miss_ns)


def run_probe_experiment():
    rng = random.Random(SEED)
    absent = [-i for i in range(1, PROBE_QUERIES + 1)]   # never inserted
    rows = []

    for kind, alphas in (("chaining", CHAIN_ALPHAS),
                         ("linear", OA_ALPHAS),
                         ("double", OA_ALPHAS)):
        for alpha in alphas:
            table, keys = build(kind, alpha, rng)
            present = rng.sample(keys, min(PROBE_QUERIES, len(keys)))
            hit, miss, hit_ns, miss_ns = measure(table, present, absent)

            if kind == "chaining":
                th_hit, th_miss = chain_successful(alpha), chain_unsuccessful(alpha)
            elif kind == "linear":
                th_hit, th_miss = linear_successful(alpha), linear_unsuccessful(alpha)
            else:
                th_hit, th_miss = uniform_successful(alpha), uniform_unsuccessful(alpha)

            rows.append({
                "strategy": kind, "alpha": alpha,
                "hit_probes": round(hit, 3), "hit_theory": round(th_hit, 3),
                "miss_probes": round(miss, 3), "miss_theory": round(th_miss, 3),
                "hit_ns": round(hit_ns, 1), "miss_ns": round(miss_ns, 1),
            })
    return rows


def run_churn_experiment():
    """Hold alpha at 0.5 and cycle delete+insert, reporting probe growth."""
    rng = random.Random(SEED + 1)
    rows = []
    n = M // 2
    cycles = [0, 1, 2, 4, 8]          # multiples of n delete/insert pairs

    for kind in ("chaining", "linear", "double"):
        table, keys = build(kind, 0.5, rng)
        live = list(keys)
        pool = iter(rng.sample(range(10 ** 12, 2 * 10 ** 12), n * max(cycles)))
        done = 0
        for c in cycles:
            target = c * n
            while done < target:
                victim = live.pop(rng.randrange(len(live)))
                table.delete(victim)
                fresh = next(pool)
                table.insert(fresh)
                live.append(fresh)
                done += 1
            present = rng.sample(live, PROBE_QUERIES)
            absent = [-i for i in range(1, PROBE_QUERIES + 1)]
            hit, miss, _, _ = measure(table, present, absent)
            rows.append({"strategy": kind, "cycles": c,
                         "hit_probes": round(hit, 3),
                         "miss_probes": round(miss, 3)})
    return rows


def write_csv(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main():
    print(f"Table size m = {M}, {PROBE_QUERIES} sampled queries per cell\n")

    rows = run_probe_experiment()
    write_csv("results_load_factor.csv", rows)
    header = (f"{'strategy':10s} {'alpha':>6s} {'hit':>7s} {'(theory)':>9s} "
              f"{'miss':>8s} {'(theory)':>9s} {'hit ns':>8s} {'miss ns':>8s}")
    print("Experiment 1: probes vs. load factor")
    print(header)
    print("-" * len(header))
    last = None
    for r in rows:
        if last and r["strategy"] != last:
            print()
        last = r["strategy"]
        print(f"{r['strategy']:10s} {r['alpha']:6.2f} {r['hit_probes']:7.2f} "
              f"{r['hit_theory']:9.2f} {r['miss_probes']:8.2f} "
              f"{r['miss_theory']:9.2f} {r['hit_ns']:8.1f} {r['miss_ns']:8.1f}")

    rows = run_churn_experiment()
    write_csv("results_churn.csv", rows)
    print("\nExperiment 2: tombstone churn at alpha = 0.50")
    print(f"{'strategy':10s} {'cycles':>7s} {'hit':>7s} {'miss':>8s}")
    print("-" * 35)
    last = None
    for r in rows:
        if last and r["strategy"] != last:
            print()
        last = r["strategy"]
        print(f"{r['strategy']:10s} {r['cycles']:7d} {r['hit_probes']:7.2f} "
              f"{r['miss_probes']:8.2f}")

    print("\nWrote results_load_factor.csv and results_churn.csv")


if __name__ == "__main__":
    main()
