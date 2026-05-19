from __future__ import annotations

import re
from typing import Iterable, List, Optional

from app.models.schemas import IdentityMatch, OwnershipData


CONFIRMATION_TERMS = (
    "ownership confirmed",
    "certificate of ownership",
    "registered owner",
    "սեփականության իրավունք",
    "սեփականատեր",
    "право собственности",
    "собственник",
)

PROPERTY_TYPES = (
    "apartment",
    "house",
    "office",
    "commercial area",
    "land",
    "բնակարան",
    "տուն",
    "տարածք",
    "квартира",
    "дом",
    "офис",
)


class OwnershipVerifier:
    def __init__(self, threshold: float = 0.5):
        self.threshold = threshold

    def parse(self, text: str) -> OwnershipData:
        normalized_lines = [line.strip() for line in text.splitlines() if line.strip()]
        compact = "\n".join(normalized_lines)

        owner = self._first_match(
            compact,
            [
                r"(?:owner|registered owner|owner full name)\s*[:\-]\s*(.+)",
                r"(?:սեփականատեր|սեփականատիրոջ անուն)\s*[:\-]\s*(.+)",
                r"(?:собственник|владелец)\s*[:\-]\s*(.+)",
            ],
        )
        property_type = self._extract_property_type(compact)
        address = self._first_match(
            compact,
            [
                r"(?:address|property address)\s*[:\-]\s*(.+)",
                r"(?:հասցե|գույքի հասցե)\s*[:\-]\s*(.+)",
                r"(?:адрес|адрес объекта)\s*[:\-]\s*(.+)",
            ],
        )
        ownership_confirmed = any(term in compact.lower() for term in CONFIRMATION_TERMS)

        return OwnershipData(
            owner_full_name=self._clean_field(owner),
            property_type=property_type,
            property_address=self._clean_field(address),
            ownership_confirmed=ownership_confirmed,
            raw_text_excerpt=compact[:1200],
        )

    def match_owner(self, borrower_name: str, owner_name: Optional[str]) -> IdentityMatch:
        borrower_tokens = self._name_tokens(borrower_name)
        owner_tokens = self._name_tokens(owner_name or "")
        union = borrower_tokens | owner_tokens
        similarity = len(borrower_tokens & owner_tokens) / len(union) if union else 0.0
        return IdentityMatch(
            borrower_name=borrower_name,
            extracted_owner_name=owner_name,
            jaccard_similarity=round(similarity, 4),
            threshold=self.threshold,
            matched=similarity >= self.threshold,
            compared_tokens={
                "borrower": sorted(borrower_tokens),
                "owner": sorted(owner_tokens),
            },
        )

    @staticmethod
    def _first_match(text: str, patterns: Iterable[str]) -> Optional[str]:
        for pattern in patterns:
            match = re.search(pattern, text, flags=re.IGNORECASE | re.MULTILINE)
            if match:
                return match.group(1)
        return None

    @staticmethod
    def _clean_field(value: Optional[str]) -> Optional[str]:
        if not value:
            return None
        value = re.split(r"\s{2,}|\||;", value.strip())[0].strip()
        return value[:180] or None

    @staticmethod
    def _extract_property_type(text: str) -> Optional[str]:
        lowered = text.lower()
        for property_type in PROPERTY_TYPES:
            if property_type in lowered:
                return property_type
        match = re.search(r"(?:property type|type)\s*[:\-]\s*(.+)", text, re.IGNORECASE)
        return OwnershipVerifier._clean_field(match.group(1)) if match else None

    @staticmethod
    def _name_tokens(name: str) -> set[str]:
        tokens: List[str] = re.findall(r"[\wԱ-Ֆա-ֆЁёА-Яа-я]+", name.lower())
        return {token for token in tokens if len(token) > 1}
