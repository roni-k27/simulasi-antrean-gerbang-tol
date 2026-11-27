import os
import numpy as np
import pandas as pd

DAY_NAMES_ID = {
    0: 'Senin',
    1: 'Selasa',
    2: 'Rabu',
    3: 'Kamis',
    4: 'Jumat',
    5: 'Sabtu',
    6: 'Minggu'
}


def read_raw_table(filepath: str) -> pd.DataFrame:
    """Membaca file CSV atau Excel (.xlsx / .xls) secara otomatis."""
    ext = os.path.splitext(filepath)[1].lower()
    if ext in ('.xlsx', '.xls'):
        return pd.read_excel(filepath)
    return pd.read_csv(filepath)


def prepare_dataset(
    df_raw: pd.DataFrame,
    col_arrival: str = 'waktu_kedatangan',
    col_service: str = 'waktu_pelayanan_detik'
) -> pd.DataFrame:
    """
    Menormalkan dataset eksternal apa pun agar siap masuk ke mesin simulasi.
    - Mengonversi kolom kedatangan ke datetime
    - Mengonversi kolom waktu pelayanan ke numerik (detik)
    - Membuat kolom 'hari' dan 'jam' secara otomatis jika belum tersedia
    """
    df = df_raw.copy()

    if col_arrival not in df.columns:
        raise ValueError(f"Kolom waktu kedatangan '{col_arrival}' tidak ditemukan dalam dataset.")
    if col_service not in df.columns:
        raise ValueError(f"Kolom durasi pelayanan '{col_service}' tidak ditemukan dalam dataset.")

    df['waktu_kedatangan'] = pd.to_datetime(df[col_arrival], errors='coerce')
    df['waktu_pelayanan_detik'] = pd.to_numeric(df[col_service], errors='coerce')

    # Hapus baris yang tidak valid dan pastikan durasi minimal 0.1 detik
    df = df.dropna(subset=['waktu_kedatangan', 'waktu_pelayanan_detik']).copy()
    df = df[df['waktu_pelayanan_detik'] > 0].copy()

    if len(df) == 0:
        raise ValueError("Tidak ada baris data yang valid setelah pembersihan format waktu dan durasi.")

    df = df.sort_values('waktu_kedatangan').reset_index(drop=True)

    # Buat kolom 'jam' dan 'hari' otomatis dari timestamp jika tidak ada di dataset user
    if 'jam' not in df.columns:
        df['jam'] = df['waktu_kedatangan'].dt.hour
    else:
        df['jam'] = pd.to_numeric(df['jam'], errors='coerce').fillna(df['waktu_kedatangan'].dt.hour).astype(int)

    if 'hari' not in df.columns:
        df['hari'] = df['waktu_kedatangan'].dt.dayofweek.map(DAY_NAMES_ID)

    return df


def load_data(filepath: str, col_arrival: str = 'waktu_kedatangan', col_service: str = 'waktu_pelayanan_detik') -> pd.DataFrame:
    """Membaca file dataset dan menormalkan kolomnya."""
    raw = read_raw_table(filepath)
    return prepare_dataset(raw, col_arrival=col_arrival, col_service=col_service)


def run_queue_simulation(df: pd.DataFrame, num_lanes: int) -> pd.DataFrame:
    """
    Menjalankan simulasi antrean multi-gardu (FCFS / M/G/c).
    Kendaraan otomatis memilih gardu yang paling cepat selesai melayani.
    """
    n = len(df)
    t0 = df['waktu_kedatangan'].min()
    arrivals = (df['waktu_kedatangan'] - t0).dt.total_seconds().values
    services = df['waktu_pelayanan_detik'].values

    lane_free_time = np.zeros(num_lanes)
    assigned_lane = np.zeros(n, dtype=int)
    waiting_times = np.zeros(n)
    queue_length_at_arrival = np.zeros(n, dtype=int)

    active_departures = []

    for i in range(n):
        arr = arrivals[i]
        srv = services[i]

        active_departures = [d for d in active_departures if d > arr]
        in_system = len(active_departures)
        queue_length_at_arrival[i] = max(0, in_system - num_lanes)

        lane_idx = int(np.argmin(lane_free_time))
        start_srv = max(arr, lane_free_time[lane_idx])
        wait = start_srv - arr
        dep = start_srv + srv

        lane_free_time[lane_idx] = dep
        assigned_lane[i] = lane_idx + 1
        waiting_times[i] = wait
        active_departures.append(dep)

    res = df.copy()
    res['jumlah_gardu'] = num_lanes
    res['gardu_terpilih'] = assigned_lane
    res['waktu_tunggu_detik'] = np.round(waiting_times, 2)
    res['total_waktu_sistem_detik'] = np.round(waiting_times + services, 2)
    res['panjang_antrean_saat_tiba'] = queue_length_at_arrival
    return res


def summarize_scenario(sim_df: pd.DataFrame, num_lanes: int) -> dict:
    """
    Menghitung metrik kinerja utama (KPI) untuk satu skenario jumlah gardu.
    Durasi operasional dihitung adaptif mengikuti rentang waktu dataset yang diunggah.
    """
    t_min = sim_df['waktu_kedatangan'].min()
    t_max = sim_df['waktu_kedatangan'].max()
    span_seconds = (t_max - t_min).total_seconds()
    # Minimal 1 jam (3600 detik) jika dataset sangat singkat, atau bulatkan ke hari penuh jika >= 24 jam
    if span_seconds >= 24 * 3600:
        num_days = max(1, int(np.ceil(span_seconds / (24 * 3600))))
        total_sim_seconds = num_days * 24 * 3600
    else:
        total_sim_seconds = max(3600.0, span_seconds + sim_df['waktu_pelayanan_detik'].iloc[-1])

    total_service_seconds = sim_df['waktu_pelayanan_detik'].sum()
    utilization = min(100.0, (total_service_seconds / (num_lanes * total_sim_seconds)) * 100)

    pct_wait_over_30s = (sim_df['waktu_tunggu_detik'] > 30).mean() * 100
    pct_no_wait = (sim_df['waktu_tunggu_detik'] == 0).mean() * 100

    return {
        'Jumlah Gardu': num_lanes,
        'Total Kendaraan': len(sim_df),
        'Rata-rata Waktu Tunggu (dtk)': round(sim_df['waktu_tunggu_detik'].mean(), 2),
        'Median Waktu Tunggu (dtk)': round(sim_df['waktu_tunggu_detik'].median(), 2),
        'Persentil-95 Waktu Tunggu (dtk)': round(np.percentile(sim_df['waktu_tunggu_detik'], 95), 2),
        'Maksimum Waktu Tunggu (dtk)': round(sim_df['waktu_tunggu_detik'].max(), 2),
        'Maksimum Panjang Antrean': int(sim_df['panjang_antrean_saat_tiba'].max()),
        'Tanpa Antre (%)': round(pct_no_wait, 2),
        'Tunggu > 30 Detik (%)': round(pct_wait_over_30s, 2),
        'Utilisasi Gardu (%)': round(utilization, 2)
    }
