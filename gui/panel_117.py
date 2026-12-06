"""Panel Exercise 11.7 (A-E)."""
from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from engine import ex_11_7
from engine.export import export_summary_csv
from engine.overview import format_days

from .widgets import ResultBrowser, SortableTree, fmt

COLS = ["kode", "pertanyaan", "jumlah_case", "persen_dari_total", "mean_cycle_time_hari"]
WIDTHS = {"kode": 70, "pertanyaan": 380, "jumlah_case": 110, "persen_dari_total": 130,
          "mean_cycle_time_hari": 160}
INTRO = ("Tekan 'Jalankan analisis' untuk menghitung 11.7 A-E dari log yang sedang dimuat. "
         "Klik satu baris hasil untuk melihat daftar case dan buktinya.")


class Panel117(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, padding=8)
        self.app = app
        self.results: list = []

        bar = ttk.Frame(self)
        bar.pack(fill="x")
        ttk.Button(bar, text="Jalankan analisis 11.7", command=self.run).pack(side="left")
        ttk.Button(bar, text="Reset", command=self.reset).pack(side="left", padx=6)
        ttk.Button(bar, text="Ekspor ringkasan jawaban (CSV)", command=self.export_summary).pack(side="right")

        self.summary = SortableTree(self, COLS, WIDTHS, height=5)
        self.summary.pack(fill="x", pady=(8, 4))
        self.summary.tree.bind("<<TreeviewSelect>>", self._on_pick)

        self.lbl_rule = ttk.Label(self, text=INTRO, wraplength=1000, justify="left")
        self.lbl_rule.pack(fill="x", pady=(0, 4))

        self.browser = ResultBrowser(self, get_df=lambda: self.app.df,
                                     describe=ex_11_7.describe_case_117)
        self.browser.pack(fill="both", expand=True)

    # ------------------------------------------------------------------
    def reset(self):
        self.results = []
        self.summary.clear()
        self.browser.clear()
        self.lbl_rule.config(text=INTRO)
        self.app.clear_results("11.7")

    def run(self):
        if self.app.df is None:
            messagebox.showinfo("Exercise 11.7", "Muat file XES terlebih dahulu (tombol 'Buka XES...').")
            return
        df, cases = self.app.df, self.app.cases
        self.app.run_task("Menghitung Exercise 11.7 A-E...",
                          lambda: ex_11_7.run_all(df, cases), self._done)

    def _done(self, results):
        self.load_results(results)
        self.app.status_done("Exercise 11.7 selesai dihitung.")

    def load_results(self, results, params=None):
        self.results = results
        rows = []
        for r in results:
            mean = "-" if r.mean_days is None else f"{r.mean_days:.4f}"
            pct = "-" if r.percent is None else f"{r.percent:.2f}%"
            rows.append((r.code, r.question, f"{r.n_cases:,}", pct, mean))
        self.summary.fill(rows, iids=[str(i) for i in range(len(results))])
        first = self.summary.tree.get_children()[0]
        self.summary.tree.selection_set(first)
        self._show(0)
        self.app.set_results("11.7", results)

    def _on_pick(self, _event=None):
        iid = self.summary.selected_iid()
        if iid is not None and self.results:
            self._show(int(iid))

    def _show(self, idx: int):
        r = self.results[idx]
        lines = [f"[{r.code}] Aturan: {r.rule}",
                 f"Jumlah case terpilih: {r.n_cases:,} dari denominator {r.denominator:,} case aktif."]
        if r.mean_days is not None:
            lines.append(f"Mean cycle time: {format_days(r.mean_days)}.")
        lines += [f"Catatan: {n}" for n in r.notes]
        lines += [f"PERINGATAN: {w}" for w in r.warnings]
        self.lbl_rule.config(text="\n".join(lines))
        self.browser.show(r)

    def export_summary(self):
        if not self.results:
            messagebox.showinfo("Ekspor", "Jalankan analisis terlebih dahulu.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")],
                                            initialfile="ringkasan_11_7.csv")
        if path:
            export_summary_csv(self.results, path)
            messagebox.showinfo("Ekspor", f"Ringkasan 11.7 disimpan ke:\n{path}")
