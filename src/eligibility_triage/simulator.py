"""Generate synthetic appointments, payer master, and last-check history CSVs (seeded)."""

from __future__ import annotations

import argparse
import hashlib
import random
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

import pandas as pd

from eligibility_triage.payer_catalog import PAYER_BY_CODE, PAYER_ROWS, payer_master_records
from eligibility_triage.paths import (
    APPOINTMENTS_CSV,
    DEFAULT_DATA_DIR,
    LAST_CHECK_HISTORY_CSV,
    PAYER_MASTER_CSV,
)

TARGET_APPOINTMENTS = 250
TARGET_HISTORY_ROWS = 150
PATIENT_POOL_SIZE = 215  # ceil(TARGET_HISTORY_ROWS / 0.7) ≈ 214.3

FIRST_NAMES = (
    "Jordan",
    "Riley",
    "Casey",
    "Avery",
    "Quinn",
    "Morgan",
    "Taylor",
    "Jamie",
    "Skylar",
    "Reese",
    "Cameron",
    "Drew",
    "Blake",
    "Emerson",
    "Rowan",
    "Parker",
    "Sage",
    "River",
    "Phoenix",
    "Hayden",
)
LAST_NAMES = (
    "Nguyen",
    "Patel",
    "Garcia",
    "Kim",
    "Silva",
    "Hernandez",
    "Brown",
    "Davis",
    "Wilson",
    "Martinez",
    "Lee",
    "Clark",
    "Lewis",
    "Walker",
    "Hall",
    "Young",
    "King",
    "Wright",
    "Scott",
    "Green",
)
PROVIDERS = (
    "Dr. Morgan Patel",
    "Dr. Casey Nguyen",
    "Dr. Avery Williams",
    "Dr. Jordan Kim",
    "Dr. Riley Martinez",
    "Dr. Quinn Thompson",
    "Dr. Taylor Brooks",
    "Dr. Jamie Chen",
    "Dr. Skylar Johnson",
    "Dr. Reese Anderson",
    "Dr. Cameron Lee",
    "Dr. Drew Ramirez",
)


@dataclass
class PatientProfile:
    patient_id: str
    patient_name: str
    date_of_birth: str
    stratum: str
    intended_payer_code: str
    history_payer_code: str | None
    history_member_id: str | None
    history_last_check_date: str | None
    history_result: str | None
    default_member_id: str  # appointment default when not empty


def _random_member_id(rng: random.Random, prefix: str = "") -> str:
    body = "".join(rng.choice("0123456789ABCDEF") for _ in range(10))
    return f"{prefix}{body}"


def _typo_surface(s: str, rng: random.Random) -> str:
    if len(s) < 4:
        return s
    i = rng.randrange(len(s))
    ch = s[i]
    noise = rng.choice("aeiou") if ch.lower() in "aeiou" else ("x" if ch != "x" else "z")
    return s[:i] + noise + s[i + 1 :]


def _insurance_surface_for_payer(code: str, rng: random.Random, member_hint: str) -> str:
    row = PAYER_BY_CODE[code]
    base = rng.choice(row.variations)
    roll = rng.random()
    if roll < 0.12:
        return _typo_surface(base, rng)
    if roll < 0.18 and member_hint:
        return f"{base} #{member_hint[-6:]}"
    return base


def _ambiguous_insurance_strings(rng: random.Random) -> str:
    pool = [
        "BCBSIL or United?",
        "UHC / Aetna (patient unsure)",
        "Maybe Cigna? could be Aetna",
        "self-pay",
        "cash pay / no insurance",
        "??",
        "unknown carrier",
        "Medicaid MCO not listed",
        "HMO vs PPO unclear",
    ]
    return rng.choice(pool)


def _build_stratum_list(rng: random.Random) -> list[str]:
    parts = (
        ["stale_gt30"] * 24
        + ["payer_mismatch"] * 24
        + ["member_mismatch"] * 24
        + ["high_turnover_mid"] * 24
        + ["ok_ok"] * 54
    )
    assert len(parts) == TARGET_HISTORY_ROWS
    rng.shuffle(parts)
    return parts


def _pick_two_distinct_payers(rng: random.Random) -> tuple[str, str]:
    codes = [p.payer_code for p in PAYER_ROWS]
    a, b = rng.sample(codes, 2)
    return a, b


def _high_turnover_codes(rng: random.Random) -> list[str]:
    return [p.payer_code for p in PAYER_ROWS if p.high_turnover]


def build_patient_profiles(anchor: date, rng: random.Random) -> list[PatientProfile]:
    codes = [p.payer_code for p in PAYER_ROWS]
    ht_codes = _high_turnover_codes(rng)
    stratums = _build_stratum_list(rng)
    profiles: list[PatientProfile] = []

    for i in range(PATIENT_POOL_SIZE):
        pid = f"PAT{i+1:05d}"
        name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
        y0 = rng.randint(1945, 2005)
        m0 = rng.randint(1, 12)
        d0 = rng.randint(1, 28)
        dob = date(y0, m0, d0).isoformat()

        if i >= TARGET_HISTORY_ROWS:
            intended = rng.choice(codes)
            profiles.append(
                PatientProfile(
                    patient_id=pid,
                    patient_name=name,
                    date_of_birth=dob,
                    stratum="no_history",
                    intended_payer_code=intended,
                    history_payer_code=None,
                    history_member_id=None,
                    history_last_check_date=None,
                    history_result=None,
                    default_member_id=_random_member_id(rng),
                )
            )
            continue

        st = stratums[i]
        intended: str
        hist_payer: str | None
        hist_member: str | None
        last_d: str | None
        result: str | None
        default_member = _random_member_id(rng)

        if st == "stale_gt30":
            intended = rng.choice(codes)
            hist_payer = intended
            days_ago = rng.randint(31, 58)
            last_d = (anchor - timedelta(days=days_ago)).isoformat()
            result = rng.choice(["Active", "Inactive", "Unknown"])
            hist_member = default_member
        elif st == "payer_mismatch":
            intended, hist_payer = _pick_two_distinct_payers(rng)
            days_ago = rng.randint(5, 25)
            last_d = (anchor - timedelta(days=days_ago)).isoformat()
            result = rng.choice(["Active", "Inactive", "Unknown"])
            hist_member = _random_member_id(rng, "H")
            default_member = _random_member_id(rng, "A")
        elif st == "member_mismatch":
            intended = rng.choice(codes)
            hist_payer = intended
            days_ago = rng.randint(5, 25)
            last_d = (anchor - timedelta(days=days_ago)).isoformat()
            result = rng.choice(["Active", "Inactive", "Unknown"])
            hist_member = _random_member_id(rng, "H")
            default_member = _random_member_id(rng, "A")
        elif st == "high_turnover_mid":
            intended = rng.choice(ht_codes)
            hist_payer = intended
            days_ago = rng.randint(15, 29)
            last_d = (anchor - timedelta(days=days_ago)).isoformat()
            result = rng.choice(["Active", "Unknown"])
            hist_member = default_member
        else:  # ok_ok
            intended = rng.choice(codes)
            hist_payer = intended
            row = PAYER_BY_CODE[intended]
            max_days = 12 if row.high_turnover else 28
            days_ago = rng.randint(3, max_days)
            last_d = (anchor - timedelta(days=days_ago)).isoformat()
            result = rng.choice(["Active", "Inactive", "Unknown"])
            hist_member = default_member

        profiles.append(
            PatientProfile(
                patient_id=pid,
                patient_name=name,
                date_of_birth=dob,
                stratum=st,
                intended_payer_code=intended,
                history_payer_code=hist_payer,
                history_member_id=hist_member,
                history_last_check_date=last_d,
                history_result=result,
                default_member_id=default_member,
            )
        )
    return profiles


def _appointment_insurance_and_member(
    prof: PatientProfile, rng: random.Random
) -> tuple[str, str]:
    """Return (insurance_on_file, member_id_for_row)."""
    r = rng.random()
    if r < 0.075:  # 5–10% ambiguous / missing band
        kind = rng.random()
        if kind < 0.35:
            return _ambiguous_insurance_strings(rng), (
                prof.default_member_id if rng.random() < 0.4 else ""
            )
        if kind < 0.55:
            return "", ""
        if kind < 0.75:
            return "??", ""
        return _insurance_surface_for_payer(prof.intended_payer_code, rng, prof.default_member_id), ""

    base = _insurance_surface_for_payer(prof.intended_payer_code, rng, prof.default_member_id)
    if prof.stratum == "member_mismatch" and rng.random() < 0.85:
        mem = prof.default_member_id
    elif rng.random() < 0.14:
        mem = ""
    elif rng.random() < 0.04:
        mem = _random_member_id(rng, "N")
    else:
        mem = prof.default_member_id
    return base, mem


def generate_fixtures(
    seed: int,
    out_dir: Path,
    anchor_date: date,
) -> dict[str, Path]:
    rng = random.Random(seed)
    out_dir.mkdir(parents=True, exist_ok=True)

    profiles = build_patient_profiles(anchor_date, rng)

    # Payer master
    master_df = pd.DataFrame(payer_master_records())
    master_df["high_turnover"] = master_df["high_turnover"].map({True: "true", False: "false"})
    master_df = master_df.sort_values("payer_code").reset_index(drop=True)

    # Last-check history (150 rows)
    hist_rows: list[dict[str, Any]] = []
    for p in profiles:
        if p.history_last_check_date is None:
            continue
        hist_rows.append(
            {
                "patient_id": p.patient_id,
                "payer_code": p.history_payer_code,
                "member_id": p.history_member_id,
                "last_check_date": p.history_last_check_date,
                "result": p.history_result,
            }
        )
    hist_df = pd.DataFrame(hist_rows)
    hist_df = hist_df.sort_values("patient_id").reset_index(drop=True)

    # Appointments (250): sample patients with replacement
    appt_rows: list[dict[str, Any]] = []
    for _ in range(TARGET_APPOINTMENTS):
        prof = rng.choice(profiles)
        ins, mem = _appointment_insurance_and_member(prof, rng)
        minutes = rng.randint(8 * 60, 17 * 60 - 1)
        seconds = rng.randint(0, 59)
        ap_dt = datetime.combine(anchor_date, time.min) + timedelta(minutes=minutes, seconds=seconds)
        appt_rows.append(
            {
                "patient_id": prof.patient_id,
                "patient_name": prof.patient_name,
                "date_of_birth": prof.date_of_birth,
                "appointment_datetime": ap_dt.isoformat(timespec="minutes"),
                "provider_name": rng.choice(PROVIDERS),
                "insurance_on_file": ins,
                "member_id": mem,
            }
        )
    appt_df = pd.DataFrame(appt_rows)
    appt_df = appt_df.sort_values(["appointment_datetime", "patient_id"]).reset_index(drop=True)

    paths = {
        "appointments": out_dir / APPOINTMENTS_CSV,
        "payer_master": out_dir / PAYER_MASTER_CSV,
        "last_check_history": out_dir / LAST_CHECK_HISTORY_CSV,
    }
    appt_df.to_csv(paths["appointments"], index=False)
    master_df.to_csv(paths["payer_master"], index=False)
    hist_df.to_csv(paths["last_check_history"], index=False)
    return paths


# def files_sha256(out_dir: Path) -> dict[str, str]:
#     out: dict[str, str] = {}
#     for name in (APPOINTMENTS_CSV, PAYER_MASTER_CSV, LAST_CHECK_HISTORY_CSV):
#         p = out_dir / name
#         out[name] = hashlib.sha256(p.read_bytes()).hexdigest()
#     return out


def main_cli(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic eligibility triage CSV fixtures.")
    parser.add_argument("--seed", type=int, default=42, help="RNG seed (default: 42).")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_DATA_DIR,
        help=f"Output directory (default: {DEFAULT_DATA_DIR}).",
    )
    parser.add_argument(
        "--anchor-date",
        type=str,
        default="2026-05-12",
        help='Calendar "today" for appointments and last-check offsets (ISO date, default: 2026-05-12).',
    )
    args = parser.parse_args(argv)
    anchor = date.fromisoformat(args.anchor_date)
    generate_fixtures(args.seed, args.out_dir, anchor)
    print(f"Wrote fixtures to {args.out_dir.resolve()} (seed={args.seed}, anchor={anchor.isoformat()}).")


if __name__ == "__main__":
    main_cli()
