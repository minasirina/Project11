from __future__ import annotations

from collections import defaultdict
from datetime import timedelta
from statistics import mean
from typing import Dict, List, Sequence

from app.core.config import get_settings
from app.models.schemas import FraudAnalysis, FraudIndicator, Transaction
from app.services.bank_statement import BankStatementAnalyzer


SEVERITY_WEIGHTS = {
    "low": 0.10,
    "medium": 0.25,
    "high": 0.50,
}


class FraudDetector:
    def __init__(self):
        self.settings = get_settings()

    def analyze(self, transactions: Sequence[Transaction]) -> FraudAnalysis:
        indicators: List[FraudIndicator] = []
        indicators.extend(self._short_history(transactions))
        indicators.extend(self._immediate_withdrawal(transactions))
        indicators.extend(self._identical_amounts_multi_sender(transactions))
        indicators.extend(self._activity_spike(transactions))
        indicators.extend(self._round_amounts(transactions))

        risk_score = min(1.0, round(sum(item.weight for item in indicators), 3))
        return FraudAnalysis(
            risk_score=risk_score,
            review_required=risk_score >= self.settings.fraud_review_threshold,
            indicators=indicators,
        )

    def _indicator(self, code: str, severity: str, description: str, evidence: Dict) -> FraudIndicator:
        return FraudIndicator(
            code=code,
            severity=severity,
            weight=SEVERITY_WEIGHTS[severity],
            description=description,
            evidence=evidence,
        )

    def _short_history(self, transactions: Sequence[Transaction]) -> List[FraudIndicator]:
        months = {BankStatementAnalyzer._month_key(tx.transaction_date) for tx in transactions}
        if transactions and len(months) < 2:
            return [
                self._indicator(
                    "SHORT_HISTORY",
                    "high",
                    "Statement contains less than 2 months of transaction history.",
                    {"months_observed": sorted(months)},
                )
            ]
        return []

    def _immediate_withdrawal(self, transactions: Sequence[Transaction]) -> List[FraudIndicator]:
        incoming = [tx for tx in transactions if tx.direction == "incoming"]
        outgoing = [tx for tx in transactions if tx.direction == "outgoing"]
        for deposit in incoming:
            for debit in outgoing:
                delta = debit.transaction_date - deposit.transaction_date
                if timedelta(0) <= delta <= timedelta(days=2):
                    amount_ratio = abs(deposit.amount - debit.amount) / max(deposit.amount, 1)
                    if amount_ratio <= 0.05:
                        return [
                            self._indicator(
                                "IMMEDIATE_WITHDRAWAL",
                                "high",
                                "Deposit is followed by a near-identical debit within 48 hours.",
                                {
                                    "deposit_date": str(deposit.transaction_date),
                                    "deposit_amount": deposit.amount,
                                    "debit_date": str(debit.transaction_date),
                                    "debit_amount": debit.amount,
                                },
                            )
                        ]
        return []

    def _identical_amounts_multi_sender(self, transactions: Sequence[Transaction]) -> List[FraudIndicator]:
        amount_senders: Dict[float, set[str]] = defaultdict(set)
        for tx in transactions:
            if tx.direction == "incoming":
                amount_senders[round(tx.amount, 2)].add(tx.sender_name)

        for amount, senders in amount_senders.items():
            if len(senders) >= 3:
                return [
                    self._indicator(
                        "IDENTICAL_AMOUNTS_MULTI_SENDER",
                        "high",
                        "Same amount is received from 3 or more different senders.",
                        {"amount": amount, "senders": sorted(senders)},
                    )
                ]
        return []

    def _activity_spike(self, transactions: Sequence[Transaction]) -> List[FraudIndicator]:
        monthly_volume: Dict[str, float] = defaultdict(float)
        for tx in transactions:
            if tx.direction == "incoming":
                monthly_volume[BankStatementAnalyzer._month_key(tx.transaction_date)] += tx.amount

        if len(monthly_volume) < 3:
            return []

        ordered = sorted(monthly_volume.items())
        recent_month, recent_volume = ordered[-1]
        historical = [volume for _, volume in ordered[:-1]]
        historical_average = mean(historical) if historical else 0
        if historical_average > 0 and recent_volume > historical_average * 2:
            return [
                self._indicator(
                    "ACTIVITY_SPIKE",
                    "medium",
                    "Most recent incoming volume is more than 2x the historical average.",
                    {
                        "recent_month": recent_month,
                        "recent_volume": round(recent_volume, 2),
                        "historical_average": round(historical_average, 2),
                    },
                )
            ]
        return []

    def _round_amounts(self, transactions: Sequence[Transaction]) -> List[FraudIndicator]:
        incoming = [tx for tx in transactions if tx.direction == "incoming"]
        if not incoming:
            return []
        round_count = sum(1 for tx in incoming if tx.amount % 100_000 == 0)
        ratio = round_count / len(incoming)
        if ratio >= 0.90:
            return [
                self._indicator(
                    "ROUND_AMOUNTS",
                    "low",
                    "90% or more incoming transactions are exact multiples of 100,000 AMD.",
                    {"round_amount_ratio": round(ratio, 3), "incoming_count": len(incoming)},
                )
            ]
        return []
