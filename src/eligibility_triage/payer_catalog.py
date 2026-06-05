"""Canonical payer master (~40 rows) and surface-string variations for messy `insurance_on_file`."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class PayerRow:
    payer_name: str
    payer_code: str
    plan_type: str
    high_turnover: bool
    # Strings that might appear on the front desk field for this payer (>=1 per payer).
    variations: tuple[str, ...]


def _rows() -> list[PayerRow]:
    """~40 synthetic payers; high_turnover on Medicaid MCOs + two BCBS plans per spec."""
    r: list[PayerRow] = [
        PayerRow(
            "Blue Cross Blue Shield of Illinois",
            "BCBS_IL",
            "Commercial",
            True,
            (
                "Blue Cross Blue Shield of Illinois",
                "BCBSIL",
                "BCBS IL",
                "BCBS IL PPO",
                "Blue Cross IL",
                "BCBSIL #MEMBERSTUB",
                "bcbs illinois",
                "BCBS IL HMO",
            ),
        ),
        PayerRow(
            "Blue Cross Blue Shield of Texas",
            "BCBS_TX",
            "Commercial",
            True,
            (
                "Blue Cross Blue Shield of Texas",
                "BCBSTX",
                "BCBS TX",
                "Bcbstx PPO",
            ),
        ),
        PayerRow(
            "UnitedHealthcare",
            "UHC_COMM",
            "Commercial",
            False,
            (
                "UnitedHealthcare",
                "United Healthcare",
                "UHC",
                "UHC Choice Plus",
                "United commercial",
            ),
        ),
        PayerRow("Aetna Commercial", "AETNA_COMM", "Commercial", False, ("Aetna", "AETNA", "Aetna Open Access")),
        PayerRow("Cigna Healthcare", "CIGNA_COMM", "Commercial", False, ("Cigna", "CIGNA", "Cigna PPO")),
        PayerRow("Humana Commercial", "HUMANA_COMM", "Commercial", False, ("Humana", "HUMANA", "Humana Choice")),
        PayerRow("Anthem Blue Cross California", "ANTHEM_CA", "Commercial", False, ("Anthem BC CA", "Anthem Blue Cross CA")),
        PayerRow("Kaiser Permanente", "KAISER", "Commercial", False, ("Kaiser", "Kaiser Permanente", "KP")),
        PayerRow("Molina Healthcare Commercial", "MOLINA_COMM", "Commercial", False, ("Molina", "Molina Healthcare")),
        PayerRow("Wellmark Blue Cross Blue Shield", "WELLMARK", "Commercial", False, ("Wellmark", "Wellmark BCBS")),
        PayerRow("CareFirst BlueCross BlueShield", "CAREFIRST", "Commercial", False, ("CareFirst", "Carefirst BCBS")),
        PayerRow("Highmark Blue Cross Blue Shield", "HIGHMARK", "Commercial", False, ("Highmark", "Highmark BCBS")),
        PayerRow("Independence Blue Cross", "IBX", "Commercial", False, ("Independence Blue Cross", "IBX")),
        PayerRow("Medicare Part B", "MEDICARE_B", "Medicare", False, ("Medicare", "Medicare Part B", "Traditional Medicare")),
        PayerRow("Medicare Part A", "MEDICARE_A", "Medicare", False, ("Medicare Part A",)),
        PayerRow("Medicare Railroad", "MEDICARE_RR", "Medicare", False, ("Railroad Medicare",)),
        PayerRow("UnitedHealthcare Medicare Advantage", "UHC_MA", "Medicare Advantage", False, ("UHC Medicare Advantage", "United MA")),
        PayerRow("Aetna Medicare Advantage", "AETNA_MA", "Medicare Advantage", False, ("Aetna Medicare", "Aetna MA")),
        PayerRow("Humana Medicare Advantage", "HUMANA_MA", "Medicare Advantage", False, ("Humana Gold", "Humana Medicare")),
        PayerRow("Cigna Medicare Advantage", "CIGNA_MA", "Medicare Advantage", False, ("Cigna MA",)),
        PayerRow("Wellcare Medicare Advantage", "WELLCARE_MA", "Medicare Advantage", False, ("Wellcare", "WellCare MA")),
        PayerRow("Medicaid FFS State Plan", "MEDICAID_FFS", "Medicaid", False, ("Medicaid", "State Medicaid")),
        PayerRow(
            "Amerigroup Medicaid Managed Care",
            "AMERIGROUP_MCD",
            "Medicaid",
            True,
            ("Amerigroup", "Amerigroup Medicaid", "Amerigroup MCO"),
        ),
        PayerRow(
            "Centene Medicaid Managed Care",
            "CENTENE_MCD",
            "Medicaid",
            True,
            ("Centene", "Centene Medicaid", "Superior Medicaid"),
        ),
        PayerRow(
            "Molina Medicaid Managed Care",
            "MOLINA_MCD",
            "Medicaid",
            True,
            ("Molina Medicaid", "Molina MCO"),
        ),
        PayerRow(
            "UnitedHealthcare Community Plan",
            "UHC_COMMUNITY",
            "Medicaid",
            True,
            ("UHC Community", "UnitedHealthcare Community Plan", "UHCCP"),
        ),
        PayerRow(
            "Aetna Better Health Medicaid",
            "AETNA_BH_MCD",
            "Medicaid",
            True,
            ("Aetna Better Health", "ABH Medicaid"),
        ),
        PayerRow(
            "Wellpoint Medicaid Managed Care",
            "WELLPOINT_MCD",
            "Medicaid",
            True,
            ("Wellpoint Medicaid", "Wellpoint MCO"),
        ),
        PayerRow(
            "CareSource Medicaid",
            "CARESOURCE_MCD",
            "Medicaid",
            True,
            ("CareSource", "CareSource Medicaid"),
        ),
        PayerRow("Meridian Medicaid", "MERIDIAN_MCD", "Medicaid", True, ("Meridian Health", "Meridian Medicaid")),
        PayerRow("HealthNet Medicaid", "HLTHNET_MCD", "Medicaid", True, ("Health Net Medicaid",)),
        PayerRow("Peach State Health Plan", "PEACHSTATE_MCD", "Medicaid", True, ("Peach State", "Peach State Medicaid")),
        PayerRow("Sunshine State Health Plan", "SUNSHINE_MCD", "Medicaid", True, ("Sunshine Health",)),
        PayerRow("Staywell Medicaid", "STAYWELL_MCD", "Medicaid", True, ("Staywell", "Staywell Plan")),
        PayerRow("Magellan Medicaid", "MAGELLAN_MCD", "Medicaid", True, ("Magellan Complete Care",)),
        PayerRow("Ambetter Marketplace", "AMBETTER", "Commercial", False, ("Ambetter", "Ambetter from Centene")),
        PayerRow("Bright Health", "BRIGHT", "Commercial", False, ("Bright Health", "Bright")),
        PayerRow("EmblemHealth", "EMBLEM", "Commercial", False, ("EmblemHealth", "GHI")),
        PayerRow("HealthPartners Minnesota", "HPN_MN", "Commercial", False, ("HealthPartners", "HP MN")),
        PayerRow("Regence BlueShield", "REGENCE", "Commercial", False, ("Regence", "Regence BS")),
    ]
    return r


PAYER_ROWS: tuple[PayerRow, ...] = tuple(_rows())

# Code -> row for quick lookup
PAYER_BY_CODE: dict[str, PayerRow] = {p.payer_code: p for p in PAYER_ROWS}


def all_variation_strings() -> tuple[str, ...]:
    """Distinct surface strings (>=25 across catalog)."""
    seen: list[str] = []
    for p in PAYER_ROWS:
        for v in p.variations:
            if v not in seen:
                seen.append(v)
    return tuple(seen)


def payer_master_records() -> list[dict[str, Any]]:
    return [
        {
            "payer_name": p.payer_name,
            "payer_code": p.payer_code,
            "plan_type": p.plan_type,
            "high_turnover": p.high_turnover,
        }
        for p in PAYER_ROWS
    ]