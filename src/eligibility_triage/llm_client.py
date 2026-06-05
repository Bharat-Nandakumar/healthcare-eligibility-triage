"""OpenAI client for batched payer normalization with retries and token accounting."""

from __future__ import annotations

import json
import os
from typing import TYPE_CHECKING

from openai import OpenAI
from pydantic import ValidationError

from eligibility_triage.models import LlmBatchResponse, NormalizationResult, TokenUsage

if TYPE_CHECKING:
    pass

BATCH_SIZE = 12
MAX_RETRIES = 2


def _system_prompt(valid_codes: list[str]) -> str:
    codes = ", ".join(sorted(valid_codes))
    return (
        "You map messy front-desk insurance text to exactly one payer_code from the "
        f"contracted list, or null if unmappable (self-pay, unknown, multiple incompatible payers).\n"
        f"Valid payer_code values: {codes}\n"
        "Return ONLY valid JSON matching this shape:\n"
        '{"items":[{"insurance_on_file":"<exact string from user>","payer_code":"<code or null>",'
        '"confidence":0.0-1.0,"rationale":"short"}]}\n'
        "Include one item per input string, same order as the user array."
    )


def classify_insurance_strings(
    strings: list[str],
    valid_codes: set[str],
    *,
    model: str | None = None,
    client: OpenAI | None = None,
) -> tuple[dict[str, NormalizationResult], TokenUsage]:
    """
    Call OpenAI once per chunk of strings. Returns mapping original string -> result.
    On failure after retries, maps each string in chunk to llm_failed / null.
    """
    api_key = os.environ.get("OPENAI_API_KEY", "")
    if not api_key or api_key.startswith("sk-placeholder"):
        return {}, TokenUsage()

    cli = client or OpenAI(api_key=api_key)
    model = model or os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
    valid_list = sorted(valid_codes)
    usage_total = TokenUsage()
    results: dict[str, NormalizationResult] = {}

    for i in range(0, len(strings), BATCH_SIZE):
        chunk = strings[i : i + BATCH_SIZE]
        user_payload = json.dumps({"insurance_strings": chunk})
        last_err: Exception | None = None
        parsed: LlmBatchResponse | None = None
        for attempt in range(MAX_RETRIES):
            try:
                completion = cli.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": _system_prompt(valid_list)},
                        {"role": "user", "content": user_payload},
                    ],
                    response_format={"type": "json_object"},
                    temperature=0.1,
                )
                u = completion.usage
                if u:
                    usage_total += TokenUsage(
                        prompt_tokens=u.prompt_tokens or 0,
                        completion_tokens=u.completion_tokens or 0,
                        total_tokens=u.total_tokens or 0,
                    )
                raw = completion.choices[0].message.content or "{}"
                data = json.loads(raw)
                print("\n================ LLM JSON RESPONSE ================\n")
                print(data)
                print("\n=======================================================\n")
                if "items" not in data and "results" in data:
                    data = {"items": data["results"]}
                parsed = LlmBatchResponse.model_validate(data)
                break
            except (json.JSONDecodeError, ValidationError, IndexError, AttributeError) as e:
                last_err = e
                continue
        if parsed is None:
            for s in chunk:
                results[s] = NormalizationResult(
                    payer_code=None, confidence=0.0, method="llm_failed"
                )
            continue
        # Match by insurance_on_file string; fallback by index
        items = list(parsed.items)
        for j, s in enumerate(chunk):
            pick = None
            for it in items:
                if it.insurance_on_file == s:
                    pick = it
                    break
            if pick is None and j < len(items):
                pick = items[j]
            if pick is None:
                results[s] = NormalizationResult(payer_code=None, confidence=0.0, method="llm_failed")
                continue
            code = pick.payer_code
            if code is not None and code not in valid_codes:
                code = None
            results[s] = NormalizationResult(
                payer_code=code,
                confidence=pick.confidence if code else min(pick.confidence, 0.3),
                method="llm" if code else "llm_failed",
            )
    return results, usage_total