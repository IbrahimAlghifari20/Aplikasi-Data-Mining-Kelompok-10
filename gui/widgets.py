"""Widget Tkinter yang dipakai bersama oleh semua panel latihan."""
from __future__ import annotations

import re
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import pandas as pd

from engine.columns import ACT, LC, RES, TS
from engine.export import export_cases_csv, export_events_csv
from engine.overview import case_events
from engine.results import AnalysisResult

MAX_ROWS_SHOWN = 5000


def fmt(v) -> str:
    """Format sel tabel: kosong untuk NaN/None/NaT, 4 desimal untuk float."""
    if v is None:
        return ""
    try:
        if pd.isna(v):
            return ""
    except (TypeError, ValueError):
        pass
    if isinstance(v, float):
        return f"{v:.4f}"
    return str(v)


def safe_name(text: str) -> str:
    return re.sub(r"[^0-9A-Za-z]+", "_", text).strip("_")


class SortableTree(ttk.Frame):
    """Treeview + scrollbar. Klik header untuk mengurutkan."""

    def __init__(self, master, columns, widths=None, height=15):
        super().__init__(master)
        self.tree = ttk.Treeview(self, show="headings", height=height)
        vs = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        hs = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vs.set, xscrollcommand=hs.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vs.grid(row=0, column=1, sticky="ns")
        hs.grid(row=1, column=0, sticky="ew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.columns: list = []
        self._rev: dict = {}
        self.configure_columns(columns, widths)

    def configure_columns(self, columns, widths=None):
        self.columns = list(columns)
        self._rev = {}
        self.clear()
        self.tree["columns"] = self.columns
        for c in self.columns:
            self.tree.heading(c, text=c, command=lambda c=c: self._sort(c))
            self.tree.column(c, width=(widths or {}).get(c, 120), minwidth=50, anchor="w")

    def clear(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

    def fill(self, rows, tags=None, iids=None):
        self.clear()
        for i, r in enumerate(list(rows)):
            kw = {}
            if tags is not None and tags[i]:
                kw["tags"] = tags[i]
            if iids is not None:
                kw["iid"] = iids[i]
            self.tree.insert("", "end", values=r, **kw)

    def selected_iid(self):
        sel = self.tree.selection()
        return sel[0] if sel else None

    def selected_value(self, column: str):
        """Nilai kolom pada baris terpilih sebagai string (tree.set tidak mengubah tipe)."""
        iid = self.selected_iid()
        return None if iid is None else self.tree.set(iid, column)

    def _sort(self, col):
        rev = self._rev.get(col, False)
        items = [(self.tree.set(i, col), i) for i in self.tree.get_children("")]

        def key(x):
            try:
                return (0, float(x[0].replace(",", "")), "")
            except ValueError:
                return (1, 0.0, x[0])

        items.sort(key=key, reverse=rev)
        for idx, (_, i) in enumerate(items):
            self.tree.move(i, "", idx)
        self._rev[col] = not rev


class CaseDetail(ttk.Frame):
    """Urutan event satu case; event yang menjadi bukti ditandai (warna + kolom 'bukti')."""

    COLS = ["no", TS, ACT, LC, RES, "bukti"]
    WIDTHS = {"no": 45, TS: 210, ACT: 250, LC: 100, RES: 110, "bukti": 60}
    EMPTY = "Pilih sebuah case untuk melihat urutan event-nya."

    def __init__(self, master, height=8):
        super().__init__(master)
        self.lbl = ttk.Label(self, text=self.EMPTY, justify="left")
        self.lbl.pack(anchor="w")
        self.table = SortableTree(self, self.COLS, self.WIDTHS, height=height)
        self.table.pack(fill="both", expand=True)
        self.table.tree.tag_configure("hit", background="#fff3b0")

    def clear(self, message: str | None = None):
        self.table.clear()
        self.lbl.config(text=message or self.EMPTY)

    def show(self, df: pd.DataFrame, case_id: str, highlight=(), header: str = "", highlighter=None):
        ev = case_events(df, case_id)
        if ev.empty:
            self.clear(f"Case {case_id} tidak ditemukan.")
            return
        ev = ev.reindex(columns=["no", TS, ACT, LC, RES])
        if highlighter is not None:
            hit = highlighter(ev).fillna(False).astype(bool)
        elif highlight:
            hit = ev[ACT].isin(list(highlight))
        else:
            hit = pd.Series(False, index=ev.index)
        rows, tags = [], []
        for (no, ts, act, lc, res), h in zip(ev.itertuples(index=False, name=None), hit):
            rows.append((fmt(no), fmt(ts), fmt(act), fmt(lc), fmt(res), "●" if h else ""))
            tags.append(("hit",) if h else None)
        self.table.fill(rows, tags=tags)
        self.lbl.config(text=header or f"Case {case_id}: {len(ev)} event (urutan sesuai trace)")


def open_case_window(master, df, case_id, highlight=(), header="", highlighter=None):
    win = tk.Toplevel(master)
    win.title(f"Rincian case {case_id}")
    win.geometry("900x440")
    d = CaseDetail(win, height=16)
    d.pack(fill="both", expand=True, padx=8, pady=8)
    d.show(df, case_id, highlight, header, highlighter)


class ResultBrowser(ttk.Frame):
    """Daftar case hasil sebuah analisis + pencarian + rincian case + ekspor CSV.

    get_df   : fungsi tanpa argumen -> DataFrame log aktif (atau None)
    describe : fungsi (df, case_id) -> teks keterangan/validitas kategori (opsional)
    """

    def __init__(self, master, get_df, describe=None):
        super().__init__(master)
        self.get_df = get_df
        self.describe = describe
        self.result: AnalysisResult | None = None
        self._view: pd.DataFrame | None = None

        bar = ttk.Frame(self)
        bar.pack(fill="x")
        ttk.Label(bar, text="Cari case ID:").pack(side="left")
        self.search = tk.StringVar()
        self.search.trace_add("write", lambda *_: self._refresh())
        ttk.Entry(bar, textvariable=self.search, width=30).pack(side="left", padx=6)
        self.lbl_count = ttk.Label(bar, text="")
        self.lbl_count.pack(side="left", padx=8)
        ttk.Button(bar, text="Ekspor semua case hasil ini (CSV)", command=self.export).pack(side="right")
        ttk.Button(bar, text="Ekspor bukti event (CSV)", command=self.export_events).pack(side="right", padx=6)
        ttk.Button(bar, text="Buka rincian case", command=self.open_window).pack(side="right")

        pw = ttk.PanedWindow(self, orient="vertical")
        pw.pack(fill="both", expand=True, pady=6)
        self.table = SortableTree(pw, ["case_id"], height=7)
        pw.add(self.table, weight=3)
        self.table.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.table.tree.bind("<Double-1>", lambda _e: self.open_window())
        self.detail = CaseDetail(pw, height=7)
        pw.add(self.detail, weight=2)

    # ------------------------------------------------------------------
    def clear(self):
        self.result = None
        self._view = None
        self.search.set("")
        self.table.configure_columns(["case_id"])
        self.lbl_count.config(text="")
        self.detail.clear()

    def show(self, result: AnalysisResult):
        self.result = result
        self.search.set("")
        ev = result.evidence
        widths = {"case_id": 230, "start": 190, "end": 190, "first_occurrence": 190,
                  "last_event_ts": 190, "last_activity": 130}
        self.table.configure_columns(list(ev.columns), widths)
        self.detail.clear()
        self._refresh()

    def _refresh(self):
        if self.result is None:
            return
        ev = self.result.evidence
        q = self.search.get().strip().lower()
        view = ev[ev["case_id"].astype(str).str.lower().str.contains(q, regex=False)] if q else ev
        self._view = view
        shown = view.head(MAX_ROWS_SHOWN)
        self.table.fill([tuple(fmt(v) for v in row) for row in shown.itertuples(index=False, name=None)])
        note = f" (ditampilkan {len(shown):,} pertama; gunakan pencarian)" if len(view) > MAX_ROWS_SHOWN else ""
        self.lbl_count.config(text=f"{len(view):,} dari {len(ev):,} case{note}")

    def _on_select(self, _event=None):
        cid = self.table.selected_value("case_id")
        df = self.get_df()
        if cid is None or df is None or self.result is None:
            return
        header = self.describe(df, cid) if self.describe else ""
        self.detail.show(df, cid, self.result.highlight, header, self.result.highlighter)

    def open_window(self):
        cid = self.table.selected_value("case_id")
        df = self.get_df()
        if cid is None or df is None or self.result is None:
            messagebox.showinfo("Rincian case", "Pilih sebuah case pada daftar terlebih dahulu.")
            return
        header = self.describe(df, cid) if self.describe else ""
        open_case_window(self, df, cid, self.result.highlight, header, self.result.highlighter)

    def export(self):
        if self.result is None or self.result.evidence.empty:
            messagebox.showinfo("Ekspor", "Tidak ada case untuk diekspor.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV", "*.csv")],
            initialfile=f"case_{safe_name(self.result.code)}.csv")
        if path:
            export_cases_csv(self.result, path)
            messagebox.showinfo("Ekspor", f"{self.result.n_cases:,} case ({self.result.code}) disimpan ke:\n{path}")

    def export_events(self):
        r = self.result
        if r is None or r.evidence_events is None or r.evidence_events.empty:
            messagebox.showinfo("Ekspor", "Hasil ini tidak memiliki bukti event tersendiri "
                                          "(lihat rincian case, atau ekspor daftar case).")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV", "*.csv")],
            initialfile=f"bukti_event_{safe_name(r.code)}.csv")
        if path:
            export_events_csv(r, path)
            messagebox.showinfo("Ekspor", f"{len(r.evidence_events):,} event bukti ({r.code}) disimpan ke:\n{path}")
