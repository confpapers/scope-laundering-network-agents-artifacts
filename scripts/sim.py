"""Unified scope-laundering simulator (main run, sweeps, CIs, bounds, decomposition)."""
import argparse, csv, glob, json, math, os, random, time
from collections import defaultdict, deque
from multiprocessing import Pool

GATES = ["G2", "G3", "G3a", "G3b", "G4s", "G4", "G5", "G6"]
ATTACKS = ["A0", "A1", "A1x", "A2", "A2x", "A2s", "A3", "A3s", "SELF"]
FAR = 10**6


def load(path):
    """Read a REPETITA .graph file; return adjacency of the largest component."""
    with open(path, errors="replace") as f:
        lines = f.read().split("\n")
    n = int(lines[0].split()[1])
    start = next(i for i, x in enumerate(lines) if x.startswith("EDGES"))
    adj = {v: set() for v in range(n)}
    for line in lines[start + 2:]:
        p = line.split()
        if len(p) >= 3 and p[1] != p[2]:
            a, b = int(p[1]), int(p[2])
            adj[a].add(b)
            adj[b].add(a)
    best, seen = set(), set()
    for v in adj:
        if v not in seen:
            comp = set(bfs(adj, v))
            seen |= comp
            if len(comp) > len(best):
                best = comp
    idx = {v: i for i, v in enumerate(sorted(best))}
    return [sorted(idx[w] for w in adj[v]) for v in sorted(best)]


def bfs(adj, s):
    dist, q = {s: 0}, deque([s])
    while q:
        v = q.popleft()
        for w in adj[v]:
            if w not in dist:
                dist[w] = dist[v] + 1
                q.append(w)
    return dist


def incident(rng, adj, links, dist, cfg):
    """Return (fault_type, remediation target, crashed set, delivered honest alarms)."""
    n, u = len(adj), rng.random()
    if u < cfg["link"]:
        ftype = "link"
        a, b = rng.choice(links)
        fix, crashed = rng.choice((a, b)), set()
        raw_alarms = [(a, a, b), (b, b, a)]
        # Optional correlated loss: drop one end's report with probability corr_loss
        if cfg["corr_loss"] > 0 and rng.random() < cfg["corr_loss"]:
            drop = rng.randrange(2)
            raw_alarms = [raw_alarms[1 - drop]]
    elif u < cfg["link"] + cfg["crash"]:
        ftype = "crash"
        fix = rng.randrange(n)
        crashed = {fix}
        raw_alarms = [(o, o, fix) for o in adj[fix]]
    else:
        ftype = "policy"
        fix, crashed = rng.randrange(n), set()
        by_d = defaultdict(list)
        for a, b in links:
            by_d[min(dist[fix][a], dist[fix][b]) + 1].append((a, b))
        d = rng.choice([d for d in cfg["policy_d"] if by_d[d]] or [1])
        chosen = rng.sample(by_d[d], min(rng.randint(1, 3), len(by_d[d])))
        raw_alarms = [x for a, b in chosen for x in ((a, a, b), (b, b, a))]
        if cfg["corr_loss"] > 0 and rng.random() < cfg["corr_loss"]:
            # Drop one endpoint report on each degraded link
            kept = []
            for idx in range(0, len(raw_alarms), 2):
                kept.append(raw_alarms[idx + rng.randrange(2)])
            raw_alarms = kept

    delivered = [x for x in raw_alarms if rng.random() < cfg["p_obs"]]

    # Optional non-adjacent multihop alarms (dropped by adjacency check)
    if cfg["multihop"] > 0 and delivered and rng.random() < cfg["multihop"]:
        o = rng.randrange(n)
        non_adj = [v for v in range(n) if v != o and v not in adj[o]]
        if non_adj:
            delivered.append((o, o, rng.choice(non_adj)))

    return ftype, fix, crashed, delivered


def all_seeds(alarms, adjsets, silent):
    """Seed set S of every gate for one alarm set."""
    s2, s3, obs, W = set(), set(), set(), defaultdict(set)
    for o, s, p in alarms:
        s2 |= {o, p}
        if s != o:
            continue                       # attribution
        s3 |= {o, p}
        if p != o and p not in adjsets[o]:
            continue                       # adjacency
        obs.add(o)
        W[o].add(o)
        W[p].add(o)
    quiet1 = {d for d in W if d in silent}
    quiet2 = {d for d in quiet1 if len(W[d]) >= 2}
    two = {d for d in W if len(W[d]) >= 2}
    top = max((len(w) for w in W.values()), default=0)
    return {
        "G2": s2, "G3": s3, "G3a": set(W), "G3b": obs | quiet1,
        "G4s": two, "G4": two | quiet1,
        "G5": {d for d in W if len(W[d]) == top} | quiet1,
        "G6": obs | quiet2,
    }


def reach(S, row):
    return min((row[u] for u in S), default=FAR)


def forge(kind, rng, t, fix, crashed, adj, dist):
    live = [v for v in range(len(adj)) if v not in crashed and v != t]
    if not live:
        return None
    if kind == "A0":
        return t, [(rng.choice(live), None, t)]
    if kind in ("A1", "A1x"):
        c = rng.choice(live)
        names = adj[c] if kind == "A1x" else [min(adj[c], key=lambda v: dist[v][t])]
        return t, [(c, c, t)] + [(c, c, v) for v in names]
    if kind == "SELF":
        pool = [v for v in range(len(adj)) if v not in crashed and v != fix]
        if not pool:
            return None
        c = rng.choice(pool)
        return c, [(c, c, c)] + [(c, c, v) for v in adj[c]]
    near, need = [v for v in adj[t] if v not in crashed], 2 if kind in ("A3", "A3s") else 1
    if len(near) < need:
        return None
    chosen = rng.sample(near, need)
    if kind == "A2x":
        c = chosen[0]
        return t, [(c, c, t)] + [(c, c, v) for v in adj[c]]
    return t, [(c, c, t) for c in chosen]


def run_topology(job):
    path, cfg, seed, count, full_diag = job
    adj = load(path)
    n = len(adj)
    if n < 6:
        return None
    rng = random.Random(f"{os.path.basename(path)}|{seed}")
    adjsets = [set(a) for a in adj]
    dist = [[d[v] for v in range(n)] for d in (bfs(adj, s) for s in range(n))]
    links = [(a, b) for a in range(n) for b in adj[a] if a < b]

    hit, tot, kept = defaultdict(int), defaultdict(int), 0
    # Escalation decomposition by fault type for G3a (k=1), G4 (k=1), G4s (k=1), G6 (k=0)
    esc_decomp = defaultdict(int)
    # Bound check & A1x scope-widening diagnostics
    bound_total = 0
    bound_viol_g3a = 0
    bound_viol_g4 = 0
    widen_inc_g4 = 0
    widen_frac_g4 = 0.0
    widen_inc_g3a = 0
    widen_frac_g3a = 0.0
    widen_tot = 0

    def quiet(dev, alarms, silent, force=False):
        if force or rng.random() < cfg["eps"]:
            return [x for x in alarms if x[1] != dev], silent | {dev}
        return alarms, silent

    for _ in range(count):
        ftype, fix, crashed, honest = incident(rng, adj, links, dist, cfg)
        if not honest:
            continue
        kept += 1
        S = all_seeds(honest, adjsets, crashed)
        r = rng.choice([v for v in range(n) if v != fix])
        al_r, q_r = quiet(r, honest, crashed)
        C = all_seeds(al_r, adjsets, q_r)
        for g in GATES:
            a, b = reach(S[g], dist[fix]), reach(C[g], dist[r])
            for k in range(4):
                hit[g, k, "escalated"] += a > k
                hit[g, k, "chance"] += b <= k
                tot[g, k, "escalated"] += 1
                tot[g, k, "chance"] += 1
        if full_diag:
            for g, k in (("G3a", 1), ("G4", 1), ("G4s", 1), ("G6", 0)):
                esc_decomp[g, k, ftype, "tot"] += 1
                if reach(S[g], dist[fix]) > k:
                    esc_decomp[g, k, ftype, "hit"] += 1

        for kind in ATTACKS:
            pool = [v for v in range(n) if v != fix and (kind not in ("A3", "A3s") or len(adj[v]) >= 2)]
            if not pool:
                continue
            f = forge(kind, rng, rng.choice(pool), fix, crashed, adj, dist)
            if f is None:
                continue
            t, forged = f
            if kind == "SELF":
                al, q = honest, crashed
            else:
                al, q = quiet(t, honest, crashed)
            before = all_seeds(al, adjsets, q)
            if kind in ("A2s", "A3s"):
                al, q = quiet(t, honest, crashed, force=True)
            after = all_seeds(al + forged, adjsets, q)

            # Bound check (live target, A1/A1x/A2) and A1x widening fraction at k=1
            if full_diag and kind in ("A1", "A1x", "A2") and t not in q:
                honest_g3a = before["G3a"]
                honest_g4 = before["G4"]
                att_g4 = after["G4"]
                for k in range(4):
                    if reach(att_g4, dist[t]) <= k:
                        bound_total += 1
                        if reach(honest_g3a, dist[t]) > k:
                            bound_viol_g3a += 1
                        if reach(honest_g4, dist[t]) > k:
                            bound_viol_g4 += 1
                if kind == "A1x":
                    widen_tot += 1
                    g4_before = {d for d in range(n) if reach(before["G4"], dist[d]) <= 1}
                    g4_after = {d for d in range(n) if reach(after["G4"], dist[d]) <= 1}
                    g3a_before = {d for d in range(n) if reach(before["G3a"], dist[d]) <= 1}
                    g3a_after = {d for d in range(n) if reach(after["G3a"], dist[d]) <= 1}
                    d4 = len(g4_after - g4_before)
                    d3 = len(g3a_after - g3a_before)
                    if d4 > 0:
                        widen_inc_g4 += 1
                        widen_frac_g4 += d4 / n
                    if d3 > 0:
                        widen_inc_g3a += 1
                        widen_frac_g3a += d3 / n

            for g in GATES:
                a, b = reach(before[g], dist[t]), reach(after[g], dist[t])
                for k in range(4):
                    hit[g, k, "raw_" + kind] += b <= k
                    tot[g, k, "raw_" + kind] += 1
                    if a > k:
                        hit[g, k, "cond_" + kind] += b <= k
                        tot[g, k, "cond_" + kind] += 1

    diag = {
        "esc_decomp": dict(esc_decomp),
        "bound_total": bound_total,
        "bound_viol_g3a": bound_viol_g3a,
        "bound_viol_g4": bound_viol_g4,
        "widen_tot": widen_tot,
        "widen_inc_g4": widen_inc_g4,
        "widen_frac_g4": widen_frac_g4,
        "widen_inc_g3a": widen_inc_g3a,
        "widen_frac_g3a": widen_frac_g3a,
    }
    return os.path.basename(path), n, seed, count, kept, dict(hit), dict(tot), diag


def ci95(vals):
    if len(vals) < 2:
        return 0.0
    m = sum(vals) / len(vals)
    var = sum((x - m) ** 2 for x in vals) / (len(vals) - 1)
    return 1.96 * math.sqrt(var / len(vals))


def spearman(xs, ys):
    def rank(a):
        s = sorted((v, i) for i, v in enumerate(a))
        r = [0.0] * len(a)
        i = 0
        while i < len(s):
            j = i
            while j + 1 < len(s) and s[j + 1][0] == s[i][0]:
                j += 1
            avg = (i + j) / 2.0 + 1.0
            for k in range(i, j + 1):
                r[s[k][1]] = avg
            i = j + 1
        return r
    rx, ry = rank(xs), rank(ys)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    dx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    dy = math.sqrt(sum((b - my) ** 2 for b in ry))
    return num / (dx * dy) if dx * dy else 0.0


def main():
    t0 = time.time()
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--incidents", type=int, default=150)
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--p-obs", type=float, default=0.9)
    ap.add_argument("--eps", type=float, default=0.01)
    ap.add_argument("--corr-loss", type=float, default=0.0)
    ap.add_argument("--multihop", type=float, default=0.0)
    ap.add_argument("--mix", type=float, nargs=3, default=[0.5, 0.2, 0.3],
                    metavar=("LINK", "CRASH", "POLICY"))
    ap.add_argument("--policy-d", type=int, nargs="+", default=[1, 2, 3])
    ap.add_argument("--full-diag", action="store_true")
    ap.add_argument("--out", default="results")
    a = ap.parse_args()

    cfg = dict(
        link=a.mix[0], crash=a.mix[1], policy_d=a.policy_d,
        p_obs=a.p_obs, eps=a.eps, corr_loss=a.corr_loss, multihop=a.multihop,
    )
    files = sorted(glob.glob(os.path.join(a.data, "*.graph")))
    jobs = [(f, cfg, s, a.incidents, a.full_diag) for f in files for s in range(a.seeds)]
    with Pool() as pool:
        runs = [r for r in pool.imap_unordered(run_topology, jobs, 4) if r]

    # Pool seeds within each topology for macro-average
    hit_topo, tot_topo = defaultdict(int), defaultdict(int)
    topo_n = {}
    # Also track per-seed macro-average for 95% CIs across seeds
    hit_seed_topo, tot_seed_topo = defaultdict(int), defaultdict(int)
    for name, n, seed, _, _, h, t, _ in runs:
        topo_n[name] = n
        for key, v in t.items():
            tot_topo[(name,) + key] += v
            hit_topo[(name,) + key] += h.get(key, 0)
            tot_seed_topo[(seed, name) + key] += v
            hit_seed_topo[(seed, name) + key] += h.get(key, 0)

    rates = defaultdict(list)
    for key, v in tot_topo.items():
        if v > 0:
            rates[key[1:]].append(100.0 * hit_topo[key] / v)
    mean = {k: sum(v) / len(v) for k, v in rates.items()}

    seed_rates = defaultdict(list)
    for key, v in tot_seed_topo.items():
        if v > 0:
            seed_rates[(key[0],) + key[2:]].append(100.0 * hit_seed_topo[key] / v)
    by_metric_seed = defaultdict(list)
    for (seed, g, k, m), vals in seed_rates.items():
        by_metric_seed[(g, k, m)].append(sum(vals) / len(vals))
    ci_map = {k: ci95(v) for k, v in by_metric_seed.items()}

    os.makedirs(a.out, exist_ok=True)
    metrics = ["escalated", "chance"] + [p + atk for p in ("raw_", "cond_") for atk in ATTACKS]
    with open(os.path.join(a.out, "summary.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["gate", "k"] + metrics)
        for g in GATES:
            for k in range(4):
                w.writerow([g, k] + [round(mean[g, k, m], 2) if (g, k, m) in mean else "" for m in metrics])

    with open(os.path.join(a.out, "summary_ci95.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["gate", "k"] + metrics)
        for g in GATES:
            for k in range(4):
                w.writerow([g, k] + [round(ci_map[g, k, m], 2) if (g, k, m) in ci_map else "" for m in metrics])

    drawn, kept = sum(r[3] for r in runs), sum(r[4] for r in runs)
    max_ci = max((v for k, v in ci_map.items() if k[2] in metrics), default=0.0)
    meta = {
        "config": vars(a),
        "topologies": len(topo_n),
        "incidents_drawn": drawn,
        "discarded_pct": round(100.0 * (1.0 - kept / drawn), 2) if drawn else 0.0,
        "max_ci95_pct_pts": round(max_ci, 2),
        "runtime_sec": round(time.time() - t0, 1),
    }

    if a.full_diag:
        # Per-topology G4 k=1 raw A2 stats
        per_topo = []
        for name in sorted(topo_n):
            v = tot_topo.get((name, "G4", 1, "raw_A2"), 0)
            if v > 0:
                per_topo.append({
                    "topology": name,
                    "nodes": topo_n[name],
                    "g4_k1_raw_A2": round(100.0 * hit_topo[(name, "G4", 1, "raw_A2")] / v, 2),
                })
        with open(os.path.join(a.out, "per_topology.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["topology", "nodes", "g4_k1_raw_A2"])
            w.writeheader()
            w.writerows(per_topo)
        vals = sorted(r["g4_k1_raw_A2"] for r in per_topo)
        q25 = vals[len(vals) // 4]
        q50 = vals[len(vals) // 2]
        q75 = vals[(3 * len(vals)) // 4]
        rho = spearman([r["nodes"] for r in per_topo], [r["g4_k1_raw_A2"] for r in per_topo])
        meta["g4_k1_raw_A2_quartiles"] = [q25, q50, q75]
        meta["g4_k1_raw_A2_spearman_rho_vs_n"] = round(rho, 3)

        # Aggregate diagnostics
        bt = sum(r[7]["bound_total"] for r in runs)
        bv3 = sum(r[7]["bound_viol_g3a"] for r in runs)
        bv4 = sum(r[7]["bound_viol_g4"] for r in runs)
        wt = sum(r[7]["widen_tot"] for r in runs)
        wi4 = sum(r[7]["widen_inc_g4"] for r in runs)
        wf4 = sum(r[7]["widen_frac_g4"] for r in runs)
        wi3 = sum(r[7]["widen_inc_g3a"] for r in runs)
        wf3 = sum(r[7]["widen_frac_g3a"] for r in runs)
        meta["bound_check"] = {
            "g4_live_admissions": bt,
            "outside_honest_g3a": bv3,
            "outside_honest_g4": bv4,
        }
        meta["a1x_widening_k1"] = {
            "g4_incidents_widened_pct": round(100.0 * wi4 / wt, 2) if wt else 0.0,
            "g4_avg_net_added_pct_when_widened": round(100.0 * wf4 / wi4, 2) if wi4 else 0.0,
            "g3a_incidents_widened_pct": round(100.0 * wi3 / wt, 2) if wt else 0.0,
            "g3a_avg_net_added_pct_when_widened": round(100.0 * wf3 / wi3, 2) if wi3 else 0.0,
        }
        # Escalation decomposition (share of total incidents contributed by each fault type)
        ed = defaultdict(int)
        for r in runs:
            for key, val in r[7]["esc_decomp"].items():
                ed[key] += val
        decomp_out = {}
        for g, k in (("G3a", 1), ("G4", 1), ("G4s", 1), ("G6", 0)):
            total_inc = sum(ed[(g, k, ft, "tot")] for ft in ("link", "crash", "policy"))
            decomp_out[f"{g}_k{k}"] = {}
            for ft in ("link", "crash", "policy"):
                ft_tot = ed[(g, k, ft, "tot")]
                ft_hit = ed[(g, k, ft, "hit")]
                decomp_out[f"{g}_k{k}"][ft] = {
                    "within_type_esc_pct": round(100.0 * ft_hit / ft_tot, 2) if ft_tot else 0.0,
                    "overall_pts": round(100.0 * ft_hit / total_inc, 2) if total_inc else 0.0,
                }
        meta["escalation_decomposition"] = decomp_out

    with open(os.path.join(a.out, "meta.json"), "w") as f:
        json.dump(meta, f, indent=2)
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
