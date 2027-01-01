# LogiFlow Fleet Efficiency & Cost Optimization

![LogiFlow Control Tower Banner](assets/banner_logiflow.png)

---

## Table of Contents

- [Business Understanding](#business-understanding)
  - [Business Background](#business-background)
  - [Business Problem](#business-problem)
  - [Project Objectives](#project-objectives)
  - [Key Business Questions](#key-business-questions)
- [Data Sources](#data-sources)
  - [Data Integration](#data-integration)
- [Data Cleaning & Preparation](#data-cleaning--preparation)
- [Methodology & Scoring Framework](#methodology--scoring-framework)
  - [A. Courier Performance Scoring](#a-courier-performance-scoring)
  - [B. Hub Efficiency Scoring](#b-hub-efficiency-scoring)
- [Exploratory Data Analysis & Insights](#exploratory-data-analysis--insights)
  - [A. Delivery Cost (ECOD) & SLA Overview](#a-delivery-cost-ecod--sla-overview)
  - [B. Hub Cost Efficiency Gap](#b-hub-cost-efficiency-gap)
  - [C. Monthly Cost Trend & Anomaly Detection](#c-monthly-cost-trend--anomaly-detection)
  - [D. Courier Cost-Performance Quadrant & Pareto Reallocation](#d-courier-cost-performance-quadrant--pareto-reallocation)
- [Dashboard Development](#dashboard-development)
  - [Page 1 — Hub Efficiency Overview](#page-1--hub-efficiency-overview)
  - [Page 2 — Courier Performance Diagnostics](#page-2--courier-performance-diagnostics)
  - [Page 3 — Reallocation & Cost Simulation](#page-3--reallocation--cost-simulation)
- [Key Insights & Strategic Recommendations](#key-insights--strategic-recommendations)
- [Limitations & Notes](#limitations--notes)
- [Technical Resources](#technical-resources)

---

## Business Understanding

### Business Background

**LogiFlow** operates a multi-regional last-mile logistics network spanning **16 distribution hubs** across Indonesia (Jabodetabek, Jawa Barat, Jawa Tengah, Jawa Timur, Bali & Nusra, Sumatera, Kalimantan, and Sulawesi) and **150 courier partners** (**136 active**, **14 terminated**) across three fleet classes (`Blind Van`, `CDD Box`, `Fuso Wingbox`).

Over the 6-month operating window from **July 1, 2026 to December 31, 2026**, the network processed **46,962 shipments** at a total monthly fleet expenditure of **Rp1.76bn/month** (**Rp1.64bn/month** across active partner contracts).

### Business Problem

1. **Cost-to-Reliability Blind Spot:** Standard average cost-per-shipment metrics conceal operational failures—a low nominal rate paired with late deliveries or damaged parcels inflates the true cost of a successful order.
2. **Severe Regional Unit-Cost Disparity:** High-performing hubs deliver consistently above SLA targets, while underperforming hubs incur substantially higher effective delivery costs without executive visibility into monthly anomalies.
3. **Lack of Objective Partner Evaluation:** Without a unified, normalized scoring model, management lacks a defensible threshold to separate retainable partners from chronic underperformers.
4. **Blunt Cost-Cutting Risk:** Across-the-board rate cuts risk penalizing reliable partners and degrading SLA, whereas targeted reallocation requires distinguishing *active* contracts from already *terminated* historical partners.

### Project Objectives

1. **Measure True Unit Economics (ECOD):** Quantify *Effective Cost per Order Delivered* across all 16 hubs and 150 courier partners.
2. **Detect Monthly Operational Anomalies:** Track 6-month hub-level ECOD and SLA trends to isolate corridor-specific cost spikes.
3. **Build a Composite Scoring Engine:** Normalize SLA rate, unit cost, and damage-free rate into a reproducible `0.00–1.00` score for both couriers and hubs.
4. **Classify Tiers & Reallocation Decisions:** Establish a clear evaluation cutoff (`< 0.62`) and segment partners into `Priority Reallocation`, `Phased Reallocation`, and `Retained`.
5. **Simulate Actionable Monthly Savings:** Quantify realistic cost reductions by benchmarking active underperforming partners against retained peers in the same hub.

### Key Business Questions

**A. Cost Efficiency**
- **KBQ-1:** What is the national distribution of courier ECOD and SLA, and how wide is the unit-cost gap between the most and least efficient hubs?

**B. Fleet Reliability & SLA Behavior**
- **KBQ-2:** Which hubs fail the 85% SLA benchmark, and are there specific monthly anomalies driving cost inflation?

**C. Performance Classification & Reallocation Analysis**
- **KBQ-3:** How do high-cost/low-SLA partners cluster in a cost-to-performance quadrant, and how much of the actionable savings is concentrated among top priority targets?

**D. Strategic Direction**
- **KBQ-4:** Which immediate, short-term, and long-term actions maximize monthly savings without disrupting active fleet capacity?

---

## Data Sources

The analytical pipeline ingests three relational tables stored in DuckDB (`data/logiflow.duckdb`, schema `raw`):

| Table | Records | Date Range / Scope | Key Columns |
|---|---:|---|---|
| `raw.dim_hubs` | 16 | 16 regional hubs | `hub_id`, `hub_name`, `region`, `target_sla_pct`, `monthly_capacity` |
| `raw.dim_couriers` | 150 | 136 Active, 14 Terminated | `courier_id`, `courier_name`, `hub_id`, `fleet_type`, `contract_status`, `tenure_days` |
| `raw.fact_shipments` | 46,962 | `2026-07-01` to `2026-12-31` | `shipment_id`, `shipment_date`, `hub_id`, `courier_id`, `weight_kg`, `shipping_cost_idr`, `promised_hours`, `actual_hours`, `is_on_time`, `is_damaged` |

### Data Integration

Using DuckDB SQL (`sql/build_marts.sql`), `raw.fact_shipments` is joined with `raw.dim_couriers` (on `courier_id`) and `raw.dim_hubs` (on `hub_id`) to materialize **four analytics data marts** exported to `data/powerbi_export/`:

1. `mart.mart_courier_scoring` (150 rows): Courier-level metrics, Min-Max normalized sub-scores, `final_score`, `performance_tier`, `reallocation_decision`, hub benchmarks, `total_potential_saving_idr`, and `actionable_saving_idr`.
2. `mart.mart_hub_overview` (16 rows): Hub-level volume-weighted ECOD, SLA %, damage %, active/candidate counts, `hub_efficiency_score`, and `hub_status`.
3. `mart.mart_hub_monthly_trend` (96 rows): 6-month (`2026-07` to `2026-12`) time-series of ECOD, SLA %, and shipments per hub.
4. `mart.mart_saving_waterfall` (3 rows): Waterfall bridge from `Current Active Cost` through `Priority Reallocation` and `Phased Reallocation` savings.

---

## Data Cleaning & Preparation

Automated Python and DuckDB quality checks (`scripts/generate_data.py`, `scripts/run_pipeline.py`, `sql/build_marts.sql`) enforce the following rules prior to BI export:

1. **Reproducible Generation & Ordering:** Shipment logs are generated with fixed seed (`np.random.default_rng(42)`), sorted deterministically by `shipment_date` and `shipment_id`, with shipping costs clipped to `[110,000, 650,000]` IDR (rounded to nearest 100).
2. **SLA & Duration Consistency:** `actual_hours` is strictly aligned with `is_on_time` (`0.65–1.00 × promised_hours` when on-time; `1.12–1.95 × promised_hours` when delayed).
3. **Zero-Division & Active-Month Guards:** `GREATEST(..., 1)` prevents division by zero for active months, and `NULLIF(SUM(is_on_time), 0)` safeguards ECOD calculations.
4. **Non-Negative Savings & Benchmark Fallback:** `GREATEST(0, avg_cost_idr - hub_benchmark_cost_idr)` ensures reallocation savings are never negative, with `COALESCE(hub_benchmark_cost_idr, overall_avg_cost_idr)` as fallback.
5. **Automated 5-Point Data Quality Assertions:** `run_data_quality_checks()` verifies exactly `16` hubs, `150` couriers, `0` out-of-range/null `final_score` values (`[0, 1]`), `0` negative savings, and `0` null `reallocation_decision` values.

> **Assumption note:** Courier benchmark costs are derived from the average `avg_cost_idr` of `Retained` couriers within the same hub (`hub_benchmarks`), assuming replacement capacity can be absorbed at local hub benchmark rates.

---

## Methodology & Scoring Framework

### A. Courier Performance Scoring

| Metric Component | Weight | Optimization Direction | Business Rationale |
|---|---:|---|---|
| `sla_norm` (On-Time Delivery Rate) | **45%** | Higher is better | Customer promise & hub reliability are the primary drivers of logistics retention. |
| `cost_norm` (Avg. Cost per Shipment) | **35%** | Lower is better | Controls unit economics and prevents overpaying for standard delivery routes. |
| `damage_free_norm` (Damage-Free Rate) | **20%** | Higher is better | Captures parcel handling quality and avoids hidden claims/re-delivery costs. |

```sql
-- Dynamic Min-Max Normalization (0.00 - 1.00) & Composite Score
sla_norm         = (sla_rate - MIN(sla_rate) OVER ()) / NULLIF(MAX(sla_rate) OVER () - MIN(sla_rate) OVER (), 0)
cost_norm        = (MAX(avg_cost_idr) OVER () - avg_cost_idr) / NULLIF(MAX(avg_cost_idr) OVER () - MIN(avg_cost_idr) OVER (), 0)
damage_free_norm = (damage_free_rate - MIN(damage_free_rate) OVER ()) / NULLIF(MAX(damage_free_rate) OVER () - MIN(damage_free_rate) OVER (), 0)

final_score      = ROUND((0.45 * sla_norm) + (0.35 * cost_norm) + (0.20 * damage_free_norm), 4)
```

> **Methodological rationale:** Weighting SLA (45%) above cost (35%) and damage-free rate (20%) prevents the model from rewarding "cheap but unreliable" couriers—ensuring low-cost partners with chronic delays still fall below the `0.62` evaluation threshold.

**Classification Rules:**
- **Performance Tier:** `High Performer` (`final_score >= 0.85`), `Standard Performer` (`0.62 <= final_score < 0.85`), `Low Performer` (`final_score < 0.62`).
- **Reallocation Decision:**
  - `Priority Reallocation`: `final_score < 0.62` **AND** `avg_cost_idr > overall_avg_cost_idr` (expensive *and* unreliable).
  - `Phased Reallocation`: `final_score < 0.62` **AND** `avg_cost_idr <= overall_avg_cost_idr` (low-cost *but* unreliable).
  - `Retained`: `final_score >= 0.62`.

### B. Hub Efficiency Scoring

| Hub Metric | Aggregation Basis | Optimization Direction | Business Rationale |
|---|---|---|---|
| **ECOD** (`ecod_idr`) | `SUM(shipping_cost_idr) / SUM(is_on_time)` | Lower is better | Measures true cost per *successful* on-time delivery rather than raw trip cost. |
| **SLA Rate** (`sla_rate_pct`) | `AVG(is_on_time) * 100` | Higher is better | Tracks hub compliance against the 85% operational SLA baseline. |
| **Damage Rate** (`damage_rate_pct`) | `AVG(is_damaged) * 100` | Lower is better | Monitors cargo integrity across hub sorting and dispatch. |

```sql
-- Volume-Weighted Hub Efficiency Score & Status Classification
hub_efficiency_score = ROUND(SUM(final_score * total_shipments) / NULLIF(SUM(total_shipments), 0), 4)

hub_status = CASE
    WHEN hub_efficiency_score >= 0.78 THEN 'High Efficiency'
    WHEN hub_efficiency_score < 0.62  THEN 'Needs Review'
    ELSE 'Normal Operations'
END
```

> **Volume-Weighted ECOD Note:** Both DuckDB SQL and Power BI DAX compute ECOD as `SUM(total_cost) / SUM(on_time_shipments)` rather than a simple unweighted average across couriers or months, preventing low-volume terminated couriers from distorting hub-level unit economics.

---

## Exploratory Data Analysis & Insights

*Tools: Python (`pandas`, `duckdb`, `matplotlib`, `seaborn`)* — reproducible via [`scripts/generate_eda_assets.py`](scripts/generate_eda_assets.py).

### A. Delivery Cost (ECOD) & SLA Overview

*Answers KBQ-1: What is the national distribution of courier ECOD and SLA across the 150-partner fleet?*

![Courier ECOD and SLA Distribution](assets/eda_01_ecod_sla_distribution.png)

**Findings:**
- **Courier ECOD (`ecod_idr`):** Mean **Rp268.75K**, Median **Rp243.45K**, Q3 (p75) **Rp280.20K**, Std **Rp86.79K**, Min **Rp191.90K**, Max **Rp628.42K** (right-skewed tail driven by high-cost/low-SLA partners; volume-weighted national hub ECOD is **Rp259.55K**).
- **Courier SLA (`sla_rate_pct`):** Mean **86.43%**, Median **89.66%**, Q3 (p75) **92.93%**, Std **9.97%**, Min **65.45%**, Max **98.42%** (volume-weighted national SLA is **86.51%**).

> 💡 **Insight A — Right-Skewed Cost Tail:** While the median courier delivers at Rp243.45K and 89.66% SLA, a high-cost tail stretching up to Rp628.42K pulls the unweighted mean up by over Rp25K/order—signaling concentrated rate inefficiency among a small subset of partners.

### B. Hub Cost Efficiency Gap

*Answers KBQ-1 & KBQ-2: How wide is the ECOD gap across the 16 hubs, and which hubs fail the 85% SLA target?*

![Hub ECOD and SLA Comparison](assets/eda_02_hub_ecod_comparison.png)

**Findings:**
- **63% Hub ECOD Gap:** Best hub **Surabaya** achieves **Rp219K/order** (93.6% SLA, score `0.89`), whereas **Medan** reaches **Rp357K/order** (77.0% SLA, score `0.49`).
- **Hub Status Breakdown:** **8 hubs (50.0%)** are `High Efficiency`, **5 hubs (31.3%)** are `Normal Operations`, and **3 hubs (18.8%)**—**Balikpapan** (`0.53`, 76% SLA), **Medan** (`0.49`, 77% SLA), and **Makassar** (`0.47`, 75% SLA)—are flagged as `Needs Review`.

> 💡 **Insight B — Structural Outer-Island Cost Leakage:** All three critical hubs (`Balikpapan`, `Medan`, `Makassar`) sit outside Java and simultaneously breach both cost and SLA thresholds, indicating structural partner-mix and corridor-pricing issues rather than isolated daily variance.

### C. Monthly Cost Trend & Anomaly Detection

*Answers KBQ-2: Are there specific monthly anomalies driving cost inflation across key hubs?*

![Monthly ECOD Trend and Anomaly](assets/eda_03_monthly_anomaly_trend.png)

**Findings:**
- **Stable Top Performers:** `Surabaya` and `Bandung` maintain flat ECOD trajectories between **Rp215K–Rp235K** across all six months (`2026-07` to `2026-12`).
- **October 2026 Makassar Spike:** `Makassar` experienced a sharp single-month ECOD surge in **October 2026** peaking at **Rp542,031/order** (`Rp542K`) as SLA dropped to **66.28%**.

> 💡 **Insight C — Corridor Disruption Signal:** The isolated October spike in Makassar (+52% above its normal baseline) demonstrates why static 6-month averages are insufficient—monthly anomaly tracking is essential to trigger rapid corridor audits.

### D. Courier Cost-Performance Quadrant & Pareto Reallocation

*Answers KBQ-3 & KBQ-4: How do couriers cluster in the cost-performance quadrant, and how concentrated are the actionable savings?*

![Courier Quadrant and Pareto Reallocation](assets/eda_04_cost_vs_score_pareto.png)

**Findings:**
- **Composite Score Distribution:** Mean **0.73** (`0.7286`), Median **0.796**, Q3 **0.853**, Std **0.219**, Min **0.067**, Max **0.987** — comprising **38 High Performers** (`>= 0.85`), **78 Standard Performers** (`0.62–0.85`), and **34 Low Performers** (`< 0.62`).
- **Pareto Concentration:** Out of **34 reallocation candidates** (**28 active**, **6 terminated**), just **10 active Priority Reallocation targets** generate **Rp68.79M/month** (**98.4%** of the **Rp69.88M/month** total actionable savings), reducing active monthly spend from **Rp1,635.0M** to **Rp1,565.2M** (**-4.3%**).

> 💡 **Insight D — High-Leverage 10-Partner Action:** Management does not need to overhaul all 150 couriers—replacing or renegotiating just 10 active Priority targets captures 98.4% of the Rp69.88M/month (~Rp838M/year) actionable savings.

---

## Dashboard Development

The interactive executive dashboard is built using **Power BI Project (`.pbip`)** with **PBIR** visual definitions, **TMDL** semantic modeling, volume-weighted **DAX** measures, and a custom **Midnight Slate Control Tower** theme (`1440 × 900`, `#0B1120` canvas, `#131C31` cards, luminous semantic accents).

### Page 1 — Hub Efficiency Overview

![Hub Efficiency Overview](assets/01_hub_efficiency_overview.png)

- **KPI Strip:** `16` Total Hubs | `Rp1.76bn` Monthly Fleet Cost | `Rp259.55K` Avg. ECOD | `86.51%` Avg. SLA Rate | `3` Critical Hubs.
- **Analytical Focus:** Ranks all 16 hubs horizontally without label clipping, pairs ECOD and SLA against national/target reference lines, and isolates 5 benchmark hubs to spotlight the October 2026 Makassar anomaly.

### Page 2 — Courier Performance Diagnostics

![Courier Diagnostics](assets/02_courier_diagnostics.png)

- **KPI Strip:** `150` Total Couriers | `0.73` Avg. Composite Score | `38` Top Performers | `34` Low Performers.
- **Analytical Focus:** Combines a color-coded score histogram (`< 0.62` Rose, Standard Sky, `>= 0.85` Teal), a cost-to-score quadrant scatter plot (`Rp344K @ 67% SLA` vs. `Rp214K @ 91.6% SLA`), and a sortable 150-partner evaluation matrix.

### Page 3 — Reallocation & Cost Simulation

![Reallocation Simulation](assets/03_reallocation_simulation.png)

- **KPI Strip:** `34` Reallocation Candidates | `10` Priority Active Targets | `Rp69.88M` Actionable Monthly Savings | `Rp97.57M` Total Potential Savings / Mo.
- **Analytical Focus:** Separates realistic *active* savings (`Rp69.88M/mo`) from gross theoretical savings (`Rp97.57M/mo`), visualizes the monthly spend waterfall (`Rp1,635.0M` → `Rp1,565.2M`), and ranks active targets by monthly savings potential.

---

## Key Insights & Strategic Recommendations

| Horizon | Target Scope | Recommended Action | Expected Impact |
|---|---|---|---|
| **Immediate (0–30 Days)** | **10 Active Priority Targets** | Execute contract reallocation or rate renegotiation to hub benchmark levels. | **Rp68.79M/month** savings (**98.4%** of actionable total) with zero disruption to retained fleet. |
| **Short-Term (30–90 Days)** | **3 Critical Hubs + 18 Phased Active** | Audit Balikpapan, Medan, & Makassar hub operations; investigate Makassar Oct 2026 spike (Rp542K/order); place 18 Phased partners on 60-day SLA probation. | Restores corridor SLA toward **>= 85%** and captures remaining **Rp1.09M/month** phased savings. |
| **Long-Term (90+ Days)** | **All 16 Hubs (150 Partners)** | Institutionalize SLA-linked rate cards benchmarked to Surabaya (`Rp219K @ 93.6% SLA`) and monitor monthly via the Control Tower. | Sustains **-4.3%** monthly active spend reduction (~**Rp838M/year**) and prevents future rate-to-SLA drift. |

---

## Limitations & Notes

1. **Simulated Operational Dataset:** The 46,962 shipment logs are synthetically generated (`scripts/generate_data.py`, seed `42`) to mirror realistic Indonesian last-mile cost and SLA dynamics.
2. **Replacement Capacity Assumption:** Savings simulations assume retained hub peers or replacement partners can absorb reallocated shipment volume at the hub's `Retained` benchmark rate (`hub_benchmark_cost_idr`).
3. **Transition Costs Excluded:** One-time contract termination fees, onboarding lead times, and vehicle mobilization costs are not deducted from the monthly recurring savings figure.
4. **6-Month Observation Window:** Analysis covers `2026-07-01` through `2026-12-31`; full-year seasonality (e.g., Ramadan/Lebaran peak) is outside the current window.

---

## Technical Resources

### Repository Structure

```text
Project13_logiflow-fleet-efficiency/
├── _config.yml                      # GitHub Pages Jekyll Primer configuration
├── assets/                          # Hero banner, 4 EDA charts, & 3 Power BI screenshots
├── data/
│   ├── logiflow.duckdb              # DuckDB database (raw & mart schemas)
│   └── powerbi_export/              # 4 analytics data marts (CSV)
├── powerbi/
│   ├── LogiFlow_Fleet_Efficiency.pbip
│   ├── LogiFlow_Fleet_Efficiency.Report/        # PBIR JSON definitions (3 pages)
│   ├── LogiFlow_Fleet_Efficiency.SemanticModel/ # TMDL star schema & 18 DAX measures
│   └── logiflow_theme.json                      # Midnight Slate Control Tower theme
├── scripts/
│   ├── generate_data.py             # Reproducible logistics dataset generator
│   ├── run_pipeline.py              # DuckDB ETL, data quality checks, & CSV export
│   └── generate_eda_assets.py       # Banner & EDA chart generator
├── sql/
│   └── build_marts.sql              # ECOD, Min-Max scoring, & waterfall SQL marts
├── requirements.txt
└── README.md
```

### Run Locally

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Generate data, run DuckDB SQL marts, & export CSVs
python scripts/generate_data.py
python scripts/run_pipeline.py

# 3. (Optional) Regenerate EDA visuals & banner
python scripts/generate_eda_assets.py
```

Open `powerbi/LogiFlow_Fleet_Efficiency.pbip` in **Power BI Desktop** (click **Home → Refresh** if needed to reload CSV marts).

---

**Author:** **Ahmad Alimin**  
- **GitHub Repository:** [https://github.com/al-DataEngineer/logiflow-fleet-efficiency](https://github.com/al-DataEngineer/logiflow-fleet-efficiency)  
- **LinkedIn Profile:** [https://www.linkedin.com/in/ahmad-alimin](https://www.linkedin.com/in/ahmad-alimin)
