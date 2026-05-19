from app.models.schemas import FinalStatus
from app.services.analyzer import RIDAnalyzer
from app.services.bank_statement import BankStatementAnalyzer
from app.services.fraud import FraudDetector
from app.services.ownership import OwnershipVerifier
from app.services.scoring import BehavioralScorer


def rental_statement_text(months=6, sender="Narek Sargsyan", amount=140000):
    lines = []
    for month in range(1, months + 1):
        lines.append(
            f"2025-{month:02d}-05 | Sender: {sender} | +{amount} AMD | bank transfer apartment rent"
        )
    return "\n".join(lines)


def test_owner_jaccard_match_accepts_shared_name_tokens():
    verifier = OwnershipVerifier(threshold=0.5)
    ownership = verifier.parse(
        "Certificate of ownership\nOwner: Aram Petrosyan\nProperty type: apartment\nAddress: Yerevan"
    )
    match = verifier.match_owner("Aram A. Petrosyan", ownership.owner_full_name)

    assert ownership.ownership_confirmed is True
    assert match.matched is True
    assert match.jaccard_similarity >= 0.5


def test_rental_stream_detection_requires_stable_six_month_pattern():
    analyzer = BankStatementAnalyzer()
    transactions = analyzer.parse_transactions(rental_statement_text())
    streams = analyzer.detect_rental_streams(transactions)

    assert len(streams) == 1
    assert streams[0].sender_name == "Narek Sargsyan"
    assert streams[0].monthly_amount == 140000
    assert streams[0].months_observed == 6
    assert streams[0].confidence_label == "High"
    assert "rent" in streams[0].keyword_hits


def test_split_transfers_from_same_sender_same_month_are_aggregated():
    text = "\n".join(
        [
            "2025-01-05 | Sender: Narek Sargsyan | +70000 AMD | rent split 1",
            "2025-01-06 | Sender: Narek Sargsyan | +70000 AMD | rent split 2",
            "2025-02-05 | Sender: Narek Sargsyan | +140000 AMD | rent",
            "2025-03-05 | Sender: Narek Sargsyan | +140000 AMD | rent",
            "2025-04-05 | Sender: Narek Sargsyan | +140000 AMD | rent",
            "2025-05-05 | Sender: Narek Sargsyan | +140000 AMD | rent",
            "2025-06-05 | Sender: Narek Sargsyan | +140000 AMD | rent",
        ]
    )
    analyzer = BankStatementAnalyzer()
    streams = analyzer.detect_rental_streams(analyzer.parse_transactions(text))

    assert len(streams) == 1
    assert streams[0].evidence[0]["amount"] == 140000
    assert streams[0].evidence[0]["transaction_count"] == 2


def test_fraud_score_triggers_manual_review_for_high_severity_pattern():
    text = "\n".join(
        [
            "2025-01-05 | Sender: A | +100000 AMD | transfer",
            "2025-01-06 | debit | -99000 AMD | withdrawal",
            "2025-02-05 | Sender: B | +100000 AMD | transfer",
            "2025-02-06 | Sender: C | +100000 AMD | transfer",
        ]
    )
    parser = BankStatementAnalyzer()
    fraud = FraudDetector().analyze(parser.parse_transactions(text))

    assert fraud.review_required is True
    assert fraud.risk_score >= 0.4
    assert any(indicator.code == "IMMEDIATE_WITHDRAWAL" for indicator in fraud.indicators)


def test_behavioral_score_is_feature_level_and_penalized_by_fraud():
    parser = BankStatementAnalyzer()
    streams = parser.detect_rental_streams(parser.parse_transactions(rental_statement_text(months=8)))
    fraud = FraudDetector().analyze(parser.parse_transactions(rental_statement_text(months=8)))
    score = BehavioralScorer().score(streams, fraud)

    assert score.overall_score > 0
    assert len(score.features) == 4
    assert all(feature.reasoning for feature in score.features)


def test_analyzer_skips_documents_when_dti_not_activated():
    result = RIDAnalyzer().analyze(
        borrower_name="Aram Petrosyan",
        documented_monthly_income=500000,
        total_monthly_debt=200000,
        ownership_file=None,
        statement_file=None,
    )

    assert result.final_status == FinalStatus.STANDARD_CREDIT_PROCESSING
    assert result.adjusted_dti == result.original_dti


def test_analyzer_rejects_non_pdf_when_dti_activated():
    result = RIDAnalyzer().analyze(
        borrower_name="Aram Petrosyan",
        documented_monthly_income=250000,
        total_monthly_debt=180000,
        ownership_file=("ownership.txt", b"not a pdf"),
        statement_file=("statement.pdf", b"%PDF fake"),
    )

    assert result.final_status == FinalStatus.REJECTED_INVALID_DOCUMENT
