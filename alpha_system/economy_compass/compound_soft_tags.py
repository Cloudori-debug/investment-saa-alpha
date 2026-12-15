"""복리 Soft 태그 · borrow_stress (점수·target 비가산).

박종훈: 복리 자산·실제 차입 부담 · 선행PER 단독 금지.
데이터 없으면 missing · Soft 전면 FAIL 강제 금지.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Literal, Mapping, Optional

TagTone = Literal["ok", "watch", "hot", "missing"]


@dataclass(frozen=True)
class SoftTag:
    key: str
    label_ko: str
    tone: TagTone
    value_ko: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CompoundSoftTags:
    ticker: str
    tags: tuple[SoftTag, ...]
    borrow_stress: bool
    hold_new: bool  # True → 신규 보류 Review
    summary_ko: str
    review_only: bool = True
    writes_target: bool = False
    affects_qvm: bool = False

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["tags"] = [t.to_dict() for t in self.tags]
        return d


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


def _row_get(row: Mapping[str, Any] | None, *keys: str) -> Any:
    if not row:
        return None
    for k in keys:
        if k in row and row[k] is not None and row[k] != "":
            return row[k]
    # case-insensitive fallback
    lower = {str(a).lower(): b for a, b in row.items()}
    for k in keys:
        if k.lower() in lower:
            return lower[k.lower()]
    return None


def tag_forward_per_alone_blocked() -> SoftTag:
    """게이트·UI 고정 카피 · 선행배수≠통과."""
    return SoftTag(
        key="fwd_per",
        label_ko="선행배수",
        tone="watch",
        value_ko="선행PER≠통과",
    )


def build_compound_soft_tags(
    ticker: str,
    fund: Mapping[str, Any] | None = None,
    *,
    haebu_status: str | None = None,
    net_cash_to_mcap: float | None = None,
    interest_coverage_stress_lt: float = 1.5,
) -> CompoundSoftTags:
    """종목 Soft 태그 · Soft 순위 가산 없음."""
    tk = str(ticker or "").strip().zfill(6) if ticker else ""
    tags: list[SoftTag] = [tag_forward_per_alone_blocked()]

    # 현금·저부채
    ncm = net_cash_to_mcap
    if ncm is None:
        ncm = _f(_row_get(fund, "net_cash_to_mcap", "cash_to_mcap"))
    debt_ratio = _f(_row_get(fund, "debt_ratio", "debt_to_equity", "net_debt_ratio"))
    if ncm is not None and ncm >= 0.05:
        tags.append(
            SoftTag("cash_quality", "현금품질", "ok", f"순현금/시총 {ncm:.0%}")
        )
    elif debt_ratio is not None and debt_ratio <= 0.5:
        tags.append(
            SoftTag("low_debt", "저부채", "ok", f"부채비율 {debt_ratio:.2f}")
        )
    elif ncm is None and debt_ratio is None:
        tags.append(
            SoftTag("cash_debt", "현금·부채", "missing", "데이터없음·사람Review")
        )
    else:
        tags.append(
            SoftTag("cash_debt", "현금·부채", "watch", "현금·저부채 Soft 미충족")
        )

    # 해부
    hs = str(haebu_status or _row_get(fund, "haebu_status", "phcvs_status") or "").strip().upper()
    if not hs:
        tags.append(SoftTag("haebu", "해부", "missing", "미평가·사람Review"))
    elif hs in {"FAIL", "F", "REJECT"}:
        tags.append(SoftTag("haebu", "해부", "hot", "FAIL · 신규 금지"))
    elif hs in {"PASS", "P", "OK"}:
        tags.append(SoftTag("haebu", "해부", "ok", "PASS"))
    else:
        tags.append(SoftTag("haebu", "해부", "watch", f"{hs or 'HOLD'} · 보류"))

    # 이자보상·FCF
    ic = _f(_row_get(fund, "interest_coverage", "interest_cov"))
    fcf = _f(_row_get(fund, "fcf"))
    borrow_stress = False
    if ic is not None:
        if ic < interest_coverage_stress_lt:
            borrow_stress = True
            tags.append(
                SoftTag(
                    "interest",
                    "이자보상",
                    "hot",
                    f"{ic:.2f}× · borrow_stress",
                )
            )
        else:
            tags.append(SoftTag("interest", "이자보상", "ok", f"{ic:.2f}×"))
    else:
        tags.append(SoftTag("interest", "이자보상", "missing", "미수집"))

    if fcf is not None:
        if fcf < 0:
            borrow_stress = True
            tags.append(SoftTag("fcf", "FCF", "hot", "적자 · 스트레스"))
        else:
            tags.append(SoftTag("fcf", "FCF", "ok", "양수"))
    else:
        tags.append(SoftTag("fcf", "FCF", "missing", "미수집"))

    haebu_fail = any(t.key == "haebu" and t.tone == "hot" for t in tags)
    hold_new = bool(borrow_stress or haebu_fail)

    if hold_new:
        summary = "신규 보류 · borrow_stress/해부 FAIL · HY 완화여도 단정 금지"
    elif any(t.tone == "missing" for t in tags):
        summary = "태그 일부 missing · 사람 Review · Soft 전면 폐쇄 아님"
    else:
        summary = "복리 Soft 태그 Review · 점수·target 비가산"

    return CompoundSoftTags(
        ticker=tk,
        tags=tuple(tags),
        borrow_stress=borrow_stress,
        hold_new=hold_new,
        summary_ko=summary,
    )


def soft_size_today_cap(
    today_buy_max: int,
    *,
    credit_size_brake: bool,
    floor: int = 0,
) -> int:
    """신용경로 브레이크 시 오늘 신규 상한 축소 (0 가능 · 트리거 매수 없음)."""
    n = max(0, int(today_buy_max))
    if not credit_size_brake:
        return n
    if n <= 0:
        return 0
    return max(int(floor), n - 1)


__all__ = [
    "CompoundSoftTags",
    "SoftTag",
    "build_compound_soft_tags",
    "soft_size_today_cap",
    "tag_forward_per_alone_blocked",
]
