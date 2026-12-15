"""Dialog pemetaan kolom untuk impor CSV."""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import messagebox, ttk

from engine.importer import (SEPARATOR_CHOICES, TARGET_LABELS, TARGETS, guess_mapping, read_preview,
                             separator_from_choice)
from engine.loader import XesLoadError

NONE = "(tidak ada)"


class CsvMappingDialog(tk.Toplevel):
    def __init__(self, master, path: str):
        super().__init__(master)
        self.title("Impor CSV - pemetaan kolom")
        self.transient(master)
        self.result = None
        self.path = path
        self.columns: list = []
        self.combos: dict = {}

        ttk.Label(self, text=os.path.basename(path), font=("TkDefaultFont", 10, "bold")).pack(
            anchor="w", padx=10, pady=(10, 2))
        ttk.Label(self, text="Pilih kolom CSV untuk tiap peran. Kolom bertanda * wajib.").pack(anchor="w", padx=10)

        row = ttk.Frame(self, padding=(10, 8))
        row.pack(fill="x")
        ttk.Label(row, text="Pemisah kolom:").pack(side="left")
        self.sep = tk.StringVar(value=SEPARATOR_CHOICES[0])
        cb = ttk.Combobox(row, textvariable=self.sep, values=SEPARATOR_CHOICES, state="readonly", width=18)
        cb.pack(side="left", padx=6)
        cb.bind("<<ComboboxSelected>>", lambda _e: self._load_preview())

        self.preview = ttk.Treeview(self, show="headings", height=7)
        self.preview.pack(fill="x", padx=10)

        form = ttk.Frame(self, padding=10)
        form.pack(fill="x")
        for i, t in enumerate(TARGETS):
            ttk.Label(form, text=TARGET_LABELS[t]).grid(row=i, column=0, sticky="w", pady=2)
            var = tk.StringVar(value=NONE)
            c = ttk.Combobox(form, textvariable=var, state="readonly", width=34)
            c.grid(row=i, column=1, sticky="w", padx=8, pady=2)
            self.combos[t] = (var, c)

        opt = ttk.Frame(self, padding=(10, 0))
        opt.pack(fill="x")
        ttk.Label(opt, text="Format timestamp (opsional):").pack(side="left")
        self.fmt = tk.StringVar()
        ttk.Entry(opt, textvariable=self.fmt, width=22).pack(side="left", padx=6)
        ttk.Label(opt, text="mis. %d/%m/%Y %H:%M:%S; kosong = deteksi otomatis").pack(side="left")
        self.dayfirst = tk.BooleanVar(value=False)
        ttk.Checkbutton(self, text="Tanggal berformat hari-dulu (31/12/2026)", variable=self.dayfirst).pack(
            anchor="w", padx=10, pady=4)

        btn = ttk.Frame(self, padding=10)
        btn.pack(fill="x")
        ttk.Button(btn, text="Batal", command=self.destroy).pack(side="right")
        ttk.Button(btn, text="Impor", command=self._ok).pack(side="right", padx=6)

        self._load_preview()
        if self.winfo_exists():
            self.grab_set()

    def _load_preview(self):
        try:
            df = read_preview(self.path, separator_from_choice(self.sep.get()), nrows=8)
        except XesLoadError as e:
            messagebox.showerror("Gagal membaca CSV", str(e), parent=self)
            self.destroy()
            return
        self.columns = [str(c) for c in df.columns]
        self.preview["columns"] = self.columns
        for c in self.columns:
            self.preview.heading(c, text=c)
            self.preview.column(c, width=110, minwidth=50, anchor="w")
        self.preview.delete(*self.preview.get_children())
        for r in df.itertuples(index=False, name=None):
            self.preview.insert("", "end", values=["" if v is None or v != v else v for v in r])
        guess = guess_mapping(self.columns)
        for t, (var, cb) in self.combos.items():
            cb["values"] = [NONE] + self.columns
            var.set(guess.get(t) or NONE)

    def _ok(self):
        mapping = {t: (None if var.get() == NONE else var.get()) for t, (var, _c) in self.combos.items()}
        from engine.importer import REQUIRED_TARGETS
        for t in REQUIRED_TARGETS:
            if not mapping[t]:
                messagebox.showwarning("Pemetaan belum lengkap",
                                       f"Pilih kolom untuk '{TARGET_LABELS[t]}'.", parent=self)
                return
        chosen = [v for v in mapping.values() if v]
        if len(set(chosen)) != len(chosen):
            messagebox.showwarning("Pemetaan tidak valid",
                                   "Satu kolom tidak boleh dipakai untuk dua peran.", parent=self)
            return
        self.result = dict(mapping=mapping, sep=separator_from_choice(self.sep.get()),
                           ts_format=self.fmt.get().strip() or None, dayfirst=self.dayfirst.get())
        self.destroy()

    @classmethod
    def ask(cls, master, path: str):
        dlg = cls(master, path)
        if dlg.winfo_exists():
            master.wait_window(dlg)
        return dlg.result
