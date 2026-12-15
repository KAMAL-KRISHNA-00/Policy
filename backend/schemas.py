"""Validated records used when extracting policy clauses."""
from typing import Literal

from pydantic import BaseModel, Field, field_validator

ClauseTopic = Literal[
    "waiting_period", "claim_deadline", "notice_period", "sum_insured_limit",
    "sub_limit", "co_payment", "deductible", "exclusion",
    "pre_existing_conditions", "eligibility", "documents_required",
    "grievance_process", "renewal_cancellation", "other",
]


class Clause(BaseModel):
    clause_id: str
    source: str
    page: int = Field(ge=1)
    doc_type: str
    topic: ClauseTopic
    quote: str
    plain_summary: str
    value: float | None = None
    unit: Literal["days", "months", "years", "percent", "currency"] | None = None
    condition: str | None = None
    applies_to: Literal["insured", "insurer", "employer", "any"]

    @field_validator("quote")
    @classmethod
    def quote_max_40_words(cls, value: str) -> str:
        if len(value.split()) > 40:
            raise ValueError("quote must be at most 40 words")
        return value
