from pathlib import Path
import sys
import duckdb


def run_data_quality_checks(con: duckdb.DuckDBPyConnection) -> None:
    """Validasi kualitas data otomatis sebelum diekspor ke lapisan BI."""
    n_hubs = con.execute("SELECT COUNT(*) FROM mart.mart_hub_overview").fetchone()[0]
    n_couriers = con.execute("SELECT COUNT(*) FROM mart.mart_courier_scoring").fetchone()[0]
    invalid_scores = con.execute(
        "SELECT COUNT(*) FROM mart.mart_courier_scoring WHERE final_score < 0 OR final_score > 1 OR final_score IS NULL"
    ).fetchone()[0]
    negative_savings = con.execute(
        "SELECT COUNT(*) FROM mart.mart_courier_scoring WHERE actionable_saving_idr < 0 OR total_potential_saving_idr < 0"
    ).fetchone()[0]
    null_decisions = con.execute(
        "SELECT COUNT(*) FROM mart.mart_courier_scoring WHERE reallocation_decision IS NULL"
    ).fetchone()[0]

    assert n_hubs == 16, f"Jumlah hub harus 16, ditemukan {n_hubs}"
    assert n_couriers == 150, f"Jumlah kurir harus 150, ditemukan {n_couriers}"
    assert invalid_scores == 0, f"Ditemukan {invalid_scores} skor di luar rentang 0-1"
    assert negative_savings == 0, f"Ditemukan {negative_savings} nilai penghematan negatif"
    assert null_decisions == 0, f"Ditemukan {null_decisions} kategori keputusan kosong"

    print("OK: Seluruh 5 cek kualitas data LULUS (16 Hub, 150 Kurir, skor 0-1 valid, hemat non-negatif).")


def export_for_powerbi(con: duckdb.DuckDBPyConnection, export_dir: Path) -> None:
    """Ekspor tabel mart bersih ke CSV agar siap langsung ditarik ke Power BI Desktop."""
    export_dir.mkdir(parents=True, exist_ok=True)
    tables = [
        "mart.mart_hub_overview",
        "mart.mart_hub_monthly_trend",
        "mart.mart_courier_scoring",
        "mart.mart_saving_waterfall",
    ]
    for full_name in tables:
        short_name = full_name.split(".")[1]
        out_file = export_dir / f"{short_name}.csv"
        con.execute(f"COPY {full_name} TO '{out_file.as_posix()}' (HEADER, DELIMITER ',')")
    print(f"OK: 4 tabel mart berhasil diekspor ke folder '{export_dir}'.")


def print_executive_insights(con: duckdb.DuckDBPyConnection) -> None:
    """Menampilkan angka strategis utama yang nantinya menjadi bahan storytelling Power BI & LinkedIn."""
    hub_gap = con.execute(
        """
        SELECT
            MIN(ecod_idr) AS ecod_terbaik,
            MAX(ecod_idr) AS ecod_terburuk,
            ROUND((MAX(ecod_idr) - MIN(ecod_idr)) * 100.0 / MIN(ecod_idr), 1) AS gap_ecod_persen,
            SUM(CASE WHEN hub_status = 'Needs Review' THEN 1 ELSE 0 END) AS hub_perlu_evaluasi
        FROM mart.mart_hub_overview
        """
    ).df()

    decision_summary = con.execute(
        """
        SELECT
            reallocation_decision,
            COUNT(*) AS total_kurir,
            SUM(CASE WHEN contract_status = 'Active' THEN 1 ELSE 0 END) AS kurir_aktif,
            ROUND(AVG(final_score), 3) AS rata2_skor,
            ROUND(AVG(avg_cost_idr), 0) AS rata2_biaya_kirim,
            ROUND(AVG(sla_rate_pct), 1) AS rata2_sla_pct,
            ROUND(SUM(actionable_saving_idr) / 1e6, 1) AS hemat_aktif_juta_bln,
            ROUND(SUM(total_potential_saving_idr) / 1e6, 1) AS total_potensi_juta_bln
        FROM mart.mart_courier_scoring
        GROUP BY reallocation_decision
        ORDER BY rata2_skor ASC
        """
    ).df()

    waterfall = con.execute(
        """
        SELECT
            step_order,
            step_label,
            ROUND(amount_idr / 1e6, 2) AS nilai_juta_idr
        FROM mart.mart_saving_waterfall
        ORDER BY step_order
        """
    ).df()

    print("\n=== 1. GAP EFISIENSI ANTAR-HUB (ECOD) ===")
    print(hub_gap.to_string(index=False))

    print("\n=== 2. SEGMENTASI KEPUTUSAN 150 KURIR & POTENSI HEMAT ===")
    print(decision_summary.to_string(index=False))

    print("\n=== 3. SIMULASI WATERFALL BIAYA BULANAN (AKTIF) ===")
    print(waterfall.to_string(index=False))

    net_after = waterfall["nilai_juta_idr"].sum()
    print(f"-> Proyeksi Biaya Aktif Setelah Realokasi: Rp{net_after:,.2f} Juta/bulan")


def main() -> None:
    db_path = Path("data/logiflow.duckdb")
    sql_path = Path("sql/build_marts.sql")
    export_dir = Path("data/powerbi_export")

    if not db_path.exists():
        print("ERROR: data/logiflow.duckdb belum ditemukan. Jalankan scripts/generate_data.py dulu.", file=sys.stderr)
        sys.exit(1)

    sql_script = sql_path.read_text(encoding="utf-8")

    with duckdb.connect(str(db_path)) as con:
        con.execute(sql_script)
        run_data_quality_checks(con)
        export_for_powerbi(con, export_dir)
        print_executive_insights(con)


if __name__ == "__main__":
    main()