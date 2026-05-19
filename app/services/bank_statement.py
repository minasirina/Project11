from __future__ import annotations

import math
import re
from collections import defaultdict
from datetime import date, datetime
from statistics import mean
from typing import Dict, Iterable, List, Sequence, Tuple

from app.core.config import get_settings
from app.models.schemas import RentalStream, Transaction


INCOMING_TYPES = {
    "bank_transfer": 1.0,
    "transfer": 1.0,
    "cash_deposit": 0.5,
    "atm_deposit": 0.7,
    "terminal_deposit": 0.7,
}

RENTAL_KEYWORDS = (
    "office rent",
    "rent",
    "rental",
    "lease",
    "apartment",
    "վարձ",
    "բնակարան",
    "տուն",
    "տարածք",
)

DATE_PATTERNS = ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%Y/%m/%d")


class BankStatementAnalyzer:
    """Parse statement text and detect recurring rental-income streams."""

    def __init__(self):
        self.settings = get_settings()

    def parse_transactions(self, text: str) -> List[Transaction]:
        transactions: List[Transaction] = []
        for line in text.splitlines():
            parsed = self._parse_line(line)
            if parsed:
                transactions.append(parsed)
        return sorted(transactions, key=lambda item: item.transaction_date)

    def detect_rental_streams(self, transactions: Sequence[Transaction]) -> List[RentalStream]:
        incoming = [
            tx
            for tx in transactions
            if tx.direction == "incoming" and tx.transaction_type in INCOMING_TYPES
        ]
        grouped = self._aggregate_by_sender_month(incoming)
        streams: List[RentalStream] = []

        for sender_name, monthly_entries in grouped.items():
            if len(monthly_entries) < self.settings.min_rental_history_months:
                continue

            monthly_entries = sorted(monthly_entries, key=lambda item: item["month"])
            observed_span = months_between(monthly_entries[0]["month"], monthly_entries[-1]["month"])
            if observed_span != len(monthly_entries):
                continue

            amounts = [entry["amount"] for entry in monthly_entries]
            days = [entry["average_day"] for entry in monthly_entries]
            avg_amount = mean(amounts)
            if avg_amount <= 0 or avg_amount > self.settings.max_monthly_rent_amd:
                continue

            amount_variation = self._relative_variation(amounts)
            date_deviation = self._max_day_deviation(days)
            if amount_variation > self.settings.max_amount_variation:
                continue
            if date_deviation > self.settings.max_payment_day_deviation:
                continue

            confidence = self._stream_confidence(monthly_entries)
            keyword_hits = self._keyword_hits(entry["description"] for entry in monthly_entries)
            if keyword_hits:
                confidence = min(1.0, confidence + 0.1)

            streams.append(
                RentalStream(
                    sender_name=sender_name,
                    monthly_amount=round(avg_amount, 2),
                    months_observed=len(monthly_entries),
                    first_month=monthly_entries[0]["month"],
                    last_month=monthly_entries[-1]["month"],
                    average_payment_day=round(mean(days), 2),
                    date_deviation_days=round(date_deviation, 2),
                    amount_variation_ratio=round(amount_variation, 4),
                    confidence=round(confidence, 3),
                    confidence_label=self._confidence_label(confidence),
                    keyword_hits=keyword_hits,
                    evidence=monthly_entries,
                )
            )

        return sorted(streams, key=lambda stream: stream.monthly_amount, reverse=True)

    def _parse_line(self, line: str) -> Transaction | None:
        clean = " ".join(line.strip().split())
        if not clean:
            return None

        date_match = re.search(r"\b(\d{4}[-/]\d{2}[-/]\d{2}|\d{2}[./]\d{2}[./]\d{4})\b", clean)
        if not date_match:
            return None
        transaction_date = self._parse_date(date_match.group(1))
        if not transaction_date:
            return None

        amount = self._extract_amount(clean, date_match.span())
        if amount is None:
            return None

        lowered = clean.lower()
        direction = "outgoing" if amount < 0 or any(term in lowered for term in ("debit", "withdrawal", "atm withdrawal", "ելք", "списание")) else "incoming"
        transaction_type = self._detect_transaction_type(lowered, direction)
        sender = self._extract_sender(clean, direction)

        return Transaction(
            sender_name=sender,
            transaction_date=transaction_date,
            amount=abs(float(amount)),
            description=clean,
            transaction_type=transaction_type,
            direction=direction,
        )

    @staticmethod
    def _parse_date(value: str) -> date | None:
        for pattern in DATE_PATTERNS:
            try:
                return datetime.strptime(value, pattern).date()
            except ValueError:
                continue
        return None

    @staticmethod
    def _parse_amount(value: str) -> float | None:
        try:
            normalized = value.replace(" ", "").replace(",", "")
            return float(normalized)
        except ValueError:
            return None

    @staticmethod
    def _extract_amount(line: str, date_span: tuple[int, int]) -> float | None:
        without_date = f"{line[:date_span[0]]} {line[date_span[1]:]}"
        explicit = re.findall(
            r"(?<![\w])([-+]?\d[\d,\s]*(?:\.\d{1,2})?)\s*(?:AMD|֏)\b",
            without_date,
            flags=re.IGNORECASE,
        )
        candidates = explicit or re.findall(r"(?<![\w])[-+]?\d[\d,\s]*(?:\.\d{1,2})?(?![\w])", without_date)
        parsed = [BankStatementAnalyzer._parse_amount(candidate) for candidate in candidates]
        parsed = [amount for amount in parsed if amount is not None]
        if not parsed:
            return None
        return max(parsed, key=lambda amount: abs(amount))

    @staticmethod
    def _detect_transaction_type(text: str, direction: str) -> str:
        if direction == "outgoing":
            return "debit"
        if "atm" in text and "deposit" in text:
            return "atm_deposit"
        if "terminal" in text or "payment terminal" in text:
            return "terminal_deposit"
        if "cash" in text and "deposit" in text:
            return "cash_deposit"
        if "deposit" in text and ("sender" not in text and "from" not in text):
            return "cash_deposit"
        return "bank_transfer"

    @staticmethod
    def _extract_sender(line: str, direction: str) -> str:
        if direction == "outgoing":
            return "ACCOUNT_HOLDER"

        patterns = [
            r"(?:sender|from|payer)\s*[:\-]\s*([^|;,]+)",
            r"(?:ուղարկող|վճարող)\s*[:\-]\s*([^|;,]+)",
            r"(?:отправитель|плательщик)\s*[:\-]\s*([^|;,]+)",
        ]
        for pattern in patterns:
            match = re.search(pattern, line, flags=re.IGNORECASE)
            if match:
                return BankStatementAnalyzer._clean_sender(match.group(1))

        parts = [part.strip() for part in re.split(r"\||;", line) if part.strip()]
        if len(parts) >= 2:
            for part in parts:
                if not re.search(r"\d{4}[-/]\d{2}[-/]\d{2}|\d{2}[./]\d{2}[./]\d{4}", part) and not re.search(r"\d", part):
                    return BankStatementAnalyzer._clean_sender(part)

        if "atm" in line.lower():
            return "ATM_DEPOSIT"
        if "terminal" in line.lower():
            return "TERMINAL_DEPOSIT"
        if "cash" in line.lower():
            return "CASH_DEPOSIT"
        return "UNKNOWN_SENDER"

    @staticmethod
    def _clean_sender(value: str) -> str:
        value = re.sub(r"\b(amount|amd|description|type)\b.*", "", value, flags=re.IGNORECASE)
        return " ".join(value.strip(" :-|;,").split()) or "UNKNOWN_SENDER"

    @staticmethod
    def _month_key(day: date) -> str:
        return f"{day.year:04d}-{day.month:02d}"

    def _aggregate_by_sender_month(self, transactions: Sequence[Transaction]) -> Dict[str, List[Dict]]:
        buckets: Dict[Tuple[str, str], List[Transaction]] = defaultdict(list)
        for tx in transactions:
            buckets[(tx.sender_name, self._month_key(tx.transaction_date))].append(tx)

        grouped: Dict[str, List[Dict]] = defaultdict(list)
        for (sender, month), txs in buckets.items():
            total = sum(tx.amount for tx in txs)
            days = [tx.transaction_date.day for tx in txs]
            grouped[sender].append(
                {
                    "month": month,
                    "amount": round(total, 2),
                    "transaction_count": len(txs),
                    "average_day": mean(days),
                    "transaction_types": sorted({tx.transaction_type for tx in txs}),
                    "description": " | ".join(tx.description for tx in txs)[:600],
                }
            )
        return grouped

    @staticmethod
    def _relative_variation(amounts: Sequence[float]) -> float:
        avg = mean(amounts)
        if avg == 0:
            return math.inf
        return max(abs(amount - avg) / avg for amount in amounts)

    @staticmethod
    def _max_day_deviation(days: Sequence[float]) -> float:
        if not days:
            return 0.0
        average_day = mean(days)
        return max(abs(day - average_day) for day in days)

    @staticmethod
    def _keyword_hits(descriptions: Iterable[str]) -> List[str]:
        lowered = "\n".join(descriptions).lower()
        return sorted({keyword for keyword in RENTAL_KEYWORDS if keyword in lowered})

    @staticmethod
    def _stream_confidence(entries: Sequence[Dict]) -> float:
        weights: List[float] = []
        for entry in entries:
            entry_weights = [INCOMING_TYPES.get(tx_type, 0.5) for tx_type in entry["transaction_types"]]
            weights.append(max(entry_weights) if entry_weights else 0.5)
        return mean(weights) if weights else 0.0

    @staticmethod
    def _confidence_label(confidence: float) -> str:
        if confidence >= 0.85:
            return "High"
        if confidence >= 0.65:
            return "Medium"
        return "Low"


def months_between(first: str, last: str) -> int:
    first_year, first_month = [int(part) for part in first.split("-")]
    last_year, last_month = [int(part) for part in last.split("-")]
    return (last_year - first_year) * 12 + last_month - first_month + 1


