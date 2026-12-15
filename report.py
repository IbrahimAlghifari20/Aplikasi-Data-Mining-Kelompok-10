"""Laporan ringkas HTML (opsional pada F07): parameter, hasil, dan contoh bukti."""
from __future__ import annotations

from html import escape

import pandas as pd

CSS = """
body{font-family:Segoe UI,Arial,sans-serif;max-width:1050px;margin:24px auto;padding:0 16px;color:#1b2a3a}
h1{font-size:24px} h2{font-size:18px;margin-top:28px;border-bottom:1px solid #cdd6df;padding-bottom:4px}
table{border-collapse:collapse;width:100%;margin:8px 0;font-size:13px}
th,td{border:1px solid #cdd6df;padding:4px 8px;text-align:left;vertical-align:top}
th{background:#17375e;color:#fff} .num{text-align:right} .warn{color:#a33}
.meta td:first-child{width:200px;font-weight:600;background:#f2f5f8}
"""


def _fmt(v) -> str:
    try:
        if pd.isna(v):
            return ""
    except (TypeError, ValueError):
        pass
    return f"{v:.4f}" if isinstance(v, float) else str(v)


def _table(df: pd.DataFrame, max_rows: int) -> str:
    if df is None or df.empty:
        return "<p><i>Tidak ada case.</i></p>"
    head = "".join(f"<th>{escape(str(c))}</th>" for c in df.columns)
    body = "".join("<tr>" + "".join(f"<td>{escape(_fmt(v))}</td>" for v in row) + "</tr>"
                   for row in df.head(max_rows).itertuples(index=False, name=None))
    more = f"<p><i>Menampilkan {min(max_rows, len(df))} dari {len(df):,} baris.</i></p>" if len(df) > max_rows else ""
    return f"<table><tr>{head}</tr>{body}</table>{more}"


def build_html(results: list, meta: dict, max_rows: int = 15) -> str:
    rows = ""
    for r in results:
        pct = "-" if r.percent is None else f"{r.percent:.2f}%"
        mean = "-" if r.mean_days is None else f"{r.mean_days:.4f}"
        rows += (f"<tr><td>{escape(r.code)}</td><td>{escape(r.question)}</td>"
                 f"<td class='num'>{r.n_cases:,}</td><td class='num'>{r.denominator:,}</td>"
                 f"<td class='num'>{pct}</td><td class='num'>{mean}</td></tr>")
    meta_rows = "".join(f"<tr><td>{escape(str(k))}</td><td>{escape(str(v))}</td></tr>" for k, v in meta.items())

    file_label = escape(str(meta.get("File", "Event Log")))
    parts = [
        "<!doctype html><html lang='id'><head><meta charset='utf-8'>",
        f"<title>Laporan Analisis Event Log - {file_label}</title>", f"<style>{CSS}</style></head><body>",
        f"<h1>Laporan Analisis Event Log ({file_label})</h1>",
        f"<table class='meta'>{meta_rows}</table>",
        "<h2>Ringkasan jawaban</h2>",
        "<table><tr><th>Kode</th><th>Pertanyaan</th><th>Jumlah case</th><th>Denominator</th>"
        f"<th>Persentase</th><th>Mean cycle time (hari)</th></tr>{rows}</table>",
    ]
    for r in results:
        parts.append(f"<h2>{escape(r.code)} - {escape(r.question)}</h2>")
        parts.append(f"<p><b>Aturan/filter:</b> {escape(r.rule)}</p>")
        for n in r.notes:
            parts.append(f"<p>Catatan: {escape(n)}</p>")
        for w in r.warnings:
            parts.append(f"<p class='warn'>Peringatan: {escape(w)}</p>")
        parts.append(_table(r.evidence, max_rows))
        if r.evidence_events is not None and not r.evidence_events.empty:
            parts.append("<p><b>Contoh bukti event:</b></p>")
            parts.append(_table(r.evidence_events, max_rows))
    parts.append("</body></html>")
    return "\n".join(parts)


def build_discovery_html(res, meta: dict) -> str:
    """Laporan HTML ringkas untuk Process Discovery & Evaluasi Kualitas Model (Tahap 2)."""
    file_label = escape(str(meta.get("File", "Event Log")))
    meta_rows = "".join(f"<tr><td>{escape(str(k))}</td><td>{escape(str(v))}</td></tr>" for k, v in meta.items())
    df_sum = res.to_summary_dataframe()
    sum_rows = "".join(
        f"<tr><td>{escape(str(k))}</td><td>{escape(str(df_sum.iloc[0][k]))}</td></tr>"
        for k in df_sum.columns
    )
    diag_html = "".join(f"<li>{escape(d)}</li>" for d in res.soundness.diagnostics) or "<li>Tidak ada pesan diagnostik.</li>"
    parts = [
        "<!doctype html><html lang='id'><head><meta charset='utf-8'>",
        f"<title>Laporan Process Discovery - {file_label}</title>", f"<style>{CSS}</style></head><body>",
        f"<h1>Laporan Process Discovery &amp; Evaluasi Model ({file_label})</h1>",
        f"<table class='meta'>{meta_rows}</table>",
        f"<h2>Hasil Eksekusi: {escape(res.algorithm_label)}</h2>",
        f"<table class='meta'>{sum_rows}</table>",
        "<h2>Diagnostik Soundness (PM4Py)</h2>",
        f"<ul>{diag_html}</ul>",
        "</body></html>",
    ]
    return "\n".join(parts)
