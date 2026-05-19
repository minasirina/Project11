from __future__ import annotations

from statistics import mean, pstdev
from typing import List, Sequence

from app.models.schemas import AIBehavioralScore, FraudAnalysis, RentalStream, ScoreFeature


class BehavioralScorer:
    """Explainable behavioral scoring for detected rental income."""

    FEATURE_WEIGHTS = {
        "Income stability": 0.30,
        "Rental predictability": 0.25,
        "Transaction consistency": 0.25,
        "Payment discipline": 0.20,
    }

    def score(self, streams: Sequence[RentalStream], fraud: FraudAnalysis) -> AIBehavioralScore:
        features = [
            self._income_stability(streams),
            self._rental_predictability(streams),
            self._transaction_consistency(streams),
            self._payment_discipline(streams),
        ]
        weighted_total = sum(feature.weighted_score for feature in features)
        fraud_penalty = round(fraud.risk_score * 0.30, 3)
        overall = max(0.0, min(1.0, round(weighted_total - fraud_penalty, 3)))
        segment = self._segment(overall, fraud.risk_score)

        return AIBehavioralScore(
            overall_score=overall,
            risk_segment=segment,
            fraud_penalty=fraud_penalty,
            features=features,
            explanation=(
                f"Weighted behavioral score is {weighted_total:.3f}; "
                f"fraud penalty is {fraud_penalty:.3f}; final score is {overall:.3f}."
            ),
        )

    def _feature(self, name: str, score: float, reasoning: str) -> ScoreFeature:
        score = max(0.0, min(1.0, round(score, 3)))
        weight = self.FEATURE_WEIGHTS[name]
        return ScoreFeature(
            name=name,
            score=score,
            weight=weight,
            weighted_score=round(score * weight, 3),
            reasoning=reasoning,
        )

    def _income_stability(self, streams: Sequence[RentalStream]) -> ScoreFeature:
        if not streams:
            return self._feature("Income stability", 0.0, "No qualifying rental streams were detected.")
        variations = [stream.amount_variation_ratio for stream in streams]
        avg_variation = mean(variations)
        score = 1.0 - min(avg_variation / 0.10, 1.0) * 0.35
        return self._feature(
            "Income stability",
            score,
            f"Average monthly amount variation is {avg_variation:.2%}; lower variation increases stability.",
        )

    def _rental_predictability(self, streams: Sequence[RentalStream]) -> ScoreFeature:
        if not streams:
            return self._feature("Rental predictability", 0.0, "No recurring monthly pattern was found.")
        date_scores = [1.0 - min(stream.date_deviation_days / 7.0, 1.0) * 0.5 for stream in streams]
        tenure_scores = [min(stream.months_observed / 12.0, 1.0) for stream in streams]
        score = mean([(date + tenure) / 2 for date, tenure in zip(date_scores, tenure_scores)])
        return self._feature(
            "Rental predictability",
            score,
            "Payment dates are compared against the 7-day deviation rule and rewarded for longer tenure.",
        )

    def _transaction_consistency(self, streams: Sequence[RentalStream]) -> ScoreFeature:
        if not streams:
            return self._feature("Transaction consistency", 0.0, "No stream confidence can be measured.")
        avg_confidence = mean(stream.confidence for stream in streams)
        keyword_ratio = mean(1.0 if stream.keyword_hits else 0.0 for stream in streams)
        score = avg_confidence * 0.75 + keyword_ratio * 0.25
        return self._feature(
            "Transaction consistency",
            score,
            f"Average transaction confidence is {avg_confidence:.2f}; keyword support ratio is {keyword_ratio:.2f}.",
        )

    def _payment_discipline(self, streams: Sequence[RentalStream]) -> ScoreFeature:
        if not streams:
            return self._feature("Payment discipline", 0.0, "No regular rental payment tenure exists.")
        regularity_scores = [1.0 - min(stream.date_deviation_days / 7.0, 1.0) for stream in streams]
        tenure_scores = [min(stream.months_observed / 12.0, 1.0) for stream in streams]
        score = mean([(regularity * 0.6) + (tenure * 0.4) for regularity, tenure in zip(regularity_scores, tenure_scores)])
        return self._feature(
            "Payment discipline",
            score,
            "Regular payment day behavior and observed tenure are combined to estimate discipline.",
        )

    @staticmethod
    def _segment(overall_score: float, fraud_score: float) -> str:
        if overall_score >= 0.70 and fraud_score < 0.30:
            return "low"
        if fraud_score >= 0.60:
            return "high"
        if fraud_score >= 0.30 or overall_score < 0.40:
            return "elevated"
        return "moderate"


def coefficient_of_variation(values: Sequence[float]) -> float:
    if not values:
        return 0.0
    avg = mean(values)
    if avg == 0:
        return 0.0
    return pstdev(values) / avg
