"""AI-Powered Complaint-to-Case Creation Engine."""

from .analyzer import analyze_complaint
from .copilot import answer_copilot_question, verify_legal_claims
from .copilot_context import generate_case_ai_data
from .ingest import parse_uploaded_complaint
from .law_release import LAW_RELEASES
from .models import (
    ALL_BUCKETS,
    ALL_OUTCOMES,
    CaseApprovalPayload,
    ComplaintProposal,
    CopilotFeedbackPayload,
    CopilotQueryRequest,
    CreatedCase,
)
from .samples import SAMPLE_COMPLAINTS

__all__ = [
    "ALL_BUCKETS",
    "ALL_OUTCOMES",
    "CaseApprovalPayload",
    "ComplaintProposal",
    "CopilotFeedbackPayload",
    "CopilotQueryRequest",
    "CreatedCase",
    "LAW_RELEASES",
    "SAMPLE_COMPLAINTS",
    "analyze_complaint",
    "answer_copilot_question",
    "generate_case_ai_data",
    "parse_uploaded_complaint",
    "verify_legal_claims",
]
