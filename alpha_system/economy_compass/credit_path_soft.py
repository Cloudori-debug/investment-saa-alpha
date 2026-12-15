"""신용경로 Soft — HY/CCC OAS persist (Review-only).

박종훈: 국채↓만 믿지 말고 가산금리·몇 달 지속 확인.
Soft 사이즈↓·신규 보류만 · stage·QVM·target 불변.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal, Mapping, Optional, Sequence

from alpha_system.economy_signal import EconomySignal, SignalInput, load_cached_signal

SOURCE_LINE = (
    "신용경로 Soft · HY/CCC persist · Soft 사이즈↓만 · "
    "stage·순위·target 비가산 · 박종훈 펀치카드"
)

PathId = Literal["easing_persist", "easing_brief", "widening", "missing"]
ToneId = Literal["ok", "watch", "hot", "missing"]

# 월 단위 persist: 히스토리 행이 일별이어도 달 버킷으로 판정
_PERSIST_MONTHS = 3
_BRIEF_MONTHS = 1


@dataclass(frozen=True)
class CreditPathSoftBoard:
    path: PathId
    tone: ToneId
    title_ko: str
    hint_ko: str
    size_brake: bool
    hy_last_bp: Optional[float] = None
    hy_delta_3m_bp: Optional[float] = None
    ccc_status: str = "missing"
    months_easing: int = 0
    as_of: str = ""
    source_note: str = SOURCE_LINE
    review_only: bool = True
    writes_target: bool = False
    affects_qvm: bool = False
    affects_stage: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _f(v: Any) -> Optional[float]:
    try:
        if v is None or v == "":
            return None
        x = float(v)
    except (TypeError, ValueError):
        return None
    if x != x:
        return None
    return x


def _by_key(inputs: Sequence[SignalInput]) -> dict[str, SignalInput]:
    out: dict[str, SignalInput] = {}
    for item in inputs or ():
        key = str(getattr(item, "key", "") or "")
        if key:
            out[key] = item
    return out


def _score_status(score: object) -> str:
    if score is None or score == "":
        return "missing"
    try:
        n = int(score)
    except (TypeError, ValueError):
        return "missing"
    if n <= 0:
        return "ok"
    if n == 1:
        return "watch"
    return "hot"


def _month_key(date_s: str) -> str:
    s = str(date_s or "").strip()[:7]
    return s if len(s) >= 7 else ""


def load_hy_oas_month_series(
    root: Path | str,
    *,
    history: Sequence[Mapping[str, Any]] | None = None,
) -> list[tuple[str, float]]:
    """달별 마지막 hy_oas_bp (오래된→최신)."""
    if history is not None:
        rows = list(history)
    else:
        path = Path(root) / "data" / "macro_tier2_history.csv"
        if not path.is_file():
            return []
        try:
            import pandas as pd

            df = pd.read_csv(path, dtype=str)
        except (OSError, ValueError):
            return []
        if df.empty or "hy_oas_bp" not in df.columns:
            return []
        rows = df.to_dict(orient="records")

    by_m: dict[str, float] = {}
    order: list[str] = []
    for row in rows:
        mk = _month_key(str(row.get("date") or ""))
        bp = _f(row.get("hy_oas_bp"))
        if not mk or bp is None:
            continue
        if mk not in by_m:
            order.append(mk)
        by_m[mk] = bp
    return [(m, by_m[m]) for m in order]


def _classify_hy_months(
    month_series: Sequence[tuple[str, float]],
) -> tuple[PathId, int, Optional[float], Optional[float], str]:
    if len(month_series) < 2:
        return "missing", 0, None, None, "HY 시계열 부족"

    last_m, last_bp = month_series[-1]
    # 연속 완화(전월 대비 하락) 개월 수
    easing = 0
    for i in range(len(month_series) - 1, 0, -1):
        cur = month_series[i][1]
        prev = month_series[i - 1][1]
        if cur < prev - 0.5:  # bp 소폭 노이즈 무시
            easing += 1
        else:
            break

    # 약 3달 전 대비 델타
    ref_i = max(0, len(month_series) - 1 - _PERSIST_MONTHS)
    ref_bp = month_series[ref_i][1]
    delta = last_bp - ref_bp

    if delta > 15.0 or (easing == 0 and last_bp > month_series[-2][1] + 0.5):
        return (
            "widening",
            easing,
            last_bp,
            delta,
            f"HY 확대 · {last_m} {last_bp:.0f}bp · 3mΔ {delta:+.0f}bp",
        )
    if easing >= _PERSIST_MONTHS and delta < -5.0:
        return (
            "easing_persist",
            easing,
            last_bp,
            delta,
            f"HY 완화 {easing}개월 지속 · {last_bp:.0f}bp · Soft 사이즈는 실익·차입과 함께",
        )
    if easing >= _BRIEF_MONTHS or delta < -1.0:
        return (
            "easing_brief",
            easing,
            last_bp,
            delta,
            f"HY 완화 짧음({easing}개월) · 몇 달 확인 전 Soft 확대 보류",
        )
    return (
        "easing_brief",
        easing,
        last_bp,
        delta,
        f"HY 횡보·짧은 완화 · {last_bp:.0f}bp · 보류 쪽 Review",
    )


def build_credit_path_soft_board(
    root: Path | str | None = None,
    *,
    signal: EconomySignal | None = None,
    hy_history: Sequence[Mapping[str, Any]] | None = None,
) -> CreditPathSoftBoard:
    """표시·자세만 · Soft 사이즈 브레이크 플래그."""
    base = Path(root or ".")
    sig = signal if signal is not None else load_cached_signal(base)
    keyed = _by_key(getattr(sig, "inputs", None) or () if sig is not None else ())
    hy_in = keyed.get("hy_oas")
    ccc_in = keyed.get("ccc_oas")
    ccc_st = _score_status(None if ccc_in is None else ccc_in.score)

    series = load_hy_oas_month_series(base, history=hy_history)
    path, months_easing, last_bp, delta, detail = _classify_hy_months(series)

    # 스냅샷만 있고 히스토리 없을 때 신호 점수로 보수 판정
    if path == "missing" and hy_in is not None and hy_in.value is not None:
        last_bp = _f(hy_in.value)
        hy_st = _score_status(hy_in.score)
        if hy_st == "hot" or ccc_st == "hot":
            path, detail = "widening", "HY/CCC 위험 Soft · 시계열 없음 · 확대 가정 보류"
        else:
            path, detail = (
                "easing_brief",
                "HY 스냅샷만 · persist 미확인 · Soft 확대 보류",
            )

    as_of = ""
    if series:
        as_of = series[-1][0]
    elif getattr(sig, "fetched_at", None):
        as_of = str(sig.fetched_at)[:10]

    if path == "missing":
        return CreditPathSoftBoard(
            path="missing",
            tone="missing",
            title_ko="신용경로 · 데이터 부족",
            hint_ko="macro_tier2_history·HY OAS 갱신 후 Review · 전면 Soft 폐쇄 아님",
            size_brake=False,
            hy_last_bp=last_bp,
            hy_delta_3m_bp=delta,
            ccc_status=ccc_st,
            months_easing=months_easing,
            as_of=as_of,
        )

    if path == "widening":
        return CreditPathSoftBoard(
            path="widening",
            tone="hot",
            title_ko="신용경로 · 스프레드 확대",
            hint_ko=f"{detail} · Soft 신규·사이즈 축소 · HY↓매수 금지",
            size_brake=True,
            hy_last_bp=last_bp,
            hy_delta_3m_bp=delta,
            ccc_status=ccc_st,
            months_easing=months_easing,
            as_of=as_of,
        )

    if path == "easing_brief":
        return CreditPathSoftBoard(
            path="easing_brief",
            tone="watch",
            title_ko="신용경로 · 완화 짧음 · 보류",
            hint_ko=f"{detail} · 오늘 Soft 신규 축소",
            size_brake=True,
            hy_last_bp=last_bp,
            hy_delta_3m_bp=delta,
            ccc_status=ccc_st,
            months_easing=months_easing,
            as_of=as_of,
        )

    # easing_persist — 사이즈 확대 트리거 아님 (실익·차입과 함께 Review)
    return CreditPathSoftBoard(
        path="easing_persist",
        tone="ok",
        title_ko="신용경로 · 완화 지속 (매수 트리거 아님)",
        hint_ko=f"{detail} · 종목 borrow_stress·실익 확인 후 Soft만",
        size_brake=False,
        hy_last_bp=last_bp,
        hy_delta_3m_bp=delta,
        ccc_status=ccc_st,
        months_easing=months_easing,
        as_of=as_of,
    )


__all__ = [
    "CreditPathSoftBoard",
    "build_credit_path_soft_board",
    "load_hy_oas_month_series",
]
