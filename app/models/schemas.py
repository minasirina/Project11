from __future__ import annotations

from datetime import date, datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class FinalStatus(str, Enum):
    STANDARD_CREDIT_PROCESSING = "STANDARD_CREDIT_PROCESSING"
    APPROVED_BLACK_INCOME_DETECTED = "APPROVED_BLACK_INCOME_DETECTED"
    REJECTED_NO_STABLE_PATTERN = "REJECTED_NO_STABLE_PATTERN"
    REJECTED_OWNER_MISMATCH = "REJECTED_OWNER_MISMATCH"
    REJECTED_INVALID_DOCUMENT = "REJECTED_INVALID_DOCUMENT"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"


class ProcessingStep(BaseModel):
    phase: str
    status: str
    message: str
    metadata: Dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=utc_now)


class OwnershipData(BaseModel):
    owner_full_name: Optional[str] = None
    property_type: Optional[str] = None
    property_address: Optional[str] = None
    ownership_confirmed: bool = False
    raw_text_excerpt: str = ""


class IdentityMatch(BaseModel):
    borrower_name: str
    extracted_owner_name: Optional[str]
    jaccard_similarity: float
    threshold: float
    matched: bool
    compared_tokens: Dict[str, List[str]]


class Transaction(BaseModel):
    sender_name: str
    transaction_date: date
    amount: float
    description: str = ""
    transaction_type: str
    direction: str = "incoming"


class RentalStream(BaseModel):
    sender_name: str
    monthly_amount: float
    months_observed: int
    first_month: str
    last_month: str
    average_payment_day: float
    date_deviation_days: float
    amount_variation_ratio: float
    confidence: float
    confidence_label: str
    keyword_hits: List[str] = Field(default_factory=list)
    evidence: List[Dict[str, Any]] = Field(default_factory=list)


class FraudIndicator(BaseModel):
    code: str
    severity: str
    weight: float
    description: str
    evidence: Dict[str, Any] = Field(default_factory=dict)


class FraudAnalysis(BaseModel):
    risk_score: float
    review_required: bool
    indicators: List[FraudIndicator] = Field(default_factory=list)


class ScoreFeature(BaseModel):
    name: str
    score: float
    weight: float
    weighted_score: float
    reasoning: str


class AIBehavioralScore(BaseModel):
    overall_score: float
    risk_segment: str
    fraud_penalty: float
    features: List[ScoreFeature]
    explanation: str
    claude_narrative: Optional[str] = None


class ManualReviewCase(BaseModel):
    required: bool
    queue_id: Optional[str] = None
    reasons: List[str] = Field(default_factory=list)
    assigned_team: str = "credit-risk-review"


class AnalysisResult(BaseModel):
    case_id: str
    final_status: FinalStatus
    ownership_data: Optional[OwnershipData] = None
    identity_match: Optional[IdentityMatch] = None
    rental_streams: List[RentalStream] = Field(default_factory=list)
    fraud_analysis: Optional[FraudAnalysis] = None
    ai_behavioral_score: Optional[AIBehavioralScore] = None
    original_dti: float
    adjusted_dti: Optional[float] = None
    documented_monthly_income: float
    estimated_total_monthly_income: float = 0.0
    total_monthly_debt: float
    decision_explanation: str
    manual_review: ManualReviewCase = Field(default_factory=lambda: ManualReviewCase(required=False))
    processing_steps: List[ProcessingStep] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utc_now)
