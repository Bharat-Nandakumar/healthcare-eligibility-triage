"""Load fixture CSVs and join appointments with last-check history."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from eligibility_triage.paths import default_csv_paths

#converts high turnover column to boolean
def _parse_high_turnover(series: pd.Series) -> pd.Series:
    return series.astype(str).str.lower().isin(("true", "1", "yes"))


def load_payer_master(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["high_turnover"] = _parse_high_turnover(df["high_turnover"])
    return df


def load_last_check_history(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype={"patient_id": "string", "member_id": "string"})
    df["last_check_date"] = pd.to_datetime(df["last_check_date"]).dt.normalize()
    # Latest row per patient if duplicates exist    
    df = df.sort_values("last_check_date").groupby("patient_id", as_index=False).last()
    return df


def load_appointments(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype={"member_id": "string", "patient_id": "string"})
    df["appointment_datetime"] = pd.to_datetime(df["appointment_datetime"])
    return df


def join_appointments_history(
    appointments: pd.DataFrame,
    history: pd.DataFrame,
) -> pd.DataFrame:
#so that no problem occurs during joining, we rename the common columns
    h = history.rename(
        columns={
            "payer_code": "history_payer_code",
            "member_id": "history_member_id",
            "last_check_date": "history_last_check_date",
            "result": "history_result",
        }
    )
    out = appointments.merge(h, on="patient_id", how="left")
    return out


def load_tables(data_dir: Path | None = None) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Returns (appointments_with_history, payer_master, history_raw).

    appointments_with_history: left join of appointments + latest history per patient.
    """
    paths = default_csv_paths(data_dir)
    appts = load_appointments(paths["appointments"])
    master = load_payer_master(paths["payer_master"])
    hist = load_last_check_history(paths["last_check_history"])
    merged = join_appointments_history(appts, hist)
    return merged, master, hist
