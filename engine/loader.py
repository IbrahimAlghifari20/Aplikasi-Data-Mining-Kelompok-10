"""F01 - Impor dan validasi event log XES (PM4Py)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Callable, Optional

import pandas as pd

from .columns import ACT, CASE, LC, OPTIONAL, REQUIRED, RES, TS


class XesLoadError(Exception):
    """Kesalahan yang pesannya aman ditampilkan langsung ke pengguna."""


@dataclass
class ValidationReport:
    ok: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    attributes: list[str] = field(default_factory=list)
    has_lifecycle: bool = False
    has_resource: bool = False
    n_cases: int = 0
    n_events: int = 0


def validate_dataframe(df: pd.DataFrame) -> ValidationReport:
    """Validasi atribut penting. Tidak mengubah df."""
    rep = ValidationReport(ok=True, attributes=sorted(map(str, df.columns)))
    rep.n_events = int(len(df))

    if df.empty:
        rep.ok = False
        rep.errors.append("Log kosong: tidak ada event yang terbaca.")
        return rep

    for col in REQUIRED:
        if col not in df.columns:
            rep.ok = False
            rep.errors.append(f"Atribut wajib tidak ditemukan: '{col}'.")
    if not rep.ok:
        return rep

    rep.n_cases = int(df[CASE].nunique())
    rep.has_lifecycle = LC in df.columns
    rep.has_resource = RES in df.columns

    for col in OPTIONAL:
        if col not in df.columns:
            rep.warnings.append(f"Atribut opsional tidak ada: '{col}'.")

    n_bad_ts = int(pd.to_datetime(df[TS], errors="coerce", utc=True).isna().sum())
    if n_bad_ts:
        rep.warnings.append(f"{n_bad_ts} event memiliki timestamp kosong/tidak valid.")
    n_no_act = int(df[ACT].isna().sum())
    if n_no_act:
        rep.warnings.append(f"{n_no_act} event tidak memiliki nama aktivitas.")
    if rep.has_resource:
        n_no_res = int(df[RES].isna().sum())
        if n_no_res:
            rep.warnings.append(f"{n_no_res} event tidak memiliki resource (nilai kosong).")
    return rep


def prepare_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Rapikan DataFrame untuk analisis.

    - timestamp dipastikan bertipe datetime (UTC)
    - event dikelompokkan per case dengan sort STABIL, sehingga urutan
      event di dalam case tetap sama dengan urutan pada log.
    """
    out = df.copy()
    out[TS] = pd.to_datetime(out[TS], errors="coerce", utc=True)
    out[CASE] = out[CASE].astype(str)
    return out.sort_values(CASE, kind="stable").reset_index(drop=True)


def _read_with_pm4py(path: str) -> pd.DataFrame:
    try:
        import pm4py
    except ImportError as e:  # pragma: no cover
        raise XesLoadError(
            "Library PM4Py belum terpasang. Jalankan: pip install pm4py"
        ) from e

    log = pm4py.read_xes(path)
    if isinstance(log, pd.DataFrame):
        return log
    return pm4py.convert_to_dataframe(log)  # EventLog lama -> DataFrame


def load_xes(
    path: str,
    progress: Optional[Callable[[str], None]] = None,
) -> tuple[pd.DataFrame, ValidationReport]:
    """Baca file .xes, validasi, dan kembalikan (DataFrame siap pakai, laporan)."""
    say = progress or (lambda _msg: None)

    if not path or not os.path.isfile(path):
        raise XesLoadError(f"File tidak ditemukan: {path}")
    if not path.lower().endswith((".xes", ".xes.gz")):
        raise XesLoadError("Ekstensi file harus .xes (atau .xes.gz).")

    say("Membaca file XES dengan PM4Py (mohon tunggu untuk log berukuran besar)...")
    try:
        raw = _read_with_pm4py(path)
    except XesLoadError:
        raise
    except Exception as e:
        raise XesLoadError(f"File XES tidak dapat dibaca (rusak/format salah): {e}") from e

    say("Memvalidasi atribut...")
    rep = validate_dataframe(raw)
    if not rep.ok:
        raise XesLoadError(" ".join(rep.errors))

    say("Menyiapkan data...")
    out = prepare_dataframe(raw)
    out.attrs["source_path"] = path
    return out, rep
