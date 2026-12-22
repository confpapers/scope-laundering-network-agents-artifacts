# Detailed Instructions: Emulated Lab `p_obs` & Correlated-Loss Calibration

This guide documents how to reproduce the Linux network-namespace + netlink + UDP-syslog + `tc netem` lab experiment used to empirically calibrate dual-endpoint alarm delivery (`p_obs`) and single-end loss.

---

## 1. Prerequisites

- Ubuntu 22.04/24.04 (or any modern Linux VM with kernel network-namespace & `netem` support).
- `sudo` / root privileges (required for `ip netns`, `veth`, and `tc qdisc`).
- Packages: `iproute2` (`ip`, `tc`) and `python3` (stdlib only).

Tested on GCP instance `pq-avx512` (`c3-standard-4`, 4 vCPUs, 16 GiB RAM, Ubuntu 24.04 LTS, zone `us-central1-a`).

---

## 2. Lab Topology & Design

![Emulated 10-router lab topology](figures/lab_topology.svg)

```mermaid
flowchart LR
  subgraph DP["Data plane (15 veth links: ring + 5 chords)"]
    r0((r0)) --- r1((r1)) --- r2((r2)) --- r3((r3)) --- r4((r4)) --- r5((r5))
    r5 --- r6((r6)) --- r7((r7)) --- r8((r8)) --- r9((r9)) --- r0
    r0 -.- r5
    r1 -.- r6
    r2 -.- r7
    r3 -.- r8
    r4 -.- r9
  end
  subgraph MP["Management plane (10.99.0.0/24)"]
    netem["tc netem egress\n(vr0..vr9: 0% | 5%/25% | 15%/50%)"]
    br["br_mgmt\n(Linux bridge)"]
    col["netns: col\n10.99.0.1:5140/udp\n(syslog_*.log)"]
    netem -->|UDP syslog| br --> col
  end
  DP -->|carrier-down alarms| netem
```

- **Routers:** 10 isolated Linux network namespaces (`r0`–`r9`) connected in a 15-link partial-mesh topology (`veth` data-plane pairs).
- **Management plane:** Separate bridge `br_mgmt` (`10.99.0.0/24`) connecting every router namespace to a central collector namespace (`col` at `10.99.0.1:5140/udp`).
- **Shaping (`tc netem`):** Applied on each router's management egress interface (`vr0`–`vr9`) across three profiles:
  1. `clean_0pct`: `0%` loss, `0%` burst correlation (sanity check).
  2. `moderate_5pct`: `5%` loss, `25%` burst correlation.
  3. `severe_15pct`: `15%` loss, `50%` burst correlation.
- **Fault injection:** For each of `150` random link events per profile (`450` total real kernel link-down events), the script executes `ip link set l<id>_a down`, verifies real carrier/operstate transitions (`down` / `lowerlayerdown`) on **both** endpoints via `/sys/class/net/<iface>/operstate`, and sends RFC-style UDP syslog alarms from each detecting endpoint to `col`.
- **Measured metrics:**
  - `p_obs`: delivered alarms / `(2 × n_events)`.
  - `single_end_obs_pct`: observed % of link failures where **only one** endpoint's alarm arrived.
  - `single_end_indep_pct`: independent binomial prediction $2 p_{\mathrm{obs}}(1 - p_{\mathrm{obs}})$.
  - `excess_single_end_pts`: observed minus independent prediction.

---

## 3. Running on GCP (`pq-avx512`)

```bash
export PATH="/home/dmohanty/src/google-cloud-sdk/bin:$PATH"

# 1. Start the VM
gcloud compute instances start pq-avx512 --zone=us-central1-a

# 2. Upload script
gcloud compute scp --zone=us-central1-a \
  scripts/lab_pobs_calib.py pq-avx512:~/scope_work/scripts/

# 3. Run calibration (requires sudo for netns/tc)
gcloud compute ssh pq-avx512 --zone=us-central1-a \
  --command="cd ~/scope_work && sudo python3 scripts/lab_pobs_calib.py --events 150 --seed 42 --out results/lab_calib"

# 4. Download results and raw syslog logs
gcloud compute scp --zone=us-central1-a --recurse \
  pq-avx512:~/scope_work/results/lab_calib results/

# 5. Stop the VM (preserves disk)
gcloud compute instances stop pq-avx512 --zone=us-central1-a
```

---

## 4. Outputs

- `results/lab_calib/lab_pobs_summary.csv` — summary table across all 3 profiles.
- `results/lab_calib/lab_pobs_summary.json` — JSON version of the same summary.
- `results/lab_calib/syslog_*.log` — raw UDP syslog transcripts captured by `col`.

---

## 5. Honest Scope Limits

- This lab calibrates **protocol-level dual-endpoint alarm delivery (`p_obs`) and single-end loss** under real Linux link transitions, UDP syslog, and `tc netem` loss/bursts.
- It does **not** include BGP/OSPF daemon convergence timers or calibrate a real operator's **fault mix** (link/crash/policy) or **policy-fault distance `d`**.
