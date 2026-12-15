"""Tab Model Proses (Petri Net): Discovery Alpha/Inductive, Soundness & 4 Kualitas (Tahap 2: F09-F12)."""
from __future__ import annotations

import tkinter as tk

import pandas as pd
from tkinter import filedialog, messagebox, ttk

from engine.columns import LC
from engine.discovery import DiscoveryResult, discover_and_evaluate
from engine.petrinet_scene import PetriScene, build_petri_scene, petri_to_png, petri_to_svg
from engine.report import build_discovery_html


class PanelDiscovery(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, padding=6)
        self.app = app
        self._result: DiscoveryResult | None = None
        self._scene: PetriScene | None = None
        self._zoom = 1.0
        self._node_items: list[tuple[float, float, float, float, str]] = []

        # --- Bar Kontrol Atas
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(0, 4))

        ttk.Label(bar, text="Algoritma:").pack(side="left")
        self.algo = tk.StringVar(value="alpha")
        ttk.Radiobutton(bar, text="Alpha Miner (default)", variable=self.algo, value="alpha",
                        command=self._on_algo_change).pack(side="left", padx=(4, 8))
        ttk.Radiobutton(bar, text="Inductive Miner", variable=self.algo, value="inductive",
                        command=self._on_algo_change).pack(side="left", padx=(0, 8))

        ttk.Radiobutton(bar, text="Heuristics Miner", variable=self.algo, value="heuristics",
                        command=self._on_algo_change).pack(side="left", padx=(0, 8))
        ttk.Label(bar, text="Dependency:").pack(side="left")
        self.dep = tk.StringVar(value="0.5")
        self.ent_dep = ttk.Entry(bar, textvariable=self.dep, width=5)
        self.ent_dep.pack(side="left", padx=(4, 10))
        self._history = {}

        ttk.Label(bar, text="Noise threshold:").pack(side="left")
        self.noise = tk.StringVar(value="0.0")
        self.ent_noise = ttk.Entry(bar, textvariable=self.noise, width=6)
        self.ent_noise.pack(side="left", padx=(4, 10))

        self.only_complete = tk.BooleanVar(value=False)
        self.chk_lc = ttk.Checkbutton(bar, text="Hanya 'complete'", variable=self.only_complete)
        self.chk_lc.pack(side="left", padx=(0, 10))

        self.btn_run = ttk.Button(bar, text="Jalankan Discovery & Evaluasi", command=self.run)
        self.btn_run.pack(side="left")
        ttk.Button(bar, text="Reset", command=self.reset).pack(side="left", padx=6)
        ttk.Button(bar, text="Perbandingan...", command=self.compare).pack(side="left")

        # --- Bar Kontrol Visualisasi
        vbar = ttk.Frame(self)
        vbar.pack(fill="x", pady=(0, 4))

        self.lbl_status = ttk.Label(vbar, text="Muat event log, pilih algoritma, lalu klik 'Jalankan Discovery & Evaluasi'.")
        self.lbl_status.pack(side="left")

        ttk.Button(vbar, text="Ekspor SVG...", command=self.export_svg).pack(side="right")
        ttk.Button(vbar, text="Ekspor PNG...", command=self.export_png).pack(side="right", padx=4)
        ttk.Button(vbar, text="Pas layar", command=self.fit).pack(side="right", padx=(8, 4))
        ttk.Button(vbar, text="+", width=3, command=lambda: self.zoom(1.25)).pack(side="right")
        ttk.Button(vbar, text="-", width=3, command=lambda: self.zoom(0.8)).pack(side="right", padx=2)

        ttk.Label(vbar, text="Arah:").pack(side="right", padx=(8, 2))
        self.direction = tk.StringVar(value="LR")
        ttk.Radiobutton(vbar, text="Kiri→Kanan", variable=self.direction, value="LR",
                        command=self._rebuild_scene).pack(side="right")
        ttk.Radiobutton(vbar, text="Atas→Bawah", variable=self.direction, value="TB",
                        command=self._rebuild_scene).pack(side="right", padx=4)

        # --- Split Utama: Kiri (Petri Net Canvas) | Kanan (Soundness & Kualitas)
        pw = ttk.PanedWindow(self, orient="horizontal")
        pw.pack(fill="both", expand=True)

        left = ttk.Frame(pw)
        pw.add(left, weight=3)

        box = ttk.Frame(left)
        box.pack(fill="both", expand=True)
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

        self.lbl_legend = ttk.Label(
            left,
            text="Legenda: ● Hijau = Initial Marking | ◎ Merah = Final Marking | ■ Gelap (τ) = Silent Transition | □ Biru = Aktivitas (seret untuk geser, Ctrl+scroll zoom, klik simpul untuk detail).",
            foreground="#546e7a", wraplength=720, justify="left",
        )
        self.lbl_legend.pack(anchor="w", pady=(3, 0))

        # --- Panel Kanan: Evaluasi & Metrik
        right = ttk.Frame(pw, padding=(8, 0, 0, 0))
        pw.add(right, weight=2)

        # 1. Soundness Card
        f_snd = ttk.LabelFrame(right, text="Correctness · Soundness (PM4Py check_soundness)", padding=8)
        f_snd.pack(fill="x", pady=(0, 6))
        snd_top = ttk.Frame(f_snd)
        snd_top.pack(fill="x")
        ttk.Label(snd_top, text="Status:").pack(side="left")
        self.lbl_sound = tk.Label(snd_top, text="Belum dihitung", bg="#eceff1", fg="#37474f",
                                  padx=8, pady=2, font=("TkDefaultFont", 9, "bold"))
        self.lbl_sound.pack(side="left", padx=6)
        self.txt_sound = tk.Text(f_snd, height=4, wrap="word", state="disabled",
                                 background="#fafafa", relief="flat", font=("TkDefaultFont", 8))
        self.txt_sound.pack(fill="x", pady=(4, 0))

        # 2. 4 Dimensi Kualitas Card
        f_qual = ttk.LabelFrame(right, text="Empat Dimensi Kualitas Model (PM4Py Default)", padding=8)
        f_qual.pack(fill="x", pady=(0, 6))
        self._metric_widgets: dict[str, tuple[ttk.Label, ttk.Progressbar, ttk.Label]] = {}
        defs = [
            ("fitness", "Fitness (TBR log_fitness)", "Mengukur kemampuan model memutar ulang trace pada log."),
            ("precision", "Precision (TBR)", "Mengukur seberapa ketat model mencegah perilaku di luar log."),
            ("generalization", "Generalization (TBR)", "Mengukur kemampuan model menggeneralisasi pola proses."),
            ("simplicity", "Simplicity (Arc degree)", "Mengukur keringkasan struktur Petri net (semakin tinggi = lebih ringkas)."),
        ]
        for key, title, hint in defs:
            row = ttk.Frame(f_qual)
            row.pack(fill="x", pady=(2, 4))
            top_r = ttk.Frame(row)
            top_r.pack(fill="x")
            ttk.Label(top_r, text=title, font=("TkDefaultFont", 9, "bold")).pack(side="left")
            val_lbl = ttk.Label(top_r, text="-", font=("TkDefaultFont", 9, "bold"))
            val_lbl.pack(side="right")
            pb = ttk.Progressbar(row, maximum=1.0, value=0.0)
            pb.pack(fill="x", pady=(2, 1))
            note_lbl = ttk.Label(row, text=hint, foreground="#546e7a", wraplength=380, justify="left",
                                 font=("TkDefaultFont", 8))
            note_lbl.pack(anchor="w")
            self._metric_widgets[key] = (val_lbl, pb, note_lbl)

        # 3. Metadata & Eksekusi
        f_meta = ttk.LabelFrame(right, text="Metadata Eksekusi & Interpretasi", padding=8)
        f_meta.pack(fill="both", expand=True)
        self.txt_meta = tk.Text(f_meta, height=8, wrap="word", state="disabled",
                                background="#fafafa", relief="flat", font=("Consolas", 8))
        self.txt_meta.pack(fill="both", expand=True)

        # 4. Ekspor Metrik
        exp_bar = ttk.Frame(right)
        exp_bar.pack(fill="x", pady=(6, 0))
        ttk.Button(exp_bar, text="Ekspor Metrik Model (CSV)", command=self.export_csv).pack(side="left")
        ttk.Button(exp_bar, text="Buat Laporan Model (HTML)", command=self.export_html).pack(side="left", padx=6)

        self._on_algo_change()

    # ------------------------------------------------------------------ state
    def _on_algo_change(self):
        is_ind = self.algo.get() == "inductive"
        self.ent_noise.config(state="normal" if is_ind else "disabled")
        self.ent_dep.config(state="normal" if self.algo.get() == "heuristics" else "disabled")

    def on_data(self):
        self._history.clear()
        self.reset()
        df = self.app.df
        has_lc = df is not None and LC in df.columns
        self.chk_lc.state(["!disabled"] if has_lc else ["disabled"])
        if not has_lc:
            self.only_complete.set(False)

    def reset(self):
        self._result = None
        self._scene = None
        self._node_items = []
        self.canvas.delete("all")
        self.lbl_status.config(
            text="Muat event log, pilih algoritma, lalu klik 'Jalankan Discovery & Evaluasi'."
            if self.app.df is not None else "Muat event log terlebih dahulu."
        )
        self.lbl_sound.config(text="Belum dihitung", bg="#eceff1", fg="#37474f")
        self._set_text(self.txt_sound, "")
        self._set_text(self.txt_meta, "")
        default_hints = {
            "fitness": "Mengukur kemampuan model memutar ulang trace pada log.",
            "precision": "Mengukur seberapa ketat model mencegah perilaku di luar log.",
            "generalization": "Mengukur kemampuan model menggeneralisasi pola proses.",
            "simplicity": "Mengukur keringkasan struktur Petri net (semakin tinggi = lebih ringkas).",
        }
        for key, (val_lbl, pb, note_lbl) in self._metric_widgets.items():
            val_lbl.config(text="-", foreground="#102027")
            pb["value"] = 0.0
            note_lbl.config(text=default_hints[key], foreground="#546e7a")

    @staticmethod
    def _set_text(widget: tk.Text, text: str):
        widget.config(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text)
        widget.config(state="disabled")

    # -------------------------------------------------------------- execution
    def run(self):
        if self.app.df is None:
            messagebox.showinfo("Model Proses", "Muat file event log terlebih dahulu.")
            return
        algo = self.algo.get()
        nt = 0.0
        if algo == "inductive":
            try:
                nt = float(self.noise.get().strip().replace(",", "."))
            except ValueError:
                messagebox.showwarning("Parameter tidak valid", "Noise threshold harus berupa angka antara 0.0 dan 1.0.")
                return
            if not 0.0 <= nt <= 1.0:
                messagebox.showwarning("Parameter tidak valid", "Noise threshold harus di rentang 0.0 sampai 1.0.")
                return

        dep = 0.5
        if algo == "heuristics":
            try:
                dep = float(self.dep.get().strip().replace(",", "."))
            except ValueError:
                dep = -1.0
            if not 0.0 <= dep <= 1.0:
                messagebox.showwarning("Parameter tidak valid", "Dependency threshold harus 0.0 sampai 1.0.")
                return
        name = {"alpha": "Alpha Miner", "inductive": "Inductive Miner", "heuristics": "Heuristics Miner"}[algo]
        only_c = self.only_complete.get()
        df = self.app.df
        desc = self.app.filter_spec.describe()
        subset_label = "Seluruh log aktif" if not desc else "Log terfilter (" + "; ".join(desc) + ")"

        # Pastikan hasil sebelumnya dibersihkan sebelum eksekusi baru (anti stale data)
        self.reset()
        self.lbl_status.config(text=f"Menjalankan {name}...")

        def work():
            return discover_and_evaluate(
                df, algorithm=algo, noise_threshold=nt, only_complete=only_c, subset_label=subset_label, dependency_threshold=dep,
            )

        def on_fail(err):
            self.reset()
            self.lbl_status.config(text=f"Gagal: {type(err).__name__}: {err}")
            messagebox.showerror("Discovery Gagal", f"Gagal menjalankan discovery/evaluasi:\n{type(err).__name__}: {err}")

        self.app.run_task("Menjalankan Process Discovery & Evaluasi PM4Py...", work, self._done, on_error=on_fail)

    def _done(self, res: DiscoveryResult):
        self._result = res
        self._history[(res.algorithm, str(res.parameters))] = res
        self._zoom = 1.0
        self._rebuild_scene()
        self._populate_metrics(res)
        self.app.status_done(f"{res.algorithm_label} selesai ({res.discovery_sec:.2f} detik).")

    def _populate_metrics(self, res: DiscoveryResult):
        # Soundness
        snd = res.soundness
        if snd.status == "Sound":
            self.lbl_sound.config(text="SOUND (Benar / Valid)", bg="#c8e6c9", fg="#1b5e20")
        elif snd.status == "Not Sound":
            self.lbl_sound.config(text="NOT SOUND (Ada Anomali Struktur)", bg="#ffcdd2", fg="#b71c1c")
        else:
            self.lbl_sound.config(text="N/A (Gagal Diperiksa)", bg="#ffe0b2", fg="#e65100")

        snd_lines = []
        if snd.diagnostics:
            snd_lines.extend(f"- {m}" for m in snd.diagnostics)
        if snd.dead_tasks:
            snd_lines.append(f"- Dead tasks: {', '.join(snd.dead_tasks)}")
        if snd.uncovered_places:
            snd_lines.append(f"- Uncovered places: {', '.join(snd.uncovered_places)}")
        if snd.error:
            snd_lines.append(f"- Penyebab N/A: {snd.error}")
        if not snd_lines:
            snd_lines.append("Tidak ada catatan diagnostik tambahan.")
        self._set_text(self.txt_sound, "\n".join(snd_lines))

        # 4 Dimensi Kualitas
        notes_map = {
            "fitness": (res.fitness, lambda m: (
                f"log_fitness={m.display} | fit traces={m.details.get('perc_fit_traces', 0):.1f}%"
                if "perc_fit_traces" in m.details else "Token-based replay pada seluruh trace."
            )),
            "precision": (res.precision, lambda _m: "Semakin mendekati 1.0, model tidak mengizinkan jalur berlebih."),
            "generalization": (res.generalization, lambda _m: "Semakin tinggi, struktur model cukup sering dilalui kembali oleh log."),
            "simplicity": (res.simplicity, lambda _m: "Semakin mendekati 1.0, rasio arc terhadap node semakin sederhana."),
        }
        for key, (mv, mk_note) in notes_map.items():
            val_lbl, pb, note_lbl = self._metric_widgets[key]
            if mv.value is None:
                val_lbl.config(text="N/A", foreground="#c62828")
                pb["value"] = 0.0
                note_lbl.config(text=f"Gagal dihitung: {mv.error}", foreground="#c62828")
            else:
                val_lbl.config(text=mv.display, foreground="#0d47a1")
                pb["value"] = max(0.0, min(1.0, mv.value))
                note_lbl.config(text=mk_note(mv), foreground="#37474f")

        # Metadata
        p_str = ", ".join(f"{k}={v}" for k, v in res.parameters.items())
        meta_lines = [
            f"Algoritma       : {res.algorithm_label}",
            f"Parameter       : {p_str}",
            f"Versi PM4Py     : {res.pm4py_ver}",
            f"Cakupan log     : {res.subset_label}",
            f"Dievaluasi      : {res.n_cases:,} case, {res.n_events:,} event, {res.n_activities:,} aktivitas",
            f"Waktu discovery : {res.discovery_sec:.4f} detik (tidak termasuk impor & render)",
            f"Waktu evaluasi  : {res.evaluation_sec:.4f} detik",
            f"Struktur net    : {res.n_places} place, {res.n_transitions} transition "
            f"({res.n_silent_transitions} silent τ), {res.n_arcs} arc",
        ]
        self._set_text(self.txt_meta, "\n".join(meta_lines))

    # --------------------------------------------------------------- drawing
    def _rebuild_scene(self):
        if self._result is None:
            return
        self._scene = build_petri_scene(self._result.net, self._result.im, self._result.fm, self.direction.get())
        self.lbl_status.config(
            text=f"{self._result.algorithm_label} | {self._result.n_places} place, "
                 f"{self._result.n_transitions} transition ({self._result.n_silent_transitions} τ), "
                 f"{self._result.n_arcs} arc | Soundness: {self._result.soundness.status}"
        )
        self._draw()

    def _draw(self):
        c, sc, z = self.canvas, self._scene, self._zoom
        c.delete("all")
        self._node_items = []
        if sc is None:
            return

        # Arcs
        for a in sc.arcs:
            flat = [v * z for p in a.pts for v in p]
            color = "#78909c" if a.is_back else "#455a64"
            kw = {"dash": (5, 3)} if a.is_back else {}
            c.create_line(*flat, width=max(1.0, 1.6 * z), fill=color, arrow="last",
                          arrowshape=(9 * z, 11 * z, 4 * z), smooth=len(a.pts) > 2, **kw)

        fs = max(6, int(round(10 * z)))
        fs_sm = max(6, int(round(8.5 * z)))
        for n in sc.nodes:
            x0, y0 = (n.x - n.w / 2.0) * z, (n.y - n.h / 2.0) * z
            x1, y1 = (n.x + n.w / 2.0) * z, (n.y + n.h / 2.0) * z
            self._node_items.append((x0, y0, x1, y1, n.tooltip))
            if n.kind == "place":
                if n.im_tokens > 0:
                    stroke, fill = "#2e7d32", "#e8f5e9"
                elif n.fm_tokens > 0:
                    stroke, fill = "#c62828", "#ffebee"
                else:
                    stroke, fill = "#455a64", "#ffffff"
                c.create_oval(x0, y0, x1, y1, fill=fill, outline=stroke, width=max(1.2, 2.0 * z))
                if n.fm_tokens > 0:
                    pad = 4.5 * z
                    c.create_oval(x0 + pad, y0 + pad, x1 - pad, y1 - pad, outline=stroke, width=max(1.0, 1.4 * z))
                if n.im_tokens == 1:
                    rt = 5.5 * z
                    cx, cy = n.x * z, n.y * z
                    c.create_oval(cx - rt, cy - rt, cx + rt, cy + rt, fill="#2e7d32", outline="")
                elif n.im_tokens > 1:
                    c.create_text(n.x * z, n.y * z, text=str(n.im_tokens), fill="#1b5e20",
                                  font=("TkDefaultFont", fs, "bold"))
                if n.lines:
                    c.create_text(n.x * z, y1 + 10 * z, text=n.lines[0], fill="#37474f", font=("TkDefaultFont", fs_sm))
            elif n.kind == "silent":
                c.create_rectangle(x0, y0, x1, y1, fill="#263238", outline="#102027", width=max(1.0, 1.2 * z))
                c.create_text(n.x * z, n.y * z, text="τ", fill="#ffffff", font=("TkDefaultFont", fs, "bold"))
            else:
                c.create_rectangle(x0, y0, x1, y1, fill="#e3f2fd", outline="#1565c0", width=max(1.0, 1.5 * z))
                top = n.y - (len(n.lines) - 1) * 7.5
                for i, txt in enumerate(n.lines):
                    c.create_text(n.x * z, (top + i * 15) * z, text=txt, fill="#102027",
                                  font=("TkDefaultFont", fs))

        c.configure(scrollregion=(0, 0, sc.width * z, sc.height * z))

    def _on_press(self, event):
        self.canvas.scan_mark(event.x, event.y)
        cx, cy = self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)
        for x0, y0, x1, y1, tip in self._node_items:
            if x0 <= cx <= x1 and y0 <= cy <= y1:
                self.lbl_status.config(text=f"Terpilih -> {tip}")
                break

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

    # ---------------------------------------------------------------- export
    def export_svg(self):
        if self._scene is None or not self._scene.nodes:
            messagebox.showinfo("Ekspor SVG", "Jalankan discovery terlebih dahulu.")
            return
        algo = self._result.algorithm if self._result else "petri_net"
        path = filedialog.asksaveasfilename(defaultextension=".svg", filetypes=[("SVG", "*.svg")],
                                            initialfile=f"petri_net_{algo}.svg")
        if path:
            title = f"{self._result.algorithm_label} - {self.app.file_name}" if self._result else "Petri Net"
            with open(path, "w", encoding="utf-8") as f:
                f.write(petri_to_svg(self._scene, title))
            messagebox.showinfo("Ekspor SVG", f"Model Petri net disimpan ke:\n{path}")

    def export_png(self):
        if self._scene is None or not self._scene.nodes:
            messagebox.showinfo("Ekspor PNG", "Jalankan discovery terlebih dahulu.")
            return
        algo = self._result.algorithm if self._result else "petri_net"
        path = filedialog.asksaveasfilename(defaultextension=".png", filetypes=[("PNG Image", "*.png")],
                                            initialfile=f"petri_net_{algo}.png")
        if path:
            petri_to_png(self._scene, path, scale=2.0)
            messagebox.showinfo("Ekspor PNG", f"Gambar Petri net disimpan ke:\n{path}")

    def compare(self):
        if not self._history:
            messagebox.showinfo("Perbandingan", "Jalankan minimal satu algoritma dulu.")
            return
        table = pd.concat([r.to_summary_dataframe() for r in self._history.values()], ignore_index=True)
        cols = ["algoritma", "parameter", "soundness", "fitness", "precision", "generalization",
                "simplicity", "n_places", "n_transitions", "n_arcs", "waktu_discovery_detik"]
        win = tk.Toplevel(self)
        win.title("Perbandingan Algoritma")
        win.geometry("1150x260")
        tree = ttk.Treeview(win, columns=cols, show="headings")
        for c in cols:
            tree.heading(c, text=c)
            tree.column(c, width=200 if c == "parameter" else 95)
        for row in table[cols].itertuples(index=False):
            tree.insert("", "end", values=list(row))
        tree.pack(fill="both", expand=True, padx=8, pady=8)

        def save():
            path = filedialog.asksaveasfilename(parent=win, defaultextension=".csv", filetypes=[("CSV", "*.csv")],
                                                initialfile="perbandingan_algoritma.csv")
            if path:
                table.to_csv(path, index=False, encoding="utf-8-sig")

        ttk.Button(win, text="Ekspor CSV", command=save).pack(pady=(0, 8))

    def export_csv(self):
        if self._result is None:
            messagebox.showinfo("Ekspor Metrik", "Jalankan discovery & evaluasi terlebih dahulu.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV", "*.csv")],
                                            initialfile=f"metrik_{self._result.algorithm}.csv")
        if path:
            self._result.to_summary_dataframe().to_csv(path, index=False, encoding="utf-8-sig")
            messagebox.showinfo("Ekspor Metrik", f"Metrik evaluasi disimpan ke:\n{path}")

    def export_html(self):
        if self._result is None:
            messagebox.showinfo("Laporan Model", "Jalankan discovery & evaluasi terlebih dahulu.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".html", filetypes=[("HTML", "*.html")],
                                            initialfile=f"laporan_model_{self._result.algorithm}.html")
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(build_discovery_html(self._result, self.app.report_meta()))
            messagebox.showinfo("Laporan Model", f"Laporan HTML model disimpan ke:\n{path}")
