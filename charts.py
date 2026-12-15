"""Grafik batang sederhana di atas tk.Canvas (tanpa matplotlib)."""
from __future__ import annotations

import math
import tkinter as tk


class BarChart(tk.Canvas):
    def __init__(self, master, title: str = "", height: int = 170, color: str = "#1565c0"):
        super().__init__(master, height=height, background="white",
                         highlightthickness=1, highlightbackground="#cfd8dc")
        self.title_text, self.color = title, color
        self.labels: list = []
        self.values: list = []
        self.bind("<Configure>", lambda _e: self.redraw())

    def set(self, labels, values):
        self.labels, self.values = list(labels), list(values)
        self.redraw()

    def redraw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        self.create_text(8, 10, text=self.title_text, anchor="w", font=("TkDefaultFont", 9, "bold"))
        if not self.values or w < 60:
            self.create_text(w / 2, h / 2, text="(tidak ada data)", fill="#78909c")
            return
        n, vmax = len(self.values), max(self.values) or 1
        left, right, top, bottom = 10, w - 10, 28, h - 30
        slot = (right - left) / n
        bw = max(2.0, slot * 0.72)
        step = max(1, math.ceil(n * 56 / max(1, right - left)))
        for i, (lab, v) in enumerate(zip(self.labels, self.values)):
            x0 = left + i * slot + (slot - bw) / 2
            y0 = bottom - (bottom - top) * v / vmax
            self.create_rectangle(x0, y0, x0 + bw, bottom, fill=self.color, outline="")
            if bw >= 22:
                self.create_text(x0 + bw / 2, y0 - 7, text=f"{v:,}", font=("TkDefaultFont", 7))
            if i % step == 0:
                self.create_text(x0 + bw / 2, bottom + 4, text=str(lab)[:11], anchor="n",
                                 font=("TkDefaultFont", 7))
        self.create_line(left, bottom, right, bottom, fill="#90a4ae")
