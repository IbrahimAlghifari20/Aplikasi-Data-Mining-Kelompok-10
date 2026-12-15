"""Impor event log umum: CSV dengan pemetaan kolom (XES tetap lewat engine.loader)."""
from __future__ import annotations

import csv
from typing import Callable, Optional

import pandas as pd

from .columns import ACT, CASE, LC, RES, TS
from .timezones import OFFSET_COL, offset_minutes
from .loader import XesLoadError, prepare_dataframe, validate_dataframe

TARGETS = (CASE, ACT, TS, RES, LC)
REQUIRED_TARGETS = (CASE, ACT, TS)
TARGET_LABELS = {
    CASE: "Case ID *", ACT: "Aktivitas *", TS: "Timestamp *",
    RES: "Resource (opsional)", LC: "Lifecycle (opsional)",
}

_GUESS = {
    CASE: ("case:concept:name", "case id", "case_id", "caseid", "case", "id case", "id kasus", "trace", "instance"),
    ACT: ("concept:name", "activity", "aktivitas", "event", "event name", "task", "action", "step"),
    TS: ("time:timestamp", "timestamp", "complete timestamp", "time", "datetime", "date", "waktu", "tanggal"),
    RES: ("org:resource", "resource", "user", "pengguna", "performer", "actor", "employee"),
    LC: ("lifecycle:transition", "lifecycle", "transition"),
}
_SEPARATORS = {"otomatis": None, "koma (,)": ",", "titik koma (;)": ";", "tab": "\t", "pipa (|)": "|"}
SEPARATOR_CHOICES = tuple(_SEPARATORS)


def separator_from_choice(choice: str) -> Optional[str]:
    return _SEPARATORS.get(choice)


def _norm(s: str) -> str:
    return " ".join(str(s).strip().casefold().replace("_", " ").split())


def guess_mapping(columns) -> dict:
    """Tebak kolom sumber untuk tiap kolom standar (None jika tidak ketemu)."""
    cols = [str(c) for c in columns]
    normed = {c: _norm(c) for c in cols}
    used: set = set()
    out: dict = {}
    for target in TARGETS:
        found = None
        for cand in _GUESS[target]:
            hit = next((c for c in cols if normed[c] == _norm(cand) and c not in used), None)
            if hit:
                found = hit
                break
        out[target] = found
        if found:
            used.add(found)
    return out


def sniff_separator(path: str) -> str:
    enc_err = None
    for enc in ("utf-8-sig", "latin-1"):
        try:
            with open(path, "r", encoding=enc, newline="") as f:
                head = f.read(8192)
            break
        except UnicodeDecodeError as e:  # pragma: no cover
            enc_err = e
    else:  # pragma: no cover
        raise XesLoadError(f"Encoding file tidak dikenali: {enc_err}")
    try:
        return csv.Sniffer().sniff(head, delimiters=",;\t|").delimiter
    except csv.Error:
        return ","


def _read_csv(path: str, sep: Optional[str], nrows: Optional[int] = None) -> pd.DataFrame:
    sep = sep or sniff_separator(path)
    last: Exception | None = None
    for enc in ("utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(path, sep=sep, dtype=str, nrows=nrows, encoding=enc)
        except UnicodeDecodeError as e:
            last = e
        except (pd.errors.ParserError, pd.errors.EmptyDataError) as e:
            raise XesLoadError(f"File CSV tidak dapat dibaca: {e}") from e
    raise XesLoadError(f"Encoding file tidak dikenali: {last}")


def read_preview(path: str, sep: Optional[str] = None, nrows: int = 200) -> pd.DataFrame:
    return _read_csv(path, sep, nrows=nrows)


def _parse_ts(s: pd.Series, fmt: Optional[str], dayfirst: bool) -> pd.Series:
    if fmt:
        return pd.to_datetime(s, format=fmt, errors="coerce", utc=True)
    first = pd.to_datetime(s, errors="coerce", utc=True, dayfirst=dayfirst)
    if first.isna().mean() > 0.05 and s.notna().any():
        try:
            second = pd.to_datetime(s, errors="coerce", utc=True, dayfirst=dayfirst, format="mixed")
            if second.isna().sum() < first.isna().sum():
                return second
        except (ValueError, TypeError):
            pass
    return first


def load_csv(
    path: str,
    mapping: dict,
    sep: Optional[str] = None,
    ts_format: Optional[str] = None,
    dayfirst: bool = False,
    progress: Optional[Callable[[str], None]] = None,
):
    """Baca CSV, ubah ke kolom standar, urutkan per case menurut timestamp. -> (df, laporan)."""
    say = progress or (lambda _m: None)
    for t in REQUIRED_TARGETS:
        if not mapping.get(t):
            raise XesLoadError(f"Kolom untuk '{TARGET_LABELS[t]}' belum dipilih.")
    chosen = [mapping[t] for t in TARGETS if mapping.get(t)]
    if len(set(chosen)) != len(chosen):
        raise XesLoadError("Satu kolom CSV tidak boleh dipakai untuk dua peran sekaligus.")

    say("Membaca file CSV...")
    raw = _read_csv(path, sep)
    missing = [c for c in chosen if c not in raw.columns]
    if missing:
        raise XesLoadError(f"Kolom tidak ada di file: {', '.join(missing)}")

    sources = {mapping[t]: t for t in TARGETS if mapping.get(t)}
    # kolom lain yang kebetulan bernama sama dengan kolom standar dibuang agar tidak bentrok
    drop = [c for c in raw.columns if c in TARGETS and c not in sources]
    df = raw.drop(columns=drop).rename(columns=sources)

    say("Menyiapkan data...")
    for col in (CASE, ACT):
        df[col] = df[col].astype("string").str.strip()
    n_before = len(df)
    df = df[df[CASE].notna() & (df[CASE] != "")].copy()
    n_dropped = n_before - len(df)
    df[CASE] = df[CASE].astype(str)
    df[ACT] = df[ACT].astype(object).where(df[ACT].notna(), None)
    offsets = df[TS].map(offset_minutes)
    df[TS] = _parse_ts(df[TS], ts_format, dayfirst)

    rep = validate_dataframe(df)
    if n_dropped:
        rep.warnings.append(f"{n_dropped} baris tanpa Case ID dibuang.")
    if not rep.ok:
        raise XesLoadError(" ".join(rep.errors))
    df[OFFSET_COL] = offsets
    out = prepare_dataframe(df).sort_values([CASE, TS], kind="stable").reset_index(drop=True)
    return out, rep
