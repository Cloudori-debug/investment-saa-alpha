"""코스피 밸류 밴드 Review — CAPE/PBR percentile · 국면식 불변.

docs/KOSPI_VALUATION_BAND_REVIEW_SPEC.md
Never writes stage / target / QVM ranks.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Optional, Sequence

BandTone = Literal["hot", "watch", "ok", "missing"]

# Spec draft thresholds (operator-approved defaults)
PCTL_RICH = 75.0
PCTL_CHEAP = 25.0


@dataclass(frozen=True)
class ValuationPoint:
    date: str
    pbr: Optional[float] = None
    pe: Optional[float] = None


@dataclass(frozen=True)
class KospiValuationBand:
    tone: BandTone
    label_ko: str
    detail: str
    pbr: Optional[float]
    pe: Optional[float]
    pbr_pctl: Optional[float]
    pe_pctl: Optional[float]
    n_history: int
    as_of: str
    source: str
    review_only: bool = True

    @property
    def status(self) -> BandTone:
        return self.tone


def valuation_history_path(root: Path) -> Path:
    return Path(root) / "data" / "kospi_valuation_history.csv"


def load_valuation_history(path: Path) -> list[ValuationPoint]:
    if not path.exists():
        return []
    rows: list[ValuationPoint] = []
    with path.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for r in reader:
            d = str(r.get("date") or "").strip()[:10]
            if not d:
                continue

            def _f(key: str) -> Optional[float]:
                v = r.get(key)
                if v is None or str(v).strip() == "":
                    return None
                try:
                    return float(v)
                except (TypeError, ValueError):
                    return None

            rows.append(ValuationPoint(date=d, pbr=_f("pbr"), pe=_f("pe")))
    rows.sort(key=lambda x: x.date)
    return rows


def _percentile_rank(value: float, sample: Sequence[float]) -> Optional[float]:
    if not sample:
        return None
    n = len(sample)
    below = sum(1 for x in sample if x < value)
    equal = sum(1 for x in sample if x == value)
    # Mid-rank percentile 0..100
    return round(100.0 * (below + 0.5 * equal) / n, 1)


def _tone_from_pctl(pctl: Optional[float]) -> tuple[BandTone, str]:
    if pctl is None:
        return "missing", "데이터없음"
    if pctl >= PCTL_RICH:
        return "hot", "비쌈"
    if pctl <= PCTL_CHEAP:
        return "ok", "쌈(단정금지)"
    return "watch", "중립"


def build_kospi_valuation_band(
    root: Path | None = None,
    *,
    history: Sequence[ValuationPoint] | None = None,
) -> KospiValuationBand:
    """Band Review from history CSV (latest row vs distribution)."""
    src = "data/kospi_valuation_history.csv"
    if history is None:
        path = valuation_history_path(Path(root or "."))
        hist = load_valuation_history(path)
    else:
        hist = list(history)
    if not hist:
        return KospiValuationBand(
            tone="missing",
            label_ko="데이터없음",
            detail=(
                "kospi_valuation_history.csv 없음 · "
                "수동/수집 후 PBR 밴드 Review · 국면식 불변 · 싸다 단정 금지"
            ),
            pbr=None,
            pe=None,
            pbr_pctl=None,
            pe_pctl=None,
            n_history=0,
            as_of="",
            source=src,
        )

    latest = hist[-1]
    pbrs = [float(p.pbr) for p in hist if p.pbr is not None and p.pbr > 0]
    pes = [float(p.pe) for p in hist if p.pe is not None and p.pe > 0]
    pbr_pctl = (
        _percentile_rank(float(latest.pbr), pbrs) if latest.pbr is not None else None
    )
    pe_pctl = _percentile_rank(float(latest.pe), pes) if latest.pe is not None else None

    # Prefer PBR band; fall back to PE percentile
    primary_pctl = pbr_pctl if pbr_pctl is not None else pe_pctl
    tone, label = _tone_from_pctl(primary_pctl)

    bits = []
    if latest.pbr is not None:
        bits.append(f"PBR {latest.pbr:.2f}")
        if pbr_pctl is not None:
            bits.append(f"장기%ile {pbr_pctl:.0f}")
    if latest.pe is not None:
        bits.append(f"PER {latest.pe:.1f}")
        if pe_pctl is not None and pbr_pctl is None:
            bits.append(f"PER%ile {pe_pctl:.0f}")
    bits.append(f"표본 {len(hist)}포인트")

    if tone == "hot":
        action = "알파 노출·추매 축소 Review · 현금/단기채↑ 검토 · 자동매수 없음"
    elif tone == "ok":
        action = "저평가 여지 칩만 · ‘싸다’ 단정·자동편입 금지 · QVM·사다리만"
    elif tone == "watch":
        action = "중립 · 히어로 봉투%·스크리너 기존 규칙"
    else:
        action = "지표 채운 뒤 재확인"

    return KospiValuationBand(
        tone=tone,
        label_ko=label,
        detail=" · ".join(bits) + " · " + action,
        pbr=latest.pbr,
        pe=latest.pe,
        pbr_pctl=pbr_pctl,
        pe_pctl=pe_pctl,
        n_history=len(hist),
        as_of=latest.date,
        source=src,
    )


__all__ = [
    "PCTL_RICH",
    "PCTL_CHEAP",
    "ValuationPoint",
    "KospiValuationBand",
    "valuation_history_path",
    "load_valuation_history",
    "build_kospi_valuation_band",
]
