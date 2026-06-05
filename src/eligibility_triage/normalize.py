"""Map insurance_on_file to canonical payer_code: catalog, fuzzy, then batched LLM."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

import pandas as pd
from rapidfuzz import fuzz, process

from eligibility_triage.llm_client import classify_insurance_strings
from eligibility_triage.models import NormalizationResult, TokenUsage
from eligibility_triage.payer_catalog import PAYER_ROWS

if TYPE_CHECKING:
    pass

FUZZY_ACCEPT_SCORE = 92
FUZZY_MARGIN = 3
FUZZY_MIN_FOR_ATTEMPT = 45

_SELF_PAY = re.compile(r"self[\s-]?pay|cash\s*pay|no\s*insurance", re.I)


def preprocess_for_match(text: str) -> str:
    if not isinstance(text, str):
        text = str(text) if text is not None else ""        
    s = text.strip()
    if not s:
        return ""

    #removes multiple spaces and replaces them with a single space
    s = re.sub(r"\s+", " ", s)
    #removes member id from the string
    s = re.sub(r"\s*#\s*[A-Z0-9]{4,}\s*$", "", s, flags=re.I)
    return s.casefold()

#builds a dictionary of payer codes and their variations
def _build_exact_map() -> dict[str, str]:
    m: dict[str, str] = {}
    for row in PAYER_ROWS:
        for v in row.variations:
            key = preprocess_for_match(v)
            if key and key not in m:
                m[key] = row.payer_code
    return m


_EXACT_MAP = _build_exact_map()
_VAR_CHOICES = list(_EXACT_MAP.keys())


def _fuzzy_lookup(pre: str) -> NormalizationResult | None:
    if not pre or not _VAR_CHOICES:
        return None
    hits = process.extract(pre, _VAR_CHOICES, scorer=fuzz.WRatio, limit=2)
    if not hits:
        return None
    top_match, top_score, _ = hits[0]
    second_score = hits[1][1] if len(hits) > 1 else 0.0
    if top_score < FUZZY_ACCEPT_SCORE:
        return None
    if top_score - second_score < FUZZY_MARGIN:
        return None
    code = _EXACT_MAP.get(top_match)
    if not code:
        return None
    return NormalizationResult(
        payer_code=code,
        confidence=min(1.0, top_score / 100.0),
        method="fuzzy",
    )


def _deterministic_only(raw: str) -> tuple[NormalizationResult | None, bool]:
    """
    Returns (result, needs_llm).
    If result is not None, done. If needs_llm True, wait for LLM map.
    """
    stripped = raw.strip() if isinstance(raw, str) else ""
    if not stripped:
        return NormalizationResult(payer_code=None, confidence=0.0, method="empty_unmapped"), False
    if _SELF_PAY.search(stripped):
        return NormalizationResult(payer_code=None, confidence=0.0, method="self_pay_unmapped"), False

    pre = preprocess_for_match(stripped)
    if not pre:
        return NormalizationResult(payer_code=None, confidence=0.0, method="empty_unmapped"), False

    code = _EXACT_MAP.get(pre)
    if code:
        return NormalizationResult(payer_code=code, confidence=1.0, method="catalog_exact"), False

    fuzzy = _fuzzy_lookup(pre)
    if fuzzy is not None:
        return fuzzy, False

    best = process.extractOne(pre, _VAR_CHOICES, scorer=fuzz.WRatio) if _VAR_CHOICES else None
    if best is None or best[1] < FUZZY_MIN_FOR_ATTEMPT:
        return NormalizationResult(payer_code=None, confidence=0.0, method="llm_failed"), False

    return None, True


def add_normalized_payer_columns(
    df: pd.DataFrame,
    master: pd.DataFrame,
    *,
    use_llm: bool = True,
) -> tuple[pd.DataFrame, TokenUsage]:
    valid_codes = set(master["payer_code"].astype(str).unique())
    series_raw = df["insurance_on_file"].fillna("").astype(str)
    #removes duplicate values from insurance_on_file column
    unique_raw = list(dict.fromkeys(series_raw.tolist()))

    resolved: dict[str, NormalizationResult] = {}
    needs_llm: list[str] = []

    #iterates over each unique value in the insurance_on_file column
    for raw in unique_raw:
        #determines if the value is a deterministic match or needs to be mapped using the LLM
        det, need = _deterministic_only(raw)
        if det is not None:
            resolved[raw] = det
        #if the value needs to be mapped using the LLM, adds it to the needs_llm list
        elif need:
            needs_llm.append(raw)

    usage = TokenUsage()
    llm_map: dict[str, NormalizationResult] = {}
    if needs_llm and use_llm:
        llm_map, usage = classify_insurance_strings(needs_llm, valid_codes)
    elif needs_llm:
        for r in needs_llm:
            llm_map[r] = NormalizationResult(
                payer_code=None, confidence=0.0, method="llm_skipped"
            )

    for raw in needs_llm:
        if raw in llm_map:
            resolved[raw] = llm_map[raw]
        else:
            resolved[raw] = NormalizationResult(
                payer_code=None, confidence=0.0, method="llm_failed"
            )

#creates new columns in the dataframe with the normalized payer code, confidence, and method
    codes = [resolved[r].payer_code for r in series_raw]
    confs = [resolved[r].confidence for r in series_raw]
    methods = [resolved[r].method for r in series_raw]
    
#creates a new dataframe with the normalized payer code, confidence, and method columns
    out = df.copy()
    out["normalized_payer_code"] = codes
    out["normalization_confidence"] = confs
    out["normalization_method"] = methods
    return out, usage