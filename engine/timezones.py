"""Waktu mulai case dalam zona waktu asli file, UTC, offset, atau nama zona."""
from __future__ import annotations

import gzip
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from functools import lru_cache

import pandas as pd

from .columns import CASE

OFFSET_COL = "@@offset_min"


def offset_minutes(text) -> int:
    m = re.search(r"([+-])(\d\d):?(\d\d)$", str(text).strip())
    if not m:
        return 0
    return (-1 if m[1] == "-" else 1) * (int(m[2]) * 60 + int(m[3]))


@lru_cache(maxsize=2)
def _xes_offsets(path: str) -> dict:
    """PM4Py mengubah waktu ke UTC, jadi offset asli dibaca ulang dari XES."""
    out = {}
    opener = gzip.open if path.lower().endswith(".gz") else open
    with opener(path, "rb") as f:
        for _, el in ET.iterparse(f):
            if el.tag.split("}")[-1] != "trace":
                continue
            cid, best = None, None
            for child in el:
                if child.get("key") == "concept:name":
                    cid = child.get("value")
                for a in child:
                    if a.get("key") == "time:timestamp":
                        ts = datetime.fromisoformat(a.get("value").replace("Z", "+00:00"))
                        if ts.tzinfo is None:
                            ts = ts.replace(tzinfo=timezone.utc)
                        if best is None or ts < best:
                            best = ts
            if best is not None:
                out[str(cid)] = best.utcoffset().total_seconds() / 60
            el.clear()
    return out


def local_start(df: pd.DataFrame, cases: pd.DataFrame, tz: str) -> pd.Series:
    start = pd.to_datetime(cases["start"], utc=True)
    tz = (tz or "asli").strip()
    if tz.lower() == "asli":
        if OFFSET_COL in df.columns:
            first = df.sort_values("time:timestamp", kind="stable").drop_duplicates(CASE)
            off = cases["case_id"].map(dict(zip(first[CASE], first[OFFSET_COL])))
        else:
            path = df.attrs.get("source_path")
            off = cases["case_id"].map(_xes_offsets(path)) if path else pd.Series(0, index=cases.index)
        return (start + pd.to_timedelta(off.fillna(0), unit="m")).dt.tz_localize(None)
    if tz[0] in "+-":
        return (start + pd.Timedelta(minutes=offset_minutes(tz))).dt.tz_localize(None)
    return start.dt.tz_convert(tz).dt.tz_localize(None)
