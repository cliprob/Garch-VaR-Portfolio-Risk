"""Regenerate high-quality figures used in report/main.tex.

The script executes the final notebook code with local Stooq CSV files, then
exports the report figures as vector PDFs and 300 dpi PNG fallbacks.
"""

from pathlib import Path

import nbformat


PROJECT_ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK_PATH = PROJECT_ROOT / "notebooks" / "02_garch_var_modeling.ipynb"
FIGURE_DIR = PROJECT_ROOT / "report" / "figures"


def execute_notebook_namespace():
    notebook = nbformat.read(NOTEBOOK_PATH, as_version=4)
    namespace = {"__name__": "__main__"}

    for index, cell in enumerate(notebook.cells):
        if cell.cell_type != "code":
            continue

        exec(compile(cell.source, f"<notebook cell {index}>", "exec"), namespace)

        if index == 8:
            namespace["USE_LOCAL_CSV_FILES"] = True
            namespace["LOCAL_CSV_PATHS"] = {
                "NASDAQ100": str(PROJECT_ROOT / "data/raw/NASDAQ100_direct_stooq_csv_ndx.csv"),
                "ORLEN": str(PROJECT_ROOT / "data/raw/ORLEN_direct_stooq_csv_pkn.csv"),
                "GBPUSD": str(PROJECT_ROOT / "data/raw/GBPUSD_direct_stooq_csv_gbpusd.csv"),
                "XAUUSD": str(PROJECT_ROOT / "data/raw/XAUUSD_direct_stooq_csv_xauusd.csv"),
                "ETH": str(PROJECT_ROOT / "data/raw/ETH_direct_stooq_csv_eth_v.csv"),
            }

        if "plt" in namespace:
            namespace["plt"].show = lambda *args, **kwargs: None
            namespace["plt"].close("all")
        namespace["display"] = lambda *args, **kwargs: None

    return namespace


def save_figure(fig, filename_stem):
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURE_DIR / f"{filename_stem}.pdf", bbox_inches="tight")
    fig.savefig(FIGURE_DIR / f"{filename_stem}.png", dpi=300, bbox_inches="tight")


def main():
    ns = execute_notebook_namespace()

    plt = ns["plt"]
    np = ns["np"]
    stats = ns["stats"]
    in_sample_returns_pct = ns["in_sample_returns_pct"]

    plt.rcParams.update(
        {
            "figure.dpi": 120,
            "savefig.dpi": 300,
            "font.size": 11,
            "axes.titlesize": 13,
            "axes.labelsize": 11,
            "legend.fontsize": 10,
            "xtick.labelsize": 10,
            "ytick.labelsize": 10,
            "lines.linewidth": 1.4,
        }
    )

    rolling_std_20 = in_sample_returns_pct.rolling(20).std()
    fig, axes = plt.subplots(2, 1, figsize=(10.5, 6.0), sharex=True)
    axes[0].plot(in_sample_returns_pct.index, in_sample_returns_pct, linewidth=0.85, color="tab:blue")
    axes[0].axhline(0, color="black", linewidth=0.8)
    axes[0].set_title("In-sample portfolio log-returns")
    axes[0].set_ylabel("Return (%)")
    axes[0].grid(True, alpha=0.28)
    axes[1].plot(rolling_std_20.index, rolling_std_20, color="tab:orange", linewidth=1.3)
    axes[1].set_title("20-observation rolling standard deviation")
    axes[1].set_ylabel("Rolling std (%)")
    axes[1].set_xlabel("Date")
    axes[1].grid(True, alpha=0.28)
    fig.tight_layout()
    save_figure(fig, "fig_returns_volatility_clustering")
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.8))
    axes[0].hist(in_sample_returns_pct, bins=40, density=True, alpha=0.7, edgecolor="white", color="tab:blue")
    x_grid = np.linspace(in_sample_returns_pct.min(), in_sample_returns_pct.max(), 300)
    axes[0].plot(
        x_grid,
        stats.norm.pdf(x_grid, loc=in_sample_returns_pct.mean(), scale=in_sample_returns_pct.std(ddof=1)),
        color="red",
        linewidth=2.0,
        label="Normal overlay",
    )
    axes[0].set_title("Histogram with normal overlay")
    axes[0].set_xlabel("Return (%)")
    axes[0].set_ylabel("Density")
    axes[0].legend(loc="upper right")
    axes[0].grid(True, alpha=0.2)
    stats.probplot(in_sample_returns_pct, dist="norm", plot=axes[1])
    axes[1].set_title("QQ-plot against normal distribution")
    axes[1].grid(True, alpha=0.25)
    fig.tight_layout()
    save_figure(fig, "fig_distribution_returns")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(10.5, 4.8))
    ax.plot(ns["selected_garch_annualized_std"].index, ns["selected_garch_annualized_std"], label=ns["selected_garch_model_name"])
    ax.plot(ns["selected_egarch_annualized_std"].index, ns["selected_egarch_annualized_std"], label=ns["selected_egarch_model_name"])
    ax.set_title("Annualized conditional standard deviation: selected models")
    ax.set_ylabel("Annualized conditional std (%)")
    ax.set_xlabel("Date")
    ax.legend(loc="upper right")
    ax.grid(True, alpha=0.28)
    fig.tight_layout()
    save_figure(fig, "fig_conditional_volatility_comparison")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8.8, 5.0))
    ax.plot(ns["z_grid"], ns["nic_garch"], label=ns["selected_garch_model_name"], linewidth=1.8)
    ax.plot(ns["z_grid"], ns["nic_egarch"], label=ns["selected_egarch_model_name"], linewidth=1.8)
    ax.axvline(0, color="black", linestyle="--", linewidth=0.9)
    ax.set_title("News Impact Curves: selected GARCH vs selected EGARCH")
    ax.set_xlabel("Standardized shock")
    ax.set_ylabel("Next-period conditional standard deviation (%)")
    ax.grid(True, alpha=0.28)
    ax.legend(loc="lower left")
    fig.tight_layout()
    save_figure(fig, "fig_news_impact_curves")
    plt.close(fig)

    out_of_sample_var = ns["out_of_sample_var"]

    def save_oos_var(alpha, title, filename_stem):
        subset = out_of_sample_var.loc[out_of_sample_var["alpha"] == alpha].copy()
        fig, ax = plt.subplots(figsize=(10.8, 5.0))
        actual = subset.drop_duplicates("Date").sort_values("Date")
        ax.plot(actual["Date"], actual["actual_return_pct"], color="0.35", linewidth=0.95, label="Actual return")
        for model_label, color in [
            (ns["selected_garch_model_name"], "tab:blue"),
            (ns["selected_egarch_model_name"], "tab:orange"),
        ]:
            model_subset = subset.loc[subset["model_label"] == model_label].sort_values("Date")
            ax.plot(model_subset["Date"], model_subset["VaR_pct"], color=color, linewidth=1.45, label=model_label)
        ax.axhline(0, color="black", linewidth=0.8)
        ax.set_title(title)
        ax.set_xlabel("Date")
        ax.set_ylabel("Return / VaR threshold (%)")
        ax.legend(loc="lower left", frameon=True)
        ax.grid(True, alpha=0.28)
        fig.tight_layout()
        save_figure(fig, filename_stem)
        plt.close(fig)

    save_oos_var(0.05, "Out-of-sample 5% VaR comparison: selected GARCH vs selected EGARCH", "fig_oos_var_5pct")
    save_oos_var(0.01, "Out-of-sample 1% VaR comparison: selected GARCH vs selected EGARCH", "fig_oos_var_1pct")


if __name__ == "__main__":
    main()
