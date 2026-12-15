"""신용경로 Soft — HY persist · size brake · target/stage 불변."""

from __future__ import annotations

from pathlib import Path

from alpha_system.economy_compass.credit_path_soft import (
    build_credit_path_soft_board,
)
from alpha_system.economy_compass.mid_kospi_entry_gate import build_mid_kospi_entry_gate
from alpha_system.economy_compass.kospi_valuation_band import (
    ValuationPoint,
    build_kospi_valuation_band,
)
from alpha_system.economy_compass.mean_reversion_review import build_mean_reversion_board
from alpha_system.ui.services.economy_compass_board import credit_path_soft_panel_html


def _hist_rows(bps: list[tuple[str, float]]) -> list[dict]:
    return [{"date": d, "hy_oas_bp": bp} for d, bp in bps]


def test_widening_size_brake() -> None:
    rows = _hist_rows(
        [
            ("2026-07-15", 280.0),
            ("2026-08-15", 300.0),
            ("2026-09-15", 340.0),
            ("2026-10-15", 380.0),
        ]
    )
    board = build_credit_path_soft_board(".", hy_history=rows)
    assert board.path == "widening"
    assert board.size_brake is True
    assert board.writes_target is False
    assert board.affects_qvm is False
    assert board.affects_stage is False


def test_easing_persist_no_buy_trigger() -> None:
    rows = _hist_rows(
        [
            ("2026-07-15", 420.0),
            ("2026-08-15", 390.0),
            ("2026-09-15", 360.0),
            ("2026-10-15", 330.0),
        ]
    )
    board = build_credit_path_soft_board(".", hy_history=rows)
    assert board.path == "easing_persist"
    assert board.size_brake is False
    assert "트리거" in board.title_ko or "매수" in board.hint_ko


def test_easing_brief_brake() -> None:
    rows = _hist_rows(
        [
            ("2026-09-15", 350.0),
            ("2026-10-15", 340.0),
        ]
    )
    board = build_credit_path_soft_board(".", hy_history=rows)
    assert board.path == "easing_brief"
    assert board.size_brake is True


def test_missing_no_full_close(tmp_path: Path) -> None:
    from alpha_system.economy_signal import EconomySignal

    board = build_credit_path_soft_board(
        tmp_path,
        signal=EconomySignal(stage=3, equity_share=0.7, cash_share=0.3, inputs=[]),
        hy_history=[],
    )
    assert board.path == "missing"
    assert board.size_brake is False


def test_html_marks_immutable() -> None:
    rows = _hist_rows(
        [
            ("2026-08-15", 400.0),
            ("2026-09-15", 390.0),
            ("2026-10-15", 385.0),
        ]
    )
    board = build_credit_path_soft_board(".", hy_history=rows)
    html = credit_path_soft_panel_html(board)
    assert "신용경로" in html
    assert "target" in html.lower() or "불변" in html


def _val_hist(last_pbr: float) -> list[ValuationPoint]:
    base = [0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4]
    return [
        ValuationPoint(date=f"2020-{i + 1:02d}-15", pbr=v, pe=10 + v)
        for i, v in enumerate(base)
    ] + [ValuationPoint(date="2026-11-01", pbr=last_pbr, pe=12.0)]


def test_credit_brake_demotes_open_review(tmp_path: Path) -> None:
    data = tmp_path / "data"
    data.mkdir(parents=True)
    (data / "market_indicators.csv").write_text(
        "date,kospi,kospi_recent_high,vix,foreign_flow_3d\n"
        "2026-11-06,5000,9000,28,neutral\n",
        encoding="utf-8",
    )
    # widening history under tmp root
    (data / "macro_tier2_history.csv").write_text(
        "date,hy_oas_bp\n"
        "2026-07-15,280\n"
        "2026-08-15,310\n"
        "2026-09-15,350\n"
        "2026-10-15,390\n",
        encoding="utf-8",
    )
    band = build_kospi_valuation_band(history=_val_hist(0.65))
    snap = {"kospi": 5000.0, "kospi_recent_high": 9000.0, "vix": 32.0}
    mrev = build_mean_reversion_board(
        None, root=tmp_path, kospi_band=band, market_snap=snap
    )
    board = build_mid_kospi_entry_gate(
        tmp_path, kospi_band=band, mean_rev=mrev, foreign_flow_3d="neutral"
    )
    assert board.gate == "wait"
    assert board.credit_size_brake is True
    assert any(c.key == "fwd_per" for c in board.chips)
    assert any(c.key == "credit" for c in board.chips)
    assert "선행" in board.dont_ko or any(
        "선행" in c.value_ko for c in board.chips
    )
