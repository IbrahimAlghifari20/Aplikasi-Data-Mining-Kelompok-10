"""Tab Varian: jalur unik beserta frekuensi dan durasi."""
from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from engine.variants import variant_table

from .widgets import SortableTree

MAX_ROWS = 3000
COLS = ["no", "n_cases", "pct", "cum_pct", "n_steps", "mean_days", "trace_text"]
WIDTHS = {"no": 50, "n_cases": 80, "pct": 70, "cum_pct": 80, "n_steps": 70, "mean_days": 90, "trace_text": 600}


class PanelVariants(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, padding=8)
        self.app = app
        self._table = None
        self._stale = True

        bar = ttk.Frame(self)
        bar.pack(fill="x")
        self.lbl = ttk.Label(bar, text="Buka event log untuk melihat varian.")
        self.lbl.pack(side="left")
        ttk.Button(bar, text="Ekspor CSV...", command=self.export).pack(side="right")
        ttk.Button(bar, text="Filter ke varian terpilih", command=self.filter_selected).pack(side="right", padx=6)

        pw = ttk.PanedWindow(self, orient="vertical")
        pw.pack(fill="both", expand=True, pady=6)
        self.tree = SortableTree(pw, COLS, WIDTHS, height=12)
        pw.add(self.tree, weight=3)
        self.tree.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.detail = tk.Text(pw, height=8, wrap="word", state="disabled")
        pw.add(self.detail, weight=1)
        ttk.Label(self, text="Pilih satu atau beberapa varian (Ctrl/Shift+klik), lalu 'Filter ke varian terpilih'. "
                             "Kolom mean_days = rata-rata durasi case (hari).",
                  foreground="#546e7a").pack(anchor="w")

    def on_data(self):
        self._table, self._stale = None, True
        self.tree.clear()
        self._set_detail("")
        self.lbl.config(text="Membuka tab ini akan menghitung varian." if self.app.df is not None
                        else "Buka event log untuk melihat varian.")
        if self._visible():
            self.on_show()

    def _visible(self) -> bool:
        try:
            return self.app.nb.select() == str(self)
        except tk.TclError:
            return False

    def on_show(self):
        if self._stale and self.app.df is not None and self._visible():
            if self.app.busy:
                self.after(500, self.on_show)
                return
            df, cases = self.app.df, self.app.cases
            self.app.run_task("Menghitung varian...", lambda: variant_table(df, cases), self._done)

    def _done(self, table):
        self._table, self._stale = table, False
        self.app.status.set(self.app.ready_text)
        shown = table.head(MAX_ROWS)
        rows = [(int(r.no), f"{r.n_cases:,}", f"{r.pct:.2f}", f"{r.cum_pct:.2f}", int(r.n_steps),
                 "" if r.mean_days != r.mean_days else f"{r.mean_days:.2f}", r.trace_text)
                for r in shown.itertuples(index=False)]
        self.tree.fill(rows, iids=[str(r[0]) for r in rows])
        extra = f" (ditampilkan {MAX_ROWS:,} teratas)" if len(table) > MAX_ROWS else ""
        self.lbl.config(text=f"{len(table):,} varian dari {int(table['n_cases'].sum()):,} case{extra}")
        self._set_detail("")

    def _selected_traces(self) -> list:
        if self._table is None:
            return []
        nos = [int(i) for i in self.tree.tree.selection()]
        return [self._table.loc[n - 1, "trace"] for n in nos]

    def _on_select(self, _e=None):
        sel = self.tree.tree.selection()
        if not sel or self._table is None:
            return
        r = self._table.loc[int(sel[0]) - 1]
        lines = [f"Varian #{int(r['no'])}: {int(r['n_cases']):,} case ({r['pct']:.2f}%), "
                 f"{int(r['n_steps'])} langkah, rata-rata {r['mean_days']:.2f} hari, "
                 f"median {r['median_days']:.2f} hari", ""]
        lines += [f"{i}. {a}" for i, a in enumerate(r["trace"], 1)]
        self._set_detail("\n".join(lines))

    def _set_detail(self, text: str):
        self.detail.config(state="normal")
        self.detail.delete("1.0", "end")
        self.detail.insert("1.0", text)
        self.detail.config(state="disabled")

    def filter_selected(self):
        traces = self._selected_traces()
        if not traces:
            messagebox.showinfo("Filter varian", "Pilih minimal satu varian dulu.")
            return
        self.app.panel_filter.set_variants(traces)
        self.app.nb.select(self.app.panel_filter)
        self.app.panel_filter.apply()

    def export(self):
        if self._table is None or self._table.empty:
            messagebox.showinfo("Ekspor", "Belum ada data varian.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")],
                                            initialfile="varian.csv")
        if path:
            out = self._table.drop(columns=["trace"])
            out.to_csv(path, index=False, encoding="utf-8-sig")
            messagebox.showinfo("Ekspor", f"{len(out):,} varian disimpan ke:\n{path}")
