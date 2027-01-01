# LogiFlow: Fleet Efficiency & Cost Optimization Control Tower

[![Live Case Study](https://img.shields.io/badge/🚀_View_Live_Interactive_Case_Study-14B8A6?style=for-the-badge)](https://al-dataengineer.github.io/logiflow-fleet-efficiency/)
[![Power BI PBIP](https://img.shields.io/badge/Power_BI-PBIP_%2F_TMDL-F2C811?style=for-the-badge&logo=powerbi&logoColor=black)](powerbi/LogiFlow_Fleet_Efficiency.pbip)
[![DuckDB](https://img.shields.io/badge/DuckDB-SQL_Analytics-FFF000?style=for-the-badge&logo=duckdb&logoColor=black)](sql/build_marts.sql)

## Executive Summary

**LogiFlow Fleet Control Tower** is an end-to-end Business Intelligence and logistics cost-optimization project analyzing **46,962 shipment logs** across **16 distribution hubs** and **150 courier partners** (Jul–Dec 2026).

Using **ECOD (Effective Cost per Order Delivered)** and a composite partner scoring model, this project identifies unit-cost leakage, flags underperforming hubs, and simulates monthly savings from reallocating active low-performing courier contracts.

---

## Key Findings

| Metric / Dimension | Finding | Business Impact |
|---|---|---|
| **Hub ECOD Disparity** | Surabaya **Rp219K** vs. Medan **Rp357K** (**63% gap**) | 3 hubs (`Balikpapan`, `Medan`, `Makassar`) flagged as *Needs Review* |
| **October 2026 Anomaly** | Makassar ECOD spiked to **Rp542K/order** | Immediate SLA & routing audit required for Sulawesi corridor |
| **Courier Quadrant Split** | **38 Top Performers** vs. **34 Low Performers** (avg. score **0.73**) | Low performers cost **Rp344K** at 67% SLA vs. **Rp214K** at 91.6% SLA |
| **Actionable Monthly Savings** | **Rp69.88M/month** (~Rp838M/year, **-4.3%** active spend) | Active monthly spend drops from **Rp1,635.0M** to **Rp1,565.2M** |
| **Pareto Concentration** | **10 active Priority targets** = **Rp68.79M/month** | **98.4%** of actionable savings achieved with minimal disruption |

---

## Dashboard Showcase (Power BI PBIP / PBIR)

### 1. Hub Efficiency Overview
![Hub Efficiency Overview](assets/01_hub_efficiency_overview.jpg)

### 2. Courier Performance Diagnostics
![Courier Diagnostics](assets/02_courier_diagnostics.jpg)

### 3. Reallocation & Cost Simulation
![Reallocation Simulation](assets/03_reallocation_simulation.jpg)

---

## Project Structure

```text
Project13_logiflow-fleet-efficiency/
├── assets/                          # Exported 3-page Power BI dashboard visuals
├── data/
│   ├── raw/                         # Simulated shipment & partner raw logs
│   └── powerbi_export/              # 4 analytics data marts (CSV)
├── powerbi/
│   ├── LogiFlow_Fleet_Efficiency.pbip
│   ├── LogiFlow_Fleet_Efficiency.Report/        # PBIR JSON definitions (3 pages)
│   ├── LogiFlow_Fleet_Efficiency.SemanticModel/ # TMDL star schema & 18 DAX measures
│   └── logiflow_theme.json                      # Midnight Slate Control Tower theme
├── scripts/
│   ├── generate_data.py             # Synthetic logistics dataset generator
│   └── run_pipeline.py              # DuckDB ETL & mart validation pipeline
├── sql/
│   └── build_marts.sql              # ECOD, scoring, & waterfall SQL transformations
├── index.html                       # GitHub Pages executive case study
├── requirements.txt
└── README.md
```

---

## How to Run Locally

### 1. Run the Python & DuckDB Pipeline
```bash
python -m venv venv
# Windows:
venv\Scripts\activate
pip install -r requirements.txt

python scripts/generate_data.py
python scripts/run_pipeline.py
```

### 2. Open the Power BI Project
1. Open `powerbi/LogiFlow_Fleet_Efficiency.pbip` in **Power BI Desktop** (with PBIP/PBIR preview enabled).
2. Click **Home → Refresh** if needed to reload the latest CSV marts from `data/powerbi_export/`.

---

## Author

**Ahmad Alimin**  
- GitHub: [al-DataEngineer/logiflow-fleet-efficiency](https://github.com/al-DataEngineer/logiflow-fleet-efficiency)  
- LinkedIn: [linkedin.com/in/ahmad-alimin](https://www.linkedin.com/in/ahmad-alimin)
