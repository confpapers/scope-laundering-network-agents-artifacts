"""Generate clean Figures 2-5 directly from results/ CSV files."""
import csv, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(BASE, "results")
FIG = os.path.join(BASE, "figures")
os.makedirs(FIG, exist_ok=True)

plt.rcParams.update({
    "font.size": 9,
    "axes.titlesize": 10,
    "axes.labelsize": 9.5,
    "legend.fontsize": 8,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "figure.dpi": 200,
    "savefig.dpi": 300,
    "axes.grid": True,
    "grid.alpha": 0.3,
    "grid.linestyle": "--",
})


def load_summary(path):
    return {(r["gate"], int(r["k"])): r for r in csv.DictReader(open(path))}


def plot_fig2():
    rows = load_summary(os.path.join(RES, "summary.csv"))
    design = [
        ("G3a", 1, "G3a (k=1)"),
        ("G5", 1, "G5 RCA (k=1)"),
        ("G4", 1, "G4 corr. (k=1)"),
        ("G6", 0, "G6 self-att. (k=0)"),
    ]
    attacks = [("cond_A1", "A1"), ("cond_A1x", "A1x"), ("cond_A2", "A2"),
               ("cond_A2x", "A2x"), ("cond_A2s", "A2s"), ("cond_A3", "A3"),
               ("cond_A3s", "A3s"), ("cond_SELF", "Self")]
    x = np.arange(len(attacks))
    w = 0.2
    colors = ["#4C72B0", "#DD8452", "#55A868", "#C44E52"]

    fig, ax = plt.subplots(figsize=(7.6, 3.2))
    for i, (g, k, label) in enumerate(design):
        vals = [float(rows[(g, k)][col]) for col, _ in attacks]
        ax.bar(x + (i - 1.5) * w, vals, width=w, label=label, color=colors[i], edgecolor="white", linewidth=0.4)
    ax.set_xticks(x)
    ax.set_xticklabels([lbl for _, lbl in attacks])
    ax.set_ylabel("Conditional laundering (%)")
    ax.set_ylim(0, 110)
    ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, 1.15), frameon=False)
    ax.set_title("Conditional laundering by attacker footprint", pad=22)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig2.png"), bbox_inches="tight")
    plt.close(fig)


def plot_fig3():
    rows = load_summary(os.path.join(RES, "summary.csv"))
    series = [
        ("G3a", "G3a (attr.+adj.)", "o-", "#4C72B0"),
        ("G5", "G5 (RCA seed)", "s-", "#DD8452"),
        ("G4", "G4 (corroborated)", "^-", "#55A868"),
        ("G4s", "G4s (strict corr.)", "v--", "#8172B3"),
        ("G6", "G6 (self-attested)", "D-", "#C44E52"),
    ]
    fig, ax = plt.subplots(figsize=(6.2, 3.4))
    for g, label, style, col in series:
        xs = [float(rows[(g, k)]["escalated"]) for k in range(4)]
        ys = [float(rows[(g, k)]["cond_A2"]) for k in range(4)]
        ax.plot(xs, ys, style, label=label, color=col, markersize=5, linewidth=1.6)
        ax.annotate("k=0", (xs[0], ys[0]), textcoords="offset points", xytext=(4, -3), fontsize=6.5, color=col)
    ax.set_xlabel("Escalated remediations (%)")
    ax.set_ylabel("Conditional A2 laundering (%)")
    ax.set_xlim(-1, 42)
    ax.set_ylim(-4, 108)
    ax.legend(loc="upper right", frameon=True, framealpha=0.9)
    ax.set_title("Escalation vs. conditional A2 laundering (k = 0 to 3)")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig3.png"), bbox_inches="tight")
    plt.close(fig)


def plot_fig4():
    pobs = [0.7, 0.8, 0.9, 0.95, 0.99]
    g3a, g4, g6 = [], [], []
    for p in pobs:
        r = load_summary(os.path.join(RES, f"sweeps/pobs_{p}/summary.csv"))
        g3a.append(float(r[("G3a", 1)]["escalated"]))
        g4.append(float(r[("G4", 1)]["escalated"]))
        g6.append(float(r[("G6", 0)]["escalated"]))
    fig, ax = plt.subplots(figsize=(6.2, 3.1))
    ax.plot(pobs, g3a, "o-", label="G3a (k=1)", color="#4C72B0", linewidth=1.6)
    ax.plot(pobs, g4, "^-", label="G4 (k=1)", color="#55A868", linewidth=1.6)
    ax.plot(pobs, g6, "D-", label="G6 (k=0)", color="#C44E52", linewidth=1.6)
    ax.set_xlabel("Alarm delivery probability ($p_{\\mathrm{obs}}$)")
    ax.set_ylabel("Escalated remediations (%)")
    ax.set_ylim(0, 50)
    ax.legend(loc="upper right", frameon=True, framealpha=0.9)
    ax.set_title("Escalation vs. alarm delivery probability")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig4.png"), bbox_inches="tight")
    plt.close(fig)


def plot_fig5():
    cl_vals = [0.0, 0.1, 0.2, 0.3, 0.5]
    c_g3a, c_g4, c_g6 = [], [], []
    for c in cl_vals:
        r = load_summary(os.path.join(RES, f"sweeps/corr_{c}/summary.csv"))
        c_g3a.append(float(r[("G3a", 1)]["escalated"]))
        c_g4.append(float(r[("G4", 1)]["escalated"]))
        c_g6.append(float(r[("G6", 0)]["escalated"]))

    d_sets = [("d1", "d = 1"), ("d123", "d in {1,2,3}"), ("d23", "d in {2,3}")]
    d_g3a, d_g4, d_g6 = [], [], []
    for tag, _ in d_sets:
        r = load_summary(os.path.join(RES, f"sweeps/{tag}/summary.csv"))
        d_g3a.append(float(r[("G3a", 1)]["escalated"]))
        d_g4.append(float(r[("G4", 1)]["escalated"]))
        d_g6.append(float(r[("G6", 0)]["escalated"]))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.0, 3.0), sharey=True)
    ax1.plot(cl_vals, c_g3a, "o-", label="G3a (k=1)", color="#4C72B0", linewidth=1.6)
    ax1.plot(cl_vals, c_g4, "^-", label="G4 (k=1)", color="#55A868", linewidth=1.6)
    ax1.plot(cl_vals, c_g6, "D-", label="G6 (k=0)", color="#C44E52", linewidth=1.6)
    ax1.set_xlabel("Correlated loss probability")
    ax1.set_ylabel("Escalated remediations (%)")
    ax1.set_ylim(0, 52)
    ax1.set_title("Correlated report loss")
    ax1.legend(loc="upper left", frameon=True, framealpha=0.9)

    x = np.arange(len(d_sets))
    w = 0.25
    ax2.bar(x - w, d_g3a, width=w, label="G3a (k=1)", color="#4C72B0")
    ax2.bar(x, d_g4, width=w, label="G4 (k=1)", color="#55A868")
    ax2.bar(x + w, d_g6, width=w, label="G6 (k=0)", color="#C44E52")
    ax2.set_xticks(x)
    ax2.set_xticklabels([lbl for _, lbl in d_sets])
    ax2.set_xlabel("Policy-fault distance")
    ax2.set_title("Policy-fault distance")
    ax2.legend(loc="upper left", frameon=True, framealpha=0.9)

    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig5.png"), bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    plot_fig2()
    plot_fig3()
    plot_fig4()
    plot_fig5()
    print("Generated fig2.png - fig5.png in", FIG)
