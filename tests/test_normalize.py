"""Normalization tests (deterministic / fuzzy, no live LLM)."""

from __future__ import annotations

import pandas as pd

from eligibility_triage.load_tables import load_payer_master
from eligibility_triage.normalize import add_normalized_payer_columns, preprocess_for_match
from eligibility_triage.paths import DEFAULT_DATA_DIR


def test_preprocess_strips_hash_suffix() -> None:
    assert preprocess_for_match("BCBSIL #ABCDEF") == "bcbsil"


def test_catalog_exact_bcbsil() -> None:
    master = load_payer_master(DEFAULT_DATA_DIR / "payer_master.csv")
    df = pd.DataFrame({"insurance_on_file": ["BCBSIL"], "patient_id": ["P1"]})
    out, _usage = add_normalized_payer_columns(df, master, use_llm=False)
    assert out["normalized_payer_code"].iloc[0] == "BCBS_IL"
    assert out["normalization_method"].iloc[0] == "catalog_exact"
    assert out["normalization_confidence"].iloc[0] == 1.0


def test_fuzzy_typo_like_string() -> None:
    master = load_payer_master(DEFAULT_DATA_DIR / "payer_master.csv")

    df = pd.DataFrame(
        {
            "insurance_on_file": ["United Healhtcare"],
            "patient_id": ["P1"],
        }
    )

    out, _ = add_normalized_payer_columns(df, master, use_llm=False)

    assert out["normalized_payer_code"].iloc[0] == "UHC_COMM"
    assert out["normalization_method"].iloc[0] == "fuzzy"
