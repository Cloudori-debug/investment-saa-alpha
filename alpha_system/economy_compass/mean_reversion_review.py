"""Mean-reversion Review hints from FRED real yields (Hong-style framing).

Review-only · never writes target / QVM / FRED stage.
Distinct from crisis-design narratives and from bubble stress overlay.

Also surfaces Soft fear gauges (VIX · 코스피 고가대비) for
contrarian / band-rebalance *timing Review* — not trade signals.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Optional, Sequence

from alpha_system.economy_compass.kospi_valuation_band import (
    KospiValuationBand,
    build_kospi_valuation_band,
)
from alpha_system.economy_signal import EconomySignal, SignalInput
from alpha_system.ui.services.economy_playbook import TodoCard

SOURCE_LINE = (
    "평균회귀·역발상 Review · 실질금리·밸류·VIX Soft · "
    "비싸면 줄이고 싸면 산다 · 바닥 타이밍·자동주문 없음"
)

# Soft fear clocks (Hong: VIX≥30 ≈ KR 위기급 주시). Not posture/QVM inputs.
VIX_WATCH = 20.0
VIX_HOT = 30.0
KOSPI_DD_WATCH = -0.08
KOSPI_DD_HOT = -0.15

_STATUS_KO = {
    "ok": "주식 우호",
    "watch": "중립",
    "hot": "국채 우호",
    "missing": "데이터없음",
}


@dataclass(frozen=True)
class MeanRevItem:
    key: str
    label: str
    status: str  # ok | watch | hot | missing
    detail: str
    chip: str = ""

    @property
    def status_ko(self) -> str:
        if self.chip:
            return self.chip
        return _STATUS_KO.get(self.status, self.status)


@dataclass(frozen=True)
class MeanReversionBoard:
    items: tuple[MeanRevItem, ...]
    real_score: Optional[int]
    tone: str  # ok | wait | bad | off
    title: str
    cards: tuple[TodoCard, ...]
    sleeve_note: str
    source_note: str = SOURCE_LINE
    kospi_band: Optional[KospiValuationBand] = None
    vix: Optional[float] = None
    kospi_dd: Optional[float] = None
    fear_soft: str = "missing"  # ok | watch | hot | missing


def _by_key(inputs: Sequence[SignalInput]) -> dict[str, SignalInput]:
    out: dict[str, SignalInput] = {}
    for item in inputs or ():
        key = str(getattr(item, "key", "") or "")
        if key:
            out[key] = item
    return out


def _score_int(score: object) -> Optional[int]:
    if score is None or score == "":
        return None
    try:
        return int(score)
    except (TypeError, ValueError):
        return None


def _fmt_real(item: SignalInput | None) -> str:
    if item is None:
        return "실질금리 없음"
    val = item.value
    if val is None:
        return (item.note or "").strip() or "실질금리 없음"
    try:
        return f"{float(val):.2f}% · 장기 평균(약 1.5~2%) 대비 Review"
    except (TypeError, ValueError):
        return str(val)


def _f(v: Any) -> Optional[float]:
    try:
        if v is None or v == "":
            return None
        return float(v)
    except (TypeError, ValueError):
        return None


def _kospi_dd(kospi: Optional[float], high: Optional[float]) -> Optional[float]:
    if kospi is None or high is None or high <= 0:
        return None
    return float(kospi) / float(high) - 1.0


def _worse_status(a: str, b: str) -> str:
    rank = {"ok": 0, "watch": 1, "hot": 2, "missing": -1}
    if a == "missing":
        return b
    if b == "missing":
        return a
    return a if rank.get(a, 0) >= rank.get(b, 0) else b


def _fear_items(
    snap: Mapping[str, Any],
) -> tuple[MeanRevItem, MeanRevItem, MeanRevItem, Optional[float], Optional[float], str]:
    """VIX Soft · 코스피 DD · 역발상 리밸 시점 (Review only)."""
    vix = _f(snap.get("vix"))
    kospi = _f(snap.get("kospi"))
    high = _f(snap.get("kospi_recent_high"))
    dd = _kospi_dd(kospi, high)

    if vix is None:
        vix_status, vix_detail = "missing", "VIX 없음 · market_indicators 갱신 후 Soft 주시"
    elif vix >= VIX_HOT:
        vix_status = "hot"
        vix_detail = (
            f"VIX {vix:g} ≥ {VIX_HOT:g} · 과거 KR 급락과 겹친 Soft 창 · "
            "자세·QVM 가산 없음 · 안전자산·현금 대비만 Review"
        )
    elif vix >= VIX_WATCH:
        vix_status = "watch"
        vix_detail = (
            f"VIX {vix:g} ≥ {VIX_WATCH:g} · 변동성 주시 Soft · "
            "단기 예산과 별축 · 중기 전량 신호 아님"
        )
    else:
        vix_status = "ok"
        vix_detail = (
            f"VIX {vix:g} · 평온 Soft · "
            "미 VIX만으로 한국 안심 단정 금지(쏠림·구조 별도)"
        )

    if dd is None:
        dd_status, dd_detail = "missing", "코스피·최근고가 없음"
    elif dd <= KOSPI_DD_HOT:
        dd_status = "hot"
        dd_detail = (
            f"고가대비 {dd:.1%} ≤ {KOSPI_DD_HOT:.0%} · "
            "급락창 Soft · L3 재진입·밴드 리밸과 같이 Review"
        )
    elif dd <= KOSPI_DD_WATCH:
        dd_status = "watch"
        dd_detail = (
            f"고가대비 {dd:.1%} · 되돌림 주시 Soft · "
            "목표비중 미달이면 월 리밸 보드와 대조"
        )
    else:
        dd_status = "ok"
        dd_detail = f"고가대비 {dd:.1%} · 평시 Soft"

    fear = _worse_status(vix_status, dd_status)
    if fear == "hot":
        rebal_status = "hot"
        rebal_detail = (
            "공포·급락 Soft · 역발상: 목표비중 미달 시 현금→주식 리밸 Review · "
            "바닥 타이밍 금지 · 룰(밴드·사다리)만 · target 자동기입 없음"
        )
        rebal_chip = "역발상 창"
    elif fear == "watch":
        rebal_status = "watch"
        rebal_detail = (
            "변동성 주시 · 모멘텀이면 손절·트리밍 Review · "
            "역발상이면 비중 복원 후보만 · 월 리밸 보드 확인"
        )
        rebal_chip = "리밸 점검"
    elif fear == "missing":
        rebal_status = "missing"
        rebal_detail = "VIX·고가대비 대기 · 평시엔 밴드±리밸·평균회귀만"
        rebal_chip = ""
    else:
        rebal_status = "ok"
        rebal_detail = (
            "평시 · 밴드 밖이면 월 리밸 Review · "
            "모멘텀 추격 기본 아님 · 비싸면 줄이고 싸면 산다"
        )
        rebal_chip = "평시 리밸"

    return (
        MeanRevItem(
            key="vix_soft",
            label="VIX Soft",
            status=vix_status,
            detail=vix_detail,
        ),
        MeanRevItem(
            key="kospi_dd",
            label="코스피 고가대비",
            status=dd_status,
            detail=dd_detail,
        ),
        MeanRevItem(
            key="contrarian_rebal",
            label="역발상·리밸 시점",
            status=rebal_status,
            detail=rebal_detail,
            chip=rebal_chip,
        ),
        vix,
        dd,
        fear,
    )


def build_mean_reversion_board(
    signal: EconomySignal | None,
    *,
    root: Path | None = None,
    kospi_band: KospiValuationBand | None = None,
    market_snap: Mapping[str, Any] | None = None,
) -> MeanReversionBoard:
    """Build mean-reversion Review board from cached economy signal."""
    keyed = _by_key([] if signal is None else (signal.inputs or []))
    real = keyed.get("real_us")
    real_score = _score_int(None if real is None else real.score)

    snap: Mapping[str, Any] = market_snap if market_snap is not None else {}
    if market_snap is None and root is not None:
        try:
            from alpha_system.ui.services.short_vol_budget import (
                load_market_vol_snapshot,
            )

            snap = load_market_vol_snapshot(Path(root))
        except Exception:
            snap = {}

    if real_score is None:
        real_status = "missing"
        real_detail = _fmt_real(real)
    elif real_score <= 0:
        real_status = "ok"
        real_detail = _fmt_real(real) + " · 할인 부담 작음 · 주식 상대 우호"
    elif real_score == 1:
        real_status = "watch"
        real_detail = _fmt_real(real) + " · 주식·국채 상대매력 재점검"
    else:
        real_status = "hot"
        real_detail = _fmt_real(real) + " · 미 국채·단기채 Review 매력↑"

    band = kospi_band
    if band is None:
        band = build_kospi_valuation_band(root)

    if band.tone == "hot":
        kr_status = "hot"
        kr_detail = band.detail
    elif band.tone == "ok":
        kr_status = "ok"
        kr_detail = band.detail
    elif band.tone == "watch":
        kr_status = "watch"
        kr_detail = band.detail
    else:
        kr_status = "missing"
        kr_detail = band.detail or (
            "장기 PBR 밴드로만 판단 · "
            "지금은 ‘싸다’고 단정하지 않음 · 포트 QVM·혼합목표가 Review"
        )

    vix_item, dd_item, rebal_item, vix_val, kospi_dd, fear_soft = _fear_items(snap)

    items = (
        MeanRevItem(
            key="real_rate",
            label="미국 실질금리",
            status=real_status,
            detail=real_detail,
        ),
        MeanRevItem(
            key="kr_value",
            label="한국 밸류",
            status=kr_status,
            detail=kr_detail,
            chip=band.label_ko,
        ),
        vix_item,
        dd_item,
        rebal_item,
        MeanRevItem(
            key="method",
            label="평균회귀",
            status="watch",
            detail=(
                "역사 평균에서 크게 벗어나면 매수·매도 기준 · "
                "모멘텀=손절 규율 Review · 역발상=공포 때 비중 복원 Review · "
                "리밸로 비싸면 줄이고 싸면 산다"
            ),
        ),
    )

    cards: list[TodoCard] = []
    sleeve_note = ""
    if real_status == "hot":
        tone = "wait"
        title = "평균회귀 · 국채 쪽 Review"
        cards.extend(
            (
                TodoCard(
                    "미 국채·단기채",
                    "실질금리가 장기 평균 위 · 국채·현금 슬리브 매력 Review "
                    "(자동매수 없음).",
                ),
                TodoCard(
                    "주식",
                    "테마 추격보다 밸류·QVM · 비싸 보이는 구간은 비중 축소 Review.",
                ),
            )
        )
        sleeve_note = "실질금리↑ · 국채·현금 Review 우호 · 주식 추격↓"
    elif real_status == "watch":
        tone = "wait"
        title = "평균회귀 · 상대매력 점검"
        cards.append(
            TodoCard(
                "주식 vs 국채",
                "실질금리 중간대 · 히어로 봉투%와 국채 슬리브를 같이 보세요.",
            )
        )
        sleeve_note = "실질금리 중간 · 주식·국채 상대매력 재점검"
    elif real_status == "ok":
        tone = "ok"
        title = "평균회귀 · 할인 부담 작음"
        cards.append(
            TodoCard(
                "밸류 밴드",
                "금리는 주식 우호 쪽 · 그래도 한국 ‘싸다’ 단정 금지 · QVM만.",
            )
        )
        sleeve_note = "실질금리 낮음 · 할인 부담 작음 · 밸류는 따로"
    else:
        tone = "off"
        title = "평균회귀 · 지표 대기"
        cards.append(
            TodoCard(
                "다시 계산",
                "실질금리를 채운 뒤 국채·주식 상대매력을 Review하세요.",
            )
        )
        sleeve_note = ""

    if band.tone == "hot":
        cards.append(
            TodoCard(
                "코스피 밸류",
                "PBR 상위 밴드 · 알파 노출·추매 축소 Review · 현금/단기채↑ · 자동매수 없음.",
            )
        )
    elif band.tone == "ok":
        cards.append(
            TodoCard(
                "코스피 밸류",
                "저평가 여지 칩만 · ‘싸다’ 단정·자동편입 금지 · QVM·사다리만.",
            )
        )
    else:
        cards.append(
            TodoCard(
                "한국",
                "장기 PBR 밴드·포트 제안만 · ‘지금 싸다’ 단정·자동편입 없음.",
            )
        )

    if fear_soft == "hot":
        if tone == "ok":
            tone = "wait"
            title = "평균회귀 · 역발상 리밸 창"
        cards.append(
            TodoCard(
                "역발상·리밸",
                "공포 Soft · 목표비중 미달이면 현금(또는 다른 슬리브)→주식 "
                "비중 복원 Review · 눈 감고 룰만 · 바닥·자동주문 없음.",
            )
        )
        cards.append(
            TodoCard(
                "L3·월 리밸",
                "급락 trim 뒤 R1–R3 재진입 · 월 리밸 밴드 밖 종목과 같이 보세요.",
            )
        )
        extra = "역발상 리밸 Soft 창"
        sleeve_note = f"{sleeve_note} · {extra}" if sleeve_note else extra
    elif fear_soft == "watch":
        cards.append(
            TodoCard(
                "리밸 시점",
                "변동성 주시 Soft · 월 리밸 보드·밴드± · 모멘텀이면 손절 Review만.",
            )
        )

    return MeanReversionBoard(
        items=items,
        real_score=real_score,
        tone=tone,
        title=title,
        cards=tuple(cards),
        sleeve_note=sleeve_note,
        kospi_band=band,
        vix=vix_val,
        kospi_dd=kospi_dd,
        fear_soft=fear_soft,
    )


__all__ = [
    "SOURCE_LINE",
    "VIX_HOT",
    "VIX_WATCH",
    "KOSPI_DD_HOT",
    "KOSPI_DD_WATCH",
    "MeanRevItem",
    "MeanReversionBoard",
    "build_mean_reversion_board",
]
