"""중기 Soft 코스피 신규 게이트 HTML — Review-only."""

from __future__ import annotations

from html import escape
from pathlib import Path

from alpha_system.economy_compass.mid_kospi_entry_gate import (
    MidKospiEntryGateBoard,
    build_mid_kospi_entry_gate,
)
from alpha_system.ui.services.context import DashboardContext


def mid_kospi_entry_gate_html(board: MidKospiEntryGateBoard) -> str:
    esc = escape
    tone = {
        "closed": "hot",
        "wait": "watch",
        "open_review": "ok",
        "missing": "mute",
        "na": "mute",
    }.get(board.gate, "watch")
    gate_lab = {
        "closed": "닫힘",
        "wait": "대기",
        "open_review": "여지 Review",
        "missing": "데이터없음",
        "na": "비적용",
    }.get(board.gate, board.gate)
    chips = "".join(
        f'<span class="pf-kentry-chip pf-kentry-{esc(c.tone)}">'
        f"{esc(c.label_ko)} · {esc(c.value_ko)}</span>"
        for c in board.chips
    )
    asof = f" · as_of {esc(board.as_of)}" if board.as_of else ""
    return (
        f'<div class="pf-kentry pf-kentry-{esc(tone)}" role="region" '
        f'aria-label="코스피 중기 Soft 신규 게이트">'
        f'<div class="pf-kentry-h">코스피 Soft 신규 게이트 · {esc(gate_lab)}'
        f'<span class="pf-kentry-sub">{esc(board.market)}{asof}</span></div>'
        f'<div class="pf-kentry-win">{esc(board.headline_ko)}</div>'
        f'<div class="pf-kentry-chips">{chips}</div>'
        f'<p class="pf-kentry-do"><b>한다</b> · {esc(board.do_ko)}</p>'
        f'<p class="pf-kentry-dont"><b>하지 않는다</b> · {esc(board.dont_ko)}</p>'
        f'<p class="pf-kentry-why">{esc(board.why_ko)}</p>'
        f'<p class="pf-kentry-note">{esc(board.source_note_ko)}</p>'
        "</div>"
    )


def build_and_render_mid_kospi_entry_gate(
    ctx: DashboardContext,
) -> tuple[MidKospiEntryGateBoard, str]:
    market = str(getattr(ctx, "screen_market", None) or "KOSPI")
    board = build_mid_kospi_entry_gate(Path(ctx.root), market=market)
    return board, mid_kospi_entry_gate_html(board)


__all__ = [
    "mid_kospi_entry_gate_html",
    "build_and_render_mid_kospi_entry_gate",
]
