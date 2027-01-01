CREATE SCHEMA IF NOT EXISTS mart;

-- ============================================================================
-- 1. MART COURIER SCORING (Untuk Halaman 2 & Halaman 3 Power BI)
-- ============================================================================
CREATE
OR
REPLACE
TABLE mart.mart_courier_scoring AS
WITH
    courier_metrics AS (
        SELECT
            c.courier_id,
            c.courier_name,
            c.hub_id,
            h.hub_name,
            h.region,
            c.fleet_type,
            c.contract_status,
            c.tenure_days,
            COUNT(f.shipment_id) AS total_shipments,
            COUNT(
                DISTINCT CAST(
                    DATE_TRUNC ('month', f.shipment_date) AS DATE
                )
            ) AS active_months,
            ROUND(
                COUNT(f.shipment_id) * 1.0 / GREATEST(
                    COUNT(
                        DISTINCT CAST(
                            DATE_TRUNC ('month', f.shipment_date) AS DATE
                        )
                    ),
                    1
                ),
                1
            ) AS monthly_shipments,
            SUM(f.shipping_cost_idr) AS total_cost_idr,
            ROUND(
                SUM(f.shipping_cost_idr) * 1.0 / GREATEST(
                    COUNT(
                        DISTINCT CAST(
                            DATE_TRUNC ('month', f.shipment_date) AS DATE
                        )
                    ),
                    1
                ),
                0
            ) AS monthly_cost_idr,
            ROUND(AVG(f.shipping_cost_idr), 0) AS avg_cost_idr,
            ROUND(
                SUM(f.shipping_cost_idr) * 1.0 / NULLIF(SUM(f.is_on_time), 0),
                0
            ) AS ecod_idr,
            ROUND(AVG(f.is_on_time), 4) AS sla_rate,
            ROUND(1.0 - AVG(f.is_damaged), 4) AS damage_free_rate,
            ROUND(
                AVG(
                    f.actual_hours - f.promised_hours
                ),
                2
            ) AS avg_delay_hours
        FROM raw.dim_couriers AS c
            INNER JOIN raw.dim_hubs AS h ON c.hub_id = h.hub_id
            INNER JOIN raw.fact_shipments AS f ON c.courier_id = f.courier_id
        GROUP BY
            c.courier_id,
            c.courier_name,
            c.hub_id,
            h.hub_name,
            h.region,
            c.fleet_type,
            c.contract_status,
            c.tenure_days
    ),
    normalized_scores AS (
        SELECT
            *,
            -- Normalisasi Min-Max dinamis (0.00 - 1.00) menggunakan Window Function
            ROUND(
                (
                    sla_rate - MIN(sla_rate) OVER ()
                ) / NULLIF(
                    MAX(sla_rate) OVER () - MIN(sla_rate) OVER (),
                    0
                ),
                4
            ) AS sla_norm,
            ROUND(
                (
                    MAX(avg_cost_idr) OVER () - avg_cost_idr
                ) / NULLIF(
                    MAX(avg_cost_idr) OVER () - MIN(avg_cost_idr) OVER (),
                    0
                ),
                4
            ) AS cost_norm,
            ROUND(
                (
                    damage_free_rate - MIN(damage_free_rate) OVER ()
                ) / NULLIF(
                    MAX(damage_free_rate) OVER () - MIN(damage_free_rate) OVER (),
                    0
                ),
                4
            ) AS damage_free_norm,
            ROUND(AVG(avg_cost_idr) OVER (), 0) AS overall_avg_cost_idr
        FROM courier_metrics
    ),
    scored_couriers AS (
        SELECT *, ROUND(
                (0.45 * sla_norm) + (0.35 * cost_norm) + (0.20 * damage_free_norm), 4
            ) AS final_score
        FROM normalized_scores
    ),
    classified_couriers AS (
        SELECT
            *,
            CASE
                WHEN final_score >= 0.85 THEN 'High Performer'
                WHEN final_score >= 0.62 THEN 'Standard Performer'
                ELSE 'Low Performer'
            END AS performance_tier,
            CASE
                WHEN final_score < 0.62
                AND avg_cost_idr > overall_avg_cost_idr THEN 'Priority Reallocation'
                WHEN final_score < 0.62
                AND avg_cost_idr <= overall_avg_cost_idr THEN 'Phased Reallocation'
                ELSE 'Retained'
            END AS reallocation_decision,
            CASE
                WHEN contract_status = 'Active' THEN 'Active'
                ELSE 'Terminated'
            END AS status_kontrak_id
        FROM scored_couriers
    ),
    hub_benchmarks AS (
        -- Benchmark biaya realistis: rata-rata biaya kurir yang Retained di hub yang sama
        SELECT
            hub_id,
            ROUND(AVG(avg_cost_idr), 0) AS hub_benchmark_cost_idr,
            ROUND(AVG(sla_rate), 4) AS hub_benchmark_sla_rate
        FROM classified_couriers
        WHERE
            reallocation_decision = 'Retained'
        GROUP BY
            hub_id
    )

SELECT
    c.courier_id,
    c.courier_name,
    c.hub_id,
    c.hub_name,
    c.region,
    c.fleet_type,
    c.contract_status,
    c.status_kontrak_id,
    c.tenure_days,
    c.total_shipments,
    c.active_months,
    c.monthly_shipments,
    c.total_cost_idr,
    c.monthly_cost_idr,
    c.avg_cost_idr,
    c.ecod_idr,
    c.sla_rate,
    ROUND(c.sla_rate * 100, 2) AS sla_rate_pct,
    c.damage_free_rate,
    ROUND(c.damage_free_rate * 100, 2) AS damage_free_pct,
    c.avg_delay_hours,
    c.sla_norm,
    c.cost_norm,
    c.damage_free_norm,
    c.final_score,
    c.overall_avg_cost_idr,
    c.performance_tier,
    c.reallocation_decision,
    COALESCE(
        b.hub_benchmark_cost_idr,
        c.overall_avg_cost_idr
    ) AS hub_benchmark_cost_idr,
    COALESCE(
        b.hub_benchmark_sla_rate,
        c.sla_rate
    ) AS hub_benchmark_sla_rate,
    -- Potensi hemat bulanan berbasis selisih tarif vs benchmark hub (hanya untuk kandidat realokasi)
    CASE
        WHEN c.reallocation_decision IN (
            'Priority Reallocation',
            'Phased Reallocation'
        ) THEN ROUND(
            GREATEST(
                0,
                c.avg_cost_idr - COALESCE(
                    b.hub_benchmark_cost_idr,
                    c.overall_avg_cost_idr
                )
            ) * c.monthly_shipments,
            0
        )
        ELSE 0
    END AS total_potential_saving_idr,
    -- Potensi hemat aktif: hanya dari kurir yang kontraknya MASIH AKTIF saat ini
    CASE
        WHEN c.reallocation_decision IN (
            'Priority Reallocation',
            'Phased Reallocation'
        )
        AND c.contract_status = 'Active' THEN ROUND(
            GREATEST(
                0,
                c.avg_cost_idr - COALESCE(
                    b.hub_benchmark_cost_idr,
                    c.overall_avg_cost_idr
                )
            ) * c.monthly_shipments,
            0
        )
        ELSE 0
    END AS actionable_saving_idr
FROM
    classified_couriers AS c
    LEFT JOIN hub_benchmarks AS b ON c.hub_id = b.hub_id;

-- ============================================================================
-- 2. MART HUB OVERVIEW (Untuk Halaman 1 Power BI)
-- ============================================================================
CREATE
OR
REPLACE
TABLE mart.mart_hub_overview AS
WITH
    hub_shipments AS (
        SELECT
            h.hub_id,
            h.hub_name,
            h.region,
            h.target_sla_pct,
            h.monthly_capacity,
            COUNT(f.shipment_id) AS total_shipments,
            ROUND(COUNT(f.shipment_id) / 6.0, 1) AS monthly_shipments,
            SUM(f.shipping_cost_idr) AS total_cost_6m_idr,
            ROUND(
                SUM(f.shipping_cost_idr) / 6.0,
                0
            ) AS monthly_cost_idr,
            ROUND(AVG(f.shipping_cost_idr), 0) AS avg_cost_per_shipment_idr,
            ROUND(
                SUM(f.shipping_cost_idr) * 1.0 / NULLIF(SUM(f.is_on_time), 0),
                0
            ) AS ecod_idr,
            ROUND(AVG(f.is_on_time) * 100, 2) AS sla_rate_pct,
            ROUND(AVG(f.is_damaged) * 100, 2) AS damage_rate_pct
        FROM raw.dim_hubs AS h
            INNER JOIN raw.fact_shipments AS f ON h.hub_id = f.hub_id
        GROUP BY
            h.hub_id,
            h.hub_name,
            h.region,
            h.target_sla_pct,
            h.monthly_capacity
    ),
    hub_scores AS (
        SELECT
            hub_id,
            COUNT(*) AS total_couriers,
            SUM(
                CASE
                    WHEN contract_status = 'Active' THEN 1
                    ELSE 0
                END
            ) AS active_couriers,
            SUM(
                CASE
                    WHEN reallocation_decision <> 'Retained' THEN 1
                    ELSE 0
                END
            ) AS reallocate_candidates,
            SUM(
                CASE
                    WHEN reallocation_decision <> 'Retained'
                    AND contract_status = 'Active' THEN 1
                    ELSE 0
                END
            ) AS active_reallocate_candidates,
            -- Rata-rata skor tertimbang volume agar selaras dengan Halaman 2
            ROUND(
                SUM(final_score * total_shipments) / NULLIF(SUM(total_shipments), 0),
                4
            ) AS hub_efficiency_score,
            SUM(actionable_saving_idr) AS hub_actionable_saving_idr
        FROM mart.mart_courier_scoring
        GROUP BY
            hub_id
    )

SELECT
    s.*,
    sc.total_couriers,
    sc.active_couriers,
    sc.reallocate_candidates,
    sc.active_reallocate_candidates,
    sc.hub_efficiency_score,
    sc.hub_actionable_saving_idr,
    CASE
        WHEN sc.hub_efficiency_score >= 0.78 THEN 'High Efficiency'
        WHEN sc.hub_efficiency_score < 0.62 THEN 'Needs Review'
        ELSE 'Normal Operations'
    END AS hub_status
FROM
    hub_shipments AS s
    INNER JOIN hub_scores AS sc ON s.hub_id = sc.hub_id
ORDER BY sc.hub_efficiency_score DESC;

-- ============================================================================
-- 3. MART HUB MONTHLY TREND (Untuk Line Chart Tren Bulanan Halaman 1)
-- ============================================================================
CREATE
OR
REPLACE
TABLE mart.mart_hub_monthly_trend AS
SELECT
    CAST(
        DATE_TRUNC ('month', f.shipment_date) AS DATE
    ) AS month_date,
    STRFTIME (
        CAST(
            DATE_TRUNC ('month', f.shipment_date) AS DATE
        ),
        '%Y-%m'
    ) AS year_month,
    h.hub_id,
    h.hub_name,
    h.region,
    o.hub_status,
    COUNT(f.shipment_id) AS monthly_shipments,
    SUM(f.shipping_cost_idr) AS monthly_cost_idr,
    ROUND(AVG(f.shipping_cost_idr), 0) AS avg_cost_idr,
    ROUND(
        SUM(f.shipping_cost_idr) * 1.0 / NULLIF(SUM(f.is_on_time), 0),
        0
    ) AS ecod_idr,
    ROUND(AVG(f.is_on_time) * 100, 2) AS sla_rate_pct
FROM raw.fact_shipments AS f
    INNER JOIN raw.dim_hubs AS h ON f.hub_id = h.hub_id
    INNER JOIN mart.mart_hub_overview AS o ON h.hub_id = o.hub_id
GROUP BY
    CAST(
        DATE_TRUNC ('month', f.shipment_date) AS DATE
    ),
    STRFTIME (
        CAST(
            DATE_TRUNC ('month', f.shipment_date) AS DATE
        ),
        '%Y-%m'
    ),
    h.hub_id,
    h.hub_name,
    h.region,
    o.hub_status
ORDER BY month_date, h.hub_id;

-- ============================================================================
-- 4. MART SAVING WATERFALL (Untuk Waterfall Chart Halaman 3 Power BI)
-- ============================================================================
-- Catatan: Native Waterfall Chart di Power BI otomatis menghitung kolom "Total"
-- di akhir jika diberi nilai awal (+) dan potongan penghematan (-).
CREATE
OR
REPLACE
TABLE mart.mart_saving_waterfall AS
SELECT
    1 AS step_order,
    'Current Active Cost' AS step_label,
    ROUND(SUM(monthly_cost_idr), 0) AS amount_idr
FROM mart.mart_courier_scoring
WHERE
    contract_status = 'Active'
UNION ALL
SELECT
    2 AS step_order,
    'Priority Reallocation' AS step_label,
    - ROUND(SUM(actionable_saving_idr), 0) AS amount_idr
FROM mart.mart_courier_scoring
WHERE
    reallocation_decision = 'Priority Reallocation'
    AND contract_status = 'Active'
UNION ALL
SELECT
    3 AS step_order,
    'Phased Reallocation' AS step_label,
    - ROUND(SUM(actionable_saving_idr), 0) AS amount_idr
FROM mart.mart_courier_scoring
WHERE
    reallocation_decision = 'Phased Reallocation'
    AND contract_status = 'Active'
ORDER BY step_order;