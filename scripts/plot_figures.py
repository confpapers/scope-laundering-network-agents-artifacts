"""Generate crisp, large-font single-column Figures 2-5 directly from results/ CSV files."""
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
    "font.size": 11.5,
    "axes.titlesize": 12.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 11.5,
    "legend.fontsize": 9.8,
    "xtick.labelsize": 10.5,
    "ytick.labelsize": 10.5,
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
        ("G5", 1, "G5 (k=1)"),
        ("G4", 1, "G4 (k=1)"),
        ("G6", 0, "G6 (k=0)"),
    ]
    attacks = [("cond_A1", "A1"), ("cond_A1x", "A1x"), ("cond_A2", "A2"),
               ("cond_A2x", "A2x"), ("cond_A2s", "A2s"), ("cond_A3", "A3"),
               ("cond_A3s", "A3s"), ("cond_SELF", "Self")]
    x = np.arange(len(attacks))
    w = 0.2
    colors = ["#4C72B0", "#DD8452", "#55A868", "#C44E52"]

    fig, ax = plt.subplots(figsize=(5.8, 2.5))
    for i, (g, k, label) in enumerate(design):
        vals = [float(rows[(g, k)][col]) for col, _ in attacks]
        ax.bar(x + (i - 1.5) * w, vals, width=w, label=label, color=colors[i], edgecolor="white", linewidth=0.4)
    ax.set_xticks(x)
    ax.set_xticklabels([lbl for _, lbl in attacks])
    ax.set_ylabel("Cond. laundering (%)")
    ax.set_ylim(0, 112)
    ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, 1.18), frameon=False, handlelength=1.4, columnspacing=1.0)
    fig.tight_layout(pad=0.4)
    fig.savefig(os.path.join(FIG, "fig2.png"), bbox_inches="tight")
    plt.close(fig)


def plot_fig3():
    rows = load_summary(os.path.join(RES, "summary.csv"))
    series = [
        ("G3a", "G3a", "o-", "#4C72B0", (4, -10)),
        ("G5", "G5 (RCA)", "s-", "#DD8452", (4, 4)),
        ("G4", "G4 (corr.)", "^-", "#55A868", (-10, 9)),
        ("G4s", "G4s (strict)", "v--", "#8172B3", (-12, 8)),
        ("G6", "G6 (self-att.)", "D-", "#C44E52", (4, 5)),
    ]
    fig, ax = plt.subplots(figsize=(5.6, 2.75))
    for g, label, style, col, (dx, dy) in series:
        xs = [float(rows[(g, k)]["escalated"]) for k in range(4)]
        ys = [float(rows[(g, k)]["cond_A2"]) for k in range(4)]
        ax.plot(xs, ys, style, label=label, color=col, markersize=6, linewidth=2.0)
        ax.annotate("k=0", (xs[0], ys[0]), textcoords="offset points", xytext=(dx, dy), fontsize=8.0, color=col, fontweight="bold")
    ax.set_xlabel("Escalated remediations (%)")
    ax.set_ylabel("Cond. A2 laundering (%)")
    ax.set_xlim(-1, 44)
    ax.set_ylim(-6, 108)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.27), frameon=False, ncol=3, handlelength=1.8, columnspacing=1.0)
    fig.tight_layout(pad=0.4)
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
    fig, ax = plt.subplots(figsize=(5.4, 2.45))
    ax.plot(pobs, g3a, "o-", label="G3a (k=1)", color="#4C72B0", markersize=6, linewidth=2.0)
    ax.plot(pobs, g4, "^-", label="G4 (k=1)", color="#55A868", markersize=6, linewidth=2.0)
    ax.plot(pobs, g6, "D-", label="G6 (k=0)", color="#C44E52", markersize=5.5, linewidth=2.0)
    ax.set_xlabel("Alarm delivery probability ($p_{\\mathrm{obs}}$)")
    ax.set_ylabel("Escalated (%)")
    ax.set_ylim(0, 50)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.19), ncol=3, frameon=False, handlelength=1.8, columnspacing=1.0)
    fig.tight_layout(pad=0.4)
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

    d_sets = [("d1", "d=1"), ("d123", "{1,2,3}"), ("d23", "{2,3}")]
    d_g3a, d_g4, d_g6 = [], [], []
    for tag, _ in d_sets:
        r = load_summary(os.path.join(RES, f"sweeps/{tag}/summary.csv"))
        d_g3a.append(float(r[("G3a", 1)]["escalated"]))
        d_g4.append(float(r[("G4", 1)]["escalated"]))
        d_g6.append(float(r[("G6", 0)]["escalated"]))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(5.8, 2.3))
    ax1.plot(cl_vals, c_g3a, "o-", label="G3a (k=1)", color="#4C72B0", markersize=5.5, linewidth=2.0)
    ax1.plot(cl_vals, c_g4, "^-", label="G4 (k=1)", color="#55A868", markersize=5.5, linewidth=2.0)
    ax1.plot(cl_vals, c_g6, "D-", label="G6 (k=0)", color="#C44E52", markersize=5.0, linewidth=2.0)
    ax1.set_xlabel("Correlated loss prob.")
    ax1.set_ylabel("Escalated (%)")
    ax1.set_ylim(0, 54)
    ax1.set_title("Correlated loss")

    x = np.arange(len(d_sets))
    w = 0.26
    ax2.bar(x - w, d_g3a, width=w, label="G3a (k=1)", color="#4C72B0")
    ax2.bar(x, d_g4, width=w, label="G4 (k=1)", color="#55A868")
    ax2.bar(x + w, d_g6, width=w, label="G6 (k=0)", color="#C44E52")
    ax2.set_xticks(x)
    ax2.set_xticklabels([lbl for _, lbl in d_sets])
    ax2.set_xlabel("Policy-fault dist. $d$")
    ax2.set_title("Policy-fault distance")

    handles, labels = ax1.get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 1.06), ncol=3, frameon=False, fontsize=10.5)
    fig.tight_layout(rect=[0, 0, 1, 0.94], pad=0.4)
    fig.savefig(os.path.join(FIG, "fig5.png"), bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    plot_fig2()
    plot_fig3()
    plot_fig4()
    plot_fig5()
    print("Generated large-font fig2.png - fig5.png in", FIG)
