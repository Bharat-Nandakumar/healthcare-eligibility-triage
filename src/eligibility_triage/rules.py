"""Ordered eligibility triage rules (first match wins)."""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

import pandas as pd

if TYPE_CHECKING:
    pass

STATUS_RECHECK = "Re-check needed"
STATUS_OK = "OK"
STATUS_UNKNOWN = "Unknown"


def _blank(s: object) -> bool:
    if s is None or (isinstance(s, float) and pd.isna(s)):
        return True
    return str(s).strip() == ""


def _days_between(anchor: date, other: object) -> int | None:
    if other is None or pd.isna(other):
        return None
    if hasattr(other, "date"):
        od = other.date() if hasattr(other, "date") else other
    else:
        od = other
    if isinstance(od, pd.Timestamp):
        od = od.date()
    return (anchor - od).days


def evaluate_row(
    row: pd.Series,
    anchor: date,
    confidence_threshold: float,
) -> tuple[str, str]:
    """
    Returns (triage_status, triage_reason).
    Unknown short-circuit when insurance cannot be mapped to a payer.
    """
    norm_code = row.get("normalized_payer_code")
    if norm_code is None or pd.isna(norm_code) or str(norm_code).strip() == "":
        return STATUS_UNKNOWN, "Could not map insurance_on_file to a contracted payer."

    hist_date = row.get("history_last_check_date")
    no_history = hist_date is None or pd.isna(hist_date)

    if no_history:
        return STATUS_RECHECK, "No eligibility check on file for this patient."

    days_old = _days_between(anchor, hist_date)
    if days_old is None:
        return STATUS_RECHECK, "No eligibility check on file for this patient."
    if days_old > 30:
        return STATUS_RECHECK, f"Last eligibility check was {days_old} days ago (more than 30 days)."

    hist_payer = row.get("history_payer_code")
    if not _blank(hist_payer) and str(norm_code) != str(hist_payer):
        return (
            STATUS_RECHECK,
            f"Today's insurance maps to {norm_code}, but last check was for {hist_payer}.",
        )

    appt_mid = row.get("member_id")
    hist_mid = row.get("history_member_id")
    if not _blank(appt_mid) and not _blank(hist_mid) and str(appt_mid).strip() != str(hist_mid).strip():
        return STATUS_RECHECK, "Member ID on file differs from member ID at last check."

    ht = row.get("normalized_high_turnover")
    if pd.isna(ht):
        is_ht = False
    else:
        is_ht = bool(ht)
    if is_ht and days_old > 14:
        return (
            STATUS_RECHECK,
            f"Payer is high-turnover and last check was {days_old} days ago (more than 14 days).",
        )

    conf = float(row.get("normalization_confidence") or 0.0)
    if conf < confidence_threshold:
        return (
            STATUS_RECHECK,
            f"Payer match confidence ({conf:.2f}) is below the threshold ({confidence_threshold:.2f}).",
        )

    return STATUS_OK, "No re-check triggers apply; last check is recent enough and payer/member align."


def apply_rules(
    df: pd.DataFrame,
    anchor: date,
    confidence_threshold: float = 0.85,
) -> pd.DataFrame:
    out = df.copy()
    pairs = out.apply(
        lambda r: pd.Series(evaluate_row(r, anchor, confidence_threshold)),
        axis=1,
    )
    out["triage_status"] = pairs[0]
    out["triage_reason"] = pairs[1]
    return out
