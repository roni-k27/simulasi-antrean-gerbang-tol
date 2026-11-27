import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


def set_plot_style():
    plt.rcParams['figure.dpi'] = 150
    plt.rcParams['figure.facecolor'] = '#13161C'
    plt.rcParams['axes.facecolor'] = '#191D26'
    plt.rcParams['axes.edgecolor'] = '#2B313F'
    plt.rcParams['axes.labelcolor'] = '#CBD5E1'
    plt.rcParams['xtick.color'] = '#94A3B8'
    plt.rcParams['ytick.color'] = '#94A3B8'
    plt.rcParams['text.color'] = '#F8FAFC'
    plt.rcParams['axes.grid'] = True
    plt.rcParams['grid.color'] = '#282E3B'
    plt.rcParams['grid.linestyle'] = '--'
    plt.rcParams['grid.alpha'] = 0.6
    plt.rcParams['axes.spines.top'] = False
    plt.rcParams['axes.spines.right'] = False
    plt.rcParams['font.family'] = 'sans-serif'


def plot_hourly_traffic_pattern(df: pd.DataFrame, save_path: str):
    """Plot pola rata-rata volume kedatangan kendaraan per jam (adaptif terhadap tipe hari yang ada)."""
    set_plot_style()
    df = df.copy()
    df['tanggal_only'] = df['waktu_kedatangan'].dt.date
    df['tipe_hari'] = np.where(
        df['hari'].isin(['Sabtu', 'Minggu']),
        'Akhir Pekan (Sabtu–Minggu)',
        'Hari Kerja (Senin–Jumat)'
    )

    hourly = df.groupby(['tipe_hari', 'tanggal_only', 'jam']).size().reset_index(name='jumlah_kendaraan')
    avg_hourly = hourly.groupby(['tipe_hari', 'jam'])['jumlah_kendaraan'].mean().unstack(0)
    avg_hourly = avg_hourly.reindex(range(0, 24), fill_value=0)

    fig, ax = plt.subplots(figsize=(10.5, 5.2))
    x = avg_hourly.index

    if 'Hari Kerja (Senin–Jumat)' in avg_hourly.columns:
        y_work = avg_hourly['Hari Kerja (Senin–Jumat)']
        ax.plot(x, y_work, marker='o', markersize=5.5, linewidth=2.4, color='#F59E0B', label='Hari Kerja (Senin–Jumat)')
        ax.fill_between(x, y_work, color='#F59E0B', alpha=0.10)

    if 'Akhir Pekan (Sabtu–Minggu)' in avg_hourly.columns:
        y_wknd = avg_hourly['Akhir Pekan (Sabtu–Minggu)']
        ax.plot(x, y_wknd, marker='s', markersize=5, linewidth=2.4, color='#38BDF8', label='Akhir Pekan (Sabtu–Minggu)')
        ax.fill_between(x, y_wknd, color='#38BDF8', alpha=0.08)

    ax.axvspan(7, 9, color='#F59E0B', alpha=0.12, label='Rush Hour Pagi (07:00–09:00)')
    ax.axvspan(17, 19, color='#F43F5E', alpha=0.12, label='Rush Hour Sore (17:00–19:00)')

    ax.set_title('Pola Volume Kedatangan Kendaraan per Jam', fontsize=13, fontweight='bold', pad=14, color='#F8FAFC')
    ax.set_xlabel('Jam Operasional (00:00 – 23:00 WIB)', fontsize=10.5, labelpad=8)
    ax.set_ylabel('Rata-Rata Kendaraan / Jam', fontsize=10.5, labelpad=8)
    ax.set_xticks(range(0, 24))
    ax.set_xlim(-0.5, 23.5)

    leg = ax.legend(frameon=True, facecolor='#13161C', edgecolor='#2B313F', fontsize=9.5, loc='upper left')
    for text in leg.get_texts():
        text.set_color('#E2E8F0')

    plt.tight_layout()
    plt.savefig(save_path, facecolor=fig.get_facecolor())
    plt.close()


def plot_scenario_comparison(summary_df: pd.DataFrame, save_path: str, sla_mean: float = 15.0, best_lanes: int = None):
    """Plot perbandingan waktu tunggu rata-rata, P95, dan utilisasi antar skenario jumlah gardu."""
    set_plot_style()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5.2))

    lanes = summary_df['Jumlah Gardu'].astype(str) + ' Gardu'
    x = np.arange(len(lanes))
    width = 0.36

    rects1 = ax1.bar(x - width/2, summary_df['Rata-rata Waktu Tunggu (dtk)'], width, label='Rata-Rata Tunggu', color='#38BDF8', edgecolor='none')
    rects2 = ax1.bar(x + width/2, summary_df['Persentil-95 Waktu Tunggu (dtk)'], width, label='Persentil-95 (P95)', color='#F59E0B', edgecolor='none')

    ax1.axhline(sla_mean, color='#10B981', linestyle='--', linewidth=1.3, label=f'Batas SLA Maks ({sla_mean:g} dtk)')
    ax1.set_title('Waktu Tunggu per Konfigurasi Gardu', fontsize=12, fontweight='bold', pad=12)
    ax1.set_ylabel('Waktu Tunggu (Detik)', fontsize=10)
    ax1.set_xticks(x)
    ax1.set_xticklabels(lanes)
    ax1.set_ylim(0, max(sla_mean * 1.25, summary_df['Persentil-95 Waktu Tunggu (dtk)'].max() * 1.25))

    leg1 = ax1.legend(frameon=True, facecolor='#13161C', edgecolor='#2B313F', fontsize=9)
    for text in leg1.get_texts():
        text.set_color('#E2E8F0')

    for rect in rects1:
        h = rect.get_height()
        ax1.annotate(f'{h:.2f}s', xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 4),
                     textcoords='offset points', ha='center', va='bottom', fontsize=8.5, color='#BAE6FD', fontweight='bold')
    for rect in rects2:
        h = rect.get_height()
        ax1.annotate(f'{h:.2f}s', xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 4),
                     textcoords='offset points', ha='center', va='bottom', fontsize=8.5, color='#FDE68A', fontweight='bold')

    colors_util = [
        '#10B981' if (best_lanes is not None and g == best_lanes) else '#334155'
        for g in summary_df['Jumlah Gardu']
    ]
    bars = ax2.bar(lanes, summary_df['Utilisasi Gardu (%)'], color=colors_util, width=0.48)
    ax2.set_title('Tingkat Utilisasi Rata-Rata Gardu', fontsize=12, fontweight='bold', pad=12)
    ax2.set_ylabel('Utilisasi (%)', fontsize=10)
    ax2.set_ylim(0, max(10, summary_df['Utilisasi Gardu (%)'].max() * 1.25))

    for idx, bar in enumerate(bars):
        h = bar.get_height()
        g_val = summary_df['Jumlah Gardu'].iloc[idx]
        txt_col = '#6EE7B7' if (best_lanes is not None and g_val == best_lanes) else '#CBD5E1'
        ax2.annotate(f'{h:.1f}%', xy=(bar.get_x() + bar.get_width()/2, h), xytext=(0, 4),
                     textcoords='offset points', ha='center', va='bottom', fontsize=9.5, color=txt_col, fontweight='bold')

    plt.tight_layout()
    plt.savefig(save_path, facecolor=fig.get_facecolor())
    plt.close()


def plot_daily_waiting_heatmap(sim_df: pd.DataFrame, num_lanes: int, save_path: str):
    """Heatmap rata-rata waktu tunggu berdasarkan Hari dan Jam untuk skenario gardu terpilih."""
    set_plot_style()
    day_order = ['Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu', 'Minggu']
    pivot = sim_df.pivot_table(index='hari', columns='jam', values='waktu_tunggu_detik', aggfunc='mean')
    pivot = pivot.reindex(index=day_order, columns=range(24)).fillna(0.0)

    fig, ax = plt.subplots(figsize=(12, 4.9))
    im = ax.imshow(pivot.values, aspect='auto', cmap='inferno')

    ax.set_xticks(np.arange(24))
    ax.set_xticklabels([f'{h:02d}' for h in range(24)])
    ax.set_yticks(np.arange(len(day_order)))
    ax.set_yticklabels(day_order)

    ax.set_xlabel('Jam Operasional (00 – 23 WIB)', fontsize=10.5, labelpad=8)
    ax.set_ylabel('Hari', fontsize=10.5, labelpad=8)
    ax.set_title(f'Heatmap Rata-Rata Waktu Tunggu (Detik) — Konfigurasi {num_lanes} Gardu Tol', fontsize=13, fontweight='bold', pad=14)

    cbar = plt.colorbar(im, ax=ax, pad=0.02)
    cbar.set_label('Rata-Rata Waktu Tunggu (detik)', fontsize=9.5, color='#CBD5E1')
    cbar.ax.yaxis.set_tick_params(color='#94A3B8')
    plt.setp(plt.getp(cbar.ax.axes, 'yticklabels'), color='#94A3B8')

    plt.tight_layout()
    plt.savefig(save_path, facecolor=fig.get_facecolor())
    plt.close()
