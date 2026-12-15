"""Process Discovery & Model Evaluation berbasis PM4Py (Tahap 2: F09, F11, F12).

Seluruh discovery Petri net, pemeriksaan soundness, dan evaluasi 4 dimensi
kualitas model memanggil fungsi bawaan PM4Py dengan parameter default (atau
noise_threshold yang dipilih pengguna pada Inductive Miner).
"""
from __future__ import annotations

import time
import warnings
from dataclasses import dataclass, field
from importlib import metadata
from typing import Any, Callable, Optional

import pandas as pd

from .columns import ACT, CASE, LC, TS
from .matching import isin_norm


def pm4py_version() -> str:
    try:
        return metadata.version("pm4py")
    except metadata.PackageNotFoundError:  # pragma: no cover
        return "tidak terpasang"


@dataclass
class MetricValue:
    name: str
    value: Optional[float]      # None berarti N/A (gagal dihitung)
    error: str = ""
    details: dict[str, Any] = field(default_factory=dict)

    @property
    def display(self) -> str:
        if self.value is None:
            return "N/A"
        return f"{self.value:.4f}"


@dataclass
class SoundnessReport:
    status: str                 # "Sound" | "Not Sound" | "N/A"
    is_sound: Optional[bool]
    diagnostics: list[str] = field(default_factory=list)
    dead_tasks: list[str] = field(default_factory=list)
    uncovered_places: list[str] = field(default_factory=list)
    error: str = ""


@dataclass
class DiscoveryResult:
    algorithm: str              # "alpha" | "inductive"
    algorithm_label: str
    parameters: dict[str, Any]
    pm4py_ver: str
    n_cases: int
    n_events: int
    n_activities: int
    discovery_sec: float        # waktu discovery saja (tanpa impor dan render)
    evaluation_sec: float       # waktu soundness + 4 metrik
    net: Any                    # pm4py PetriNet
    im: Any                     # Initial Marking
    fm: Any                     # Final Marking
    n_places: int
    n_transitions: int
    n_silent_transitions: int
    n_arcs: int
    soundness: SoundnessReport
    fitness: MetricValue
    precision: MetricValue
    generalization: MetricValue
    simplicity: MetricValue
    subset_label: str = "Seluruh log aktif"

    def metrics_summary_rows(self) -> list[tuple[str, str, str]]:
        """Baris ringkas untuk tabel / ekspor CSV."""
        return [
            ("Soundness", self.soundness.status,
             "; ".join(self.soundness.diagnostics) if self.soundness.diagnostics else self.soundness.error),
            ("Fitness (log_fitness)", self.fitness.display,
             self.fitness.error or _fmt_fit_extra(self.fitness.details)),
            ("Precision", self.precision.display, self.precision.error),
            ("Generalization", self.generalization.display, self.generalization.error),
            ("Simplicity", self.simplicity.display, self.simplicity.error),
        ]

    def to_summary_dataframe(self) -> pd.DataFrame:
        rows = [
            {
                "algoritma": self.algorithm_label,
                "parameter": _fmt_params(self.parameters),
                "pm4py_version": self.pm4py_ver,
                "cakupan_log": self.subset_label,
                "n_cases": self.n_cases,
                "n_events": self.n_events,
                "n_activities": self.n_activities,
                "waktu_discovery_detik": round(self.discovery_sec, 4),
                "waktu_evaluasi_detik": round(self.evaluation_sec, 4),
                "n_places": self.n_places,
                "n_transitions": self.n_transitions,
                "n_silent_transitions": self.n_silent_transitions,
                "n_arcs": self.n_arcs,
                "soundness": self.soundness.status,
                "soundness_catatan": "; ".join(self.soundness.diagnostics) or self.soundness.error,
                "fitness": self.fitness.display,
                "fitness_catatan": self.fitness.error or _fmt_fit_extra(self.fitness.details),
                "precision": self.precision.display,
                "precision_catatan": self.precision.error,
                "generalization": self.generalization.display,
                "generalization_catatan": self.generalization.error,
                "simplicity": self.simplicity.display,
                "simplicity_catatan": self.simplicity.error,
            }
        ]
        return pd.DataFrame(rows)


def _fmt_params(params: dict[str, Any]) -> str:
    return ", ".join(f"{k}={v}" for k, v in params.items()) if params else "default"


def _fmt_fit_extra(details: dict[str, Any]) -> str:
    parts = []
    if "perc_fit_traces" in details and details["perc_fit_traces"] is not None:
        parts.append(f"fit traces: {details['perc_fit_traces']:.2f}%")
    if "average_trace_fitness" in details and details["average_trace_fitness"] is not None:
        parts.append(f"avg trace fitness: {details['average_trace_fitness']:.4f}")
    return "; ".join(parts)


def prepare_discovery_log(df: pd.DataFrame, only_complete: bool = False) -> pd.DataFrame:
    """Siapkan DataFrame konsisten untuk discovery dan evaluasi PM4Py."""
    if df is None or df.empty:
        raise ValueError("Event log kosong; muat berkas XES/CSV terlebih dahulu.")
    out = df
    if only_complete and LC in out.columns:
        out = out[isin_norm(out[LC], "complete")]
    out = out.loc[out[ACT].notna() & out[TS].notna(), [CASE, ACT, TS]].copy()
    if out.empty:
        raise ValueError("Tidak ada event valid tersisa untuk diproses (cek filter atau lifecycle).")
    out[CASE] = out[CASE].astype(str)
    out[ACT] = out[ACT].astype(str)
    return out.reset_index(drop=True)


def _extract_diag_list(diag: dict, substring: str) -> list[str]:
    for k, v in diag.items():
        if substring in str(k).lower():
            if isinstance(v, (list, tuple, set)):
                return [str(x) for x in v]
            if v is not None:
                return [str(v)]
    return []


def check_model_soundness(net, im, fm) -> SoundnessReport:
    """Panggil pm4py.check_soundness(net, im, fm) dan uraikan tuple (bool, dict) dengan aman."""
    import pm4py

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            res = pm4py.check_soundness(net, im, fm)
        if isinstance(res, tuple):
            is_sound = bool(res[0])
            diag = res[1] if len(res) > 1 and isinstance(res[1], dict) else {}
        else:
            is_sound = bool(res)
            diag = {}

        msgs = _extract_diag_list(diag, "diagnostic_messages")
        dead = _extract_diag_list(diag, "dead_tasks")
        uncov = _extract_diag_list(diag, "uncovered_places")
        return SoundnessReport(
            status="Sound" if is_sound else "Not Sound",
            is_sound=is_sound,
            diagnostics=msgs,
            dead_tasks=dead,
            uncovered_places=uncov,
        )
    except Exception as e:  # noqa: BLE001
        return SoundnessReport(
            status="N/A",
            is_sound=None,
            error=f"{type(e).__name__}: {e}",
        )


def _safe_float(val: Any) -> Optional[float]:
    if val is None or pd.isna(val):
        return None
    return float(val)


def evaluate_model_quality(log_df: pd.DataFrame, net, im, fm) -> dict[str, MetricValue]:
    """Hitung 4 dimensi kualitas menggunakan fungsi default PM4Py.

    Bila suatu metrik gagal, kembalikan value=None (tampil N/A) + pesan penyebab.
    """
    import pm4py

    # 1. Fitness (token-based replay -> log_fitness)
    try:
        fit_res = pm4py.fitness_token_based_replay(log_df, net, im, fm)
        if isinstance(fit_res, dict):
            val = _safe_float(fit_res.get("log_fitness"))
            details = {
                "perc_fit_traces": _safe_float(fit_res.get("perc_fit_traces")),
                "average_trace_fitness": _safe_float(fit_res.get("average_trace_fitness")),
            }
        else:
            val = _safe_float(fit_res)
            details = {}
        if val is None:
            fitness = MetricValue("Fitness", None, error="Hasil log_fitness tidak tersedia/NaN.")
        else:
            fitness = MetricValue("Fitness", val, details=details)
    except Exception as e:  # noqa: BLE001
        fitness = MetricValue("Fitness", None, error=f"{type(e).__name__}: {e}")

    # 2. Precision (token-based replay)
    try:
        prec_res = pm4py.precision_token_based_replay(log_df, net, im, fm)
        val = _safe_float(prec_res.get("precision") if isinstance(prec_res, dict) else prec_res)
        if val is None:
            precision = MetricValue("Precision", None, error="Nilai precision tidak tersedia/NaN.")
        else:
            precision = MetricValue("Precision", val)
    except Exception as e:  # noqa: BLE001
        precision = MetricValue("Precision", None, error=f"{type(e).__name__}: {e}")

    # 3. Generalization (TBR)
    try:
        gen_res = pm4py.generalization_tbr(log_df, net, im, fm)
        val = _safe_float(gen_res.get("generalization") if isinstance(gen_res, dict) else gen_res)
        if val is None:
            generalization = MetricValue("Generalization", None, error="Nilai generalization tidak tersedia/NaN.")
        else:
            generalization = MetricValue("Generalization", val)
    except Exception as e:  # noqa: BLE001
        generalization = MetricValue("Generalization", None, error=f"{type(e).__name__}: {e}")

    # 4. Simplicity (Petri net arc degree default)
    try:
        simp_res = pm4py.simplicity_petri_net(net, im, fm)
        val = _safe_float(simp_res.get("simplicity") if isinstance(simp_res, dict) else simp_res)
        if val is None:
            simplicity = MetricValue("Simplicity", None, error="Nilai simplicity tidak tersedia/NaN.")
        else:
            simplicity = MetricValue("Simplicity", val)
    except Exception as e:  # noqa: BLE001
        simplicity = MetricValue("Simplicity", None, error=f"{type(e).__name__}: {e}")

    return {
        "fitness": fitness,
        "precision": precision,
        "generalization": generalization,
        "simplicity": simplicity,
    }


def discover_and_evaluate(
    df: pd.DataFrame,
    algorithm: str = "alpha",
    noise_threshold: float = 0.0,
    only_complete: bool = False,
    subset_label: str = "Seluruh log aktif",
    progress: Optional[Callable[[str], None]] = None,
    dependency_threshold: float = 0.5,
) -> DiscoveryResult:
    """Jalankan discovery (Alpha / Inductive) + cek soundness + 4 metrik kualitas PM4Py."""
    import pm4py

    say = progress or (lambda _m: None)
    algo = algorithm.strip().lower()
    if algo not in ("alpha", "inductive", "heuristics"):
        raise ValueError(f"Algoritma tidak dikenal: '{algorithm}'. Gunakan 'alpha' atau 'inductive'.")

    say("Menyiapkan event log untuk discovery...")
    log_df = prepare_discovery_log(df, only_complete=only_complete)
    n_cases = int(log_df[CASE].nunique())
    n_events = int(len(log_df))
    n_acts = int(log_df[ACT].nunique())

    if algo == "alpha":
        algo_label = "Alpha Miner"
        params = {"mode": "default"}
        if only_complete:
            params["only_complete"] = True
        say("Menjalankan Alpha Miner (PM4Py)...")
        t0 = time.perf_counter()
        net, im, fm = pm4py.discover_petri_net_alpha(log_df)
        discovery_sec = time.perf_counter() - t0
    elif algo == "heuristics":
        algo_label = "Heuristics Miner"
        params = {"dependency_threshold": float(dependency_threshold)}
        if only_complete:
            params["only_complete"] = True
        say("Menjalankan Heuristics Miner...")
        t0 = time.perf_counter()
        net, im, fm = pm4py.discover_petri_net_heuristics(log_df, dependency_threshold=float(dependency_threshold))
        discovery_sec = time.perf_counter() - t0
    else:
        nt = float(noise_threshold)
        if not 0.0 <= nt <= 1.0:
            raise ValueError("noise_threshold harus berada di rentang 0.0 sampai 1.0.")
        algo_label = "Inductive Miner"
        params = {"noise_threshold": nt}
        if only_complete:
            params["only_complete"] = True
        say(f"Menjalankan Inductive Miner (noise_threshold={nt})...")
        t0 = time.perf_counter()
        net, im, fm = pm4py.discover_petri_net_inductive(log_df, noise_threshold=nt)
        discovery_sec = time.perf_counter() - t0

    say("Memeriksa soundness & menghitung metrik kualitas model...")
    t1 = time.perf_counter()
    soundness = check_model_soundness(net, im, fm)
    metrics = evaluate_model_quality(log_df, net, im, fm)
    evaluation_sec = time.perf_counter() - t1

    n_silent = sum(1 for t in net.transitions if t.label is None)

    return DiscoveryResult(
        algorithm=algo,
        algorithm_label=algo_label,
        parameters=params,
        pm4py_ver=pm4py_version(),
        n_cases=n_cases,
        n_events=n_events,
        n_activities=n_acts,
        discovery_sec=discovery_sec,
        evaluation_sec=evaluation_sec,
        net=net,
        im=im,
        fm=fm,
        n_places=len(net.places),
        n_transitions=len(net.transitions),
        n_silent_transitions=n_silent,
        n_arcs=len(net.arcs),
        soundness=soundness,
        fitness=metrics["fitness"],
        precision=metrics["precision"],
        generalization=metrics["generalization"],
        simplicity=metrics["simplicity"],
        subset_label=subset_label,
    )
