from __future__ import annotations

from uuid import uuid4

from app.models.schemas import FraudAnalysis, ManualReviewCase


class ManualReviewWorkflow:
    """Creates manual review metadata without making an external side effect."""

    def build_case(self, fraud_analysis: FraudAnalysis) -> ManualReviewCase:
        if not fraud_analysis.review_required:
            return ManualReviewCase(required=False)
        return ManualReviewCase(
            required=True,
            queue_id=f"MR-{uuid4().hex[:10].upper()}",
            reasons=[indicator.code for indicator in fraud_analysis.indicators],
        )
