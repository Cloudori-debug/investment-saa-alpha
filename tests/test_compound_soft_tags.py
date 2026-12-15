"""복리 Soft 태그 · borrow_stress · Soft 점수/target 비가산."""

from __future__ import annotations

from alpha_system.economy_compass.compound_soft_tags import (
    build_compound_soft_tags,
    soft_size_today_cap,
    tag_forward_per_alone_blocked,
)


def test_forward_per_alone_copy() -> None:
    t = tag_forward_per_alone_blocked()
    assert "선행" in t.value_ko
    assert "통과" in t.value_ko or "≠" in t.value_ko


def test_borrow_stress_holds_new_even_if_hy_easing() -> None:
    tags = build_compound_soft_tags(
        "005930",
        {"interest_coverage": 0.8, "fcf": -10.0, "debt_ratio": 1.2},
        haebu_status="PASS",
    )
    assert tags.borrow_stress is True
    assert tags.hold_new is True
    assert tags.writes_target is False
    assert tags.affects_qvm is False
    assert "보류" in tags.summary_ko


def test_missing_data_not_full_fail() -> None:
    tags = build_compound_soft_tags("000660", fund=None, haebu_status=None)
    assert tags.borrow_stress is False
    assert tags.hold_new is False
    assert any(t.tone == "missing" for t in tags.tags)
    assert "전면" in tags.summary_ko or "missing" in tags.summary_ko.lower() or "사람" in tags.summary_ko


def test_haebu_fail_holds() -> None:
    tags = build_compound_soft_tags(
        "035420",
        {"interest_coverage": 5.0, "fcf": 1.0, "net_cash_to_mcap": 0.1},
        haebu_status="FAIL",
    )
    assert tags.hold_new is True


def test_soft_size_today_cap_brake() -> None:
    assert soft_size_today_cap(2, credit_size_brake=True) == 1
    assert soft_size_today_cap(1, credit_size_brake=True) == 0
    assert soft_size_today_cap(2, credit_size_brake=False) == 2
