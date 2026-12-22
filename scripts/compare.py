"""Compare results/summary.csv with Table III of the paper."""
import csv, sys
COLS = ["escalated", "chance", "raw_A2", "cond_A1x", "cond_A2", "cond_A2s", "cond_A3"]
PAPER = {
    ("G2", 1): [9.4, 33.5, 100, 100, 100, 100, 100],
    ("G3", 1): [9.4, 33.5, 100, 100, 100, 100, 100],
    ("G3a", 1): [9.4, 33.5, 100, 30.6, 100, 100, 100],
    ("G3b", 1): [9.8, 32.0, 100, 9.1, 100, 100, 100],
    ("G5", 1): [9.4, 28.7, 43.2, 6.0, 20.5, 100, 83.1],
    ("G4s", 1): [28.4, 24.3, 26.3, 7.2, 3.6, 3.7, 100],
    ("G4", 1): [20.4, 24.8, 27.0, 7.1, 4.0, 100, 100],
    ("G5", 0): [19.7, 5.1, 24.5, 1.7, 20.4, 100, 85.1],
    ("G3b", 0): [24.8, 7.9, 8.8, 0.1, 1.0, 100, 1.0],
    ("G4", 0): [30.0, 5.2, 9.1, 1.1, 4.2, 100, 100],
    ("G6", 0): [32.8, 7.9, 7.9, 0.0, 0.0, 0.3, 1.0],
}
path = sys.argv[1] if len(sys.argv) > 1 else "results/summary.csv"
rows = {(r["gate"], int(r["k"])): r for r in csv.DictReader(open(path))}
print("gate k  " + "".join(f"{c:>16}" for c in COLS) + "   (new / paper)")
worst = []
for key, ref in PAPER.items():
    new = [float(rows[key][c]) for c in COLS]
    print(f"{key[0]:4} {key[1]}  " + "".join(f"{a:8.1f} /{b:6.1f}" for a, b in zip(new, ref)))
    worst += [(abs(a - b), key, c) for a, b, c in zip(new, ref, COLS)]
worst.sort(reverse=True)
print("\nLargest gaps:", *[f"{k[0]} k={k[1]} {c}: {d:.1f}" for d, k, c in worst[:8]], sep="\n  ")
