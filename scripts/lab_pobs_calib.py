#!/usr/bin/env python3
"""Emulated Linux network-namespace + netlink + UDP-syslog + tc netem lab
to measure dual-endpoint alarm delivery (p_obs) and correlated single-end loss.

Must be run as root (e.g., sudo python3 scripts/lab_pobs_calib.py) on Linux
with iproute2 (ip, tc) available.
"""
import argparse, csv, json, os, random, socket, subprocess, threading, time

# 10-router partial-mesh topology (15 links)
LINKS = [
    (0, 1), (1, 2), (2, 3), (3, 4), (4, 5),
    (5, 6), (6, 7), (7, 8), (8, 9), (9, 0),
    (0, 5), (1, 6), (2, 7), (3, 8), (4, 9),
]
N_ROUTERS = 10
MGMT_PORT = 5140
COL_IP = "10.99.0.1"


def run(cmd, check=True):
    return subprocess.run(cmd, shell=True, check=check, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def setup_lab(gemodel_p, gemodel_r):
    cleanup_lab()
    run("ip netns add col")
    run("ip link add br_mgmt type bridge")
    run("ip link set br_mgmt up")

    # Collector veth
    run("ip link add vcol type veth peer name vcol_br")
    run("ip link set vcol netns col")
    run("ip link set vcol_br master br_mgmt")
    run("ip link set vcol_br up")
    run(f"ip netns exec col ip addr add {COL_IP}/24 dev vcol")
    run("ip netns exec col ip link set vcol up")
    run("ip netns exec col ip link set lo up")

    # Router namespaces + management veths
    for r in range(N_ROUTERS):
        run(f"ip netns add r{r}")
        run(f"ip netns exec r{r} ip link set lo up")
        run(f"ip link add vr{r} type veth peer name vr{r}_br")
        run(f"ip link set vr{r} netns r{r}")
        run(f"ip link set vr{r}_br master br_mgmt")
        run(f"ip link set vr{r}_br up")
        run(f"ip netns exec r{r} ip addr add 10.99.0.{10 + r}/24 dev vr{r}")
        run(f"ip netns exec r{r} ip link set vr{r} up")
        # Use tc netem Gilbert-Elliott loss model (replaces deprecated loss X% Y%)
        if gemodel_p > 0:
            run(f"ip netns exec r{r} tc qdisc add dev vr{r} root netem loss gemodel {gemodel_p}% {gemodel_r}%")

    # Data-plane veth pairs between routers
    for idx, (a, b) in enumerate(LINKS):
        ia, ib = f"l{idx}_a", f"l{idx}_b"
        run(f"ip link add {ia} type veth peer name {ib}")
        run(f"ip link set {ia} netns r{a}")
        run(f"ip link set {ib} netns r{b}")
        run(f"ip netns exec r{a} ip link set {ia} up")
        run(f"ip netns exec r{b} ip link set {ib} up")


def cleanup_lab():
    for r in range(N_ROUTERS):
        run(f"ip netns del r{r}", check=False)
    run("ip netns del col", check=False)
    run("ip link del br_mgmt", check=False)


def run_collector(received, stop_evt, ready_evt):
    # Open UDP socket inside collector netns by running a lightweight helper via python3
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((COL_IP, MGMT_PORT))
    sock.settimeout(0.2)
    ready_evt.set()
    while not stop_evt.is_set():
        try:
            data, _ = sock.recvfrom(4096)
            msg = data.decode("utf-8", errors="replace").strip()
            received.append(msg)
        except socket.timeout:
            continue
    sock.close()


def send_syslog(router, event_id, link_idx, peer):
    """Send one RFC-style UDP syslog alarm from router namespace to collector."""
    ts = time.strftime("%b %d %H:%M:%S", time.gmtime())
    payload = f"<131>{ts} r{router} linkd: EVENT={event_id} LINK={link_idx} PEER=r{peer} STATE=DOWN"
    code = (
        f"import socket; s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); "
        f"s.sendto({payload!r}.encode(), ({COL_IP!r}, {MGMT_PORT})); s.close()"
    )
    subprocess.run(["ip", "netns", "exec", f"r{router}", "python3", "-c", code], check=False)


def check_link_down(router, iface):
    res = subprocess.run(
        ["ip", "netns", "exec", f"r{router}", "cat", f"/sys/class/net/{iface}/operstate"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    state = res.stdout.strip()
    return state in ("down", "lowerlayerdown")


def run_profile(name, gemodel_p, gemodel_r, nominal_loss_pct, n_events, seed, out_dir):
    print(f"\n=== Profile: {name} (gemodel p={gemodel_p}% r={gemodel_r}%, nominal={nominal_loss_pct}%, n={n_events}) ===")
    setup_lab(gemodel_p, gemodel_r)
    log_path = os.path.join(out_dir, f"syslog_{name}.log")
    # Start collector inside col namespace
    col_code = f"""
import socket, signal, sys
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(({COL_IP!r}, {MGMT_PORT}))
sock.settimeout(0.5)
f = open({log_path!r}, "w", buffering=1)
running = True
def stop(*_):
    global running; running = False
signal.signal(signal.SIGTERM, stop)
while running:
    try:
        data, _ = sock.recvfrom(4096)
        f.write(data.decode("utf-8", errors="replace").strip() + "\\n")
    except socket.timeout:
        continue
f.close(); sock.close()
"""
    col_proc = subprocess.Popen(["ip", "netns", "exec", "col", "python3", "-c", col_code])
    time.sleep(0.6)

    rng = random.Random(seed)
    events = []
    try:
        for eid in range(n_events):
            lidx = rng.randrange(len(LINKS))
            a, b = LINKS[lidx]
            ia, ib = f"l{lidx}_a", f"l{lidx}_b"
            # Induce real kernel link failure on endpoint a
            run(f"ip netns exec r{a} ip link set {ia} down")
            time.sleep(0.03)
            a_det = check_link_down(a, ia)
            b_det = check_link_down(b, ib)
            if a_det:
                send_syslog(a, eid, lidx, b)
            if b_det:
                send_syslog(b, eid, lidx, a)
            # Restore link
            run(f"ip netns exec r{a} ip link set {ia} up")
            events.append((eid, lidx, a, b, int(a_det), int(b_det)))
        time.sleep(0.8)
    finally:
        col_proc.terminate()
        col_proc.wait(timeout=5)
        cleanup_lab()

    # Parse collector log
    seen = {eid: set() for eid in range(n_events)}
    if os.path.exists(log_path):
        with open(log_path) as f:
            for line in f:
                parts = dict(p.split("=", 1) for p in line.split() if "=" in p)
                if "EVENT" in parts and "LINK" in parts:
                    eid = int(parts["EVENT"])
                    toks = line.split()
                    # syslog format: <131>Mon DD HH:MM:SS rX ...
                    host = next((t for t in toks if t.startswith("r") and t[1:].isdigit()), None)
                    if host and eid in seen:
                        seen[eid].add(host)

    both = sum(1 for eid in seen if len(seen[eid]) == 2)
    one = sum(1 for eid in seen if len(seen[eid]) == 1)
    zero = sum(1 for eid in seen if len(seen[eid]) == 0)
    delivered = 2 * both + one
    expected = 2 * n_events
    p_obs = delivered / expected
    # Independent prediction for single-end delivery
    ind_one = 2 * p_obs * (1 - p_obs)
    obs_one = one / n_events
    excess_one = obs_one - ind_one

    res = {
        "profile": name,
        "gemodel_p_pct": gemodel_p,
        "gemodel_r_pct": gemodel_r,
        "nominal_loss_pct": nominal_loss_pct,
        "n_events": n_events,
        "both_delivered": both,
        "one_delivered": one,
        "zero_delivered": zero,
        "p_obs": round(p_obs, 4),
        "single_end_obs_pct": round(100.0 * obs_one, 2),
        "single_end_indep_pct": round(100.0 * ind_one, 2),
        "excess_single_end_pts": round(100.0 * excess_one, 2),
    }
    print(json.dumps(res, indent=2))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", type=int, default=150)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default="results/lab_calib")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    profiles = [
        ("clean_0pct", 0.0, 0.0, 0.0),
        ("moderate_5pct_gemodel", 2.0, 38.0, 5.0),
        ("severe_15pct_gemodel", 5.0, 28.3, 15.0),
    ]
    rows = [run_profile(n, p, r, nom, a.events, a.seed + i, a.out) for i, (n, p, r, nom) in enumerate(profiles)]
    csv_path = os.path.join(a.out, "lab_pobs_summary.csv")
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    json_path = os.path.join(a.out, "lab_pobs_summary.json")
    with open(json_path, "w") as f:
        json.dump(rows, f, indent=2)
    print(f"\nWrote {csv_path} and {json_path}")


if __name__ == "__main__":
    main()
