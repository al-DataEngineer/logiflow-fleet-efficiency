from pathlib import Path
import duckdb
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np
import pandas as pd
import seaborn as sns

ASSETS_DIR = Path("assets")
EXPORT_DIR = Path("data/powerbi_export")
DB_PATH = Path("data/logiflow.duckdb")

TEAL = "#14B8A6"
SLATE = "#64748B"
AMBER = "#F59E0B"
ROSE = "#F43F5E"
CYAN = "#38BDF8"
NAVY = "#0F172A"
DARK_BG = "#0B1120"

plt.rcParams["font.family"] = "DejaVu Sans"
plt.rcParams["axes.edgecolor"] = "#CBD5E1"
plt.rcParams["axes.linewidth"] = 0.8


def make_banner() -> None:
    fig, ax = plt.subplots(figsize=(6.0, 2.5), dpi=200)  # 1200 x 500 px
    fig.subplots_adjust(left=0, right=1, top=1, bottom=0)
    ax.set_xlim(0, 1200)
    ax.set_ylim(0, 500)
    ax.axis("off")

    # Smooth horizontal gradient #0B1120 -> #0F3D3E
    grad = np.linspace(0, 1, 512).reshape(1, -1)
    c1 = np.array([11, 17, 32]) / 255.0
    c2 = np.array([15, 61, 62]) / 255.0
    rgb = (1 - grad[..., None]) * c1 + grad[..., None] * c2
    ax.imshow(rgb, extent=[0, 1200, 0, 500], aspect="auto", zorder=0)

    # Subtle geometric grid lines
    for x in range(80, 1200, 80):
        ax.plot([x, x], [0, 500], color="#1E293B", linewidth=0.5, alpha=0.35, zorder=1)
    for y in range(60, 500, 60):
        ax.plot([0, 1200], [y, y], color="#1E293B", linewidth=0.5, alpha=0.35, zorder=1)

    # Decorative accent bar & glow circle
    ax.add_patch(patches.Rectangle((70, 358), 68, 5, facecolor=TEAL, edgecolor="none", zorder=2))
    ax.add_patch(patches.Circle((1090, 380), 170, facecolor=TEAL, alpha=0.06, edgecolor="none", zorder=1))

    # Title & Subtitle
    ax.text(70, 285, "LOGIFLOW", fontsize=34, fontweight="bold", color="#F1F5F9", zorder=3)
    ax.text(
        70,
        232,
        "Fleet Efficiency & Cost Optimization Control Tower",
        fontsize=15.5,
        color="#CBD5E1",
        zorder=3,
    )
    ax.text(
        70,
        196,
        "End-to-End Logistics Unit Economics, Composite Scoring & Pareto Reallocation",
        fontsize=10.5,
        color="#94A3B8",
        zorder=3,
    )

    # 4 Pill Badges
    pills = [
        ("16 Hubs", 70, 145),
        ("150 Courier Partners", 230, 235),
        ("46,962 Shipments", 480, 215),
        ("Python • DuckDB • Power BI", 710, 295),
    ]
    for label, px, pw in pills:
        box = patches.FancyBboxPatch(
            (px, 102),
            pw,
            38,
            boxstyle="round,pad=0.3,rounding_size=18",
            facecolor="#131C31",
            edgecolor=TEAL,
            linewidth=1.1,
            zorder=3,
        )
        ax.add_patch(box)
        ax.text(px + pw / 2, 121, label, fontsize=9.2, fontweight="bold", color="#E2E8F0", ha="center", va="center", zorder=4)

    fig.savefig(ASSETS_DIR / "banner_logiflow.png", dpi=200)
    plt.close(fig)


def make_eda_01(df_couriers: pd.DataFrame) -> dict:
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.4), dpi=200)
    fig.patch.set_facecolor("white")

    # Left: ECOD distribution
    ecod_k = df_couriers["ecod_idr"] / 1000.0
    ecod_mean = ecod_k.mean()
    ecod_med = ecod_k.median()
    sns.histplot(ecod_k, bins=22, kde=True, color=TEAL, edgecolor="white", alpha=0.75, ax=axes[0])
    axes[0].axvline(ecod_mean, color=NAVY, linestyle="--", linewidth=1.6, label=f"Mean: Rp{ecod_mean:,.1f}K")
    axes[0].axvline(ecod_med, color=ROSE, linestyle=":", linewidth=1.8, label=f"Median: Rp{ecod_med:,.1f}K")
    axes[0].set_title("Courier ECOD Distribution (IDR Thousands)", fontsize=11.5, fontweight="bold", color=NAVY, pad=10)
    axes[0].set_xlabel("Effective Cost per Order Delivered (Rp Thousands)", fontsize=9.5, color="#334155")
    axes[0].set_ylabel("Courier Count", fontsize=9.5, color="#334155")
    axes[0].legend(frameon=False, fontsize=8.5)

    # Right: SLA distribution
    sla = df_couriers["sla_rate_pct"]
    sla_mean = sla.mean()
    sla_med = sla.median()
    sns.histplot(sla, bins=20, kde=True, color="#0EA5E9", edgecolor="white", alpha=0.72, ax=axes[1])
    axes[1].axvline(85.0, color=AMBER, linestyle="--", linewidth=1.8, label="SLA Target: 85.0%")
    axes[1].axvline(sla_mean, color=NAVY, linestyle="-.", linewidth=1.5, label=f"Mean: {sla_mean:.2f}%")
    axes[1].set_title("Courier On-Time Delivery (SLA %) Distribution", fontsize=11.5, fontweight="bold", color=NAVY, pad=10)
    axes[1].set_xlabel("SLA Rate (%)", fontsize=9.5, color="#334155")
    axes[1].set_ylabel("Courier Count", fontsize=9.5, color="#334155")
    axes[1].legend(frameon=False, fontsize=8.5)

    for ax in axes:
        sns.despine(ax=ax)
        ax.grid(axis="y", color="#E2E8F0", linestyle="-", linewidth=0.6)
        ax.set_axisbelow(True)

    plt.tight_layout()
    fig.savefig(ASSETS_DIR / "eda_01_ecod_sla_distribution.png", dpi=200, bbox_inches="tight")
    plt.close(fig)

    return {
        "ecod_mean_k": float(ecod_mean),
        "ecod_median_k": float(ecod_med),
        "ecod_q3_k": float(ecod_k.quantile(0.75)),
        "ecod_std_k": float(ecod_k.std()),
        "ecod_min_k": float(ecod_k.min()),
        "ecod_max_k": float(ecod_k.max()),
        "sla_mean": float(sla_mean),
        "sla_median": float(sla_med),
        "sla_q3": float(sla.quantile(0.75)),
        "sla_std": float(sla.std()),
        "sla_min": float(sla.min()),
        "sla_max": float(sla.max()),
    }


def make_eda_02(df_hubs: pd.DataFrame) -> None:
    color_map = {"High Efficiency": TEAL, "Normal Operations": SLATE, "Needs Review": ROSE}
    fig, axes = plt.subplots(1, 2, figsize=(12.0, 5.2), dpi=200)
    fig.patch.set_facecolor("white")

    # Left: ECOD ascending (best at top)
    df_ecod = df_hubs.sort_values("ecod_idr", ascending=False)
    colors_e = [color_map[s] for s in df_ecod["hub_status"]]
    bars_e = axes[0].barh(df_ecod["hub_name"], df_ecod["ecod_idr"] / 1000.0, color=colors_e, height=0.68)
    axes[0].set_title("Effective Cost per Order (ECOD) by Hub", fontsize=11.5, fontweight="bold", color=NAVY, pad=10)
    axes[0].set_xlabel("ECOD (IDR Thousands)", fontsize=9.5, color="#334155")
    axes[0].set_xlim(0, 425)
    for bar in bars_e:
        w = bar.get_width()
        axes[0].text(w + 5, bar.get_y() + bar.get_height() / 2, f"Rp{w:.0f}K", va="center", fontsize=8, color="#1E293B")
    axes[0].annotate(
        "63% ECOD Gap\n(Surabaya Rp219K vs Medan Rp357K)",
        xy=(357, 0),
        xytext=(245, 3.2),
        arrowprops=dict(arrowstyle="->", color=ROSE, lw=1.2),
        fontsize=8.2,
        fontweight="bold",
        color=ROSE,
        bbox=dict(boxstyle="round,pad=0.3", fc="#FFF1F2", ec=ROSE, lw=0.8),
    )

    # Right: SLA descending (best at top)
    df_sla = df_hubs.sort_values("sla_rate_pct", ascending=True)
    colors_s = [color_map[s] for s in df_sla["hub_status"]]
    bars_s = axes[1].barh(df_sla["hub_name"], df_sla["sla_rate_pct"], color=colors_s, height=0.68)
    axes[1].axvline(85.0, color=AMBER, linestyle="--", linewidth=1.6, label="85% SLA Target")
    axes[1].set_title("On-Time Delivery / SLA Rate (%) by Hub", fontsize=11.5, fontweight="bold", color=NAVY, pad=10)
    axes[1].set_xlabel("SLA Rate (%)", fontsize=9.5, color="#334155")
    axes[1].set_xlim(60, 102)
    for bar in bars_s:
        w = bar.get_width()
        axes[1].text(w + 0.6, bar.get_y() + bar.get_height() / 2, f"{w:.1f}%", va="center", fontsize=8, color="#1E293B")
    axes[1].legend(frameon=False, loc="lower right", fontsize=8.5)

    for ax in axes:
        sns.despine(ax=ax)
        ax.grid(axis="x", color="#E2E8F0", linestyle="-", linewidth=0.6)
        ax.set_axisbelow(True)

    plt.tight_layout()
    fig.savefig(ASSETS_DIR / "eda_02_hub_ecod_comparison.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def make_eda_03(df_trend: pd.DataFrame) -> dict:
    hubs = ["Surabaya", "Bandung", "Balikpapan", "Medan", "Makassar"]
    palette = {
        "Surabaya": TEAL,
        "Bandung": "#10B981",
        "Balikpapan": AMBER,
        "Medan": "#FB7185",
        "Makassar": ROSE,
    }
    sub = df_trend[df_trend["hub_name"].isin(hubs)].copy()
    sub["ecod_k"] = sub["ecod_idr"] / 1000.0

    fig, ax = plt.subplots(figsize=(10.5, 4.3), dpi=200)
    fig.patch.set_facecolor("white")

    for h in hubs:
        d = sub[sub["hub_name"] == h].sort_values("year_month")
        lw = 2.8 if h in ("Makassar", "Surabaya") else 2.0
        ax.plot(d["year_month"], d["ecod_k"], marker="o", markersize=5.5, linewidth=lw, color=palette[h], label=h)

    mak_oct = sub[(sub["hub_name"] == "Makassar") & (sub["year_month"] == "2026-10")].iloc[0]
    ax.annotate(
        f"Makassar Oct 2026 Anomaly\nRp{mak_oct['ecod_k']:,.0f}K/order (SLA {mak_oct['sla_rate_pct']:.1f}%)",
        xy=("2026-10", mak_oct["ecod_k"]),
        xytext=("2026-08", 505),
        arrowprops=dict(arrowstyle="->", color=ROSE, lw=1.5),
        fontsize=8.8,
        fontweight="bold",
        color=ROSE,
        bbox=dict(boxstyle="round,pad=0.35", fc="#FFF1F2", ec=ROSE, lw=0.9),
    )

    ax.set_title("Monthly ECOD Trend — 5 Benchmark Hubs (Jul–Dec 2026)", fontsize=12, fontweight="bold", color=NAVY, pad=12)
    ax.set_xlabel("Month", fontsize=9.5, color="#334155")
    ax.set_ylabel("ECOD (IDR Thousands)", fontsize=9.5, color="#334155")
    ax.set_ylim(180, 610)
    ax.legend(frameon=False, ncol=5, loc="upper left", fontsize=8.8)
    sns.despine(ax=ax)
    ax.grid(axis="y", color="#E2E8F0", linestyle="-", linewidth=0.6)

    plt.tight_layout()
    fig.savefig(ASSETS_DIR / "eda_03_monthly_anomaly_trend.png", dpi=200, bbox_inches="tight")
    plt.close(fig)

    return {"makassar_oct_ecod_idr": float(mak_oct["ecod_idr"]), "makassar_oct_sla_pct": float(mak_oct["sla_rate_pct"])}


def make_eda_04(df_couriers: pd.DataFrame) -> dict:
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.7), dpi=200)
    fig.patch.set_facecolor("white")

    # Left: Quadrant Scatter
    dec_colors = {
        "Retained": TEAL,
        "Phased Reallocation": AMBER,
        "Priority Reallocation": ROSE,
    }
    for dec, clr in dec_colors.items():
        d = df_couriers[df_couriers["reallocation_decision"] == dec]
        axes[0].scatter(d["final_score"], d["avg_cost_idr"] / 1000.0, color=clr, alpha=0.82, s=38, edgecolors="white", linewidth=0.4, label=f"{dec} ({len(d)})")

    nat_avg_k = df_couriers["avg_cost_idr"].mean() / 1000.0
    axes[0].axvline(0.62, color=ROSE, linestyle="--", linewidth=1.4, label="Evaluation Cutoff (0.62)")
    axes[0].axhline(nat_avg_k, color=SLATE, linestyle=":", linewidth=1.4, label=f"Mean Cost (Rp{nat_avg_k:.0f}K)")
    axes[0].set_title("Courier Quadrant: Avg. Cost vs. Composite Score", fontsize=11.5, fontweight="bold", color=NAVY, pad=10)
    axes[0].set_xlabel("Composite Score (0.00 – 1.00)", fontsize=9.5, color="#334155")
    axes[0].set_ylabel("Avg. Cost / Shipment (Rp Thousands)", fontsize=9.5, color="#334155")
    axes[0].legend(frameon=False, fontsize=7.8, loc="upper right")

    # Right: Pareto Chart of Active Actionable Savings
    active_cands = df_couriers[
        (df_couriers["contract_status"] == "Active") & (df_couriers["actionable_saving_idr"] > 0)
    ].sort_values("actionable_saving_idr", ascending=False).copy()
    active_cands["saving_m"] = active_cands["actionable_saving_idr"] / 1e6
    active_cands["cum_pct"] = active_cands["saving_m"].cumsum() * 100.0 / active_cands["saving_m"].sum()

    x = np.arange(len(active_cands))
    bar_colors = [ROSE if dec == "Priority Reallocation" else AMBER for dec in active_cands["reallocation_decision"]]
    axes[1].bar(x, active_cands["saving_m"], color=bar_colors, width=0.72)
    axes[1].set_title("Pareto of Active Reallocation Monthly Savings", fontsize=11.5, fontweight="bold", color=NAVY, pad=10)
    axes[1].set_xlabel("Active Reallocation Candidates (Ranked)", fontsize=9.5, color="#334155")
    axes[1].set_ylabel("Monthly Savings (Rp Millions)", fontsize=9.5, color="#334155")
    axes[1].set_xticks(x[::2])
    axes[1].set_xticklabels(active_cands["courier_id"].iloc[::2], rotation=45, fontsize=7.2)

    ax2 = axes[1].twinx()
    ax2.plot(x, active_cands["cum_pct"], color=NAVY, marker="o", markersize=3.5, linewidth=1.8)
    ax2.axhline(98.4, color=TEAL, linestyle="--", linewidth=1.1)
    ax2.set_ylabel("Cumulative Savings (%)", fontsize=9.5, color=NAVY)
    ax2.set_ylim(0, 108)
    sns.despine(ax=ax2, top=True, left=True, right=False)

    top10_sum = active_cands.head(10)["saving_m"].sum()
    total_sum = active_cands["saving_m"].sum()
    top10_pct = top10_sum * 100.0 / total_sum
    axes[1].annotate(
        f"Top 10 Priority Targets:\nRp{top10_sum:.2f}M / Rp{total_sum:.2f}M ({top10_pct:.1f}%)",
        xy=(9, active_cands["saving_m"].iloc[9]),
        xytext=(5.5, 8.2),
        arrowprops=dict(arrowstyle="->", color=NAVY, lw=1.2),
        fontsize=8.2,
        fontweight="bold",
        color=NAVY,
        bbox=dict(boxstyle="round,pad=0.3", fc="#ECFDF5", ec=TEAL, lw=0.9),
    )

    sns.despine(ax=axes[0])
    sns.despine(ax=axes[1], right=True)
    axes[0].grid(color="#E2E8F0", linestyle="-", linewidth=0.5)
    axes[1].grid(axis="y", color="#E2E8F0", linestyle="-", linewidth=0.5)

    plt.tight_layout()
    fig.savefig(ASSETS_DIR / "eda_04_cost_vs_score_pareto.png", dpi=200, bbox_inches="tight")
    plt.close(fig)

    return {
        "n_active_saving_partners": int(len(active_cands)),
        "top10_saving_m": float(top10_sum),
        "total_active_saving_m": float(total_sum),
        "top10_pct": float(top10_pct),
    }


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    df_hubs = pd.read_csv(EXPORT_DIR / "mart_hub_overview.csv")
    df_trend = pd.read_csv(EXPORT_DIR / "mart_hub_monthly_trend.csv")
    df_couriers = pd.read_csv(EXPORT_DIR / "mart_courier_scoring.csv")
    df_wf = pd.read_csv(EXPORT_DIR / "mart_saving_waterfall.csv")

    make_banner()
    s1 = make_eda_01(df_couriers)
    make_eda_02(df_hubs)
    s3 = make_eda_03(df_trend)
    s4 = make_eda_04(df_couriers)

    with duckdb.connect(str(DB_PATH)) as con:
        raw_stats = con.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM raw.dim_hubs) AS n_hubs,
                (SELECT COUNT(*) FROM raw.dim_couriers) AS n_couriers,
                (SELECT COUNT(*) FROM raw.fact_shipments) AS n_shipments,
                (SELECT MIN(shipment_date) FROM raw.fact_shipments) AS min_date,
                (SELECT MAX(shipment_date) FROM raw.fact_shipments) AS max_date
            """
        ).df().to_dict(orient="records")[0]

    print("=== RAW STATS ===", raw_stats)
    print("=== EDA 01 STATS ===", s1)
    print("=== EDA 03 STATS ===", s3)
    print("=== EDA 04 STATS ===", s4)
    print("=== SCORE STATS ===", {
        "score_mean": float(df_couriers["final_score"].mean()),
        "score_median": float(df_couriers["final_score"].median()),
        "score_q3": float(df_couriers["final_score"].quantile(0.75)),
        "score_std": float(df_couriers["final_score"].std()),
        "score_min": float(df_couriers["final_score"].min()),
        "score_max": float(df_couriers["final_score"].max()),
        "top_performers": int((df_couriers["performance_tier"] == "High Performer").sum()),
        "std_performers": int((df_couriers["performance_tier"] == "Standard Performer").sum()),
        "low_performers": int((df_couriers["performance_tier"] == "Low Performer").sum()),
        "active_couriers": int((df_couriers["contract_status"] == "Active").sum()),
        "terminated_couriers": int((df_couriers["contract_status"] == "Terminated").sum()),
        "total_potential_m": float(df_couriers["total_potential_saving_idr"].sum() / 1e6),
    })
    print("=== WATERFALL ===", df_wf.to_dict(orient="records"))


if __name__ == "__main__":
    main()
