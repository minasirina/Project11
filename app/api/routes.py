from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, File, Form, UploadFile
from starlette.concurrency import run_in_threadpool

from app.models.schemas import AnalysisResult, FinalStatus
from app.services.analyzer import RIDAnalyzer


router = APIRouter()


@router.get("/statuses")
def statuses():
    return {
        "statuses": [
            {
                "code": status.value,
                "description": _status_description(status),
            }
            for status in FinalStatus
        ]
    }


@router.post("/analyze", response_model=AnalysisResult)
async def analyze(
    borrower_name: str = Form(...),
    documented_monthly_income: float = Form(...),
    total_monthly_debt: float = Form(...),
    ownership_certificate: Optional[UploadFile] = File(None),
    bank_statement: Optional[UploadFile] = File(None),
):
    ownership_payload = await _read_upload(ownership_certificate)
    statement_payload = await _read_upload(bank_statement)
    analyzer = RIDAnalyzer()
    return await run_in_threadpool(
        analyzer.analyze,
        borrower_name,
        documented_monthly_income,
        total_monthly_debt,
        ownership_payload,
        statement_payload,
    )


async def _read_upload(upload: Optional[UploadFile]):
    if upload is None:
        return None
    return upload.filename or "", await upload.read()


def _status_description(status: FinalStatus) -> str:
    descriptions = {
        FinalStatus.STANDARD_CREDIT_PROCESSING: "RID not activated because documented DTI is at or below 60%.",
        FinalStatus.APPROVED_BLACK_INCOME_DETECTED: "Stable rental income detected and adjusted DTI calculated.",
        FinalStatus.REJECTED_NO_STABLE_PATTERN: "No qualifying rental stream detected.",
        FinalStatus.REJECTED_OWNER_MISMATCH: "Property owner name does not match borrower name.",
        FinalStatus.REJECTED_INVALID_DOCUMENT: "Required document is missing or is not a valid PDF.",
        FinalStatus.REVIEW_REQUIRED: "Fraud risk score requires manual review.",
    }
    return descriptions[status]
