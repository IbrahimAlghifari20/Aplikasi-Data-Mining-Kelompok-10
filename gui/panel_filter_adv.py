"""Tab Filter Lanjutan: filter level event, atribut case, start/end, zona waktu, ekspor XES."""
from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from engine.columns import ACT, LC
from engine.filters import case_attributes


def _split(text: str) -> tuple:
    return tuple(x.strip() for x in text.split(";") if x.strip())


class PanelFilterAdv(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, padding=10)
        self.app = app
        self.v = {k: tk.StringVar() for k in ("prefix", "attr", "lo", "hi", "vals", "tz")}
        self.v["tz"].set("asli")

        lists = ttk.Frame(self)
        lists.pack(fill="both", expand=True)
        self.boxes = {}
        titles = (("life", "Lifecycle dipertahankan"), ("keep", "Event aktivitas dipertahankan"),
                  ("start", "Start activity"), ("end", "End activity"))
        for i, (key, title) in enumerate(titles):
            f = ttk.LabelFrame(lists, text=title, padding=4)
            f.grid(row=0, column=i, sticky="nsew", padx=3)
            lists.columnconfigure(i, weight=1)
            box = tk.Listbox(f, selectmode="multiple", exportselection=False, height=12)
            sb = ttk.Scrollbar(f, command=box.yview)
            box.configure(yscrollcommand=sb.set)
            box.pack(side="left", fill="both", expand=True)
            sb.pack(side="left", fill="y")
            self.boxes[key] = box
        lists.rowconfigure(0, weight=1)

        form = ttk.Frame(self)
        form.pack(fill="x", pady=8)

        def row(r, label, widget):
            ttk.Label(form, text=label).grid(row=r, column=0, sticky="w", pady=2)
            widget.grid(row=r, column=1, sticky="w", padx=8)

        row(0, "Awalan nama aktivitas (pisahkan ;)", ttk.Entry(form, textvariable=self.v["prefix"], width=40))
        self.cmb = ttk.Combobox(form, textvariable=self.v["attr"], state="readonly", width=38)
        row(1, "Atribut case", self.cmb)
        rng = ttk.Frame(form)
        ttk.Entry(rng, textvariable=self.v["lo"], width=14).pack(side="left")
        ttk.Label(rng, text=" s/d ").pack(side="left")
        ttk.Entry(rng, textvariable=self.v["hi"], width=14).pack(side="left")
        row(2, "Rentang angka (tanpa pemisah ribuan)", rng)
        row(3, "atau nilai teks (pisahkan ;)", ttk.Entry(form, textvariable=self.v["vals"], width=40))
        row(4, "Zona waktu filter tanggal", ttk.Combobox(
            form, textvariable=self.v["tz"], width=38, values=("asli", "UTC", "+07:00", "Asia/Jakarta")))

        bar = ttk.Frame(self)
        bar.pack(fill="x")
        ttk.Button(bar, text="Terapkan filter", command=lambda: app.panel_filter.apply()).pack(side="left")
        ttk.Button(bar, text="Reset semua", command=lambda: app.panel_filter.reset()).pack(side="left", padx=6)
        ttk.Button(bar, text="Simpan sublog (XES)...", command=self.export_xes).pack(side="right")

    def _picked(self, key):
        box = self.boxes[key]
        return tuple(box.get(i) for i in box.curselection())

    def values(self) -> dict:
        num = lambda k: float(self.v[k].get().strip().replace(",", ".")) if self.v[k].get().strip() else None
        lo, hi, vals = num("lo"), num("hi"), _split(self.v["vals"].get())
        use_attr = lo is not None or hi is not None or bool(vals)
        return dict(lifecycles=self._picked("life"), keep_activities=self._picked("keep"),
                    starts=self._picked("start"), ends=self._picked("end"),
                    prefixes=_split(self.v["prefix"].get()), tz=self.v["tz"].get().strip() or "asli",
                    attr=self.v["attr"].get() if use_attr else "", attr_min=lo, attr_max=hi, attr_values=vals)

    def clear(self):
        for var in self.v.values():
            var.set("")
        self.v["tz"].set("asli")
        for box in self.boxes.values():
            box.selection_clear(0, "end")

    def on_data(self):
        df = self.app.df_full
        self.clear()
        for box in self.boxes.values():
            box.delete(0, "end")
        if df is None:
            return
        acts = sorted(df[ACT].dropna().astype(str).unique())
        for key in ("keep", "start", "end"):
            self.boxes[key].insert("end", *acts)
        if LC in df.columns:
            self.boxes["life"].insert("end", *sorted(df[LC].dropna().astype(str).unique()))
        self.cmb.config(values=case_attributes(df))

    def export_xes(self):
        df = self.app.df
        if df is None:
            messagebox.showinfo("Ekspor XES", "Buka event log dulu.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".xes", filetypes=[("XES", "*.xes")],
                                            initialfile="sublog.xes")
        if not path:
            return

        def work():
            import pm4py
            out = df[[c for c in df.columns if not str(c).startswith("@@")]]
            pm4py.write_xes(out, path, case_id_key="case:concept:name")

        self.app.run_task("Menyimpan sublog XES...", work,
                          lambda _r: messagebox.showinfo("Ekspor XES", f"Sublog disimpan ke:\n{path}"))
