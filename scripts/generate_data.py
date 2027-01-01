from pathlib import Path
import duckdb
import numpy as np
import pandas as pd

# Seed tetap agar angka selalu konsisten saat dijalankan ulang (reproducible)
RNG = np.random.default_rng(42)

HUB_SPECS = [
    # (hub_id, hub_name, region, target_sla_pct, monthly_capacity, hidden_tier)
    ("HUB-01", "Jakarta Utara", "Jabodetabek", 95.0, 700, "high"),
    ("HUB-02", "Bandung", "Jawa Barat", 94.0, 600, "high"),
    ("HUB-03", "Surabaya", "Jawa Timur", 95.0, 650, "high"),
    ("HUB-04", "Semarang", "Jawa Tengah", 94.0, 550, "high"),
    ("HUB-05", "Jakarta Selatan", "Jabodetabek", 93.0, 650, "normal"),
    ("HUB-06", "Tangerang", "Jabodetabek", 93.0, 600, "normal"),
    ("HUB-07", "Bekasi", "Jabodetabek", 93.0, 600, "normal"),
    ("HUB-08", "Yogyakarta", "Jawa Tengah", 92.0, 500, "normal"),
    ("HUB-09", "Sidoarjo", "Jawa Timur", 92.0, 550, "normal"),
    ("HUB-10", "Malang", "Jawa Timur", 92.0, 500, "normal"),
    ("HUB-11", "Denpasar", "Bali & Nusra", 92.0, 500, "normal"),
    ("HUB-12", "Palembang", "Sumatera", 90.0, 500, "normal"),
    ("HUB-13", "Pekanbaru", "Sumatera", 90.0, 480, "normal"),
    ("HUB-14", "Medan", "Sumatera", 90.0, 550, "underperforming"),
    ("HUB-15", "Balikpapan", "Kalimantan", 90.0, 480, "underperforming"),
    ("HUB-16", "Makassar", "Sulawesi", 90.0, 500, "underperforming"),
]

# Profil tersembunyi untuk 4 karakter kurir:
# (rata2_biaya_idr, std_biaya, prob_on_time, prob_rusak)
COURIER_PROFILES = {
    "high_performer": (205_000, 16_000, 0.96, 0.004),
    "core":           (225_000, 20_000, 0.90, 0.010),
    "std_reallocate": (215_000, 18_000, 0.70, 0.030),  # Murah tapi sering telat
    "prio_reallocate": (355_000, 28_000, 0.66, 0.038), # Mahal SEKALIGUS sering telat
}

# Proporsi profil kurir berbeda tergantung kelas hub (membentuk gap efisiensi alami)
TIER_PROFILE_PROBS = {
    "high":            [0.45, 0.50, 0.05, 0.00],
    "normal":          [0.18, 0.60, 0.12, 0.10],
    "underperforming": [0.04, 0.36, 0.25, 0.35],
}


def build_dim_hubs() -> tuple[pd.DataFrame, dict[str, str]]:
    rows = []
    hidden_tiers = {}
    for hub_id, name, region, sla, cap, tier in HUB_SPECS:
        rows.append(
            {
                "hub_id": hub_id,
                "hub_name": name,
                "region": region,
                "target_sla_pct": sla,
                "monthly_capacity": cap,
            }
        )
        hidden_tiers[hub_id] = tier
    return pd.DataFrame(rows), hidden_tiers


def build_dim_couriers(
    df_hubs: pd.DataFrame, hidden_tiers: dict[str, str]
) -> tuple[pd.DataFrame, dict[str, str]]:
    fleet_types = ["Blind Van", "CDD Box", "Fuso Wingbox"]
    profile_names = list(COURIER_PROFILES.keys())

    # 6 hub pertama kelas normal mendapat 10 kurir, sisanya 9 kurir -> total tepat 150 kurir
    couriers_per_hub = [
        10 if idx in (4, 5, 6, 7, 8, 9) else 9 for idx in range(len(df_hubs))
    ]

    courier_rows = []
    hidden_profiles = {}
    courier_seq = 1

    for (_, hub_row), n_couriers in zip(df_hubs.iterrows(), couriers_per_hub):
        hub_id = hub_row["hub_id"]
        tier = hidden_tiers[hub_id]
        probs = TIER_PROFILE_PROBS[tier]

        for _ in range(n_couriers):
            cid = f"CR-{courier_seq:03d}"
            profile = str(RNG.choice(profile_names, p=probs))
            hidden_profiles[cid] = profile

            # Kurir bermasalah lebih sering sudah putus kontrak (Terminated)
            # Ini memisahkan "Potensi Hemat Aktif" vs "Total Potensi Hemat" di Halaman 3
            if profile in ("std_reallocate", "prio_reallocate"):
                status = str(RNG.choice(["Active", "Terminated"], p=[0.72, 0.28]))
            else:
                status = str(RNG.choice(["Active", "Terminated"], p=[0.96, 0.04]))

            courier_rows.append(
                {
                    "courier_id": cid,
                    "courier_name": f"Mitra Armada {courier_seq:03d}",
                    "hub_id": hub_id,
                    "fleet_type": str(RNG.choice(fleet_types, p=[0.45, 0.40, 0.15])),
                    "contract_status": status,
                    "tenure_days": int(RNG.integers(45, 950)),
                }
            )
            courier_seq += 1

    return pd.DataFrame(courier_rows), hidden_profiles


def build_fact_shipments(
    df_couriers: pd.DataFrame, hidden_profiles: dict[str, str]
) -> pd.DataFrame:
    # Periode 6 bulan: Juli - Desember 2026 (184 hari)
    all_dates = pd.date_range("2026-07-01", "2026-12-31", freq="D")
    n_days = len(all_dates)

    # Pengali kapasitas/tarif berdasarkan jenis armada
    fleet_cost_mult = {"Blind Van": 0.92, "CDD Box": 1.00, "Fuso Wingbox": 1.15}
    fleet_weight_range = {"Blind Van": (40, 180), "CDD Box": (150, 600), "Fuso Wingbox": (500, 1500)}

    chunks = []
    ship_seq = 1

    for row in df_couriers.itertuples(index=False):
        cid = row.courier_id
        hub_id = row.hub_id
        fleet = row.fleet_type
        status = row.contract_status

        mean_cost, std_cost, base_sla, base_dmg = COURIER_PROFILES[hidden_profiles[cid]]

        # Kurir Terminated berhenti mengirim sebelum Desember 2026
        if status == "Terminated":
            active_days = int(RNG.integers(70, 145))
            n_shipments = int(RNG.integers(140, 260))
        else:
            active_days = n_days
            n_shipments = int(RNG.integers(295, 355))

        day_indices = RNG.integers(0, active_days, size=n_shipments)
        ship_dates = all_dates[day_indices]

        # Berat paket & target waktu SLA (24 / 36 / 48 jam)
        w_min, w_max = fleet_weight_range[fleet]
        weights = np.round(RNG.uniform(w_min, w_max, size=n_shipments), 1)
        promised = RNG.choice([24, 36, 48], size=n_shipments, p=[0.50, 0.30, 0.20])

        # Biaya pengiriman
        cost_mult = fleet_cost_mult[fleet]
        costs = RNG.normal(mean_cost * cost_mult, std_cost, size=n_shipments)

        # Injeksi anomali nyata: HUB-16 (Makassar) mengalami lonjakan biaya 45% di Oktober 2026
        oct_spike_mask = (hub_id == "HUB-16") & (ship_dates.month == 10)
        costs = np.where(oct_spike_mask, costs * 1.45, costs)
        costs = np.clip(np.round(costs, -2), 110_000, 650_000).astype(int)

        # Status ketepatan waktu & durasi aktual (dijamin konsisten 100%)
        effective_sla = np.where(oct_spike_mask, max(0.45, base_sla - 0.15), base_sla)
        is_on_time = (RNG.random(n_shipments) < effective_sla).astype(int)

        actual_hours = np.where(
            is_on_time == 1,
            promised * RNG.uniform(0.65, 1.00, size=n_shipments),
            promised * RNG.uniform(1.12, 1.95, size=n_shipments),
        )
        actual_hours = np.round(actual_hours, 1)

        is_damaged = (RNG.random(n_shipments) < base_dmg).astype(int)
        shipment_ids = [f"SHP-{i:06d}" for i in range(ship_seq, ship_seq + n_shipments)]
        ship_seq += n_shipments

        chunks.append(
            pd.DataFrame(
                {
                    "shipment_id": shipment_ids,
                    "shipment_date": ship_dates.date,
                    "hub_id": hub_id,
                    "courier_id": cid,
                    "weight_kg": weights,
                    "shipping_cost_idr": costs,
                    "promised_hours": promised,
                    "actual_hours": actual_hours,
                    "is_on_time": is_on_time,
                    "is_damaged": is_damaged,
                }
            )
        )

    df_fact = pd.concat(chunks, ignore_index=True)
    df_fact = df_fact.sort_values(["shipment_date", "shipment_id"]).reset_index(drop=True)
    return df_fact


def main() -> None:
    db_path = Path("data/logiflow.duckdb")
    db_path.parent.mkdir(parents=True, exist_ok=True)

    df_hubs, hidden_tiers = build_dim_hubs()
    df_couriers, hidden_profiles = build_dim_couriers(df_hubs, hidden_tiers)
    df_shipments = build_fact_shipments(df_couriers, hidden_profiles)

    with duckdb.connect(str(db_path)) as con:
        con.execute("CREATE SCHEMA IF NOT EXISTS raw")
        con.register("v_hubs", df_hubs)
        con.register("v_couriers", df_couriers)
        con.register("v_shipments", df_shipments)

        con.execute("CREATE OR REPLACE TABLE raw.dim_hubs AS SELECT * FROM v_hubs")
        con.execute("CREATE OR REPLACE TABLE raw.dim_couriers AS SELECT * FROM v_couriers")
        con.execute("CREATE OR REPLACE TABLE raw.fact_shipments AS SELECT * FROM v_shipments")

        # Sanity Check otomatis agar langsung terlihat kualitas & skala datanya
        summary = con.execute(
            """
            SELECT
                COUNT(*) AS total_pengiriman,
                COUNT(DISTINCT hub_id) AS total_hub,
                COUNT(DISTINCT courier_id) AS total_kurir,
                ROUND(SUM(shipping_cost_idr) / 6.0 / 1e9, 2) AS rata2_biaya_per_bulan_miliar,
                ROUND(AVG(shipping_cost_idr), 0) AS rata2_biaya_per_kirim_idr,
                ROUND(AVG(is_on_time) * 100, 2) AS rata2_sla_persen,
                ROUND(AVG(is_damaged) * 100, 2) AS rata2_rusak_persen
            FROM raw.fact_shipments
            """
        ).df()

        hub_preview = con.execute(
            """
            SELECT
                h.hub_name,
                COUNT(*) AS total_kirim,
                ROUND(SUM(f.shipping_cost_idr) / NULLIF(SUM(f.is_on_time), 0), 0) AS ecod_idr,
                ROUND(AVG(f.is_on_time) * 100, 1) AS sla_pct
            FROM raw.fact_shipments f
            JOIN raw.dim_hubs h ON f.hub_id = h.hub_id
            GROUP BY h.hub_name
            ORDER BY ecod_idr ASC
            """
        ).df()

    print("=== RINGKASAN DATASET LOGIFLOW (6 BULAN) ===")
    print(summary.to_string(index=False))
    print("\n=== PREVIEW KONTRAS EFISIENSI HUB (ECOD TERENDAH -> TERTINGGI) ===")
    print(hub_preview.to_string(index=False))
    print(f"\nOK: Database tersimpan di {db_path}")


if __name__ == "__main__":
    main()