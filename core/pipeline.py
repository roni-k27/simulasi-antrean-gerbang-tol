import os
import pandas as pd
from core.simulation import load_data, run_queue_simulation, summarize_scenario
from core.visualization import (
    plot_hourly_traffic_pattern,
    plot_scenario_comparison,
    plot_daily_waiting_heatmap
)


def execute_full_simulation(
    base_dir: str,
    data_path: str = None,
    col_arrival: str = 'waktu_kedatangan',
    col_service: str = 'waktu_pelayanan_detik',
    scenarios=(2, 3, 4, 5, 6),
    sla_mean: float = 15.0,
    sla_p95: float = 30.0,
    verbose: bool = True
):
    """Menjalankan seluruh pipeline simulasi dari pembacaan dataset hingga ekspor output."""
    if data_path is None:
        data_path = os.path.join(base_dir, 'data', 'dataset_gerbang_tol_7hari.csv')

    output_dir = os.path.join(base_dir, 'output')
    fig_dir = os.path.join(output_dir, 'figures')
    os.makedirs(fig_dir, exist_ok=True)

    if verbose:
        print("=== SIMULASI ANTREAN GERBANG TOL ===")

    df = load_data(data_path, col_arrival=col_arrival, col_service=col_service)
    if verbose:
        print(f"Dataset dimuat: {len(df):,} transaksi kendaraan.\n")

    plot_hourly_traffic_pattern(df, os.path.join(fig_dir, '01_pola_kedatangan_per_jam.png'))

    summaries = []
    sim_results = {}

    for lanes in scenarios:
        if verbose:
            print(f"Menjalankan simulasi untuk konfigurasi {lanes} gardu...")
        sim_df = run_queue_simulation(df, num_lanes=lanes)
        sim_results[lanes] = sim_df
        summaries.append(summarize_scenario(sim_df, num_lanes=lanes))

    summary_df = pd.DataFrame(summaries)
    summary_path = os.path.join(output_dir, 'ringkasan_skenario_gardu.csv')
    summary_df.to_csv(summary_path, index=False)

    optimal = summary_df[
        (summary_df['Rata-rata Waktu Tunggu (dtk)'] <= sla_mean) &
        (summary_df['Persentil-95 Waktu Tunggu (dtk)'] <= sla_p95)
    ]
    best_lanes = int(optimal.iloc[0]['Jumlah Gardu']) if not optimal.empty else int(summary_df.iloc[-1]['Jumlah Gardu'])

    if verbose:
        print("\n=== HASIL EVALUASI SKENARIO JUMLAH GARDU ===")
        print(summary_df.to_string(index=False))
        print(f"\nRekomendasi Konfigurasi Optimal: {best_lanes} Gardu Tol")

    detail_path = os.path.join(output_dir, 'detail_simulasi_optimal.csv')
    sim_results[best_lanes].to_csv(detail_path, index=False)

    plot_scenario_comparison(
        summary_df,
        os.path.join(fig_dir, '02_perbandingan_skenario_gardu.png'),
        sla_mean=sla_mean,
        best_lanes=best_lanes
    )
    plot_daily_waiting_heatmap(
        sim_results[best_lanes],
        best_lanes,
        os.path.join(fig_dir, '03_heatmap_waktu_tunggu_optimal.png')
    )

    if verbose:
        print(f"\nSeluruh output tabel & grafik berhasil disimpan di folder '{output_dir}/'.")

    return df, summary_df, best_lanes
