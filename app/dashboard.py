import os
import shutil
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import customtkinter as ctk
from PIL import Image
import pandas as pd

from app.theme import (
    BG_MAIN, BG_SIDEBAR, BG_CARD, BG_CARD_ALT, BORDER_SUBTLE,
    ACCENT_GOLD, ACCENT_GOLD_HOVER, ACCENT_EMERALD, ACCENT_SKY, ACCENT_ROSE,
    TEXT_PRIMARY, TEXT_SECONDARY, FONT_FAMILY
)
from core.simulation import read_raw_table, load_data, run_queue_simulation, summarize_scenario
from core.pipeline import execute_full_simulation

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")


class TollGateDashboardApp(ctk.CTk):
    def __init__(self, base_dir: str):
        super().__init__()
        self.base_dir = base_dir
        os.chdir(self.base_dir)

        self.title("TollOps Studio — Simulator & Analisis Antrean Gerbang Tol")
        self.geometry("1320x820")
        self.minsize(1140, 740)
        self.configure(fg_color=BG_MAIN)

        # State Dataset & Parameter Tool
        self.current_data_path = os.path.join(self.base_dir, "data", "dataset_gerbang_tol_7hari.csv")
        self.col_arrival = "waktu_kedatangan"
        self.col_service = "waktu_pelayanan_detik"
        self.min_lanes = 2
        self.max_lanes = 6
        self.sla_mean = 15.0
        self.sla_p95 = 30.0

        self.df_raw = None
        self.summary_df = None
        self.best_lanes = 2
        self.active_page = "dataset"
        self.nav_buttons = {}

        # Variabel form pada halaman Impor Dataset
        self.var_file_path = tk.StringVar(value=self.current_data_path)
        self.var_col_arr = tk.StringVar(value=self.col_arrival)
        self.var_col_srv = tk.StringVar(value=self.col_service)
        self.var_min_lane = tk.StringVar(value=str(self.min_lanes))
        self.var_max_lane = tk.StringVar(value=str(self.max_lanes))
        self.var_sla_mean = tk.StringVar(value=str(self.sla_mean))
        self.var_sla_p95 = tk.StringVar(value=str(self.sla_p95))

        self._setup_styles()
        self._build_layout()
        self._load_initial_data()

    def _setup_styles(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Modern.Treeview",
            background=BG_CARD,
            foreground=TEXT_PRIMARY,
            fieldbackground=BG_CARD,
            borderwidth=0,
            rowheight=38,
            font=(FONT_FAMILY, 10)
        )
        style.configure(
            "Modern.Treeview.Heading",
            background="#1F2633",
            foreground=ACCENT_GOLD,
            borderwidth=0,
            relief="flat",
            font=(FONT_FAMILY, 10, "bold")
        )
        style.map(
            "Modern.Treeview",
            background=[("selected", "#273142")],
            foreground=[("selected", ACCENT_GOLD)]
        )

    def _build_layout(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # ================= SIDEBAR =================
        self.sidebar = ctk.CTkFrame(
            self, width=265, corner_radius=0,
            fg_color=BG_SIDEBAR, border_width=1, border_color=BORDER_SUBTLE
        )
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)

        brand_frame = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        brand_frame.pack(fill="x", padx=22, pady=(26, 18))

        ctk.CTkLabel(
            brand_frame, text="QUEUE SIMULATION TOOL",
            font=(FONT_FAMILY, 10, "bold"), text_color=ACCENT_GOLD
        ).pack(anchor="w")

        ctk.CTkLabel(
            brand_frame, text="TollOps Studio",
            font=(FONT_FAMILY, 21, "bold"), text_color=TEXT_PRIMARY
        ).pack(anchor="w", pady=(2, 0))

        ctk.CTkLabel(
            brand_frame, text="Multi-Server M/G/c Analyzer",
            font=(FONT_FAMILY, 12), text_color=TEXT_SECONDARY
        ).pack(anchor="w")

        ctk.CTkFrame(self.sidebar, height=1, fg_color=BORDER_SUBTLE).pack(fill="x", padx=20, pady=(0, 16))

        nav_items = [
            ("dataset", "1. Impor & Setup Dataset"),
            ("overview", "2. Ringkasan & Skenario"),
            ("traffic", "3. Pola Kedatangan Jam"),
            ("comparison", "4. Komparasi Gardu"),
            ("heatmap", "5. Heatmap Kepadatan"),
            ("simulator", "6. Uji Skenario Custom")
        ]

        for key, label in nav_items:
            btn = ctk.CTkButton(
                self.sidebar,
                text=f"  {label}",
                anchor="w",
                height=40,
                corner_radius=8,
                font=(FONT_FAMILY, 13, "bold"),
                fg_color="transparent",
                text_color=TEXT_SECONDARY,
                hover_color=BG_CARD_ALT,
                command=lambda k=key: self.switch_page(k)
            )
            btn.pack(fill="x", padx=16, pady=3)
            self.nav_buttons[key] = btn

        # Panel Dataset Aktif & Ekspor di Bawah Sidebar
        bottom_panel = ctk.CTkFrame(
            self.sidebar, fg_color=BG_CARD, corner_radius=12,
            border_width=1, border_color=BORDER_SUBTLE
        )
        bottom_panel.pack(side="bottom", fill="x", padx=16, pady=20)

        ctk.CTkLabel(
            bottom_panel, text="DATASET AKTIF SAAT INI",
            font=(FONT_FAMILY, 9, "bold"), text_color=TEXT_SECONDARY
        ).pack(anchor="w", padx=14, pady=(12, 2))

        self.active_file_lbl = ctk.CTkLabel(
            bottom_panel, text="dataset_gerbang_tol_7hari.csv",
            font=(FONT_FAMILY, 11, "bold"), text_color=ACCENT_SKY,
            wraplength=200, justify="left"
        )
        self.active_file_lbl.pack(anchor="w", padx=14, pady=(0, 6))

        self.status_lbl = ctk.CTkLabel(
            bottom_panel, text="Status: Siap digunakan",
            font=(FONT_FAMILY, 11), text_color=ACCENT_EMERALD
        )
        self.status_lbl.pack(anchor="w", padx=14, pady=(0, 10))

        self.btn_export = ctk.CTkButton(
            bottom_panel,
            text="Ekspor Hasil Simulasi...",
            height=36,
            corner_radius=8,
            font=(FONT_FAMILY, 12, "bold"),
            fg_color=BG_CARD_ALT,
            hover_color="#2A3344",
            border_width=1,
            border_color=BORDER_SUBTLE,
            text_color=TEXT_PRIMARY,
            command=self._export_results
        )
        self.btn_export.pack(fill="x", padx=14, pady=(0, 14))

        # ================= MAIN AREA =================
        self.main_container = ctk.CTkFrame(self, fg_color=BG_MAIN, corner_radius=0)
        self.main_container.grid(row=0, column=1, sticky="nsew", padx=28, pady=24)
        self.main_container.grid_columnconfigure(0, weight=1)
        self.main_container.grid_rowconfigure(1, weight=1)

        self.header_frame = ctk.CTkFrame(self.main_container, fg_color="transparent")
        self.header_frame.grid(row=0, column=0, sticky="ew", pady=(0, 18))

        self.page_title = ctk.CTkLabel(
            self.header_frame,
            text="Impor Dataset & Konfigurasi Simulasi",
            font=(FONT_FAMILY, 22, "bold"),
            text_color=TEXT_PRIMARY
        )
        self.page_title.pack(side="left")

        self.sla_badge = ctk.CTkLabel(
            self.header_frame,
            text="Target SLA: Tunggu <= 15 dtk  |  P95 <= 30 dtk",
            font=(FONT_FAMILY, 11, "bold"),
            text_color=ACCENT_SKY,
            fg_color=BG_CARD,
            corner_radius=8,
            padx=14,
            pady=6
        )
        self.sla_badge.pack(side="right")

        self.content_area = ctk.CTkFrame(self.main_container, fg_color="transparent")
        self.content_area.grid(row=1, column=0, sticky="nsew")

    def _load_initial_data(self):
        csv_summary = os.path.join(self.base_dir, "output", "ringkasan_skenario_gardu.csv")
        if os.path.exists(self.current_data_path):
            try:
                self.df_raw = load_data(self.current_data_path, self.col_arrival, self.col_service)
            except Exception:
                pass

        if os.path.exists(csv_summary) and self.df_raw is not None:
            self.summary_df = pd.read_csv(csv_summary)
            optimal = self.summary_df[
                (self.summary_df['Rata-rata Waktu Tunggu (dtk)'] <= self.sla_mean) &
                (self.summary_df['Persentil-95 Waktu Tunggu (dtk)'] <= self.sla_p95)
            ]
            self.best_lanes = int(optimal.iloc[0]['Jumlah Gardu']) if not optimal.empty else int(self.summary_df.iloc[-1]['Jumlah Gardu'])
            self.switch_page("overview")
        else:
            self.switch_page("dataset")

    def switch_page(self, page_key):
        self.active_page = page_key

        for key, btn in self.nav_buttons.items():
            if key == page_key:
                btn.configure(fg_color=BG_CARD_ALT, text_color=ACCENT_GOLD)
            else:
                btn.configure(fg_color="transparent", text_color=TEXT_SECONDARY)

        for widget in self.content_area.winfo_children():
            widget.destroy()

        titles = {
            "dataset": "Impor Dataset & Konfigurasi Simulasi",
            "overview": "Ringkasan Evaluasi & Matriks Skenario",
            "traffic": "Analisis Pola Kedatangan Kendaraan per Jam",
            "comparison": "Perbandingan Waktu Tunggu & Utilisasi Gardu",
            "heatmap": f"Distribusi Kepadatan Waktu Tunggu ({self.best_lanes} Gardu Optimal)",
            "simulator": "Simulator Interaktif Jumlah Gardu"
        }
        self.page_title.configure(text=titles.get(page_key, ""))

        if page_key == "dataset":
            self._render_dataset_page()
        elif page_key == "overview":
            self._render_overview_page()
        elif page_key == "traffic":
            self._render_image_page(
                os.path.join(self.base_dir, "output", "figures", "01_pola_kedatangan_per_jam.png"),
                "Grafik menampilkan rata-rata kedatangan per jam berdasarkan rentang tanggal pada dataset aktif."
            )
        elif page_key == "comparison":
            self._render_image_page(
                os.path.join(self.base_dir, "output", "figures", "02_perbandingan_skenario_gardu.png"),
                f"Perbandingan waktu tunggu rata-rata, Persentil-95, dan utilisasi loket terhadap batas SLA ({self.sla_mean:g} detik)."
            )
        elif page_key == "heatmap":
            heatmap_path = os.path.join(self.base_dir, "output", "figures", "03_heatmap_waktu_tunggu_optimal.png")
            if not os.path.exists(heatmap_path):
                heatmap_path = os.path.join(self.base_dir, "output", "figures", "03_heatmap_waktu_tunggu_2_gardu.png")
            self._render_image_page(
                heatmap_path,
                "Area berwarna terang menandakan jam dan hari dengan akumulasi waktu tunggu tertinggi pada konfigurasi gardu optimal."
            )
        elif page_key == "simulator":
            self._render_custom_simulator_page()

    # ================= HALAMAN 1: IMPOR & SETUP DATASET =================
    def _render_dataset_page(self):
        # Card 1: Pilih File & Pemetaan Kolom
        top_card = ctk.CTkFrame(
            self.content_area, fg_color=BG_CARD, corner_radius=12,
            border_width=1, border_color=BORDER_SUBTLE
        )
        top_card.pack(fill="x", pady=(0, 16))

        # Baris File Picker
        file_row = ctk.CTkFrame(top_card, fg_color="transparent")
        file_row.pack(fill="x", padx=22, pady=(20, 14))

        ctk.CTkLabel(
            file_row, text="File Dataset (CSV / Excel):",
            font=(FONT_FAMILY, 13, "bold"), text_color=TEXT_PRIMARY
        ).pack(side="left", padx=(0, 12))

        entry_path = ctk.CTkEntry(
            file_row, textvariable=self.var_file_path,
            height=38, fg_color=BG_CARD_ALT, border_color=BORDER_SUBTLE,
            text_color=TEXT_PRIMARY, font=(FONT_FAMILY, 12)
        )
        entry_path.pack(side="left", fill="x", expand=True, padx=(0, 12))

        ctk.CTkButton(
            file_row, text="Pilih File Dataset...", width=150, height=38,
            font=(FONT_FAMILY, 12, "bold"), fg_color=ACCENT_SKY,
            hover_color="#0284C7", text_color=BG_MAIN,
            command=self._browse_dataset_file
        ).pack(side="right")

        # Baris Mapping Kolom & Parameter Simulasi
        grid_cfg = ctk.CTkFrame(top_card, fg_color="transparent")
        grid_cfg.pack(fill="x", padx=22, pady=(4, 20))
        for c in range(4):
            grid_cfg.grid_columnconfigure(c, weight=1)

        # Kolom 0: Waktu Kedatangan
        ctk.CTkLabel(grid_cfg, text="Kolom Waktu Kedatangan", font=(FONT_FAMILY, 11, "bold"), text_color=TEXT_SECONDARY).grid(row=0, column=0, sticky="w", padx=(0, 8))
        self.combo_arr = ctk.CTkComboBox(
            grid_cfg, variable=self.var_col_arr, values=[self.col_arrival],
            height=36, fg_color=BG_CARD_ALT, border_color=BORDER_SUBTLE, button_color="#2D3748"
        )
        self.combo_arr.grid(row=1, column=0, sticky="ew", padx=(0, 8), pady=(4, 0))

        # Kolom 1: Durasi Pelayanan
        ctk.CTkLabel(grid_cfg, text="Kolom Durasi Pelayanan (dtk)", font=(FONT_FAMILY, 11, "bold"), text_color=TEXT_SECONDARY).grid(row=0, column=1, sticky="w", padx=8)
        self.combo_srv = ctk.CTkComboBox(
            grid_cfg, variable=self.var_col_srv, values=[self.col_service],
            height=36, fg_color=BG_CARD_ALT, border_color=BORDER_SUBTLE, button_color="#2D3748"
        )
        self.combo_srv.grid(row=1, column=1, sticky="ew", padx=8, pady=(4, 0))

        # Kolom 2: Rentang Jumlah Gardu (Min - Max)
        ctk.CTkLabel(grid_cfg, text="Rentang Uji Gardu (Min – Maks)", font=(FONT_FAMILY, 11, "bold"), text_color=TEXT_SECONDARY).grid(row=0, column=2, sticky="w", padx=8)
        lane_box = ctk.CTkFrame(grid_cfg, fg_color="transparent")
        lane_box.grid(row=1, column=2, sticky="ew", padx=8, pady=(4, 0))
        ctk.CTkEntry(lane_box, textvariable=self.var_min_lane, width=65, height=36, justify="center", fg_color=BG_CARD_ALT, border_color=BORDER_SUBTLE).pack(side="left")
        ctk.CTkLabel(lane_box, text=" s.d. ", text_color=TEXT_SECONDARY).pack(side="left", padx=4)
        ctk.CTkEntry(lane_box, textvariable=self.var_max_lane, width=65, height=36, justify="center", fg_color=BG_CARD_ALT, border_color=BORDER_SUBTLE).pack(side="left")

        # Kolom 3: Target SLA (Mean & P95)
        ctk.CTkLabel(grid_cfg, text="Target SLA Tunggu (Rata2 / P95)", font=(FONT_FAMILY, 11, "bold"), text_color=TEXT_SECONDARY).grid(row=0, column=3, sticky="w", padx=(8, 0))
        sla_box = ctk.CTkFrame(grid_cfg, fg_color="transparent")
        sla_box.grid(row=1, column=3, sticky="ew", padx=(8, 0), pady=(4, 0))
        ctk.CTkEntry(sla_box, textvariable=self.var_sla_mean, width=65, height=36, justify="center", fg_color=BG_CARD_ALT, border_color=BORDER_SUBTLE).pack(side="left")
        ctk.CTkLabel(sla_box, text=" / ", text_color=TEXT_SECONDARY).pack(side="left", padx=4)
        ctk.CTkEntry(sla_box, textvariable=self.var_sla_p95, width=65, height=36, justify="center", fg_color=BG_CARD_ALT, border_color=BORDER_SUBTLE).pack(side="left")

        # Card 2: Pratinjau Data & Tombol Eksekusi
        preview_card = ctk.CTkFrame(
            self.content_area, fg_color=BG_CARD, corner_radius=12,
            border_width=1, border_color=BORDER_SUBTLE
        )
        preview_card.pack(fill="both", expand=True)

        prev_header = ctk.CTkFrame(preview_card, fg_color="transparent")
        prev_header.pack(fill="x", padx=22, pady=(16, 10))

        self.preview_info_lbl = ctk.CTkLabel(
            prev_header, text="Pratinjau 15 Baris Pertama Dataset",
            font=(FONT_FAMILY, 14, "bold"), text_color=TEXT_PRIMARY
        )
        self.preview_info_lbl.pack(side="left")

        self.btn_run_tool = ctk.CTkButton(
            prev_header,
            text="Jalankan Analisis & Simulasi Sekarang",
            height=40,
            corner_radius=8,
            font=(FONT_FAMILY, 13, "bold"),
            fg_color=ACCENT_GOLD,
            hover_color=ACCENT_GOLD_HOVER,
            text_color=BG_MAIN,
            command=self._trigger_custom_dataset_run
        )
        self.btn_run_tool.pack(side="right")

        self.preview_table_wrap = tk.Frame(preview_card, bg=BG_CARD)
        self.preview_table_wrap.pack(fill="both", expand=True, padx=22, pady=(0, 18))

        self._inspect_and_preview_file(self.var_file_path.get())

    def _browse_dataset_file(self):
        filepath = filedialog.askopenfilename(
            title="Pilih Dataset Transaksi (CSV atau Excel)",
            filetypes=[
                ("Dataset Files", "*.csv *.xlsx *.xls"),
                ("CSV Files", "*.csv"),
                ("Excel Files", "*.xlsx *.xls")
            ]
        )
        if filepath:
            self.var_file_path.set(filepath)
            self._inspect_and_preview_file(filepath)

    def _inspect_and_preview_file(self, filepath):
        for w in self.preview_table_wrap.winfo_children():
            w.destroy()

        if not os.path.exists(filepath):
            ctk.CTkLabel(self.preview_table_wrap, text="File tidak ditemukan.", text_color=ACCENT_ROSE).pack(pady=30)
            return

        try:
            df_head = read_raw_table(filepath)
            cols = list(df_head.columns)

            self.combo_arr.configure(values=cols)
            self.combo_srv.configure(values=cols)

            # Deteksi otomatis nama kolom yang mirip
            for c in cols:
                cl = c.lower()
                if any(k in cl for k in ['datang', 'arrival', 'timestamp', 'waktu_masuk', 'time']):
                    self.var_col_arr.set(c)
                    break
            for c in cols:
                cl = c.lower()
                if any(k in cl for k in ['pelayanan', 'service', 'durasi', 'duration', 'lama']):
                    self.var_col_srv.set(c)
                    break

            self.preview_info_lbl.configure(
                text=f"Pratinjau Dataset ({len(df_head):,} baris | {len(cols)} kolom)".replace(",", ".")
            )

            tree = ttk.Treeview(self.preview_table_wrap, columns=cols, show="headings", style="Modern.Treeview")
            for c in cols:
                tree.heading(c, text=c)
                tree.column(c, anchor="center", width=145, minwidth=100)

            for _, row in df_head.head(15).iterrows():
                tree.insert("", "end", values=[str(v) for v in row.values])

            scroll_x = ttk.Scrollbar(self.preview_table_wrap, orient="horizontal", command=tree.xview)
            tree.configure(xscrollcommand=scroll_x.set)
            tree.pack(fill="both", expand=True)
            scroll_x.pack(fill="x", pady=(6, 0))

        except Exception as e:
            ctk.CTkLabel(self.preview_table_wrap, text=f"Gagal membaca pratinjau file: {e}", text_color=ACCENT_ROSE).pack(pady=30)

    def _trigger_custom_dataset_run(self):
        filepath = self.var_file_path.get().strip()
        if not os.path.exists(filepath):
            messagebox.showerror("File Tidak Ditemukan", "Pastikan file dataset yang dipilih valid.")
            return

        try:
            min_l = int(self.var_min_lane.get())
            max_l = int(self.var_max_lane.get())
            sla_m = float(self.var_sla_mean.get())
            sla_p = float(self.var_sla_p95.get())
            if min_l < 1 or max_l < min_l or max_l > 30:
                raise ValueError("Rentang gardu harus antara 1 sampai 30 (Min <= Maks).")
        except ValueError as e:
            messagebox.showerror("Parameter Tidak Valid", f"Periksa angka parameter simulasi:\n{e}")
            return

        self.current_data_path = filepath
        self.col_arrival = self.var_col_arr.get().strip()
        self.col_service = self.var_col_srv.get().strip()
        self.min_lanes = min_l
        self.max_lanes = max_l
        self.sla_mean = sla_m
        self.sla_p95 = sla_p

        self.sla_badge.configure(text=f"Target SLA: Tunggu <= {sla_m:g} dtk  |  P95 <= {sla_p:g} dtk")
        self.active_file_lbl.configure(text=os.path.basename(filepath))
        self.btn_run_tool.configure(state="disabled", text="Memproses Dataset...")
        self.status_lbl.configure(text="Status: Menjalankan simulasi...", text_color=ACCENT_GOLD)

        scenarios = tuple(range(min_l, max_l + 1))

        def worker():
            try:
                df_clean, summary_df, best_lanes = execute_full_simulation(
                    base_dir=self.base_dir,
                    data_path=filepath,
                    col_arrival=self.col_arrival,
                    col_service=self.col_service,
                    scenarios=scenarios,
                    sla_mean=self.sla_mean,
                    sla_p95=self.sla_p95,
                    verbose=False
                )
                self.df_raw = df_clean
                self.summary_df = summary_df
                self.best_lanes = best_lanes
                self.after(0, self._on_simulation_complete, True, "")
            except Exception as e:
                self.after(0, self._on_simulation_complete, False, str(e))

        threading.Thread(target=worker, daemon=True).start()

    def _on_simulation_complete(self, success, err_msg):
        if hasattr(self, "btn_run_tool") and self.btn_run_tool.winfo_exists():
            self.btn_run_tool.configure(state="normal", text="Jalankan Analisis & Simulasi Sekarang")

        if success:
            self.status_lbl.configure(text="Status: Analisis selesai", text_color=ACCENT_EMERALD)
            self.switch_page("overview")
        else:
            self.status_lbl.configure(text="Status: Gagal memproses", text_color=ACCENT_ROSE)
            messagebox.showerror("Gagal Memproses Dataset", f"Terjadi kesalahan saat memproses dataset:\n\n{err_msg}")

    # ================= HALAMAN 2: RINGKASAN & SKENARIO =================
    def _create_kpi_card(self, parent, col, title, value, subtitle, accent_color):
        card = ctk.CTkFrame(
            parent, fg_color=BG_CARD, corner_radius=12,
            border_width=1, border_color=BORDER_SUBTLE
        )
        card.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 8, 0 if col == 3 else 8))

        ctk.CTkLabel(card, text=title.upper(), font=(FONT_FAMILY, 10, "bold"), text_color=TEXT_SECONDARY).pack(anchor="w", padx=18, pady=(16, 4))
        ctk.CTkLabel(card, text=value, font=(FONT_FAMILY, 24, "bold"), text_color=accent_color).pack(anchor="w", padx=18, pady=2)
        ctk.CTkLabel(card, text=subtitle, font=(FONT_FAMILY, 11), text_color=TEXT_SECONDARY).pack(anchor="w", padx=18, pady=(2, 16))

    def _render_overview_page(self):
        if self.summary_df is None or self.summary_df.empty:
            ctk.CTkLabel(self.content_area, text="Belum ada hasil simulasi. Silakan impor dataset terlebih dahulu.", font=(FONT_FAMILY, 14)).pack(pady=40)
            return

        df = self.summary_df.copy()
        best_row = df[df['Jumlah Gardu'] == self.best_lanes].iloc[0]

        kpi_grid = ctk.CTkFrame(self.content_area, fg_color="transparent")
        kpi_grid.pack(fill="x", pady=(0, 18))
        for i in range(4):
            kpi_grid.grid_columnconfigure(i, weight=1)

        total_veh = f"{int(best_row['Total Kendaraan']):,}".replace(",", ".")
        self._create_kpi_card(kpi_grid, 0, "Rekomendasi Optimal", f"{self.best_lanes} Gardu Tol", "Sesuai target SLA yang diatur", ACCENT_EMERALD)
        self._create_kpi_card(kpi_grid, 1, "Total Kendaraan", total_veh, f"Sumber: {os.path.basename(self.current_data_path)}", TEXT_PRIMARY)
        self._create_kpi_card(kpi_grid, 2, "Rata-Rata Tunggu", f"{best_row['Rata-rata Waktu Tunggu (dtk)']} dtk", f"Persentil-95: {best_row['Persentil-95 Waktu Tunggu (dtk)']} detik", ACCENT_GOLD)
        self._create_kpi_card(kpi_grid, 3, "Utilisasi Gardu", f"{best_row['Utilisasi Gardu (%)']}%", f"Tanpa antre: {best_row['Tanpa Antre (%)']}% kendaraan", ACCENT_SKY)

        table_card = ctk.CTkFrame(
            self.content_area, fg_color=BG_CARD, corner_radius=12,
            border_width=1, border_color=BORDER_SUBTLE
        )
        table_card.pack(fill="both", expand=True)

        header_tbl = ctk.CTkFrame(table_card, fg_color="transparent")
        header_tbl.pack(fill="x", padx=20, pady=(16, 10))
        ctk.CTkLabel(header_tbl, text=f"Matriks Evaluasi Skenario ({self.min_lanes} – {self.max_lanes} Gardu)", font=(FONT_FAMILY, 14, "bold"), text_color=TEXT_PRIMARY).pack(side="left")
        ctk.CTkLabel(header_tbl, text="Baris hijau menandakan konfigurasi optimal", font=(FONT_FAMILY, 11), text_color=ACCENT_EMERALD).pack(side="right")

        tree_wrap = tk.Frame(table_card, bg=BG_CARD)
        tree_wrap.pack(fill="both", expand=True, padx=20, pady=(0, 18))

        display_cols = [
            "Gardu", "Total Kendaraan", "Rata-Rata Tunggu", "Median",
            "Persentil-95", "Maks Tunggu", "Antrean Maks",
            "Tanpa Antre", "Tunggu >30s", "Utilisasi"
        ]

        tree = ttk.Treeview(tree_wrap, columns=display_cols, show="headings", style="Modern.Treeview")
        col_widths = [95, 125, 130, 85, 110, 105, 105, 105, 105, 95]

        for col, w in zip(display_cols, col_widths):
            tree.heading(col, text=col)
            tree.column(col, anchor="center", width=w, minwidth=80)

        for _, r in df.iterrows():
            g = int(r['Jumlah Gardu'])
            tag = "optimal" if g == self.best_lanes else "normal"
            vals = (
                f"{g} Gardu" + (" ★" if g == self.best_lanes else ""),
                f"{int(r['Total Kendaraan']):,}".replace(",", "."),
                f"{r['Rata-rata Waktu Tunggu (dtk)']} dtk",
                f"{r['Median Waktu Tunggu (dtk)']} dtk",
                f"{r['Persentil-95 Waktu Tunggu (dtk)']} dtk",
                f"{r['Maksimum Waktu Tunggu (dtk)']} dtk",
                f"{int(r['Maksimum Panjang Antrean'])} mbl",
                f"{r['Tanpa Antre (%)']}%",
                f"{r['Tunggu > 30 Detik (%)']}%",
                f"{r['Utilisasi Gardu (%)']}%"
            )
            tree.insert("", "end", values=vals, tags=(tag,))

        tree.tag_configure("optimal", background="#1A2E28", foreground="#6EE7B7")

        scroll_x = ttk.Scrollbar(tree_wrap, orient="horizontal", command=tree.xview)
        tree.configure(xscrollcommand=scroll_x.set)
        tree.pack(fill="both", expand=True)
        scroll_x.pack(fill="x", pady=(6, 0))

    # ================= HALAMAN 3, 4, 5: GRAFIK VISUALISASI =================
    def _render_image_page(self, img_path, caption_text):
        card = ctk.CTkFrame(
            self.content_area, fg_color=BG_CARD, corner_radius=12,
            border_width=1, border_color=BORDER_SUBTLE
        )
        card.pack(fill="both", expand=True)

        if not os.path.exists(img_path):
            ctk.CTkLabel(card, text="Grafik belum tersedia. Jalankan simulasi pada menu Impor Dataset terlebih dahulu.", text_color=TEXT_SECONDARY).pack(pady=50)
            return

        pil_img = Image.open(img_path)
        orig_w, orig_h = pil_img.size
        target_w = 940
        target_h = int(orig_h * (target_w / orig_w))
        if target_h > 490:
            target_h = 490
            target_w = int(orig_w * (target_h / orig_h))

        ctk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(target_w, target_h))
        ctk.CTkLabel(card, image=ctk_img, text="").pack(expand=True, padx=20, pady=(20, 10))

        note_box = ctk.CTkFrame(card, fg_color=BG_CARD_ALT, corner_radius=8)
        note_box.pack(fill="x", padx=24, pady=(0, 20))
        ctk.CTkLabel(
            note_box, text=f"Catatan Analisis: {caption_text}",
            font=(FONT_FAMILY, 12), text_color=TEXT_SECONDARY,
            wraplength=900, justify="left"
        ).pack(anchor="w", padx=16, pady=12)

    # ================= HALAMAN 6: SIMULATOR INTERAKTIF CUSTOM =================
    def _render_custom_simulator_page(self):
        control_card = ctk.CTkFrame(
            self.content_area, fg_color=BG_CARD, corner_radius=12,
            border_width=1, border_color=BORDER_SUBTLE
        )
        control_card.pack(fill="x", pady=(0, 18))

        inner = ctk.CTkFrame(control_card, fg_color="transparent")
        inner.pack(fill="x", padx=24, pady=20)

        ctk.CTkLabel(inner, text="Uji Jumlah Gardu Tol:", font=(FONT_FAMILY, 14, "bold"), text_color=TEXT_PRIMARY).pack(side="left")

        self.slider_val_lbl = ctk.CTkLabel(inner, text="3 Gardu", font=(FONT_FAMILY, 16, "bold"), text_color=ACCENT_GOLD, width=95)
        self.slider_val_lbl.pack(side="left", padx=(16, 10))

        self.lane_slider = ctk.CTkSlider(
            inner,
            from_=1,
            to=15,
            number_of_steps=14,
            width=300,
            progress_color=ACCENT_GOLD,
            button_color=ACCENT_GOLD,
            button_hover_color=ACCENT_GOLD_HOVER,
            command=lambda v: self.slider_val_lbl.configure(text=f"{int(round(v))} Gardu")
        )
        self.lane_slider.set(3)
        self.lane_slider.pack(side="left", padx=10)

        ctk.CTkButton(
            inner,
            text="Simulasikan Sekarang",
            font=(FONT_FAMILY, 12, "bold"),
            fg_color=ACCENT_EMERALD,
            hover_color="#059669",
            text_color=BG_MAIN,
            height=38,
            command=self._run_single_custom_sim
        ).pack(side="right")

        self.custom_result_frame = ctk.CTkFrame(
            self.content_area, fg_color=BG_CARD, corner_radius=12,
            border_width=1, border_color=BORDER_SUBTLE
        )
        self.custom_result_frame.pack(fill="both", expand=True)

        ctk.CTkLabel(
            self.custom_result_frame,
            text="Geser jumlah gardu (1–15) di atas lalu klik 'Simulasikan Sekarang' untuk menguji dataset aktif pada jumlah loket tersebut.",
            font=(FONT_FAMILY, 13),
            text_color=TEXT_SECONDARY
        ).pack(expand=True)

    def _run_single_custom_sim(self):
        if self.df_raw is None:
            messagebox.showwarning("Data Kosong", "Silakan muat dataset terlebih dahulu pada menu 1.")
            return

        lanes = int(round(self.lane_slider.get()))
        for w in self.custom_result_frame.winfo_children():
            w.destroy()

        sim_df = run_queue_simulation(self.df_raw, num_lanes=lanes)
        stats = summarize_scenario(sim_df, num_lanes=lanes)

        grid = ctk.CTkFrame(self.custom_result_frame, fg_color="transparent")
        grid.pack(fill="both", expand=True, padx=24, pady=24)
        for c in range(3):
            grid.grid_columnconfigure(c, weight=1)
        for r in range(2):
            grid.grid_rowconfigure(r, weight=1)

        metrics = [
            ("Rata-Rata Waktu Tunggu", f"{stats['Rata-rata Waktu Tunggu (dtk)']} detik", ACCENT_GOLD),
            ("Persentil-95 Waktu Tunggu", f"{stats['Persentil-95 Waktu Tunggu (dtk)']} detik", ACCENT_SKY),
            ("Waktu Tunggu Maksimum", f"{stats['Maksimum Waktu Tunggu (dtk)']} detik", ACCENT_ROSE),
            ("Antrean Terpanjang", f"{stats['Maksimum Panjang Antrean']} kendaraan", TEXT_PRIMARY),
            ("Kendaraan Tanpa Antre", f"{stats['Tanpa Antre (%)']}%", ACCENT_EMERALD),
            ("Utilisasi Rata-Rata Gardu", f"{stats['Utilisasi Gardu (%)']}%", ACCENT_GOLD)
        ]

        for idx, (m_title, m_val, m_col) in enumerate(metrics):
            r, c = divmod(idx, 3)
            box = ctk.CTkFrame(
                grid, fg_color=BG_CARD_ALT, corner_radius=10,
                border_width=1, border_color=BORDER_SUBTLE
            )
            box.grid(row=r, column=c, sticky="nsew", padx=8, pady=8)
            ctk.CTkLabel(box, text=m_title, font=(FONT_FAMILY, 12), text_color=TEXT_SECONDARY).pack(anchor="w", padx=18, pady=(18, 4))
            ctk.CTkLabel(box, text=m_val, font=(FONT_FAMILY, 22, "bold"), text_color=m_col).pack(anchor="w", padx=18, pady=(0, 18))

    # ================= EKSPOR HASIL KE FOLDER PILIHAN USER =================
    def _export_results(self):
        out_dir = os.path.join(self.base_dir, "output")
        if not os.path.exists(os.path.join(out_dir, "ringkasan_skenario_gardu.csv")):
            messagebox.showwarning("Belum Ada Output", "Jalankan simulasi terlebih dahulu sebelum mengekspor hasil.")
            return

        dest_folder = filedialog.askdirectory(title="Pilih Folder Tujuan Ekspor Hasil Simulasi")
        if not dest_folder:
            return

        try:
            target_sub = os.path.join(dest_folder, "Hasil_Simulasi_Gerbang_Tol")
            if os.path.exists(target_sub):
                shutil.rmtree(target_sub)
            shutil.copytree(out_dir, target_sub)
            messagebox.showinfo("Ekspor Berhasil", f"Seluruh tabel CSV dan grafik PNG telah disimpan ke:\n{target_sub}")
        except Exception as e:
            messagebox.showerror("Gagal Ekspor", f"Terjadi kesalahan saat menyalin file:\n{e}")
