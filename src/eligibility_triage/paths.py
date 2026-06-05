"""Default locations for generated fixtures (used by CLI, tests, and later Streamlit)."""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = REPO_ROOT / "data" / "generated"

APPOINTMENTS_CSV = "appointments.csv"
PAYER_MASTER_CSV = "payer_master.csv"
LAST_CHECK_HISTORY_CSV = "last_check_history.csv"


def default_csv_paths(data_dir: Path | None = None) -> dict[str, Path]:
    """Resolved paths to the three fixture CSVs under data_dir (default: data/generated)."""
    base = data_dir if data_dir is not None else DEFAULT_DATA_DIR
    return {
        "appointments": base / APPOINTMENTS_CSV,
        "payer_master": base / PAYER_MASTER_CSV,
        "last_check_history": base / LAST_CHECK_HISTORY_CSV,
    }
