"""GUI Tkinter: Process Mining Analyzer (General-Purpose ala Disco + PM4Py Discovery & Studi Kasus)."""
from __future__ import annotations

import os
import platform
import queue
import sys
import threading
import tkinter as tk
from importlib import metadata
from tkinter import filedialog, messagebox, ttk

import pandas as pd

from engine.filters import FilterSpec, apply_filters
from engine.importer import load_csv
from engine.loader import XesLoadError, load_xes
from engine.overview import activity_frequency, build_overview, case_table

from .dialog_csv import CsvMappingDialog
from .panel_discovery import PanelDiscovery
from .panel_filter import PanelFilter
from .panel_filter_adv import PanelFilterAdv
from .panel_map import PanelMap
from .panel_overview import PanelOverview
from .panel_patterns import PanelPatterns
from .panel_variants import PanelVariants
from .widgets import MAX_ROWS_SHOWN, CaseDetail, SortableTree, fmt
from .worker import run_async


def _ver(pkg: str) -> str:
    try:
        return metadata.version(pkg)
    except metadata.PackageNotFoundError:
        return "tidak terpasang"


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Process Mining Analyzer (PM4Py Desktop)")
        self.geometry("1240x800")
        self.minsize(1000, 640)
        self._configure_style()

        self.df: pd.DataFrame | None = None          # data aktif (setelah filter)
        self.df_full: pd.DataFrame | None = None     # data asli hasil impor
        self.cases: pd.DataFrame | None = None
        self.ov = None
        self.ov_full = None
        self.filter_spec = FilterSpec()
        self.q: queue.Queue = queue.Queue()
        self.busy = False
        self.file_name = ""
        self._results: dict = {}
        self.ready_text = "Belum ada file. Klik 'Buka event log...'."

        self._build_menu()
        self._build_top()
        self._build_tabs()
        self.after(100, self._poll)

    @staticmethod
    def _configure_style():
        style = ttk.Style()
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("TNotebook.Tab", padding=(10, 5))
        style.configure("Treeview", rowheight=23)
        style.configure("Treeview.Heading", font=("TkDefaultFont", 9, "bold"))

    # ---------------------------------------------------------------- layout
    def _build_menu(self):
        m = tk.Menu(self)
        f = tk.Menu(m, tearoff=0)
        f.add_command(label="Buka event log (XES / CSV)...", command=self.open_file)
        f.add_command(label="Reset semua filter", command=self.reset_all_filters)
        f.add_separator()
        f.add_command(label="Keluar", command=self.destroy)
        m.add_cascade(label="File", menu=f)
        h = tk.Menu(m, tearoff=0)
        h.add_command(label="About", command=self.show_about)
        m.add_cascade(label="Bantuan", menu=h)
        self.config(menu=m)

    def _build_top(self):
        top = ttk.Frame(self, padding=(8, 8, 8, 4))
        top.pack(fill="x")
        self.btn_open = ttk.Button(top, text="Buka event log (XES / CSV)...", command=self.open_file)
        self.btn_open.pack(side="left")
        self.status = tk.StringVar(value=self.ready_text)
        ttk.Label(top, textvariable=self.status, font=("TkDefaultFont", 9, "bold")).pack(side="left", padx=12)

        self.btn_reset_filter = ttk.Button(top, text="Reset Filter", command=self.reset_all_filters)
        self.lbl_filter_badge = tk.Label(
            top, text="Filter: Semua Data", bg="#e3f2fd", fg="#0d47a1",
            padx=8, pady=2, font=("TkDefaultFont", 8, "bold"),
        )
        self.btn_reset_filter.pack(side="right", padx=(4, 0))
        self.btn_reset_filter.config(state="disabled")
        self.lbl_filter_badge.pack(side="right")

        self.bar = ttk.Progressbar(self, mode="indeterminate")
        self.bar.pack(fill="x", padx=8, pady=(0, 2))

    def _build_tabs(self):
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=8, pady=(2, 8))
        self.nb.bind("<<NotebookTabChanged>>", self._on_tab)

        # 1. Peta Proses (DFG ala Disco)
        self.panel_map = PanelMap(self.nb, self)
        self.nb.add(self.panel_map, text="Peta Proses")

        # 2. Model Proses (Petri Net Discovery & Evaluasi PM4Py - Tahap 2)
        self.panel_discovery = PanelDiscovery(self.nb, self)
        self.nb.add(self.panel_discovery, text="Model Proses (Petri Net)")

        # 3. Overview & Statistik (KPI + Grafik + Tabel Aktivitas/Resource)
        self.panel_overview = PanelOverview(self.nb, self)
        self.nb.add(self.panel_overview, text="Overview & Statistik")

        # 4. Varian
        self.panel_variants = PanelVariants(self.nb, self)
        self.nb.add(self.panel_variants, text="Varian")

        # 5. Case Explorer
        t3 = ttk.Frame(self.nb, padding=8)
        self.nb.add(t3, text="Case Explorer")
        bar = ttk.Frame(t3)
        bar.pack(fill="x")
        ttk.Label(bar, text="Cari case ID:").pack(side="left")
        self.search = tk.StringVar()
        self.search.trace_add("write", lambda *_: self._refresh_cases())
        ttk.Entry(bar, textvariable=self.search, width=34).pack(side="left", padx=6)
        self.lbl_count = ttk.Label(bar, text="")
        self.lbl_count.pack(side="left", padx=8)
        ttk.Button(bar, text="Ekspor daftar case (CSV)", command=self.export_cases).pack(side="right")

        pw = ttk.PanedWindow(t3, orient="vertical")
        pw.pack(fill="both", expand=True, pady=6)
        self.case_tree = SortableTree(
            pw, ["case_id", "n_events", "start", "end", "duration_days"],
            {"case_id": 240, "n_events": 80, "start": 190, "end": 190, "duration_days": 120}, height=9)
        pw.add(self.case_tree, weight=3)
        self.case_tree.tree.bind("<<TreeviewSelect>>", self._on_case_select)
        self.case_detail = CaseDetail(pw, height=8)
        pw.add(self.case_detail, weight=2)

        # 6. Filter
        self.panel_filter = PanelFilter(self.nb, self)
        self.nb.add(self.panel_filter, text="Filter")
        self.panel_filter_adv = PanelFilterAdv(self.nb, self)
        self.nb.add(self.panel_filter_adv, text="Filter Lanjutan")

        # 7. Analisis Pola & Kinerja (General-Purpose: Outcome/Endpoint, Rework & Resource, Sequence, Durasi)
        self.panel_patterns = PanelPatterns(self.nb, self)
        self.nb.add(self.panel_patterns, text="Analisis Pola & Kinerja")

        # 8. Dataset & Aturan Log
        t1 = ttk.Frame(self.nb, padding=8)
        self.nb.add(t1, text="Dataset & Status")
        self.info = tk.Text(t1, height=16, wrap="word", state="disabled")
        self.info.pack(fill="both", expand=True)
        self._set_text(self.info, "Belum ada dataset dimuat. Klik 'Buka event log (XES / CSV)...' di kiri atas.")

    def report_meta(self) -> dict:
        from datetime import datetime
        n_cases = 0 if self.cases is None else len(self.cases)
        n_events = 0 if self.df is None else len(self.df)
        return {
            "File": self.file_name or "-",
            "Filter aktif": "; ".join(self.filter_spec.describe()) or "tidak ada",
            "Jumlah case": f"{n_cases:,}",
            "Jumlah event": f"{n_events:,}",
            "Dibuat": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "Python": sys.version.split()[0],
            "PM4Py": _ver("pm4py"),
            "pandas": _ver("pandas"),
        }

    # --------------------------------------------------------------- helpers
    @staticmethod
    def _set_text(widget: tk.Text, text: str):
        widget.config(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text)
        widget.config(state="disabled")

    def _set_busy(self, busy: bool):
        self.busy = busy
        self.btn_open.config(state="disabled" if busy else "normal")
        if busy:
            self.bar.start(12)
        else:
            self.bar.stop()

    def status_done(self, message: str):
        self.status.set(f"{self.ready_text}  |  {message}")

    def run_task(self, label: str, fn, on_done, on_error=None):
        """Jalankan fn() di background thread dengan indikator progres; hasil -> on_done di GUI."""
        if self.busy:
            messagebox.showinfo("Sedang bekerja", "Tunggu proses yang sedang berjalan selesai.")
            return
        self._set_busy(True)
        self.status.set(label)

        def ok(val):
            self._set_busy(False)
            on_done(val)

        def err(e):
            self._set_busy(False)
            self.status.set(self.ready_text)
            if on_error is not None:
                on_error(e)
            else:
                messagebox.showerror("Kesalahan", f"{type(e).__name__}: {e}")

        run_async(self, fn, ok, err)

    # ------------------------------------------------------------ F01 / F08 import
    def open_file(self):
        if self.busy:
            return
        path = filedialog.askopenfilename(
            title="Pilih file event log",
            filetypes=[("Event log (XES / CSV)", "*.xes *.xes.gz *.csv *.tsv *.txt"),
                       ("XES event log", "*.xes *.xes.gz"), ("CSV", "*.csv *.tsv *.txt"),
                       ("Semua file", "*.*")])
        if not path:
            return
        opts = None
        if path.lower().endswith((".csv", ".tsv", ".txt")):
            opts = CsvMappingDialog.ask(self, path)
            if opts is None:
                return
        self._set_busy(True)
        self.status.set("Memulai...")
        threading.Thread(target=self._worker, args=(path, opts), daemon=True).start()

    def _worker(self, path: str, opts=None):
        """Thread terpisah; berkomunikasi dengan GUI hanya lewat queue."""
        try:
            progress = lambda m: self.q.put(("progress", m))  # noqa: E731
            if opts is not None:
                df, rep = load_csv(path, progress=progress, **opts)
            else:
                df, rep = load_xes(path, progress=progress)
            self.q.put(("progress", "Menghitung ringkasan dan tabel case..."))
            cases = case_table(df)
            ov = build_overview(df, cases)
            freq = activity_frequency(df)
            self.q.put(("done", dict(path=path, df=df, rep=rep, cases=cases, ov=ov, freq=freq)))
        except XesLoadError as e:
            self.q.put(("error", str(e)))
        except Exception as e:  # noqa: BLE001
            self.q.put(("error", f"Terjadi kesalahan tak terduga: {type(e).__name__}: {e}"))

    def _poll(self):
        try:
            while True:
                kind, payload = self.q.get_nowait()
                if kind == "progress":
                    self.status.set(payload)
                elif kind == "error":
                    self._set_busy(False)
                    self.status.set(self.ready_text)
                    messagebox.showerror("Gagal memuat event log", payload)
                elif kind == "done":
                    self._set_busy(False)
                    self._on_loaded(payload)
        except queue.Empty:
            pass
        self.after(100, self._poll)

    def _on_loaded(self, r: dict):
        self.df, self.df_full, self.cases = r["df"], r["df"], r["cases"]
        rep, ov = r["rep"], r["ov"]
        self.ov = self.ov_full = ov
        self.filter_spec = FilterSpec()
        self.file_name = os.path.basename(r["path"])
        self._set_ready(ov)

        lines = [
            f"File            : {os.path.basename(r['path'])}",
            f"Lokasi          : {r['path']}",
            "Status impor    : BERHASIL",
            f"Jumlah case     : {rep.n_cases:,}",
            f"Jumlah event    : {rep.n_events:,}",
            f"Jumlah aktivitas: {ov.n_activities:,}",
            f"case:concept:name    : ada",
            f"concept:name         : ada",
            f"time:timestamp       : ada",
            f"lifecycle:transition : {'ada' if rep.has_lifecycle else 'TIDAK ada'}",
            f"org:resource         : {'ada' if rep.has_resource else 'TIDAK ada'}",
            "",
            f"Atribut tersedia ({len(rep.attributes)}):",
            "  " + ", ".join(rep.attributes),
        ]
        if rep.warnings:
            lines += ["", "Peringatan:"] + [f"  - {w}" for w in rep.warnings]
        self._set_text(self.info, "\n".join(lines))

        self.panel_filter.on_data()
        self._refresh_filtered(ov, r["freq"])

    def _set_ready(self, ov):
        text = f"OK: {self.file_name} - {ov.n_cases:,} case, {ov.n_events:,} event"
        if self.ov_full is not None and ov.n_cases != self.ov_full.n_cases:
            text += f" (difilter dari {self.ov_full.n_cases:,} case)"
        self.ready_text = text
        self.status.set(text)

        desc = self.filter_spec.describe()
        if desc:
            self.lbl_filter_badge.config(text=f"Filter Aktif ({len(desc)})", bg="#fff3cd", fg="#856404")
            self.btn_reset_filter.config(state="normal")
        else:
            self.lbl_filter_badge.config(text="Filter: Semua Data", bg="#e3f2fd", fg="#0d47a1")
            self.btn_reset_filter.config(state="disabled")

    def _refresh_filtered(self, ov, freq):
        """Segarkan semua tampilan yang bergantung pada data aktif (setelah impor atau filter)."""
        self.ov = ov
        self._set_ready(ov)
        self.panel_overview.refresh(self.df, self.cases, ov, freq)

        self.search.set("")
        self._refresh_cases()
        self.case_detail.clear()
        for p in (self.panel_map, self.panel_discovery, self.panel_variants, self.panel_patterns):
            p.on_data()
        self.panel_filter.refresh_stats()

    def apply_filter(self, spec: FilterSpec):
        """Terapkan filter ke data asli (di background); semua tab memakai hasilnya."""
        full = self.df_full
        if full is None:
            return

        def work():
            df = apply_filters(full, spec)
            if df.empty:
                raise ValueError("Filter menghasilkan 0 case. Longgarkan kriteria filter.")
            cases = case_table(df)
            return df, cases, build_overview(df, cases), activity_frequency(df)

        def done(res):
            self.df, self.cases, ov, freq = res
            self.filter_spec = spec
            self._refresh_filtered(ov, freq)

        self.run_task("Menerapkan filter...", work, done)

    def reset_all_filters(self):
        self.panel_filter.reset()

    def quick_filter_activity(self, activity_name: str):
        if self.df_full is None:
            return
        self.apply_filter(FilterSpec(activities=(activity_name,), act_mode="any"))

    def _on_tab(self, _event=None):
        try:
            w = self.nametowidget(self.nb.select())
        except tk.TclError:
            return
        if hasattr(w, "on_show"):
            w.on_show()

    # ------------------------------------------------------ F02 case explorer
    def _filtered_cases(self) -> pd.DataFrame:
        if self.cases is None:
            return pd.DataFrame()
        q = self.search.get().strip().lower()
        c = self.cases
        return c[c["case_id"].str.lower().str.contains(q, regex=False)] if q else c

    def _refresh_cases(self):
        if self.cases is None:
            return
        c = self._filtered_cases()
        shown = c.head(MAX_ROWS_SHOWN)
        self.case_tree.fill([tuple(fmt(v) for v in row)
                             for row in shown.itertuples(index=False, name=None)])
        note = (f"  (ditampilkan {len(shown):,} pertama; persempit pencarian)"
                if len(c) > MAX_ROWS_SHOWN else "")
        self.lbl_count.config(text=f"{len(c):,} dari {len(self.cases):,} case{note}")

    def _on_case_select(self, _event=None):
        cid = self.case_tree.selected_value("case_id")
        if cid is None or self.df is None:
            return
        self.case_detail.show(self.df, cid)

    def export_cases(self):
        c = self._filtered_cases()
        if c.empty:
            messagebox.showinfo("Ekspor", "Tidak ada data untuk diekspor.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")],
                                            initialfile="daftar_case.csv")
        if path:
            c.to_csv(path, index=False, encoding="utf-8-sig")
            messagebox.showinfo("Ekspor", f"{len(c):,} case disimpan ke:\n{path}")

    # ------------------------------------------------------------------ about
    def show_about(self):
        messagebox.showinfo(
            "About",
            "Process Mining Analyzer (General-Purpose + PM4Py Discovery)\n\n"
            f"Python : {sys.version.split()[0]} ({platform.system()})\n"
            f"PM4Py  : {_ver('pm4py')}\n"
            f"pandas : {_ver('pandas')}\n",
        )


def run():
    App().mainloop()
