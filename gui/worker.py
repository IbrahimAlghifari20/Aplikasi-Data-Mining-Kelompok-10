"""Menjalankan komputasi berat di thread terpisah agar GUI tidak freeze."""
from __future__ import annotations

import queue
import threading


def run_async(root, fn, on_done, on_error):
    """Jalankan fn() di thread; panggil on_done(hasil) / on_error(exception) di thread GUI."""
    q: queue.Queue = queue.Queue()

    def target():
        try:
            q.put(("ok", fn()))
        except Exception as e:  # noqa: BLE001 - diteruskan ke GUI
            q.put(("err", e))

    def poll():
        try:
            kind, val = q.get_nowait()
        except queue.Empty:
            root.after(100, poll)
            return
        if kind == "ok":
            on_done(val)
        else:
            on_error(val)

    threading.Thread(target=target, daemon=True).start()
    root.after(100, poll)
