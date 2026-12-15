"""중기 Soft 코스피 신규 게이트 — Review-only · 점수·target 불변."""

from __future__ import annotations

from pathlib import Path

from alpha_system.economy_compass.kospi_valuation_band import ValuationPoint
from alpha_system.economy_compass.mean_reversion_review import build_mean_reversion_board
from alpha_system.economy_compass.mid_kospi_entry_gate import build_mid_kospi_entry_gate
from alpha_system.economy_compass.kospi_valuation_band import build_kospi_valuation_band
from alpha_system.ui.services.mid_kospi_entry_gate_board import mid_kospi_entry_gate_html


def _hist(last_pbr: float) -> list[ValuationPoint]:
    base = [0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4]
    return [
        ValuationPoint(date=f"2020-{i + 1:02d}-15", pbr=v, pe=10 + v)
        for i, v in enumerate(base)
    ] + [ValuationPoint(date="2026-11-01", pbr=last_pbr, pe=12.0)]


def _root_with_flow(tmp_path: Path, flow: str) -> Path:
    data = tmp_path / "data"
    data.mkdir(parents=True)
    (data / "market_indicators.csv").write_text(
        "date,kospi,kospi_recent_high,vix,foreign_flow_3d\n"
        f"2026-11-06,5000,9000,28,{flow}\n",
        encoding="utf-8",
    )
    return tmp_path


def test_kosdaq_na(tmp_path: Path) -> None:
    board = build_mid_kospi_entry_gate(tmp_path, market="KOSDAQ")
    assert board.gate == "na"
    assert board.writes_target is False
    assert board.affects_qvm is False


def test_rich_closes(tmp_path: Path) -> None:
    root = _root_with_flow(tmp_path, "neutral")
    band = build_kospi_valuation_band(history=_hist(1.45))
    snap = {"kospi": 5000.0, "kospi_recent_high": 9000.0, "vix": 22.0}
    mrev = build_mean_reversion_board(None, root=root, kospi_band=band, market_snap=snap)
    board = build_mid_kospi_entry_gate(
        root, kospi_band=band, mean_rev=mrev, foreign_flow_3d="neutral"
    )
    assert board.gate == "closed"
    assert "비쌈" in board.headline_ko or "닫힘" in board.headline_ko


def test_cheap_with_outflow_waits(tmp_path: Path) -> None:
    root = _root_with_flow(tmp_path, "outflow")
    band = build_kospi_valuation_band(history=_hist(0.65))
    snap = {"kospi": 5000.0, "kospi_recent_high": 9000.0, "vix": 32.0}
    mrev = build_mean_reversion_board(None, root=root, kospi_band=band, market_snap=snap)
    board = build_mid_kospi_entry_gate(
        root, kospi_band=band, mean_rev=mrev, foreign_flow_3d="outflow"
    )
    assert board.gate == "wait"
    assert "외인" in board.headline_ko or "대기" in board.headline_ko
    assert board.writes_target is False


def test_cheap_dd_no_outflow_open_review(tmp_path: Path) -> None:
    root = _root_with_flow(tmp_path, "neutral")
    # credit missing → size_brake False so open_review 유지
    band = build_kospi_valuation_band(history=_hist(0.65))
    snap = {"kospi": 5000.0, "kospi_recent_high": 9000.0, "vix": 32.0}
    mrev = build_mean_reversion_board(None, root=root, kospi_band=band, market_snap=snap)
    board = build_mid_kospi_entry_gate(
        root, kospi_band=band, mean_rev=mrev, foreign_flow_3d="neutral"
    )
    assert board.gate == "open_review"
    assert "자동" in board.dont_ko or "선행" in board.dont_ko
    assert any(c.key == "fwd_per" for c in board.chips)
    html = mid_kospi_entry_gate_html(board)
    assert "pf-kentry" in html
    assert "여지" in html or board.headline_ko in html


def test_dd_only_not_buy(tmp_path: Path) -> None:
    root = _root_with_flow(tmp_path, "neutral")
    band = build_kospi_valuation_band(history=_hist(1.05))  # mid → watch
    snap = {"kospi": 5000.0, "kospi_recent_high": 9000.0, "vix": 18.0}
    mrev = build_mean_reversion_board(None, root=root, kospi_band=band, market_snap=snap)
    board = build_mid_kospi_entry_gate(
        root, kospi_band=band, mean_rev=mrev, foreign_flow_3d="neutral"
    )
    assert board.gate in {"wait", "closed"}
    assert board.gate != "open_review" or "단정" in board.dont_ko
