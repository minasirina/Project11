# Diploma Thesis Outline — RID System

## Proposed Title

**AI-Powered Detection of Undocumented Rental Income for Credit Risk Analysis**

## Abstract

The RID System is a credit analysis prototype that estimates undocumented rental
income by combining property ownership verification, bank transaction behavior,
fraud detection, and explainable scoring. The system activates only when the
borrower's official Debt-to-Income ratio exceeds 60%, avoiding unnecessary document
processing for standard low-risk cases.

## Research Problem

Banks often reject otherwise solvent borrowers because only officially documented
income is included in DTI calculations. In markets where rental income may be
informal or weakly documented, bank statements and ownership certificates can
provide behavioral evidence of income. The challenge is to identify such income
without creating unsafe, opaque, or fraud-prone credit decisions.

## Research Objectives

1. Design an activation rule based on documented DTI.
2. Verify property ownership through PDF text extraction and fuzzy identity matching.
3. Detect recurring rental income streams from bank transaction behavior.
4. Identify suspicious transaction patterns that require manual review.
5. Recalculate adjusted DTI with detected rental income.
6. Produce feature-level explanations for every score and final decision.
7. Provide an API-first prototype with frontend demonstration.

## System Architecture

```text
Core Banking DTI Check
        |
        v
RID Activation Gate (> 60%)
        |
        v
PDF Validation -> Ownership Extraction -> Identity Match
        |
        v
Bank Statement Parsing -> Rental Stream Detection
        |                         |
        |                         v
        +-----------------> Fraud Detection
                                  |
                                  v
Explainable Behavioral Scoring -> DTI Recalculation -> Final Decision
                                  |
                                  v
                            Audit Log + Manual Review Metadata
```

## Methodology

### 1. Document Extraction

The extraction chain is designed for mixed-quality PDFs:

1. `pdfplumber` for text-native PDFs.
2. PyMuPDF for alternate text extraction.
3. Tesseract OCR with Armenian, Russian, and English language packs.
4. EasyOCR fallback for image-based or difficult documents.

### 2. Ownership Verification

The certificate parser extracts:

- owner full name,
- property type,
- property address,
- ownership confirmation status.

Borrower and owner names are normalized into token sets and compared with Jaccard
similarity:

```text
similarity = intersection(tokens) / union(tokens)
match when similarity >= 0.50
```

### 3. Rental Stream Detection

The detector supports bank transfers, cash deposits, ATM deposits, and terminal
deposits. It groups transactions by sender and month, aggregating split transfers
within the same month. A stream is accepted only when all business rules are met:

- at least 6 months of history,
- monthly recurrence,
- payment date deviation no more than 7 days,
- monthly amount no more than 300,000 AMD,
- amount stability within +/-10%.

### 4. Fraud Detection

Fraud indicators are rule-based and auditable:

| Indicator | Severity | Weight |
| --- | --- | --- |
| SHORT_HISTORY | high | 0.50 |
| IMMEDIATE_WITHDRAWAL | high | 0.50 |
| IDENTICAL_AMOUNTS_MULTI_SENDER | high | 0.50 |
| ACTIVITY_SPIKE | medium | 0.25 |
| ROUND_AMOUNTS | low | 0.10 |

Manual review is required when total fraud risk score is at least 0.40.

### 5. Explainable Behavioral Score

The score is deterministic and split into feature-level components:

| Feature | Weight | Inputs |
| --- | ---: | --- |
| Income stability | 30% | variation across monthly stream amounts |
| Rental predictability | 25% | payment date deviation and history length |
| Transaction consistency | 25% | confidence weighting and rental keywords |
| Payment discipline | 20% | regularity and tenure |

Fraud penalty:

```text
final_score = weighted_feature_score - (fraud_risk_score * 0.30)
```

### 6. Risk Segmentation

```text
overall >= 0.70 and fraud < 0.30 -> low
fraud >= 0.60 -> high
fraud >= 0.30 or overall < 0.40 -> elevated
otherwise -> moderate
```

## API Design

The API is designed as a microservice boundary. The main endpoint accepts multipart
form data and returns a single `AnalysisResult` JSON document containing all
decision evidence, not only a status.

Important endpoints:

- `POST /api/v1/analyze`
- `GET /api/v1/statuses`
- `GET /health`

## Data Protection and Ethics

RID should be deployed only with explicit borrower consent. The prototype stores
audit logs for reproducibility, but a production system should add:

- encryption at rest,
- strict retention rules,
- role-based access control,
- personally identifiable information masking,
- human appeal and correction process,
- regular bias and false-positive reviews.

## Limitations

- Bank statement formats vary significantly by institution; production deployments
  should add bank-specific parsers.
- OCR quality depends on scan resolution and installed language data.
- The Claude integration is intentionally limited to narrative summarization and
  does not make credit decisions.
- The current prototype writes local JSON audit logs instead of using a centralized
  immutable audit service.

## Future Work

- Add institution-specific PDF templates and table extraction models.
- Connect manual review cases to a workflow queue.
- Add encrypted object storage for documents.
- Add bank analyst authentication and role permissions.
- Train a supervised classifier after collecting labeled rental income cases, while
  preserving rule-based explanations for decisions.

## Requirement-to-Implementation Matrix

| Requirement | Implementation |
| --- | --- |
| DTI activation > 60% | `RIDAnalyzer.analyze` activation phase |
| PDF-only documents | `DocumentExtractor.is_pdf` |
| Ownership verification | `OwnershipVerifier` |
| Jaccard owner matching | `OwnershipVerifier.match_owner` |
| Bank transaction parsing | `BankStatementAnalyzer.parse_transactions` |
| Multiple rental streams | `detect_rental_streams` groups each sender independently |
| Split transfer aggregation | `_aggregate_by_sender_month` |
| Fraud indicators | `FraudDetector` |
| Explainable AI score | `BehavioralScorer` |
| DTI recalculation | `RIDAnalyzer` decision phase |
| Manual review workflow | `ManualReviewWorkflow` |
| Audit logs | `AuditLogger` |
| Frontend DTI calculator | `frontend/index.html` and `frontend/src/App.jsx` |
