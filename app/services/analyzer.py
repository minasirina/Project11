from __future__ import annotations

from typing import List, Optional, Tuple
from uuid import uuid4

from app.core.config import get_settings
from app.models.schemas import AnalysisResult, FinalStatus, ProcessingStep
from app.services.ai_explainer import ClaudeExplainer
from app.services.audit import AuditLogger
from app.services.bank_statement import BankStatementAnalyzer
from app.services.document_extractor import DocumentExtractor
from app.services.fraud import FraudDetector
from app.services.manual_review import ManualReviewWorkflow
from app.services.ownership import OwnershipVerifier
from app.services.scoring import BehavioralScorer


class RIDAnalyzer:
    """Coordinates the end-to-end RID pipeline with auditable early exits."""

    def __init__(self):
        self.settings = get_settings()
        self.extractor = DocumentExtractor()
        self.ownership = OwnershipVerifier(self.settings.owner_match_threshold)
        self.statement = BankStatementAnalyzer()
        self.fraud = FraudDetector()
        self.scorer = BehavioralScorer()
        self.manual_review = ManualReviewWorkflow()
        self.audit = AuditLogger()
        self.claude = ClaudeExplainer()

    def analyze(
        self,
        borrower_name: str,
        documented_monthly_income: float,
        total_monthly_debt: float,
        ownership_file: Optional[Tuple[str, bytes]],
        statement_file: Optional[Tuple[str, bytes]],
    ) -> AnalysisResult:
        case_id = f"RID-{uuid4().hex[:12].upper()}"
        steps: List[ProcessingStep] = []
        original_dti = self._safe_dti(total_monthly_debt, documented_monthly_income)
        self._step(
            steps,
            "activation",
            "completed",
            "Calculated original documented DTI.",
            {"original_dti": original_dti, "threshold": self.settings.activation_dti_threshold},
        )

        if original_dti <= self.settings.activation_dti_threshold:
            self._step(steps, "activation", "early_exit", "Standard credit processing applies.")
            result = AnalysisResult(
                case_id=case_id,
                final_status=FinalStatus.STANDARD_CREDIT_PROCESSING,
                original_dti=original_dti,
                adjusted_dti=original_dti,
                documented_monthly_income=documented_monthly_income,
                total_monthly_debt=total_monthly_debt,
                decision_explanation="DTI is at or below 60%; RID document analysis is not activated.",
                processing_steps=steps,
            )
            self.audit.write(result)
            return result

        invalid_reason = self._validate_required_pdfs(ownership_file, statement_file)
        if invalid_reason:
            self._step(steps, "document_validation", "failed", invalid_reason)
            result = AnalysisResult(
                case_id=case_id,
                final_status=FinalStatus.REJECTED_INVALID_DOCUMENT,
                original_dti=original_dti,
                documented_monthly_income=documented_monthly_income,
                total_monthly_debt=total_monthly_debt,
                decision_explanation=invalid_reason,
                processing_steps=steps,
            )
            self.audit.write(result)
            return result
        self._step(steps, "document_validation", "completed", "Both required files are valid PDFs.")

        assert ownership_file is not None and statement_file is not None
        ownership_extraction = self.extractor.extract_pdf_text(ownership_file[1])
        ownership_data = self.ownership.parse(ownership_extraction.text)
        identity_match = self.ownership.match_owner(borrower_name, ownership_data.owner_full_name)
        self._step(
            steps,
            "ownership_verification",
            "completed",
            "Extracted ownership data and compared owner identity.",
            {
                "extraction_method": ownership_extraction.method,
                "warnings": ownership_extraction.warnings,
                "similarity": identity_match.jaccard_similarity,
            },
        )

        if not identity_match.matched:
            self._step(steps, "ownership_verification", "early_exit", "Owner name does not match borrower.")
            result = AnalysisResult(
                case_id=case_id,
                final_status=FinalStatus.REJECTED_OWNER_MISMATCH,
                ownership_data=ownership_data,
                identity_match=identity_match,
                original_dti=original_dti,
                documented_monthly_income=documented_monthly_income,
                total_monthly_debt=total_monthly_debt,
                decision_explanation="Extracted owner name does not meet the fuzzy identity match threshold.",
                processing_steps=steps,
            )
            self.audit.write(result)
            return result

        statement_extraction = self.extractor.extract_pdf_text(statement_file[1])
        transactions = self.statement.parse_transactions(statement_extraction.text)
        rental_streams = self.statement.detect_rental_streams(transactions)
        self._step(
            steps,
            "bank_statement_analysis",
            "completed",
            "Parsed transactions and searched for independent rental streams.",
            {
                "extraction_method": statement_extraction.method,
                "warnings": statement_extraction.warnings,
                "transactions_found": len(transactions),
                "streams_found": len(rental_streams),
            },
        )

        fraud_analysis = self.fraud.analyze(transactions)
        self._step(
            steps,
            "fraud_detection",
            "completed",
            "Fraud indicators evaluated in parallel with bank statement analysis.",
            {
                "fraud_risk_score": fraud_analysis.risk_score,
                "indicator_codes": [indicator.code for indicator in fraud_analysis.indicators],
            },
        )

        estimated_income = round(sum(stream.monthly_amount for stream in rental_streams), 2)
        adjusted_dti = self._safe_dti(total_monthly_debt, documented_monthly_income + estimated_income)
        behavioral_score = self.scorer.score(rental_streams, fraud_analysis)
        self._step(
            steps,
            "behavioral_scoring",
            "completed",
            "Explainable behavioral score calculated from feature-level evidence.",
            {
                "ai_score": behavioral_score.overall_score,
                "risk_segment": behavioral_score.risk_segment,
                "adjusted_dti": adjusted_dti,
            },
        )

        manual_review = self.manual_review.build_case(fraud_analysis)
        if fraud_analysis.review_required:
            final_status = FinalStatus.REVIEW_REQUIRED
            explanation = "Fraud risk score is at or above the review threshold; manual review is required."
        elif rental_streams:
            final_status = FinalStatus.APPROVED_BLACK_INCOME_DETECTED
            explanation = "Stable undocumented rental income was detected and DTI was recalculated."
        else:
            final_status = FinalStatus.REJECTED_NO_STABLE_PATTERN
            explanation = "No rental stream satisfied the recurrence, stability, tenure, and amount rules."

        self._step(steps, "decision", "completed", explanation, {"final_status": final_status})
        result = AnalysisResult(
            case_id=case_id,
            final_status=final_status,
            ownership_data=ownership_data,
            identity_match=identity_match,
            rental_streams=rental_streams,
            fraud_analysis=fraud_analysis,
            ai_behavioral_score=behavioral_score,
            original_dti=original_dti,
            adjusted_dti=adjusted_dti,
            documented_monthly_income=documented_monthly_income,
            estimated_total_monthly_income=estimated_income,
            total_monthly_debt=total_monthly_debt,
            decision_explanation=explanation,
            manual_review=manual_review,
            processing_steps=steps,
        )

        narrative = self.claude.explain(result)
        if narrative and result.ai_behavioral_score:
            result.ai_behavioral_score.claude_narrative = narrative

        self.audit.write(result)
        return result

    def _validate_required_pdfs(
        self,
        ownership_file: Optional[Tuple[str, bytes]],
        statement_file: Optional[Tuple[str, bytes]],
    ) -> Optional[str]:
        if not ownership_file or not statement_file:
            return "Both ownership certificate and bank statement PDFs are required when DTI exceeds 60%."
        if not self.extractor.is_pdf(ownership_file[0], ownership_file[1]):
            return "Ownership certificate must be a valid PDF file."
        if not self.extractor.is_pdf(statement_file[0], statement_file[1]):
            return "Bank statement must be a valid PDF file."
        return None

    @staticmethod
    def _safe_dti(total_monthly_debt: float, monthly_income: float) -> float:
        if monthly_income <= 0:
            return 1.0
        return round(total_monthly_debt / monthly_income, 4)

    @staticmethod
    def _step(
        steps: List[ProcessingStep],
        phase: str,
        status: str,
        message: str,
        metadata: Optional[dict] = None,
    ) -> None:
        steps.append(
            ProcessingStep(
                phase=phase,
                status=status,
                message=message,
                metadata=metadata or {},
            )
        )
