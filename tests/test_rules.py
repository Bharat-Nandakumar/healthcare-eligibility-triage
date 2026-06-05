"""Unit tests for eligibility triage rules."""

from __future__ import annotations

from datetime import date

import pandas as pd
import pytest

from eligibility_triage.rules import (
    STATUS_OK,
    STATUS_RECHECK,
    STATUS_UNKNOWN,
    evaluate_row,
)


def _row(**kwargs) -> pd.Series:
    base = {
        "normalized_payer_code": "BCBS_IL",
        "normalization_confidence": 1.0,
        "history_last_check_date": pd.Timestamp(2026, 5, 1),
        "history_payer_code": "BCBS_IL",
        "history_member_id": "MID123",
        "member_id": "MID123",
        "normalized_high_turnover": True,
    }
    base.update(kwargs)
    return pd.Series(base)


def test_unknown_when_no_normalized_payer() -> None:
    r = _row(normalized_payer_code=None)
    s, reason = evaluate_row(r, date(2026, 5, 12), 0.85)
    assert s == STATUS_UNKNOWN
    assert "Could not map" in reason


def test_rule1_no_history() -> None:
    r = _row(history_last_check_date=pd.NaT)
    s, reason = evaluate_row(r, date(2026, 5, 12), 0.85)
    assert s == STATUS_RECHECK
    assert "No eligibility" in reason


def test_rule1_stale_over_30_days() -> None:
    r = _row(history_last_check_date=pd.Timestamp(2026, 4, 1))
    s, reason = evaluate_row(r, date(2026, 5, 12), 0.85)
    assert s == STATUS_RECHECK
    assert "30 days" in reason


def test_rule2_payer_mismatch() -> None:
    r = _row(history_payer_code="AETNA_COMM")
    s, reason = evaluate_row(r, date(2026, 5, 12), 0.85)
    assert s == STATUS_RECHECK
    assert "AETNA_COMM" in reason


def test_rule3_member_mismatch() -> None:
    r = _row(member_id="OTHER999")
    s, reason = evaluate_row(r, date(2026, 5, 12), 0.85)
    assert s == STATUS_RECHECK
    assert "Member ID" in reason


def test_rule4_high_turnover_over_14_days() -> None:
    r = _row(
        history_last_check_date=pd.Timestamp(2026, 4, 20),
        normalized_high_turnover=True,
    )
    s, reason = evaluate_row(r, date(2026, 5, 12), 0.85)
    assert s == STATUS_RECHECK
    assert "14 days" in reason


def test_rule5_low_confidence() -> None:
    r = _row(
        normalization_confidence=0.5,
        history_last_check_date=pd.Timestamp(2026, 5, 10),
        normalized_high_turnover=False,
    )
    s, reason = evaluate_row(r, date(2026, 5, 12), 0.85)
    assert s == STATUS_RECHECK
    assert "confidence" in reason.lower()


def test_ok_clean_row() -> None:
    r = _row(
        history_last_check_date=pd.Timestamp(2026, 5, 10),
        normalized_high_turnover=False,
        normalization_confidence=1.0,
    )
    s, reason = evaluate_row(r, date(2026, 5, 12), 0.85)
    assert s == STATUS_OK


def test_rule3_skips_when_member_empty() -> None:
    r = _row(
        member_id="",
        history_member_id="X",
        history_last_check_date=pd.Timestamp(2026, 5, 10),
        normalized_high_turnover=False,
    )
    s, reason = evaluate_row(r, date(2026, 5, 12), 0.85)
    assert s == STATUS_OK
    assert "Member ID" not in reason
