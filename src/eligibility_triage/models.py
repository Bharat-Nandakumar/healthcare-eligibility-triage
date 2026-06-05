"""Pydantic models for LLM structured output and pipeline rows."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class LlmPayerPick(BaseModel):
    """Single-row LLM response for mapping one insurance string to a master payer code."""

    payer_code: str | None = Field(description="Canonical payer_code from master list, or null if unmappable")
    confidence: float = Field(ge=0.0, le=1.0, description="Model confidence 0-1")
    rationale: str = Field(default="", description="Brief reason for the choice")


class LlmBatchItem(BaseModel):
    insurance_on_file: str
    payer_code: str | None
    confidence: float = Field(ge=0.0, le=1.0)
    rationale: str = ""


class LlmBatchResponse(BaseModel):
    items: list[LlmBatchItem]


class NormalizationResult(BaseModel):
    payer_code: str | None
    confidence: float = Field(ge=0.0, le=1.0)
    method: Literal[
        "catalog_exact",
        "fuzzy",
        "llm",
        "llm_failed",
        "llm_skipped",
        "empty_unmapped",
        "self_pay_unmapped",
    ]


class TokenUsage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

    def __add__(self, other: TokenUsage) -> TokenUsage:
        return TokenUsage(
            prompt_tokens=self.prompt_tokens + other.prompt_tokens,
            completion_tokens=self.completion_tokens + other.completion_tokens,
            total_tokens=self.total_tokens + other.total_tokens,
        )
