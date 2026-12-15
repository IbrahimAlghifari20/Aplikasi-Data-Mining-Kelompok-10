"""Tab Peta Proses: directly-follows graph dengan slider aktivitas/jalur (ala Disco)."""
from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from engine.columns import LC
from engine.dfg import END, START, build_dfg, format_duration, simplify
from engine.mapscene import build_scene, scene_to_png, scene_to_svg


class PanelMap(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, padding=6)
        self.app = app
        self._dfg = None
        self._scene = None
        self._stale = True
        self._zoom = 1.0
        self._after = None
        self._node_boxes: list[tuple[float, float, float, float, str]] = []
        self._selected_act: str | None = None

        bar = ttk.Frame(self)
        bar.pack(fill="x")
        self.mode = tk.StringVar(value="freq")
        for label, val in (
            ("Frekuensi Event", "freq"),
            ("Frekuensi Case", "cases"),
            ("Waktu Rata-rata", "time"),
            ("Waktu Median", "median"),
        ):
            ttk.Radiobutton(bar, text=label, variable=self.mode, value=val, command=self.redraw).pack(side="left", padx=(0, 6))
        self.only_complete = tk.BooleanVar(value=False)
        self.chk = ttk.Checkbutton(bar, text="Hanya 'complete'", variable=self.only_complete,
                                   command=self.refresh)
        self.chk.pack(side="left", padx=6)
        ttk.Button(bar, text="Ekspor SVG...", command=self.export_svg).pack(side="right")
        ttk.Button(bar, text="Ekspor PNG...", command=self.export_png).pack(side="right", padx=4)
        ttk.Button(bar, text="Pas layar", command=self.fit).pack(side="right", padx=4)
        ttk.Button(bar, text="+", width=3, command=lambda: self.zoom(1.25)).pack(side="right")
        ttk.Button(bar, text="-", width=3, command=lambda: self.zoom(0.8)).pack(side="right", padx=2)

        sl = ttk.Frame(self)
        sl.pack(fill="x", pady=4)
        self.act = tk.DoubleVar(value=100)
        self.path = tk.DoubleVar(value=100)
        self.lbl_act = ttk.Label(sl, width=5)
        self.lbl_path = ttk.Label(sl, width=5)
        ttk.Label(sl, text="Aktivitas").pack(side="left")
        ttk.Scale(sl, from_=1, to=100, variable=self.act, length=210, command=self._on_slide).pack(side="left", padx=4)
        self.lbl_act.pack(side="left")
        ttk.Label(sl, text="Jalur").pack(side="left", padx=(18, 0))
        ttk.Scale(sl, from_=1, to=100, variable=self.path, length=210, command=self._on_slide).pack(side="left", padx=4)
        self.lbl_path.pack(side="left")
        self.btn_filter_act = ttk.Button(sl, text="Filter aktivitas terpilih", command=self._filter_selected_act, state="disabled")
        self.btn_filter_act.pack(side="right")
        self.info = ttk.Label(self, text="Buka event log untuk melihat peta proses.")
        self.info.pack(anchor="w")

        box = ttk.Frame(self)
        box.pack(fill="both", expand=True, pady=4)
        self.canvas = tk.Canvas(box, background="white", highlightthickness=1, highlightbackground="#cfd8dc")
        vs = ttk.Scrollbar(box, orient="vertical", command=self.canvas.yview)
        hs = ttk.Scrollbar(box, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=vs.set, xscrollcommand=hs.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        vs.grid(row=0, column=1, sticky="ns")
        hs.grid(row=1, column=0, sticky="ew")
        box.rowconfigure(0, weight=1)
        box.columnconfigure(0, weight=1)
        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", lambda e: self.canvas.scan_dragto(e.x, e.y, gain=1))
        self.canvas.bind("<MouseWheel>", lambda e: self.canvas.yview_scroll(-1 if e.delta > 0 else 1, "units"))
        self.canvas.bind("<Control-MouseWheel>", lambda e: self.zoom(1.1 if e.delta > 0 else 0.9))
        self.canvas.bind("<Button-4>", lambda e: self.canvas.yview_scroll(-1, "units"))
        self.canvas.bind("<Button-5>", lambda e: self.canvas.yview_scroll(1, "units"))
        ttk.Label(self, text="Tips: seret untuk menggeser, Ctrl+roda mouse untuk zoom, klik simpul aktivitas untuk inspeksi & filter cepat. "
                             "Slider 'Aktivitas' menyisakan aktivitas tersering; 'Jalur' menyisakan panah tersering.",
                  foreground="#546e7a").pack(anchor="w")
        self._update_labels()

    # ------------------------------------------------------------------ data
    def on_data(self):
        """Dipanggil saat dataset/filter berubah."""
        self._dfg, self._scene, self._stale = None, None, True
        self._node_boxes = []
        self._selected_act = None
        self.btn_filter_act.config(state="disabled")
        self.canvas.delete("all")
        df = self.app.df
        has_lc = df is not None and LC in df.columns
        self.chk.state(["!disabled"] if has_lc else ["disabled"])
        if not has_lc:
            self.only_complete.set(False)
        self.info.config(text="Membuka tab ini akan membangun peta proses." if df is not None else
                         "Buka event log untuk melihat peta proses.")
        if self._is_visible():
            self.on_show()

    def _is_visible(self) -> bool:
        try:
            return self.app.nb.select() == str(self)
        except tk.TclError:
            return False

    def on_show(self):
        if self._stale and self.app.df is not None and self._is_visible():
            if self.app.busy:
                self.after(500, self.on_show)
                return
            self.refresh()

    def refresh(self):
        df = self.app.df
        if df is None:
            return
        oc = self.only_complete.get()
        self.app.run_task("Membangun peta proses...", lambda: build_dfg(df, only_complete=oc), self._on_dfg)

    def _on_dfg(self, dfg):
        self._dfg, self._stale = dfg, False
        self.app.status.set(self.app.ready_text)
        self.redraw()

    # --------------------------------------------------------------- tampilan
    def _update_labels(self):
        self.lbl_act.config(text=f"{self.act.get():.0f}%")
        self.lbl_path.config(text=f"{self.path.get():.0f}%")

    def _on_slide(self, _v=None):
        self._update_labels()
        if self._after:
            self.after_cancel(self._after)
        self._after = self.after(120, self.redraw)

    def redraw(self):
        if self._dfg is None:
            return
        if self._dfg.empty:
            self.info.config(text="Tidak ada event untuk digambar (cek filter lifecycle).")
            self.canvas.delete("all")
            return
        s = simplify(self._dfg, self.act.get(), self.path.get())
        self._scene = build_scene(s, self.mode.get())
        self.info.config(text=(f"{len(s.nodes)} dari {self._dfg.total_nodes} aktivitas, "
                               f"{len(s.edges)} dari {self._dfg.total_edges} jalur (termasuk Start/End), "
                               f"{self._dfg.n_cases:,} case"
                               + ("; dibatasi maks. 60 aktivitas" if self._dfg.total_nodes > 60 else "")))
        self._draw()

    def _draw(self):
        sc, z, c = self._scene, self._zoom, self.canvas
        c.delete("all")
        self._node_boxes = []
        if sc is None:
            return
        fs = max(6, int(10 * z))
        for e in sc.edges:
            flat = [v * z for p in e.pts for v in p]
            c.create_line(*flat, width=max(1.0, e.width * z), fill=e.color, arrow="last",
                          arrowshape=(10 * z, 12 * z, 4 * z), smooth=len(e.pts) > 2)
            t = c.create_text(e.label_xy[0] * z, e.label_xy[1] * z, text=e.label, font=("TkDefaultFont", max(6, fs - 1)))
            bb = c.bbox(t)
            if bb:
                r = c.create_rectangle(bb[0] - 1, bb[1], bb[2] + 1, bb[3], fill="white", outline="")
                c.tag_lower(r, t)
        for n in sc.nodes:
            x0, y0, x1, y1 = (n.x - n.w / 2) * z, (n.y - n.h / 2) * z, (n.x + n.w / 2) * z, (n.y + n.h / 2) * z
            self._node_boxes.append((x0, y0, x1, y1, n.name))
            if n.kind == "act":
                c.create_rectangle(x0, y0, x1, y1, fill=n.fill, outline="#0d47a1")
            else:
                c.create_oval(x0, y0, x1, y1, fill=n.fill, outline="")
            rows = n.lines + ([n.sub] if n.sub else [])
            top = n.y - (len(rows) - 1) * 8
            for i, txt in enumerate(rows):
                bold = bool(n.sub) and i == len(rows) - 1
                c.create_text(n.x * z, (top + i * 16) * z, text=txt, fill=n.fg,
                              font=("TkDefaultFont", fs, "bold") if bold else ("TkDefaultFont", fs))
        c.configure(scrollregion=(0, 0, sc.width * z, sc.height * z))

    def _on_press(self, event):
        self.canvas.scan_mark(event.x, event.y)
        if self._dfg is None:
            return
        cx, cy = self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)
        for x0, y0, x1, y1, name in self._node_boxes:
            if x0 <= cx <= x1 and y0 <= cy <= y1:
                if name in (START, END):
                    self._selected_act = None
                    self.btn_filter_act.config(state="disabled")
                    self.info.config(text=f"Simpul {name}")
                    return
                self._selected_act = name
                self.btn_filter_act.config(state="normal")
                row = self._dfg.nodes[self._dfg.nodes["activity"] == name]
                if not row.empty:
                    ev_n = int(row.iloc[0]["n_events"])
                    cs_n = int(row.iloc[0]["n_cases"])
                    out_e = self._dfg.edges[self._dfg.edges["src"] == name]
                    avg_out = out_e["mean_sec"].mean() if not out_e.empty else float("nan")
                    self.info.config(
                        text=f"Aktivitas '{name}': {ev_n:,} event pada {cs_n:,} case | "
                             f"Rata-rata waktu keluar: {format_duration(avg_out)}"
                    )
                return

    def _filter_selected_act(self):
        if self._selected_act and hasattr(self.app, "quick_filter_activity"):
            self.app.quick_filter_activity(self._selected_act)

    def zoom(self, factor: float):
        self._zoom = max(0.2, min(3.0, self._zoom * factor))
        self._draw()

    def fit(self):
        if self._scene is None:
            return
        self.update_idletasks()
        cw, ch = max(200, self.canvas.winfo_width()), max(200, self.canvas.winfo_height())
        self._zoom = max(0.2, min(1.5, cw / self._scene.width, ch / self._scene.height))
        self._draw()

    def export_svg(self):
        if self._scene is None or not self._scene.nodes:
            messagebox.showinfo("Ekspor", "Belum ada peta proses untuk diekspor.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".svg", filetypes=[("SVG", "*.svg")],
                                            initialfile="peta_proses.svg")
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(scene_to_svg(self._scene, f"Peta proses - {self.app.file_name}"))
            messagebox.showinfo("Ekspor", f"Peta proses disimpan ke:\n{path}")

    def export_png(self):
        if self._scene is None or not self._scene.nodes:
            messagebox.showinfo("Ekspor", "Belum ada peta proses untuk diekspor.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".png", filetypes=[("PNG Image", "*.png")],
                                            initialfile="peta_proses.png")
        if path:
            scene_to_png(self._scene, path, scale=2.0)
            messagebox.showinfo("Ekspor", f"Gambar peta proses disimpan ke:\n{path}")
