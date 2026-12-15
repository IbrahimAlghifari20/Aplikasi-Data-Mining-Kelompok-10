"""Panel Exercise 11.22."""
from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from engine import ex_11_22

from .panel_base import ResultsPanel


class Panel1122(ResultsPanel):
    KEY = "11.22"
    TITLE = "Exercise 11.22"
    RUN_TEXT = "Jalankan analisis 11.22"
    SUMMARY_FILE = "ringkasan_11_22.csv"
    SUMMARY_ROWS = 1
    INTRO = ("11.22: case yang memiliki O_Cancelled lalu (kemudian) O_Accepted pada posisi lebih akhir; "
             "tidak harus bersebelahan. Tekan tombol jalankan. Klik sebuah case untuk melihat timeline trace "
             "dengan pasangan Cancelled -> Accepted yang ditandai.")

    def build_params(self, frame):
        ttk.Button(frame, text="Analisis Tambahan: Level Offer ID (Section 7.3)",
                   command=self.show_offer_analysis).pack(side="left")

    def show_offer_analysis(self):
        if self.app.df is None:
            messagebox.showinfo(self.TITLE, "Muat file XES terlebih dahulu (tombol 'Buka event log...').")
            return
        
        info = ex_11_22.analyze_offer_level(self.app.df)
        win = tk.Toplevel(self)
        win.title("Analisis Tambahan: Level Offer ID (Instruksi Section 7.3)")
        win.geometry("750x420")
        win.minsize(600, 320)
        win.transient(self)

        top_f = ttk.Frame(win, padding=12)
        top_f.pack(fill="both", expand=True)

        header = ("Analisis Tambahan Berlabel Terpisah (Instruksi Proyek Section 7.3):\n"
                  "Interpretasi Multi-Offer pada Urutan O_Cancelled -> O_Accepted\n")
        lbl = ttk.Label(top_f, text=header, font=("TkDefaultFont", 10, "bold"), justify="left")
        lbl.pack(anchor="w", pady=(0, 8))

        txt = tk.Text(top_f, wrap="word", padx=8, pady=8, font=("Consolas", 10))
        txt.pack(fill="both", expand=True)

        if not info["available"]:
            content = f"Status: TIDAK TERSEDIA\nAlasan: {info['reason']}\n\n"
            content += "\n".join(info.get("notes", []))
        else:
            content = "Status: TERSEDIA (Berhasil Ditemukan)\n"
            content += f"Kolom Offer: {info['offer_column']}\n"
            content += f"Jumlah Unique Offer ID: {info['n_unique_offers']:,}\n"
            content += f"Kasus Same-Offer (Cancelled -> Accepted pada offer yang sama): {info['n_same_offer']:,}\n\n"
            content += "Ringkasan & Temuan Analisis:\n"
            content += "\n".join(info["notes"])

        txt.insert("1.0", content)
        txt.config(state="disabled")

        btn_f = ttk.Frame(top_f)
        btn_f.pack(fill="x", pady=(8, 0))
        ttk.Button(btn_f, text="Tutup", command=win.destroy).pack(side="right")

    def compute(self, df, cases, params):
        return ex_11_22.run_all(df, cases)

    def describe(self, df, case_id) -> str:
        return ex_11_22.describe_case_1122(df, case_id)
