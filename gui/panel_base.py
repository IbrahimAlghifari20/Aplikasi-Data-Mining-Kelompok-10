"""Kerangka panel latihan: tombol jalankan/reset, tabel ringkasan, daftar case + rincian + ekspor."""
from __future__ import annotations

from tkinter import filedialog, messagebox, ttk

from engine.export import export_summary_csv
from engine.overview import format_days

from .widgets import ResultBrowser, SortableTree

COLS = ["kode", "pertanyaan", "jumlah_case", "persen_dari_total", "mean_cycle_time_hari"]
WIDTHS = {"kode": 70, "pertanyaan": 430, "jumlah_case": 110, "persen_dari_total": 130,
          "mean_cycle_time_hari": 160}


class ResultsPanel(ttk.Frame):
    """Dasar panel. Turunan mengisi KEY, INTRO, compute(), dan (opsional) build_params/read_params/describe."""

    KEY = ""
    INTRO = ""
    RUN_TEXT = "Jalankan analisis"
    TITLE = ""
    SUMMARY_FILE = "ringkasan.csv"
    SUMMARY_ROWS = 3

    def __init__(self, master, app):
        super().__init__(master, padding=8)
        self.app = app
        self.results: list = []
        self.used: dict = {}

        bar = ttk.Frame(self)
        bar.pack(fill="x")
        ttk.Button(bar, text=self.RUN_TEXT, command=self.run).pack(side="left")
        ttk.Button(bar, text="Reset", command=self.reset).pack(side="left", padx=6)
        params = ttk.Frame(bar)
        params.pack(side="left", padx=12)
        self.build_params(params)
        ttk.Button(bar, text="Ekspor ringkasan jawaban (CSV)", command=self.export_summary).pack(side="right")

        self.summary = SortableTree(self, COLS, WIDTHS, height=self.SUMMARY_ROWS)
        self.summary.pack(fill="x", pady=(8, 4))
        self.summary.tree.bind("<<TreeviewSelect>>", self._on_pick)

        self.lbl_rule = ttk.Label(self, text=self.INTRO, wraplength=1050, justify="left")
        self.lbl_rule.pack(fill="x", pady=(0, 4))

        self.browser = ResultBrowser(self, get_df=lambda: self.app.df, describe=self._describe)
        self.browser.pack(fill="both", expand=True)

    # ------------------------------------------------------------ hook turunan
    def build_params(self, frame):
        pass

    def read_params(self) -> dict:
        """Dipanggil di thread GUI; boleh melempar ValueError(pesan) bila input tidak valid."""
        return {}

    def compute(self, df, cases, params) -> list:
        raise NotImplementedError

    def describe(self, df, case_id) -> str:
        return ""

    def _describe(self, df, case_id) -> str:
        return self.describe(df, case_id)

    # ------------------------------------------------------------------ aksi
    def reset(self):
        self.results = []
        self.summary.clear()
        self.browser.clear()
        self.lbl_rule.config(text=self.INTRO)
        self.app.clear_results(self.KEY)

    def run(self):
        if self.app.df is None:
            messagebox.showinfo(self.TITLE, "Muat file XES terlebih dahulu (tombol 'Buka XES...').")
            return
        try:
            params = self.read_params()
        except ValueError as e:
            messagebox.showwarning(self.TITLE, str(e))
            return
        df, cases = self.app.df, self.app.cases
        self.app.run_task(f"Menghitung {self.TITLE}...",
                          lambda: self.compute(df, cases, params),
                          lambda res: self._done(res, params))

    def _done(self, results, params):
        self.load_results(results, params)
        self.app.status_done(f"{self.TITLE} selesai dihitung.")

    def load_results(self, results, params=None):
        """Tampilkan hasil (dari tombol panel ini atau dari 'Jalankan semua')."""
        self.results = results
        if params is not None:
            self.used = params
        rows = []
        for r in results:
            mean = "-" if r.mean_days is None else f"{r.mean_days:.4f}"
            pct = "-" if r.percent is None else f"{r.percent:.2f}%"
            rows.append((r.code, r.question, f"{r.n_cases:,}", pct, mean))
        self.summary.fill(rows, iids=[str(i) for i in range(len(results))])
        if results:
            self.summary.tree.selection_set(self.summary.tree.get_children()[0])
            self._show(0)
        self.app.set_results(self.KEY, results)

    def _on_pick(self, _event=None):
        iid = self.summary.selected_iid()
        if iid is not None and self.results:
            self._show(int(iid))

    def _show(self, idx: int):
        r = self.results[idx]
        lines = [f"[{r.code}] Aturan: {r.rule}",
                 f"Jumlah case terpilih: {r.n_cases:,} dari denominator {r.denominator:,} case aktif"
                 + ("" if r.percent is None else f" ({r.percent:.2f}%).")]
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
                                            initialfile=self.SUMMARY_FILE)
        if path:
            export_summary_csv(self.results, path)
            messagebox.showinfo("Ekspor", f"Ringkasan {self.TITLE} disimpan ke:\n{path}")
