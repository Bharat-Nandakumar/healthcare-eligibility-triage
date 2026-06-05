"""Orchestrate load → normalize → join master fields → rules."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

from eligibility_triage.load_tables import load_tables
from eligibility_triage.models import TokenUsage
from eligibility_triage.normalize import add_normalized_payer_columns
from eligibility_triage.rules import apply_rules

# to set anchor date from appointments
def default_anchor_from_appointments(df: pd.DataFrame) -> date:
    ts = pd.to_datetime(df["appointment_datetime"])
    return ts.dt.normalize().max().date()

# to add payer details from payer master after normalization
def attach_normalized_master_fields(df: pd.DataFrame, master: pd.DataFrame) -> pd.DataFrame:
    idx = master.set_index("payer_code")
    out = df.copy()
    out["normalized_payer_name"] = out["normalized_payer_code"].map(idx["payer_name"])
    out["normalized_plan_type"] = out["normalized_payer_code"].map(idx["plan_type"])
    out["normalized_high_turnover"] = out["normalized_payer_code"].map(idx["high_turnover"])
    out["normalized_high_turnover"] = out["normalized_high_turnover"].fillna(False).astype(bool)
    return out


def run_pipeline(
    data_dir: Path | None = None,
    anchor_date: date | None = None,
    confidence_threshold: float = 0.85,
    use_llm: bool = True,
    load_env: bool = True,
) -> tuple[pd.DataFrame, TokenUsage, date]:

    """
    Full triage pipeline. Loads CSVs from data_dir, normalizes insurance, applies rules.

    Returns (result_dataframe, token_usage, anchor_date_used).
    """
    if load_env:
        load_dotenv()

    merged, master, _hist = load_tables(data_dir)
    anchor = anchor_date or default_anchor_from_appointments(merged)

    normalized, usage = add_normalized_payer_columns(merged, master, use_llm=use_llm)
    with_master = attach_normalized_master_fields(normalized, master)
    final = apply_rules(with_master, anchor, confidence_threshold=confidence_threshold)
    return final, usage, anchor