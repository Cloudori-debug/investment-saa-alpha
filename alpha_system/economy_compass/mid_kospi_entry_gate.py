"""중기 Soft 코스피 신규 게이트 — 밸류×낙폭×외인 Soft (Review-only).

고점 −45%만으로 저가매수 단정 금지 · QVM·target·국면식 불변.
코스피 장부 한정 · 코스닥·정적 본체·Executable과 합산 집행 금지.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal, Mapping, Optional, Sequence

from alpha_system.economy_compass.compound_soft_tags import (
    tag_forward_per_alone_blocked,
)
from alpha_system.economy_compass.credit_path_soft import (
    CreditPathSoftBoard,
    build_credit_path_soft_board,
)
from alpha_system.economy_compass.kospi_valuation_band import (
    KospiValuationBand,
    build_kospi_valuation_band,
)
from alpha_system.economy_compass.mean_reversion_review import (
    MeanReversionBoard,
    build_mean_reversion_board,
)
from alpha_system.economy_signal import EconomySignal, load_cached_signal

GateId = Literal["closed", "wait", "open_review", "missing", "na"]
ChipTone = Literal["hot", "watch", "ok", "missing"]

_OUTFLOW = frozenset(
    {"heavy_selling", "sell", "negative", "outflow", "selling"}
)
_INFLOW = frozenset(
    {"recovery", "buying", "positive", "inflow", "buy"}
)


@dataclass(frozen=True)
class GateChip:
    key: str
    label_ko: str
    tone: ChipTone
    value_ko: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class MidKospiEntryGateBoard:
    gate: GateId
    headline_ko: str
    do_ko: str
    dont_ko: str
    chips: tuple[GateChip, ...]
    market: str = "KOSPI"
    as_of: str = ""
    why_ko: str = ""
    review_only: bool = True
    writes_target: bool = False
    affects_qvm: bool = False
    source_note_ko: str = (
        "코스피 중기 Soft 신규 게이트 · 낙폭≠저가매수 · 선행배수≠통과 · "
        "신용경로 Soft · 예탁 미수집 시 사람 Review · target·점수 불변"
    )
    credit_path: str = ""
    credit_size_brake: bool = False

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["chips"] = [c.to_dict() for c in self.chips]
        return d


def _item(board: MeanReversionBoard, key: str):
    return next((i for i in board.items if i.key == key), None)


def _norm_flow(raw: Any) -> tuple[ChipTone, str]:
    s = str(raw or "").strip().lower()
    if not s or s in {"nan", "none", "null"}:
        return "missing", "데이터없음"
    if s in _OUTFLOW:
        return "hot", f"외인매도({s})"
    if s in _INFLOW:
        return "ok", f"외인유입({s})"
    return "watch", f"외인중립({s})"


def _load_flow_asof(root: Path) -> tuple[str, str]:
    path = Path(root) / "data" / "market_indicators.csv"
    if not path.is_file():
        return "", ""
    try:
        import pandas as pd

        df = pd.read_csv(path, dtype=str)
    except (OSError, ValueError):
        return "", ""
    if df.empty:
        return "", ""
    row = df.iloc[-1]
    return (
        str(row.get("foreign_flow_3d") or "").strip(),
        str(row.get("date") or "").strip()[:10],
    )


def _credit_chip(credit: CreditPathSoftBoard) -> GateChip:
    path_lab = {
        "easing_persist": "완화지속",
        "easing_brief": "완화짧음",
        "widening": "확대",
        "missing": "데이터없음",
    }.get(credit.path, credit.path)
    tone: ChipTone = credit.tone if credit.tone in {"hot", "watch", "ok", "missing"} else "missing"  # type: ignore[assignment]
    return GateChip("credit", "신용경로", tone, path_lab)


def _fwd_per_chip() -> GateChip:
    t = tag_forward_per_alone_blocked()
    return GateChip(t.key, t.label_ko, t.tone, t.value_ko)  # type: ignore[arg-type]


def _with_credit(
    board: MidKospiEntryGateBoard,
    credit: CreditPathSoftBoard,
) -> MidKospiEntryGateBoard:
    """신용경로 브레이크면 open_review → wait (매수 트리거 금지)."""
    chips = tuple(board.chips) + (_fwd_per_chip(), _credit_chip(credit))
    gate = board.gate
    headline = board.headline_ko
    do_ko = board.do_ko
    dont_ko = board.dont_ko
    why = board.why_ko
    if credit.size_brake and gate == "open_review":
        gate = "wait"
        headline = "대기 · 신용경로 Soft 브레이크 (완화짧음/확대)"
        do_ko = "신규 축소·보류 · Soft 통과≠오늘 매수 · 사람 Review"
        dont_ko = "HY↓·선행PER만으로 추격 · target 자동"
        why = f"{board.why_ko} · 신용경로={credit.path}"
    elif credit.size_brake and gate not in {"closed", "na", "missing"}:
        why = f"{why} · 신용경로={credit.path} 사이즈↓"
    return MidKospiEntryGateBoard(
        gate=gate,  # type: ignore[arg-type]
        headline_ko=headline,
        do_ko=do_ko,
        dont_ko=dont_ko if "선행" in dont_ko else f"{dont_ko} · 선행배수≠통과",
        chips=chips,
        market=board.market,
        as_of=board.as_of or credit.as_of,
        why_ko=why,
        credit_path=credit.path,
        credit_size_brake=bool(credit.size_brake),
    )


def build_mid_kospi_entry_gate(
    root: Path | str,
    *,
    market: str = "KOSPI",
    signal: EconomySignal | None = None,
    mean_rev: MeanReversionBoard | None = None,
    kospi_band: KospiValuationBand | None = None,
    foreign_flow_3d: str | None = None,
    market_snap: Mapping[str, Any] | None = None,
    credit: CreditPathSoftBoard | None = None,
) -> MidKospiEntryGateBoard:
    """코스피만 · Soft 신규 열림/대기/닫힘 Review · 점수·target 불변."""
    root = Path(root)
    mkt = str(market or "KOSPI").strip().upper()
    if mkt.startswith("KOSDAQ"):
        return MidKospiEntryGateBoard(
            gate="na",
            headline_ko="코스닥 장부 · 이 게이트 비적용",
            do_ko="코스닥 Soft·게이트는 별도 · 코스피 밴드와 섞지 않음",
            dont_ko="코스피 −45% 논리를 코스닥·정적 본체에 복사",
            chips=(),
            market=mkt,
            why_ko="장부 분리 불변",
        )

    sig = signal if signal is not None else load_cached_signal(root)
    band = kospi_band if kospi_band is not None else build_kospi_valuation_band(root)
    mrev = (
        mean_rev
        if mean_rev is not None
        else build_mean_reversion_board(
            sig, root=root, kospi_band=band, market_snap=market_snap
        )
    )
    cred = (
        credit
        if credit is not None
        else build_credit_path_soft_board(root, signal=sig)
    )
    flow_raw, as_of_csv = _load_flow_asof(root)
    if foreign_flow_3d is not None:
        flow_raw = str(foreign_flow_3d)
    flow_tone, flow_lab = _norm_flow(flow_raw)

    value = _item(mrev, "kr_value")
    dd = _item(mrev, "kospi_dd")
    rebal = _item(mrev, "contrarian_rebal")
    v_tone: ChipTone = (
        value.status if value is not None else band.tone  # type: ignore[assignment]
    )
    if v_tone not in {"hot", "watch", "ok", "missing"}:
        v_tone = "missing"
    dd_tone: ChipTone = dd.status if dd is not None else "missing"  # type: ignore[assignment]
    if dd_tone not in {"hot", "watch", "ok", "missing"}:
        dd_tone = "missing"
    rebal_hot = rebal is not None and rebal.status == "hot"

    chips = (
        GateChip(
            "value",
            "밸류밴드",
            v_tone,
            (value.chip if value and value.chip else band.label_ko) or v_tone,
        ),
        GateChip(
            "dd",
            "고점대비",
            dd_tone,
            (dd.chip if dd and dd.chip else (dd.detail[:24] if dd else "—")),
        ),
        GateChip("flow", "외인3일", flow_tone, flow_lab),
        GateChip(
            "deposit",
            "예탁 Soft",
            "missing",
            "미수집·사람Review",
        ),
    )

    as_of = str(getattr(mrev, "as_of", "") or as_of_csv or band.as_of or "")

    # --- 판정 (자동매수 없음) ---
    if v_tone == "missing" and dd_tone == "missing":
        base = MidKospiEntryGateBoard(
            gate="missing",
            headline_ko="데이터 부족 · Soft 신규 판단 보류",
            do_ko="확인①·밸류 CSV·시장지표 갱신 후 다시 Review",
            dont_ko="고점 낙폭만으로 저가매수 · target 기입",
            chips=chips,
            market="KOSPI",
            as_of=as_of,
            why_ko="밸류·낙폭 Soft 대기",
        )
        return _with_credit(base, cred)

    if v_tone == "hot":
        base = MidKospiEntryGateBoard(
            gate="closed",
            headline_ko="신규 Soft 닫힘 · 밸류 비쌈",
            do_ko="신규·추격 축소 · 보유는 배지·게이트·목표가만",
            dont_ko="싸다 단정 · 낙폭 매수 · Soft+가계 합산",
            chips=chips,
            market="KOSPI",
            as_of=as_of,
            why_ko="PBR 밴드 비쌈 → 신규 열지 않음",
        )
        return _with_credit(base, cred)

    if v_tone == "ok" and flow_tone == "hot":
        base = MidKospiEntryGateBoard(
            gate="wait",
            headline_ko="대기 · 쌈 여지 있으나 외인 매도(바닥 미확인)",
            do_ko="신규 보류 · 수급·예탁(사람) 교차 · Soft 통과≠오늘 매수",
            dont_ko="−45%·쌈 밴드만으로 추격 · 자동매수",
            chips=chips,
            market="KOSPI",
            as_of=as_of,
            why_ko="밸류 OK + 외인 매도 Soft → 박종훈형 ‘바닥 미확인’에 가깝게 대기",
        )
        return _with_credit(base, cred)

    if v_tone == "ok" and (dd_tone == "hot" or rebal_hot) and flow_tone != "hot":
        base = MidKospiEntryGateBoard(
            gate="open_review",
            headline_ko="신규 여지 Review · Soft·사다리만 (자동매수 없음)",
            do_ko="중기 Soft 적격·교차검증·하케다카만 · 사람 HTS",
            dont_ko="낙폭=매수 신호 · target 자동 · 정적 본체와 합산",
            chips=chips,
            market="KOSPI",
            as_of=as_of,
            why_ko="쌈 밴드 + 공포/낙폭 Soft + 외인 매도 Soft 아님 → 여지 개방(단정 금지)",
        )
        return _with_credit(base, cred)

    if dd_tone == "hot" and v_tone == "watch":
        base = MidKospiEntryGateBoard(
            gate="wait",
            headline_ko="대기 · 낙폭≠저가 · 밸류·수급 교차",
            do_ko="기존 Soft 컷·이평·배지만 · 신규 올인 금지",
            dont_ko="고점대비 %만으로 저가매수",
            chips=chips,
            market="KOSPI",
            as_of=as_of,
            why_ko="급락 Soft만 있고 밸류 중립 → 영상·스펙 모두 매수 단정 금지",
        )
        return _with_credit(base, cred)

    if v_tone == "ok":
        base = MidKospiEntryGateBoard(
            gate="wait",
            headline_ko="대기 · 쌈 여지 · 교차 Soft 추가 확인",
            do_ko="외인·예탁(사람)·교차검증 확인 후 Soft 신규만",
            dont_ko="밴드 쌈=전량 매수",
            chips=chips,
            market="KOSPI",
            as_of=as_of,
            why_ko="밸류 OK이나 낙폭/역발상 Soft 미충족 또는 흐름 애매",
        )
        return _with_credit(base, cred)

    base = MidKospiEntryGateBoard(
        gate="wait",
        headline_ko="중립 · 기존 Soft·게이트 규칙",
        do_ko="중기 Soft 컷·교차검증·배지 Review",
        dont_ko="코스피 타이밍을 정적·Executable에 이식",
        chips=chips,
        market="KOSPI",
        as_of=as_of,
        why_ko="특별 개폐 조건 없음",
    )
    return _with_credit(base, cred)


__all__ = [
    "GateChip",
    "MidKospiEntryGateBoard",
    "build_mid_kospi_entry_gate",
]
