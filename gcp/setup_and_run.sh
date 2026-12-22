#!/usr/bin/env bash
set -euo pipefail

WORKDIR="${HOME}/scope_work"
mkdir -p "${WORKDIR}/results/sweeps" "${WORKDIR}/figures"
cd "${WORKDIR}"

if [ ! -d topologies ]; then
  git clone --depth 1 https://github.com/svissicchio/Repetita topologies
fi
git -C topologies rev-parse HEAD > TOPOLOGY_COMMIT.txt
D="${WORKDIR}/topologies/data/2016TopologyZooUCL_unary"

echo "[1/4] Running main experiment (258 topologies, 150 incidents x 10 seeds, full diagnostics)..."
python3 scripts/sim.py --data "${D}" --incidents 150 --seeds 10 --full-diag --out results

echo "[2/4] Running data-center fabric experiments (k=8 fat tree, 8x32 leaf-spine)..."
python3 scripts/run_fabrics.py

echo "[3/4] Running sensitivity sweeps (50 incidents x 3 seeds)..."
for p in 0.7 0.8 0.9 0.95 0.99; do
  python3 scripts/sim.py --data "${D}" --incidents 50 --seeds 3 --p-obs "${p}" --out "results/sweeps/pobs_${p}"
done
for e in 0 0.01 0.05 0.1 0.2; do
  python3 scripts/sim.py --data "${D}" --incidents 50 --seeds 3 --eps "${e}" --out "results/sweeps/eps_${e}"
done
for c in 0.0 0.1 0.2 0.3 0.5; do
  python3 scripts/sim.py --data "${D}" --incidents 50 --seeds 3 --corr-loss "${c}" --out "results/sweeps/corr_${c}"
done
python3 scripts/sim.py --data "${D}" --incidents 50 --seeds 3 --multihop 0.5 --out results/sweeps/multihop_0.5
python3 scripts/sim.py --data "${D}" --incidents 50 --seeds 3 --policy-d 1     --out results/sweeps/d1
python3 scripts/sim.py --data "${D}" --incidents 50 --seeds 3 --policy-d 1 2 3 --out results/sweeps/d123
python3 scripts/sim.py --data "${D}" --incidents 50 --seeds 3 --policy-d 2 3   --out results/sweeps/d23
python3 scripts/sim.py --data "${D}" --incidents 50 --seeds 3 --mix 0.3 0.5 0.2 --out results/sweeps/mix_crash_heavy
python3 scripts/sim.py --data "${D}" --incidents 50 --seeds 3 --mix 0.3 0.2 0.5 --out results/sweeps/mix_policy_heavy

echo "[4/4] Generating Figures 2-5 from CSVs..."
python3 scripts/plot_figures.py

echo "DONE. Results in ${WORKDIR}/results and figures in ${WORKDIR}/figures."
