"""Tab Analisis Pola & Kinerja (General-Purpose):
- Outcome & Endpoint (Contains / Ends With untuk aktivitas apa pun pada log aktif)
- Rework & Resource (Pengulangan aktivitas & resource identik)
- Urutan Aktivitas (Eventually / Directly Follows antar dua aktivitas + atribut grup opsional)
- Perbandingan Durasi (Kasus Cepat vs Lambat dengan ambang hari fleksibel)
"""
from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from engine.columns import ACT, CASE, LC, RES, TS
from engine.export import export_summary_csv
from engine.fast_slow import compare_fast_slow
from engine.overview import format_days
from engine.patterns import (
    analyze_contains,
    analyze_endpoint,
    analyze_rework,
    analyze_sequence,
    summarize_all_outcomes,
)
from engine.report import build_html

from .widgets import ResultBrowser, SortableTree, fmt


class PanelPatterns(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, padding=6)
        self.app = app

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True)

        self.tab_outcome = _OutcomeSubTab(self.nb, app)
        self.tab_rework = _ReworkSubTab(self.nb, app)
        self.tab_seq = _SequenceSubTab(self.nb, app)
        self.tab_dur = _DurationSubTab(self.nb, app)

        self.nb.add(self.tab_outcome, text="Outcome & Endpoint")
        self.nb.add(self.tab_rework, text="Rework & Resource")
        self.nb.add(self.tab_seq, text="Urutan Aktivitas (Follows)")
        self.nb.add(self.tab_dur, text="Cepat vs Lambat")

    def on_data(self):
        for tab in (self.tab_outcome, self.tab_rework, self.tab_seq, self.tab_dur):
            tab.on_data()


# ============================================================ 1. Outcome & Endpoint
class _OutcomeSubTab(ttk.Frame):
    COLS = ["activity", "cases_contains", "pct_contains", "mean_days_contains",
            "cases_endpoint", "pct_endpoint", "mean_days_endpoint"]
    WIDTHS = {"activity": 260, "cases_contains": 110, "pct_contains": 95, "mean_days_contains": 130,
              "cases_endpoint": 110, "pct_endpoint": 95, "mean_days_endpoint": 130}

    def __init__(self, master, app):
        super().__init__(master, padding=8)
        self.app = app
        self._summary_df = None
        self._last_results: list = []

        bar = ttk.Frame(self)
        bar.pack(fill="x")
        ttk.Label(bar, text="Aktivitas target:").pack(side="left")
        self.cmb_act = ttk.Combobox(bar, state="readonly", width=30)
        self.cmb_act.pack(side="left", padx=6)

        self.mode = tk.StringVar(value="both")
        ttk.Radiobutton(bar, text="Contains & Endpoint", variable=self.mode, value="both").pack(side="left", padx=4)
        ttk.Radiobutton(bar, text="Hanya Contains", variable=self.mode, value="contains").pack(side="left", padx=4)
        ttk.Radiobutton(bar, text="Hanya Endpoint", variable=self.mode, value="endpoint").pack(side="left", padx=4)

        ttk.Button(bar, text="Analisis Aktivitas", command=self.run_selected).pack(side="left", padx=(8, 4))
        ttk.Button(bar, text="Ringkas Semua Aktivitas", command=self.run_all_activities).pack(side="left")
        ttk.Button(bar, text="Buat Laporan HTML", command=self.export_html).pack(side="right")
        ttk.Button(bar, text="Ekspor Tabel (CSV)", command=self.export_table).pack(side="right", padx=6)

        pw = ttk.PanedWindow(self, orient="vertical")
        pw.pack(fill="both", expand=True, pady=(6, 0))

        top_box = ttk.Frame(pw)
        pw.add(top_box, weight=2)
        self.tree = SortableTree(top_box, self.COLS, self.WIDTHS, height=6)
        self.tree.pack(fill="both", expand=True)
        self.tree.tree.bind("<<TreeviewSelect>>", self._on_pick_activity)
        self.lbl_info = ttk.Label(
            top_box,
            text="Pilih aktivitas atau klik 'Ringkas Semua Aktivitas' untuk melihat statistik Contains & Endpoint pada log aktif.",
            foreground="#37474f", wraplength=1080, justify="left",
        )
        self.lbl_info.pack(anchor="w", pady=(4, 0))

        self.browser = ResultBrowser(pw, get_df=lambda: self.app.df)
        pw.add(self.browser, weight=3)

    def on_data(self):
        self._summary_df = None
        self._last_results = []
        self.tree.clear()
        self.browser.clear()
        df = self.app.df
        if df is not None and not df.empty:
            acts = sorted(df[ACT].dropna().astype(str).unique().tolist())
            self.cmb_act["values"] = acts
            self.cmb_act.set(acts[0] if acts else "")
            self.lbl_info.config(text="Dataset dimuat. Pilih aktivitas lalu jalankan analisis, atau klik 'Ringkas Semua Aktivitas'.")
        else:
            self.cmb_act["values"] = []
            self.cmb_act.set("")
            self.lbl_info.config(text="Muat event log terlebih dahulu.")

    def run_selected(self):
        if self.app.df is None:
            messagebox.showinfo("Outcome & Endpoint", "Muat event log terlebih dahulu.")
            return
        act = self.cmb_act.get().strip()
        if not act:
            messagebox.showwarning("Outcome & Endpoint", "Pilih aktivitas target terlebih dahulu.")
            return
        df, cases, mode = self.app.df, self.app.cases, self.mode.get()

        def work():
            res = []
            if mode in ("both", "contains"):
                res.append(analyze_contains(df, cases, act))
            if mode in ("both", "endpoint"):
                res.append(analyze_endpoint(df, cases, act))
            return res

        def done(res):
            self._last_results = res
            rows = []
            c_res = next((r for r in res if r.code == "Contains"), None)
            e_res = next((r for r in res if r.code == "Endpoint"), None)
            rows.append((
                act,
                f"{c_res.n_cases:,}" if c_res else "-",
                f"{c_res.percent:.2f}%" if (c_res and c_res.percent is not None) else "-",
                f"{c_res.mean_days:.4f}" if (c_res and c_res.mean_days is not None) else "-",
                f"{e_res.n_cases:,}" if e_res else "-",
                f"{e_res.percent:.2f}%" if (e_res and e_res.percent is not None) else "-",
                f"{e_res.mean_days:.4f}" if (e_res and e_res.mean_days is not None) else "-",
            ))
            self.tree.fill(rows, iids=[act])
            self.tree.tree.selection_set(act)
            pick = c_res or e_res
            if pick:
                self._show_result_detail(pick)
            self.app.status_done(f"Analisis Outcome & Endpoint untuk '{act}' selesai.")

        self.app.run_task(f"Menganalisis '{act}'...", work, done)

    def run_all_activities(self):
        if self.app.df is None:
            messagebox.showinfo("Outcome & Endpoint", "Muat event log terlebih dahulu.")
            return
        df, cases = self.app.df, self.app.cases

        def work():
            return summarize_all_outcomes(df, cases)

        def done(tbl):
            self._summary_df = tbl
            rows = [
                (
                    r.activity,
                    f"{int(r.cases_contains):,}", f"{r.pct_contains:.2f}%", fmt(r.mean_days_contains) or "-",
                    f"{int(r.cases_endpoint):,}", f"{r.pct_endpoint:.2f}%", fmt(r.mean_days_endpoint) or "-",
                )
                for r in tbl.itertuples(index=False)
            ]
            self.tree.fill(rows, iids=[r.activity for r in tbl.itertuples(index=False)])
            self.lbl_info.config(
                text=f"Menampilkan {len(tbl):,} aktivitas unik dari {len(cases):,} case aktif. "
                     "Klik salah satu baris aktivitas untuk memeriksa daftar case dan bukti trace."
            )
            self.app.status_done("Ringkasan outcome semua aktivitas selesai.")

        self.app.run_task("Menghitung outcome seluruh aktivitas...", work, done)

    def _on_pick_activity(self, _e=None):
        act = self.tree.selected_iid()
        if not act or self.app.df is None:
            return
        self.cmb_act.set(act)
        df, cases, mode = self.app.df, self.app.cases, self.mode.get()
        # Jika baru selesai run_selected untuk aktivitas yang sama, tampilkan langsung
        if self._last_results and any(act in r.question for r in self._last_results):
            target = self._last_results[-1] if mode == "endpoint" else self._last_results[0]
            self._show_result_detail(target)
            return

        def work():
            return analyze_endpoint(df, cases, act) if mode == "endpoint" else analyze_contains(df, cases, act)

        self.app.run_task(f"Memuat bukti case untuk '{act}'...", work, self._show_result_detail)

    def _show_result_detail(self, r):
        self._last_results = [r]
        mean_txt = format_days(r.mean_days) if r.mean_days is not None else "-"
        pct_txt = f"{r.percent:.2f}%" if r.percent is not None else "-"
        lines = [
            f"[{r.code}] {r.question}",
            f"Aturan: {r.rule} | Terpilih: {r.n_cases:,} dari {r.denominator:,} case ({pct_txt}) | Mean cycle time: {mean_txt}",
        ]
        lines += [f"Catatan: {n}" for n in r.notes]
        self.lbl_info.config(text="\n".join(lines))
        self.browser.show(r)

    def export_table(self):
        if self._summary_df is None or self._summary_df.empty:
            if not self._last_results:
                messagebox.showinfo("Ekspor", "Jalankan analisis terlebih dahulu.")
                return
            path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")],
                                                initialfile="ringkasan_outcome.csv")
            if path:
                export_summary_csv(self._last_results, path)
                messagebox.showinfo("Ekspor", f"Ringkasan disimpan ke:\n{path}")
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")],
                                            initialfile="ringkasan_outcome_semua_aktivitas.csv")
        if path:
            self._summary_df.to_csv(path, index=False, encoding="utf-8-sig")
            messagebox.showinfo("Ekspor", f"Ringkasan disimpan ke:\n{path}")

    def export_html(self):
        if not self._last_results:
            messagebox.showinfo("Laporan", "Pilih/analisis minimal satu aktivitas terlebih dahulu.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".html", filetypes=[("HTML", "*.html")],
                                            initialfile="laporan_outcome_pola.html")
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(build_html(self._last_results, self.app.report_meta()))
            messagebox.showinfo("Laporan", f"Laporan HTML disimpan ke:\n{path}")


# ============================================================ 2. Rework & Resource
class _ReworkSubTab(ttk.Frame):
    COLS = ["kategori", "pertanyaan", "jumlah_case", "persen_dari_total", "mean_cycle_time_hari"]
    WIDTHS = {"kategori": 130, "pertanyaan": 400, "jumlah_case": 100, "persen_dari_total": 120,
              "mean_cycle_time_hari": 150}

    def __init__(self, master, app):
        super().__init__(master, padding=8)
        self.app = app
        self.results: list = []

        bar = ttk.Frame(self)
        bar.pack(fill="x")
        ttk.Label(bar, text="Aktivitas:").pack(side="left")
        self.cmb_act = ttk.Combobox(bar, state="readonly", width=28)
        self.cmb_act.pack(side="left", padx=(4, 10))

        ttk.Label(bar, text="Lifecycle:").pack(side="left")
        self.cmb_lc = ttk.Combobox(bar, state="readonly", width=14)
        self.cmb_lc.pack(side="left", padx=(4, 10))

        ttk.Label(bar, text="Min. pengulangan:").pack(side="left")
        self.var_n = tk.StringVar(value="2")
        ttk.Entry(bar, textvariable=self.var_n, width=5).pack(side="left", padx=(4, 10))

        ttk.Button(bar, text="Analisis Rework & Resource", command=self.run).pack(side="left")
        ttk.Button(bar, text="Ekspor Ringkasan (CSV)", command=self.export_csv).pack(side="right")

        self.summary = SortableTree(self, self.COLS, self.WIDTHS, height=2)
        self.summary.pack(fill="x", pady=(8, 4))
        self.summary.tree.bind("<<TreeviewSelect>>", self._on_pick)

        self.lbl_rule = ttk.Label(
            self,
            text="Pilih aktivitas, lifecycle, dan minimal pengulangan untuk menganalisis rework dan pengulangan oleh resource yang sama.",
            wraplength=1080, justify="left",
        )
        self.lbl_rule.pack(fill="x", pady=(0, 4))

        self.browser = ResultBrowser(self, get_df=lambda: self.app.df)
        self.browser.pack(fill="both", expand=True)

    def on_data(self):
        self.results = []
        self.summary.clear()
        self.browser.clear()
        df = self.app.df
        if df is not None and not df.empty:
            acts = sorted(df[ACT].dropna().astype(str).unique().tolist())
            self.cmb_act["values"] = acts
            self.cmb_act.set(acts[0] if acts else "")
            lcs = ["(semua)"]
            if LC in df.columns:
                found = sorted(df[LC].dropna().astype(str).unique().tolist())
                lcs = found + ["(semua)"]
            self.cmb_lc["values"] = lcs
            pref = next((x for x in lcs if x.lower() == "complete"), lcs[0])
            self.cmb_lc.set(pref)
        else:
            self.cmb_act["values"] = []
            self.cmb_act.set("")
            self.cmb_lc["values"] = []
            self.cmb_lc.set("")

    def run(self):
        if self.app.df is None:
            messagebox.showinfo("Rework & Resource", "Muat event log terlebih dahulu.")
            return
        act = self.cmb_act.get().strip()
        lc = self.cmb_lc.get().strip()
        try:
            n = int(self.var_n.get().strip())
        except ValueError:
            messagebox.showwarning("Rework & Resource", "Minimal pengulangan harus bilangan bulat >= 1.")
            return
        if not act or n < 1:
            messagebox.showwarning("Rework & Resource", "Pilih aktivitas dan masukkan N >= 1.")
            return

        df, cases = self.app.df, self.app.cases
        self.app.run_task(
            f"Menganalisis rework '{act}'...",
            lambda: analyze_rework(df, cases, act, min_count=n, lifecycle_filter=lc),
            self._done,
        )

    def _done(self, results):
        self.results = results
        rows = []
        for r in results:
            mean = "-" if r.mean_days is None else f"{r.mean_days:.4f}"
            pct = "-" if r.percent is None else f"{r.percent:.2f}%"
            rows.append((r.code, r.question, f"{r.n_cases:,}", pct, mean))
        self.summary.fill(rows, iids=[str(i) for i in range(len(rows))])
        if results:
            self.summary.tree.selection_set("0")
            self._show(0)
        self.app.status_done("Analisis Rework & Resource selesai.")

    def _on_pick(self, _e=None):
        iid = self.summary.selected_iid()
        if iid is not None and self.results:
            self._show(int(iid))

    def _show(self, idx: int):
        r = self.results[idx]
        lines = [
            f"[{r.code}] Aturan: {r.rule}",
            f"Terpilih: {r.n_cases:,} dari denominator {r.denominator:,} case aktif.",
        ]
        if r.mean_days is not None:
            lines.append(f"Mean cycle time: {format_days(r.mean_days)}.")
        lines += [f"Catatan: {n}" for n in r.notes]
        lines += [f"PERINGATAN: {w}" for w in r.warnings]
        self.lbl_rule.config(text="\n".join(lines))
        self.browser.show(r)

    def export_csv(self):
        if not self.results:
            messagebox.showinfo("Ekspor", "Jalankan analisis terlebih dahulu.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")],
                                            initialfile="ringkasan_rework_resource.csv")
        if path:
            export_summary_csv(self.results, path)
            messagebox.showinfo("Ekspor", f"Ringkasan disimpan ke:\n{path}")


# ============================================================ 3. Urutan Aktivitas
class _SequenceSubTab(ttk.Frame):
    COLS = ["pola", "jumlah_case", "denominator", "persen_dari_total", "mean_cycle_time_hari"]
    WIDTHS = {"pola": 420, "jumlah_case": 100, "denominator": 100, "persen_dari_total": 120,
              "mean_cycle_time_hari": 150}

    def __init__(self, master, app):
        super().__init__(master, padding=8)
        self.app = app
        self._result = None

        bar = ttk.Frame(self)
        bar.pack(fill="x")
        ttk.Label(bar, text="Aktivitas Awal:").pack(side="left")
        self.cmb_a = ttk.Combobox(bar, state="readonly", width=22)
        self.cmb_a.pack(side="left", padx=(4, 8))

        ttk.Label(bar, text="Diikuti oleh:").pack(side="left")
        self.cmb_b = ttk.Combobox(bar, state="readonly", width=22)
        self.cmb_b.pack(side="left", padx=(4, 8))

        self.mode = tk.StringVar(value="eventually")
        ttk.Radiobutton(bar, text="Eventually (i < j)", variable=self.mode, value="eventually").pack(side="left", padx=2)
        ttk.Radiobutton(bar, text="Directly (langsung)", variable=self.mode, value="directly").pack(side="left", padx=2)

        ttk.Label(bar, text="Atribut Grup (opsional):").pack(side="left", padx=(8, 2))
        self.cmb_grp = ttk.Combobox(bar, state="readonly", width=16)
        self.cmb_grp.pack(side="left", padx=4)

        ttk.Button(bar, text="Analisis Urutan", command=self.run).pack(side="left", padx=(6, 0))
        ttk.Button(bar, text="Ekspor CSV", command=self.export_csv).pack(side="right")

        self.summary = SortableTree(self, self.COLS, self.WIDTHS, height=2)
        self.summary.pack(fill="x", pady=(8, 4))

        self.lbl_rule = ttk.Label(
            self,
            text="Pilih Aktivitas Awal dan Aktivitas Lanjutan untuk mencari pola urutan kejadian pada trace (opsional: periksa apakah atribut grup seperti OfferID sama atau berbeda).",
            wraplength=1080, justify="left",
        )
        self.lbl_rule.pack(fill="x", pady=(0, 4))

        self.browser = ResultBrowser(self, get_df=lambda: self.app.df)
        self.browser.pack(fill="both", expand=True)

    def on_data(self):
        self._result = None
        self.summary.clear()
        self.browser.clear()
        df = self.app.df
        if df is not None and not df.empty:
            acts = sorted(df[ACT].dropna().astype(str).unique().tolist())
            self.cmb_a["values"] = acts
            self.cmb_b["values"] = acts
            self.cmb_a.set(acts[0] if acts else "")
            self.cmb_b.set(acts[-1] if acts else "")

            std = {CASE, ACT, TS, LC, RES}
            extras = [str(c) for c in df.columns if c not in std]
            self.cmb_grp["values"] = ["(tidak ada)"] + extras
            self.cmb_grp.set("(tidak ada)")
        else:
            for c in (self.cmb_a, self.cmb_b, self.cmb_grp):
                c["values"] = []
                c.set("")

    def run(self):
        if self.app.df is None:
            messagebox.showinfo("Urutan Aktivitas", "Muat event log terlebih dahulu.")
            return
        a, b = self.cmb_a.get().strip(), self.cmb_b.get().strip()
        grp = self.cmb_grp.get().strip()
        group_col = None if (not grp or grp == "(tidak ada)") else grp
        mode = self.mode.get()
        df, cases = self.app.df, self.app.cases

        self.app.run_task(
            f"Menganalisis urutan '{a}' -> '{b}'...",
            lambda: analyze_sequence(df, cases, a, b, mode=mode, group_col=group_col),
            self._done,
        )

    def _done(self, payload):
        r, _grp_info = payload
        self._result = r
        mean = "-" if r.mean_days is None else f"{r.mean_days:.4f}"
        pct = "-" if r.percent is None else f"{r.percent:.2f}%"
        self.summary.fill([(r.question, f"{r.n_cases:,}", f"{r.denominator:,}", pct, mean)], iids=["0"])
        self.summary.tree.selection_set("0")

        lines = [
            f"Aturan: {r.rule}",
            f"Terpilih: {r.n_cases:,} dari {r.denominator:,} case ({pct}) | Mean cycle time: {format_days(r.mean_days)}",
        ]
        lines += [f"Catatan: {n}" for n in r.notes]
        lines += [f"PERINGATAN: {w}" for w in r.warnings]
        self.lbl_rule.config(text="\n".join(lines))
        self.browser.show(r)
        self.app.status_done("Analisis urutan aktivitas selesai.")

    def export_csv(self):
        if self._result is None:
            messagebox.showinfo("Ekspor", "Jalankan analisis terlebih dahulu.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")],
                                            initialfile="ringkasan_urutan_aktivitas.csv")
        if path:
            export_summary_csv([self._result], path)
            messagebox.showinfo("Ekspor", f"Ringkasan disimpan ke:\n{path}")


# ============================================================ 4. Cepat vs Lambat
class _DurationSubTab(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, padding=8)
        self.app = app
        self._df_cmp = None

        bar = ttk.Frame(self)
        bar.pack(fill="x")
        ttk.Label(bar, text="Ambang batas durasi (hari):").pack(side="left")
        self.var_thr = tk.StringVar(value="45")
        ttk.Entry(bar, textvariable=self.var_thr, width=8).pack(side="left", padx=6)
        ttk.Button(bar, text="Bandingkan Kelompok", command=self.run).pack(side="left")
        ttk.Button(bar, text="Ekspor Perbandingan (CSV)", command=self.export_csv).pack(side="right")

        self.tree = SortableTree(self, ["Metrik", "Kelompok Cepat", "Kelompok Lambat"],
                                 {"Metrik": 280, "Kelompok Cepat": 240, "Kelompok Lambat": 240}, height=12)
        self.tree.pack(fill="both", expand=True, pady=8)

        self.txt = tk.Text(self, height=7, wrap="word", state="disabled", background="#fafafa")
        self.txt.pack(fill="x")

    def on_data(self):
        self._df_cmp = None
        self.tree.clear()
        self.txt.config(state="normal")
        self.txt.delete("1.0", "end")
        self.txt.insert("1.0", "Tentukan ambang batas durasi (hari), lalu klik 'Bandingkan Kelompok'.")
        self.txt.config(state="disabled")

    def run(self):
        if self.app.df is None or self.app.cases is None:
            messagebox.showinfo("Perbandingan Durasi", "Muat event log terlebih dahulu.")
            return
        try:
            thr = float(self.var_thr.get().strip().replace(",", "."))
        except ValueError:
            messagebox.showwarning("Perbandingan Durasi", "Ambang batas hari harus berupa angka.")
            return
        if thr <= 0:
            messagebox.showwarning("Perbandingan Durasi", "Ambang batas harus > 0.")
            return

        cmp = compare_fast_slow(self.app.df, self.app.cases, threshold_days=thr)
        df_cmp = cmp.to_dataframe()
        self._df_cmp = df_cmp
        self.tree.configure_columns(
            list(df_cmp.columns),
            {df_cmp.columns[0]: 280, df_cmp.columns[1]: 240, df_cmp.columns[2]: 240},
        )
        self.tree.fill([tuple(r) for r in df_cmp.itertuples(index=False, name=None)])

        lines = [f"• {i}" for i in cmp.insights]
        lines.append("")
        lines.append("Top Aktivitas Kelompok Cepat : " + (", ".join(f"{a} ({c:,}x)" for a, c in cmp.fast.top_activities[:5]) or "-"))
        lines.append("Top Aktivitas Kelompok Lambat: " + (", ".join(f"{a} ({c:,}x)" for a, c in cmp.slow.top_activities[:5]) or "-"))
        self.txt.config(state="normal")
        self.txt.delete("1.0", "end")
        self.txt.insert("1.0", "\n".join(lines))
        self.txt.config(state="disabled")

    def export_csv(self):
        if self._df_cmp is None:
            messagebox.showinfo("Ekspor", "Jalankan perbandingan terlebih dahulu.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")],
                                            initialfile="perbandingan_cepat_vs_lambat.csv")
        if path:
            self._df_cmp.to_csv(path, index=False, encoding="utf-8-sig")
            messagebox.showinfo("Ekspor", f"Tabel disimpan ke:\n{path}")
