# RID System — AI-Powered Undocumented Rental Income Detection

RID (Rental Income Detection) is a bachelor diploma thesis project that demonstrates
an API-first credit analysis system for detecting stable, undocumented rental income
from property ownership documents and bank statement behavior.

The system activates only when the borrower's documented Debt-to-Income ratio (DTI)
is above 60%. It then verifies property ownership, analyzes recurring rental-like
transactions, flags fraud patterns, recalculates DTI, and returns a fully explainable
decision trace.

## Core Features

- FastAPI backend with modular, microservice-ready services.
- Sequential early-exit pipeline:
  1. DTI activation gate.
  2. PDF validation.
  3. Property ownership verification.
  4. Bank statement transaction analysis.
  5. Fraud detection.
  6. Explainable behavioral scoring.
  7. Final decision and audit logging.
- OCR/text extraction chain: `pdfplumber -> PyMuPDF -> Tesseract OCR -> EasyOCR`.
- Armenian, Russian, and English keyword support.
- Deterministic, feature-level scoring with no black-box credit decisions.
- Manual review workflow metadata for risky cases.
- Dark themed single-page frontend and standalone HTML fallback.
- Focused pytest coverage for the most important decision rules.

## Activation Rule

```text
DTI = total_monthly_debt / documented_monthly_income
Activate RID when DTI > 0.60
```

When DTI is `<= 60%`, document upload is not required and standard credit processing
continues.

## Project Structure

```text
app/
  main.py                     FastAPI application entrypoint
  api/routes.py               HTTP API routes
  core/config.py              Settings and constants
  models/schemas.py           Pydantic request/response models
  services/
    analyzer.py               End-to-end RID pipeline orchestration
    document_extractor.py     PDF extraction and OCR fallback chain
    ownership.py              Ownership parsing and fuzzy identity matching
    bank_statement.py         Transaction parsing and rental stream detection
    fraud.py                  Fraud pattern detection
    scoring.py                Explainable behavioral score
    ai_explainer.py           Optional Claude narrative summarizer
    audit.py                  Analysis audit log writer
    manual_review.py          Manual review case metadata
frontend/
  index.html                  Standalone UI fallback
  src/App.jsx                 React JSX implementation
docs/
  thesis_outline.md           Diploma thesis chapter plan and methodology
tests/                        Focused automated tests
```

## Installation

For a short beginner-friendly guide, see [`RUNNING.md`](RUNNING.md).

System packages:

```bash
sudo apt-get update
sudo apt-get install -y tesseract-ocr tesseract-ocr-hye
```

Python dependencies:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Run the backend:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Run the React frontend:

```bash
cd frontend
npm install
npm run dev
```

Then visit `http://localhost:5173`.

Shortcut scripts are also available:

```bash
bash scripts/run_backend.sh
bash scripts/run_frontend.sh
```

## API

### `GET /health`

Returns service health and configured version.

### `GET /api/v1/statuses`

Returns all supported final statuses.

### `POST /api/v1/analyze`

Multipart form fields:

| Field | Type | Required when DTI > 60% | Description |
| --- | --- | --- | --- |
| `borrower_name` | string | yes | Borrower's full legal name |
| `documented_monthly_income` | float | yes | Official monthly income in AMD |
| `total_monthly_debt` | float | yes | Total monthly debt obligations in AMD |
| `ownership_certificate` | PDF file | yes | Property ownership certificate |
| `bank_statement` | PDF file | yes | Bank statement |

Example:

```bash
curl -X POST http://localhost:8000/api/v1/analyze \
  -F "borrower_name=Aram Petrosyan" \
  -F "documented_monthly_income=250000" \
  -F "total_monthly_debt=180000" \
  -F "ownership_certificate=@ownership.pdf;type=application/pdf" \
  -F "bank_statement=@statement.pdf;type=application/pdf"
```

## Decision Statuses

| Status | Meaning |
| --- | --- |
| `STANDARD_CREDIT_PROCESSING` | DTI is not above 60%; RID is not activated. |
| `APPROVED_BLACK_INCOME_DETECTED` | Stable rental income found and adjusted DTI calculated. |
| `REJECTED_NO_STABLE_PATTERN` | No qualifying rental stream detected. |
| `REJECTED_OWNER_MISMATCH` | Property owner name does not match borrower. |
| `REJECTED_INVALID_DOCUMENT` | Required document is missing or is not a PDF. |
| `REVIEW_REQUIRED` | Fraud risk score is at or above the manual-review threshold. |

## Rental Stream Rules

A stream qualifies as rental income when it satisfies all of the following:

- Same sender or deposit channel recurs monthly.
- Payment date deviation is no more than 7 days.
- Monthly amount is no more than 300,000 AMD.
- At least 6 months of history exists.
- Monthly amount is stable within +/-10%.
- Split transfers from the same sender within the same month are aggregated.

Rental keywords boost confidence when found in descriptions:

- English: `rent`, `rental`, `lease`, `apartment`, `office rent`
- Armenian: `վարձ`, `բնակարան`, `տուն`, `տարածք`

## Fraud Rules

| Code | Severity | Description |
| --- | --- | --- |
| `SHORT_HISTORY` | High | Less than 2 months of statement data. |
| `IMMEDIATE_WITHDRAWAL` | High | Deposit followed by near-identical debit within 48h. |
| `IDENTICAL_AMOUNTS_MULTI_SENDER` | High | Same amount from 3+ different senders. |
| `ACTIVITY_SPIKE` | Medium | Recent volume is more than 2x historical average. |
| `ROUND_AMOUNTS` | Low | 90%+ of transactions are exact multiples of 100,000 AMD. |

Fraud risk score is the sum of severity weights:

```text
low = 0.10, medium = 0.25, high = 0.50
manual review threshold = 0.40
```

## Claude API Integration

The credit decision itself is deterministic and explainable. If `ANTHROPIC_API_KEY`
is configured and the optional `anthropic` package is installed, RID can ask Claude
Sonnet 4 (`claude-sonnet-4-20250514`) to generate a human-readable narrative from
the already-computed evidence. This narrative is informational only and does not
override scores, fraud rules, or final statuses.

## Running Tests

```bash
pytest
```

## Academic Positioning

This implementation is suitable as a diploma thesis prototype because it includes:

- A clear business problem and activation condition.
- Document AI and OCR pipeline design.
- Transparent decision algorithms.
- Fraud risk controls.
- Manual review governance.
- API and UI layers.
- Auditability and reproducibility.
- Testable requirements mapped directly to source code.

See `docs/thesis_outline.md` for a complete suggested thesis structure.
