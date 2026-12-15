"""Nama kolom standar hasil konversi XES -> DataFrame oleh PM4Py."""

CASE = "case:concept:name"      # Case ID
ACT = "concept:name"            # Nama aktivitas
TS = "time:timestamp"           # Waktu kejadian
LC = "lifecycle:transition"     # Lifecycle (opsional)
RES = "org:resource"            # Resource (opsional)

REQUIRED = (CASE, ACT, TS)
OPTIONAL = (LC, RES)
