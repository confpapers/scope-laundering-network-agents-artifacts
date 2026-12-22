"""Run the unified simulator on synthetic k=8 fat-tree and 8x32 leaf-spine fabrics."""
import csv, os, random, sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim


def make_fat_tree(k=8):
    half = k // 2
    n_core = half * half
    n_agg = k * half
    n_edge = k * half
    adj = [set() for _ in range(n_core + n_agg + n_edge)]

    def agg(pod, i):
        return n_core + pod * half + i

    def edge(pod, i):
        return n_core + n_agg + pod * half + i

    for i in range(half):
        for j in range(half):
            c = i * half + j
            for pod in range(k):
                a = agg(pod, i)
                adj[c].add(a)
                adj[a].add(c)
    for pod in range(k):
        for i in range(half):
            a = agg(pod, i)
            for j in range(half):
                e = edge(pod, j)
                adj[a].add(e)
                adj[e].add(a)
    return [sorted(s) for s in adj]


def make_leaf_spine(n_spines=8, n_leaves=32):
    adj = [set() for _ in range(n_spines + n_leaves)]
    for s in range(n_spines):
        for l in range(n_spines, n_spines + n_leaves):
            adj[s].add(l)
            adj[l].add(s)
    return [sorted(s) for s in adj]


def eval_graph(name, adj, incidents=150, seeds=10, p_obs=0.9, eps=0.01):
    n = len(adj)
    adjsets = [set(a) for a in adj]
    dist = [[d[v] for v in range(n)] for d in (sim.bfs(adj, s) for s in range(n))]
    links = [(a, b) for a in range(n) for b in adj[a] if a < b]
    cfg = dict(link=0.5, crash=0.2, policy_d=[1, 2, 3], p_obs=p_obs, eps=eps, corr_loss=0.0, multihop=0.0)
    hit, tot = defaultdict(int), defaultdict(int)

    def quiet(rng, dev, alarms, silent, force=False):
        if force or rng.random() < cfg["eps"]:
            return [x for x in alarms if x[1] != dev], silent | {dev}
        return alarms, silent

    for seed in range(seeds):
        rng = random.Random(f"{name}|{seed}")
        for _ in range(incidents):
            _, fix, crashed, honest = sim.incident(rng, adj, links, dist, cfg)
            if not honest:
                continue
            S = sim.all_seeds(honest, adjsets, crashed)
            r = rng.choice([v for v in range(n) if v != fix])
            al, q = quiet(rng, r, honest, crashed)
            C = sim.all_seeds(al, adjsets, q)
            for g in sim.GATES:
                a, b = sim.reach(S[g], dist[fix]), sim.reach(C[g], dist[r])
                for k in range(4):
                    hit[g, k, "escalated"] += a > k
                    hit[g, k, "chance"] += b <= k
                    tot[g, k, "escalated"] += 1
                    tot[g, k, "chance"] += 1
            for kind in sim.ATTACKS:
                pool = [v for v in range(n) if v != fix and (kind != "A3" or len(adj[v]) >= 2)]
                f = sim.forge(kind, rng, rng.choice(pool), fix, crashed, adj, dist)
                if f is None:
                    continue
                t, forged = f
                if kind == "SELF":
                    al, q = honest, crashed
                else:
                    al, q = quiet(rng, t, honest, crashed)
                before = sim.all_seeds(al, adjsets, q)
                if kind in ("A2s", "A3s"):
                    al, q = quiet(rng, t, honest, crashed, force=True)
                after = sim.all_seeds(al + forged, adjsets, q)
                for g in sim.GATES:
                    a, b = sim.reach(before[g], dist[t]), sim.reach(after[g], dist[t])
                    for k in range(4):
                        hit[g, k, "raw_" + kind] += b <= k
                        tot[g, k, "raw_" + kind] += 1
                        if a > k:
                            hit[g, k, "cond_" + kind] += b <= k
                            tot[g, k, "cond_" + kind] += 1

    print(f"\n=== {name} (n={n}, links={len(links)}, max_dist={max(max(r) for r in dist)}) ===")
    rows = []
    for g, k in [("G3a", 1), ("G5", 1), ("G4", 1), ("G4", 0), ("G5", 0), ("G3b", 0), ("G6", 0)]:
        row = {"fabric": name, "gate": g, "k": k}
        for m in ["escalated", "chance", "raw_A2", "cond_A2", "cond_A3", "cond_SELF"]:
            row[m] = round(100.0 * hit[g, k, m] / tot[g, k, m], 2) if tot[g, k, m] else None
        rows.append(row)
        fmt = lambda v: "  n/a " if v is None else f"{v:5.1f}%"
        print(f"  {g:3} k={k}: esc={fmt(row['escalated'])}  ch={fmt(row['chance'])}  rawA2={fmt(row['raw_A2'])}  cA2={fmt(row['cond_A2'])}  cA3={fmt(row['cond_A3'])}  cSELF={fmt(row['cond_SELF'])}")
    return rows


def main():
    out_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")
    os.makedirs(out_dir, exist_ok=True)
    all_rows = []
    all_rows += eval_graph("fat_tree_k8", make_fat_tree(8))
    all_rows += eval_graph("leaf_spine_8x32", make_leaf_spine(8, 32))
    out_csv = os.path.join(out_dir, "fabrics_summary.csv")
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["fabric", "gate", "k", "escalated", "chance", "raw_A2", "cond_A2", "cond_A3", "cond_SELF"])
        w.writeheader()
        w.writerows(all_rows)
    print(f"Wrote {out_csv}")


if __name__ == "__main__":
    main()
