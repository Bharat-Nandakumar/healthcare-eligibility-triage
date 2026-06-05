from __future__ import annotations

import tempfile
from datetime import date
from pathlib import Path

import pandas as pd

from eligibility_triage.payer_catalog import PAYER_ROWS
from eligibility_triage.paths import APPOINTMENTS_CSV, LAST_CHECK_HISTORY_CSV, PAYER_MASTER_CSV
from eligibility_triage.simulator import TARGET_APPOINTMENTS, TARGET_HISTORY_ROWS, generate_fixtures


def test_same_seed_produces_identical_csv_bytes() -> None:
    anchor = date(2026, 5, 12)
    seed = 12345
    with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
        da, db = Path(a), Path(b)
        generate_fixtures(seed, da, anchor)
        generate_fixtures(seed, db, anchor)
        for name in (APPOINTMENTS_CSV, PAYER_MASTER_CSV, LAST_CHECK_HISTORY_CSV):
            assert (da / name).read_bytes() == (db / name).read_bytes()


def test_row_counts() -> None:
    anchor = date(2026, 5, 12)
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        generate_fixtures(99, d, anchor)
        ap = pd.read_csv(d / APPOINTMENTS_CSV)
        pm = pd.read_csv(d / PAYER_MASTER_CSV)
        hi = pd.read_csv(d / LAST_CHECK_HISTORY_CSV)
        assert len(ap) == TARGET_APPOINTMENTS
        assert len(pm) == len(PAYER_ROWS)
        assert len(hi) == TARGET_HISTORY_ROWS


def test_high_turnover_flags_include_medicaid_mco_and_bcbs() -> None:
    by_code = {p.payer_code: p for p in PAYER_ROWS}
    assert by_code["BCBS_IL"].high_turnover is True
    medicaid_ht = [p for p in PAYER_ROWS if p.plan_type == "Medicaid" and p.high_turnover]
    assert len(medicaid_ht) >= 5


def test_at_least_25_distinct_insurance_variation_strings() -> None:
    from eligibility_triage.payer_catalog import all_variation_strings

    assert len(all_variation_strings()) >= 25
