"""Tab Filter & Statistik: filter case ala Disco + grafik ringkas."""
from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from engine.columns import ACT
from engine.fast_slow import compare_fast_slow
from engine.filters import FilterSpec, parse_date
from engine.stats import histogram, monthly_cases

from .charts import BarChart


def _num(text: str, kind=float):
    text = text.strip().replace(",", ".")
    if not text:
        return None
    return kind(text)


class PanelFilter(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, padding=8)
        self.app = app
        self._variants: tuple = ()

        left = ttk.LabelFrame(self, text="Filter case", padding=8)
        left.pack(side="left", fill="y")
        right = ttk.Frame(self, padding=(10, 0, 0, 0))
        right.pack(side="left", fill="both", expand=True)

        self.v = {k: tk.StringVar() for k in ("d_from", "d_to", "dur_min", "dur_max", "ev_min", "ev_max", "topn")}
        grid = ttk.Frame(left)
        grid.pack(fill="x")
        rows = [("Case dimulai dari (YYYY-MM atau -DD)", "d_from", "sampai", "d_to"),
                ("Durasi case min (hari)", "dur_min", "maks", "dur_max"),
                ("Event per case min", "ev_min", "maks", "ev_max")]
        for i, (la, ka, lb, kb) in enumerate(rows):
            ttk.Label(grid, text=la).grid(row=i * 2, column=0, sticky="w", columnspan=2)
            ttk.Entry(grid, textvariable=self.v[ka], width=14).grid(row=i * 2 + 1, column=0, sticky="w", pady=(0, 6))
            f = ttk.Frame(grid)
            f.grid(row=i * 2 + 1, column=1, sticky="w", padx=6, pady=(0, 6))
            ttk.Label(f, text=lb).pack(side="left", padx=(0, 4))
            ttk.Entry(f, textvariable=self.v[kb], width=14).pack(side="left")

        ttk.Label(left, text="Aktivitas").pack(anchor="w")
        lb = ttk.Frame(left)
        lb.pack(fill="x")
        self.listbox = tk.Listbox(lb, selectmode="multiple", height=9, width=40, exportselection=False)
        sb = ttk.Scrollbar(lb, orient="vertical", command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=sb.set)
        self.listbox.pack(side="left", fill="x", expand=True)
        sb.pack(side="left", fill="y")
        self.mode = tk.StringVar(value="any")
        mf = ttk.Frame(left)
        mf.pack(fill="x", pady=4)
        for text, val in (("memuat salah satu", "any"), ("memuat semua", "all"), ("tidak memuat", "none")):
            ttk.Radiobutton(mf, text=text, variable=self.mode, value=val).pack(side="left", padx=(0, 8))

        tf = ttk.Frame(left)
        tf.pack(fill="x", pady=4)
        ttk.Label(tf, text="Hanya N varian teratas:").pack(side="left")
        ttk.Entry(tf, textvariable=self.v["topn"], width=8).pack(side="left", padx=6)

        vf = ttk.Frame(left)
        vf.pack(fill="x", pady=4)
        self.lbl_var = ttk.Label(vf, text="Filter varian: tidak ada")
        self.lbl_var.pack(side="left")
        ttk.Button(vf, text="Hapus", width=7, command=lambda: self.set_variants(())).pack(side="right")

        bf = ttk.Frame(left)
        bf.pack(fill="x", pady=(10, 0))
        ttk.Button(bf, text="Terapkan filter", command=self.apply).pack(side="left")
        ttk.Button(bf, text="Reset semua", command=self.reset).pack(side="left", padx=6)

        ttk.Button(left, text="Bandingkan Kasus Cepat vs Lambat...",
                   command=self.show_fast_slow).pack(fill="x", pady=(10, 0))

        self.summary = tk.Text(right, height=9, wrap="word", state="disabled")
        self.summary.pack(fill="x")
        self.ch_month = BarChart(right, "Case dimulai per bulan")
        self.ch_dur = BarChart(right, "Distribusi durasi case (hari)", color="#2e7d32")
        self.ch_ev = BarChart(right, "Distribusi jumlah event per case", color="#ef6c00")
        for ch in (self.ch_month, self.ch_dur, self.ch_ev):
            ch.pack(fill="both", expand=True, pady=(6, 0))
        self._write_summary("Belum ada dataset dimuat.")

    # ---------------------------------------------------------------- input
    def set_variants(self, traces):
        self._variants = tuple(tuple(t) for t in traces)
        self.lbl_var.config(text=f"Filter varian: {len(self._variants)} varian terpilih" if self._variants
                            else "Filter varian: tidak ada")

    def build_spec(self) -> FilterSpec:
        try:
            acts = tuple(self.listbox.get(i) for i in self.listbox.curselection())
            return FilterSpec(
                start_from=parse_date(self.v["d_from"].get()), start_to=parse_date(self.v["d_to"].get(), end=True),
                min_days=_num(self.v["dur_min"].get()), max_days=_num(self.v["dur_max"].get()),
                min_events=_num(self.v["ev_min"].get(), int), max_events=_num(self.v["ev_max"].get(), int),
                **self.app.panel_filter_adv.values(),
                activities=acts, act_mode=self.mode.get(),
                top_variants=_num(self.v["topn"].get(), int) or None, variants=self._variants)
        except ValueError as e:
            raise ValueError(f"Isian filter tidak valid ({e}). Tanggal: YYYY-MM-DD; angka: gunakan titik/koma desimal.")

    def apply(self):
        if self.app.df_full is None:
            messagebox.showinfo("Filter", "Buka event log dulu.")
            return
        try:
            spec = self.build_spec()
        except ValueError as e:
            messagebox.showerror("Filter", str(e))
            return
        self.app.apply_filter(spec)

    def clear_inputs(self):
        for var in self.v.values():
            var.set("")
        self.listbox.selection_clear(0, "end")
        self.mode.set("any")
        self.set_variants(())
        self.app.panel_filter_adv.clear()

    def reset(self):
        self.clear_inputs()
        if self.app.df_full is not None and not self.app.filter_spec.is_empty():
            self.app.apply_filter(FilterSpec())

    # ----------------------------------------------------------------- data
    def on_data(self):
        """Dataset baru dimuat: isi daftar aktivitas dan kosongkan isian."""
        self.app.panel_filter_adv.on_data()
        self.clear_inputs()
        self.listbox.delete(0, "end")
        df = self.app.df_full
        if df is not None:
            for a in sorted(df[ACT].dropna().astype(str).unique()):
                self.listbox.insert("end", a)

    def refresh_stats(self):
        cases, ov, full = self.app.cases, self.app.ov, self.app.ov_full
        if cases is None or ov is None:
            return
        spec = self.app.filter_spec
        desc = spec.describe()
        pct = ov.n_cases / full.n_cases * 100 if full and full.n_cases else 100.0
        lines = ["Filter aktif: " + ("; ".join(desc) if desc else "tidak ada (seluruh data)"),
                 "",
                 f"Case   : {ov.n_cases:,} dari {full.n_cases:,} ({pct:.1f}%)",
                 f"Event  : {ov.n_events:,} dari {full.n_events:,}",
                 f"Aktivitas unik : {ov.n_activities:,}   Resource unik : {ov.n_resources:,}",
                 f"Rentang waktu  : {ov.first_ts} s/d {ov.last_ts}",
                 f"Cycle time rata-rata / median : {ov.mean_cycle_days:.2f} / {ov.median_cycle_days:.2f} hari",
                 "",
                 "Catatan: seluruh tab (Peta Proses, Model Proses, Overview, Varian, Case Explorer, dan Analisis Pola) memakai data yang sudah difilter."]
        self._write_summary("\n".join(lines))
        self.ch_month.set(*monthly_cases(cases))
        self.ch_dur.set(*histogram(cases["duration_days"], bins=10, fmt="{:.1f}"))
        self.ch_ev.set(*histogram(cases["n_events"], bins=10, fmt="{:.0f}"))

    def _write_summary(self, text: str):
        self.summary.config(state="normal")
        self.summary.delete("1.0", "end")
        self.summary.insert("1.0", text)
        self.summary.config(state="disabled")

    def show_fast_slow(self):
        if self.app.df is None or self.app.cases is None:
            messagebox.showinfo("Fast vs Slow Cases", "Muat file log terlebih dahulu.")
            return

        cmp = compare_fast_slow(self.app.df, self.app.cases, threshold_days=45.0)
        df_cmp = cmp.to_dataframe()

        win = tk.Toplevel(self)
        win.title("Perbandingan Kasus Cepat vs Lambat")
        win.geometry("820x540")
        win.minsize(680, 420)
        win.transient(self)

        top_f = ttk.Frame(win, padding=12)
        top_f.pack(fill="both", expand=True)

        header = ("Analisis Perbandingan Durasi:\n"
                  "Karakteristik Kasus Cepat (< 45 hari) vs Kasus Lambat (>= 45 hari)")
        ttk.Label(top_f, text=header, font=("TkDefaultFont", 10, "bold"), justify="left").pack(anchor="w", pady=(0, 8))

        # Tabel perbandingan
        cols = list(df_cmp.columns)
        tree = ttk.Treeview(top_f, columns=cols, show="headings", height=8)
        widths = {cols[0]: 260, cols[1]: 230, cols[2]: 230}
        for c in cols:
            tree.heading(c, text=c)
            tree.column(c, width=widths.get(c, 200), anchor="w")
        for _, row in df_cmp.iterrows():
            tree.insert("", "end", values=list(row))
        tree.pack(fill="x", pady=(0, 8))

        # Insights text box
        ttk.Label(top_f, text="Temuan & Wawasan Analisis:", font=("TkDefaultFont", 9, "bold")).pack(anchor="w")
        txt = tk.Text(top_f, height=7, wrap="word", padx=8, pady=8, font=("Consolas", 9))
        txt.pack(fill="both", expand=True, pady=(2, 8))
        txt_content = "\n\n".join(f"• {item}" for item in cmp.insights)
        txt_content += "\n\nTop Aktivitas Fast Cases:\n" + ", ".join(f"{a} ({c:,}x)" for a, c in cmp.fast.top_activities)
        txt_content += "\nTop Aktivitas Slow Cases:\n" + ", ".join(f"{a} ({c:,}x)" for a, c in cmp.slow.top_activities)
        txt.insert("1.0", txt_content)
        txt.config(state="disabled")

        # Tombol aksi
        btn_bar = ttk.Frame(top_f)
        btn_bar.pack(fill="x")

        def export_csv():
            path = filedialog.asksaveasfilename(
                title="Simpan Perbandingan Fast vs Slow",
                defaultextension=".csv",
                filetypes=[("File CSV", "*.csv")],
                initialfile="fast_vs_slow_cases_comparison.csv",
            )
            if path:
                df_cmp.to_csv(path, index=False)
                messagebox.showinfo("Ekspor Berhasil", f"Data berhasil disimpan ke:\n{path}")

        ttk.Button(btn_bar, text="Ekspor Tabel ke CSV", command=export_csv).pack(side="left")
        ttk.Button(btn_bar, text="Tutup", command=win.destroy).pack(side="right")
