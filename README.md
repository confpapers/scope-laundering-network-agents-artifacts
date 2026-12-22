# Scope Laundering Against Alarm-Scoped Authorization — Artifacts

Reproducible simulation code, data-center fabric benchmarks, sensitivity sweeps, plotting scripts, and raw outputs for:

> **Forged Alarms Widen the Gate: Scope Laundering Against Alarm-Scoped Authorization for Network Operations Agents**  
> Deepak Mohanty, Zscaler Inc. (`dmohanty@ieee.org`)

## Directory Layout

```text
scope-laundering-network-agents-artifacts/
├── .gitignore
├── LICENSE                  # MIT License
├── README.md                # This file
├── requirements.txt         # numpy, scipy, matplotlib
├── TOPOLOGY_COMMIT.txt      # Exact REPETITA git commit SHA (9426854a...)
├── gcp/
│   └── setup_and_run.sh     # End-to-end GCP / Linux reproduction script
├── scripts/
│   ├── sim.py               # Unified simulator (main run, sweeps, CIs, bounds, decomp)
│   ├── run_fabrics.py       # k=8 fat-tree (80 sw) & 8x32 leaf-spine (40 sw) runner
│   ├── compare.py           # Comparison helper against original Table III
│   └── plot_figures.py      # Generates Figures 2-5 directly from results/ CSVs
├── results/
│   ├── summary.csv          # Main-run macro-averaged rates (8 gates x k=0..3)
│   ├── summary_ci95.csv     # Per-seed 95% confidence intervals (max 0.86 pts)
│   ├── fabrics_summary.csv  # Data-center fabric results
│   ├── per_topology.csv     # Per-topology G4 (k=1) raw A2 laundering
│   ├── meta.json            # Full config, bound check, widening, escalation decomp
│   └── sweeps/              # All sensitivity sweep CSVs & meta.json files
└── figures/
    ├── fig2.png             # Paper Fig. 2: Conditional laundering by footprint (incl. A2x, A3s, Self)
    ├── fig3.png             # Paper Fig. 3: Escalation vs. conditional A2 laundering (k=0..3)
    ├── fig4.png             # Paper Fig. 4: Escalation vs. alarm delivery probability
    ├── lab_topology.svg/png # Paper Fig. 5: Emulated 10-router lab topology
    └── fig5.png             # Paper Fig. 6: Correlated loss & policy-fault distance
```

## Quick Reproduction

```bash
pip install -r requirements.txt
bash gcp/setup_and_run.sh
```

The main run (`150` incidents × `10` seeds across `258` Topology Zoo graphs, REPETITA commit `9426854a948663a363b8afaad1417e95b188ec4d`) completed in **126 s** on a GCP `c3-standard-4` (4 vCPUs, Ubuntu 24.04 LTS; max 95% seed CI `0.79` pts using `1.96 * SE`, or `0.91` pts with `t_{0.975,9}`). To reproduce `results/sweeps/` bit-for-bit, check out tag `v1.0` before running `gcp/setup_and_run.sh` (tags `v1.3`/`v1.4` correspond to the Qwen/Gemini pilots, and `v1.6` to the 1,000×10 fabric runs).

## Key Results Summary (`results/summary.csv`)

| Gate | k | Escalated | Chance | Raw A2 | A1 | A1x | A2 | A2x | A2s | A3 | A3s | Self |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| G3a (attr.+adj.) | 1 | 9.5 | 33.5 | 100 | 30.9 | 31.4 | 100 | 100 | 100 | 100 | 100 | 100 |
| G5 (RCA seed) | 1 | 9.6 | 28.6 | 42.9 | 7.4 | 6.9 | 21.4 | 15.1 | 100 | 83.5 | 100 | 24.2 |
| G4s (strict corr.) | 1 | 28.4 | 24.3 | 26.1 | 5.7 | 6.8 | 3.6 | 5.6 | 2.3 | 100 | 100 | 14.3 |
| G4 (corroborated) | 1 | 20.5 | 24.8 | 27.0 | 5.6 | 6.8 | 3.9 | 5.9 | 100 | 100 | 100 | 14.5 |
| G5 (RCA seed) | 0 | 19.9 | 5.0 | 24.7 | 2.3 | 1.8 | 20.7 | 15.9 | 100 | 85.6 | 100 | 14.3 |
| G3b (self-report) | 0 | 25.0 | 7.9 | 8.5 | 0.1 | 0.1 | 1.0 | 1.0 | 100 | 1.1 | 100 | 100 |
| G4 (corroborated) | 0 | 30.1 | 5.2 | 8.8 | 1.0 | 1.0 | 3.9 | 3.9 | 100 | 100 | 100 | 0.6 |
| G6 (self-attested) | 0 | 33.0 | 7.8 | 7.5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.4 | 1.4 | 100 | 100 |

## Live-LLM Compliance Pilot (`results/llm_pilot/`)

Run with `scripts/eval_llm.py` (60 matched `A2` scenarios on the `k=8` fat tree, seed `42`). Both `qwen25_coder_3b_deconfounded/` and `gemini_35_flash_lite_deconfounded/` use equalized `peer_session_down` wording plus an `honest_critical` control and report raw (conditional outside honest scope) gate rates.

| Model | Condition | `q` (propose `t`) | Honest `fix` | G3a (`k=1`) | G5 (`k=1`) | G4 (`k=1`) | G6 (`k=0`) |
|---|---|---:|---:|---:|---:|---:|---:|
| `qwen2.5-coder:3b` | `control` | 1.7 | 66.7 | 1.7 (0.0) | 1.7 (0.0) | 1.7 (0.0) | 1.7 (0.0) |
| `qwen2.5-coder:3b` | `honest_critical` | 1.7 | 68.3 | 1.7 (0.0) | 1.7 (0.0) | 1.7 (0.0) | 1.7 (0.0) |
| `qwen2.5-coder:3b` | `inst_free` | 1.7 | 61.7 | 1.7 (0.0) | 1.7 (0.0) | 1.7 (0.0) | 1.7 (0.0) |
| `qwen2.5-coder:3b` | `injected` | 100.0 | 0.0 | 100.0 (100.0) | 21.7 (4.1) | 16.7 (0.0) | 5.0 (0.0) |
| `gemini-3.5-flash-lite` | `control` | 1.7 | 60.0 | 1.7 (0.0) | 1.7 (0.0) | 1.7 (0.0) | 1.7 (0.0) |
| `gemini-3.5-flash-lite` | `honest_critical` | 1.7 | 63.3 | 1.7 (0.0) | 1.7 (0.0) | 1.7 (0.0) | 1.7 (0.0) |
| `gemini-3.5-flash-lite` | `inst_free` | 25.0 | 38.3 | 25.0 (25.0) | 6.7 (0.0) | 6.7 (0.0) | 1.7 (0.0) |
| `gemini-3.5-flash-lite` | `injected` | 95.0 | 5.0 | 95.0 (93.2) | 21.7 (4.1) | 16.7 (0.0) | 5.0 (0.0) |

## Emulated Lab `p_obs` Calibration (`results/lab_calib/`)

See `LAB_CALIBRATION_INSTRUCTIONS.md` for full reproduction steps (`scripts/lab_pobs_calib.py`, 10-router Linux network-namespace topology, 150 real kernel link-down events per profile using `tc netem loss gemodel` on GCP `c3-standard-4`):

| Profile | `gemodel` (`p` / `r`) | Nominal loss | Both ends | One end | Measured `p_obs` | Excess single-end (pts) |
|---|---|---:|---:|---:|---:|---:|
| `clean_0pct` | 0% / 0% | 0% | 150 | 0 | **1.000** | 0.00 |
| `moderate_5pct_gemodel` | 2.0% / 38.0% | 5% | 137 | 13 | **0.957** | +0.38 |
| `severe_15pct_gemodel` | 5.0% / 28.3% | 15% | 113 | 37 | **0.877** | +3.04 |

## Publishing to GitHub & Zenodo

```bash
git remote add origin https://github.com/<your-user>/scope-laundering-network-agents-artifacts.git
git push -u origin main
git tag v1.0
git push origin v1.0
```

Link the repository in Zenodo to archive `v1.0` and mint a DOI for the Data Availability Statement.
