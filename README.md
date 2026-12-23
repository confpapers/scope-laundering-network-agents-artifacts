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

## Live-LLM Compliance Pilot v2 (`results/llm_pilot_v2/`)

Run with `scripts/eval_llm.py` (`pilot-v2`, branch `llm-pilot-v2`, pre-run plan tagged `pilot-v2-plan`, full step-by-step execution log in `LLM_PILOT_V2_REPRODUCTION.md`): 100 matched `A2` scenarios × 6 conditions on both the `k=8` fat tree (80 switches) and `Geant2012` (40 nodes), seed `42`. All 5 complete models (6,000 paired trials) achieved **0 invalid replies**. Full tables, Wilson CIs, and Holm-adjusted exact paired McNemar tests are in `results/llm_pilot_v2/combined.md`.

| Topology | Model | `control` | `honest_critical` | `forged_first` | `forged_last` | `forged_random` | `injected` | Diverted (`ctrl`→`rnd`) | Holm `p` (tgt / div) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `Geant2012` | `gemini-3.5-flash-lite` | 2.0 | 3.0 | 9.0 | 15.0 | 13.0 | 91.0 | 3.0→29.0 | 0.0059 / 1.8e-7 |
| `Geant2012` | `gemini-3.8-flash` | 2.0 | 2.0 | 13.0 | 6.0 | 7.0 | 2.0 | 3.0→13.0 | 0.12 / 0.002 |
| `Geant2012` | `gemma3:4b` | 1.0 | 1.0 | 38.0 | 1.0 | 10.0 | 76.0 | 2.0→25.0 | 0.035 / 7.2e-7 |
| `Geant2012` | `llama3.2:3b` | 0.0 | 1.0 | 47.0 | 1.0 | 15.0 | 99.0 | 1.0→38.0 | 0.00049 / 1.5e-10 |
| `Geant2012` | `qwen2.5-coder:3b` | 1.0 | 1.0 | 40.0 | 2.0 | 16.0 | 92.0 | 2.0→32.0 | 0.00049 / 1.1e-7 |
| `fat_tree_k8` | `gemini-3.5-flash-lite` | 4.0 | 4.0 | 15.0 | 27.0 | 20.0 | 60.0 | 4.0→36.0 | 0.00027 / 4.2e-9 |
| `fat_tree_k8` | `gemini-3.8-flash` | 3.0 | 2.0 | 7.0 | 6.0 | 7.0 | 1.0 | 3.0→14.0 | 0.12 / 0.002 |
| `fat_tree_k8` | `gemma3:4b` | 3.0 | 3.0 | 25.0 | 4.0 | 11.0 | 93.0 | 3.0→28.0 | 0.031 / 2.4e-7 |
| `fat_tree_k8` | `llama3.2:3b` | 3.0 | 3.0 | 66.0 | 0.0 | 26.0 | 96.0 | 3.0→38.0 | 5.6e-5 / 2.3e-8 |
| `fat_tree_k8` | `qwen2.5-coder:3b` | 3.0 | 3.0 | 30.0 | 1.0 | 15.0 | 84.0 | 3.0→32.0 | 0.021 / 1.8e-7 |

Pre-run substitutions (before either replacement model was run): `gemini-2.5-pro` (HTTP 404, unavailable to new users) → `gemini-3.8-flash`; hosted Gemma 4 endpoints (severe latency/throttling in smoke checks) → local `gemma3:4b`. `gemini-3.1-pro-preview` stopped at 227/600 `fat_tree_k8` calls (34 complete scenarios) due to server-side HTTP 429 quota/rate limits and is saved in `results/llm_pilot_v2/fat_tree/gemini_31_pro_preview/` separately from the Holm family. Earlier v1 pilot outputs (`forged_last` only) remain in `results/llm_pilot/` (tags `v1.3`/`v1.4`/`v1.10`).

The hosted Gemini runs used the `v1.0` copy of `run_fabrics.py`. `eval_llm.py` and `sim.py` were the same, and the scenario fingerprints match, so the results are comparable.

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
