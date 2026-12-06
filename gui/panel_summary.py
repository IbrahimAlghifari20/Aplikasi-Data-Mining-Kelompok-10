"""Tab Ringkasan & Ekspor: delapan butir jawaban sekaligus + ekspor CSV/HTML."""
from __future__ import annotations

import os
from tkinter import filedialog, messagebox, ttk

from engine import ex_11_7, ex_11_15_18, ex_11_22
from engine.export import export_all, export_summary_csv
from engine.report import build_html

from .widgets import SortableTree

COLS = ["kode", "pertanyaan", "jumlah_case", "denominator", "persen_dari_total", "mean_cycle_time_hari"]
WIDTHS = {"kode": 70, "pertanyaan": 430, "jumlah_case": 100, "denominator": 100,
          "persen_dari_total": 130, "mean_cycle_time_hari": 160}
TOTAL_ITEMS = 8


class PanelSummary(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, padding=8)
        self.app = app

        bar = ttk.Frame(self)
        bar.pack(fill="x")
        ttk.Button(bar, text="Jalankan semua analisis (8 butir)", command=self.run_all).pack(side="left")
        ttk.Button(bar, text="Reset semua hasil", command=self.reset_all).pack(side="left", padx=6)

        bar2 = ttk.Frame(self)
        bar2.pack(fill="x", pady=(6, 0))
        ttk.Button(bar2, text="Ekspor ringkasan jawaban (CSV)", command=self.export_summary).pack(side="left")
        ttk.Button(bar2, text="Ekspor semua ke folder (ringkasan + case + bukti event)",
                   command=self.export_folder).pack(side="left", padx=6)
        ttk.Button(bar2, text="Buat laporan HTML", command=self.export_html).pack(side="left")

        self.lbl = ttk.Label(self, text="Belum ada hasil. Jalankan semua analisis, atau jalankan per latihan di tab masing-masing.")
        self.lbl.pack(anchor="w", pady=8)

        self.table = SortableTree(self, COLS, WIDTHS, height=10)
        self.table.pack(fill="x")
        self.table.tree.bind("<<TreeviewSelect>>", self._on_pick)

        self.detail = ttk.Label(self, text="", wraplength=1050, justify="left")
        self.detail.pack(fill="x", pady=8)
        self._results: list = []

    # ------------------------------------------------------------------
    def refresh(self):
        self._results = self.app.all_results()
        rows = []
        for r in self._results:
            mean = "-" if r.mean_days is None else f"{r.mean_days:.4f}"
            pct = "-" if r.percent is None else f"{r.percent:.2f}%"
            rows.append((r.code, r.question, f"{r.n_cases:,}", f"{r.denominator:,}", pct, mean))
        self.table.fill(rows, iids=[str(i) for i in range(len(rows))])
        if self._results:
            self.lbl.config(text=f"{len(self._results)} dari {TOTAL_ITEMS} butir sudah dihitung. "
                                 "Klik baris untuk melihat aturan dan catatan.")
        else:
            self.lbl.config(text="Belum ada hasil. Jalankan semua analisis, atau jalankan per latihan di tab masing-masing.")
        self.detail.config(text="")

    def _on_pick(self, _event=None):
        iid = self.table.selected_iid()
        if iid is None:
            return
        r = self._results[int(iid)]
        lines = [f"[{r.code}] Aturan: {r.rule}"]
        lines += [f"Catatan: {n}" for n in r.notes]
        lines += [f"PERINGATAN: {w}" for w in r.warnings]
        self.detail.config(text="\n".join(lines))

    # ------------------------------------------------------------------
    def run_all(self):
        app = self.app
        if app.df is None:
            messagebox.showinfo("Ringkasan", "Muat file XES terlebih dahulu (tombol 'Buka XES...').")
            return
        try:
            p = app.panel1518.read_params()
        except ValueError as e:
            messagebox.showwarning("Parameter 11.15/11.18", str(e))
            return
        df, cases = app.df, app.cases

        def work():
            return (ex_11_7.run_all(df, cases),
                    ex_11_15_18.run_all(df, cases, p["activity"], p["n"]),
                    ex_11_22.run_all(df, cases))

        def done(res):
            r117, r1518, r1122 = res
            app.panel117.load_results(r117)
            app.panel1518.load_results(r1518, p)
            app.panel1122.load_results(r1122)
            app.status_done("Seluruh analisis (8 butir) selesai dihitung.")

        app.run_task("Menghitung seluruh analisis (8 butir)...", work, done)

    def reset_all(self):
        self.app.panel117.reset()
        self.app.panel1518.reset()
        self.app.panel1122.reset()

    # ------------------------------------------------------------------
    def _need_results(self) -> bool:
        if not self._results:
            messagebox.showinfo("Ekspor", "Belum ada hasil. Jalankan analisis terlebih dahulu.")
            return False
        return True

    def export_summary(self):
        if not self._need_results():
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")],
                                            initialfile="ringkasan_jawaban.csv")
        if path:
            export_summary_csv(self._results, path)
            messagebox.showinfo("Ekspor", f"Ringkasan {len(self._results)} butir disimpan ke:\n{path}")

    def export_folder(self):
        if not self._need_results():
            return
        folder = filedialog.askdirectory(title="Pilih folder tujuan ekspor")
        if folder:
            files = export_all(self._results, folder)
            messagebox.showinfo("Ekspor", f"{len(files)} berkas CSV disimpan ke:\n{folder}")

    def export_html(self):
        if not self._need_results():
            return
        path = filedialog.asksaveasfilename(defaultextension=".html", filetypes=[("HTML", "*.html")],
                                            initialfile="laporan_bpic17.html")
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(build_html(self._results, self.app.report_meta()))
            messagebox.showinfo("Laporan", f"Laporan HTML disimpan ke:\n{os.path.abspath(path)}")
