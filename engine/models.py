"""Pydantic schemas and domain constants for Complaint-to-Case Creation."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


IntakeMode = Literal["new_complaint", "fir_already_registered"]
SourceFormat = Literal[
    "text",
    "scanned_document",
    "image",
    "word_document",
    "recording",
]
ReviewStatus = Literal["pending", "accepted", "rejected", "edited"]
PersonRole = Literal["Complainant", "Victim", "Suspect", "Witness", "Other Involved"]
LegalBucket = Literal[
    "Going In",
    "May Also Apply",
    "May Be Added Later",
    "Considered but Not Applied",
]
ProbabilityLabel = Literal["Most Likely", "High", "Medium"]
OutcomeType = Literal[
    "Register FIR",
    "FIR after one check",
    "Enquiry first",
    "NC report",
    "Close",
    "Juvenile Justice Board",
    "Inquest first",
    "More facts needed",
]
OfficerRole = Literal[
    "Station Writer",
    "Investigating Officer",
    "Station House Officer",
]

ALL_OUTCOMES: list[OutcomeType] = [
    "Register FIR",
    "FIR after one check",
    "Enquiry first",
    "NC report",
    "Close",
    "Juvenile Justice Board",
    "Inquest first",
    "More facts needed",
]

ALL_BUCKETS: list[LegalBucket] = [
    "Going In",
    "May Also Apply",
    "May Be Added Later",
    "Considered but Not Applied",
]


class ExtractedPerson(BaseModel):
    id: str
    name: str
    role: PersonRole
    age_estimate: int | None = None
    is_minor: bool = False
    details: str = ""
    source_quote: str = ""
    start_char: int = -1
    end_char: int = -1
    confidence: float = Field(default=0.85, ge=0.0, le=1.0)
    status: ReviewStatus = "pending"
    exclusion_reason: str = ""


class DigitalIdentifier(BaseModel):
    id: str
    kind: str
    value: str
    context: str = ""
    source_quote: str = ""
    start_char: int = -1
    end_char: int = -1
    confidence: float = Field(default=0.9, ge=0.0, le=1.0)
    status: ReviewStatus = "pending"
    exclusion_reason: str = ""


class PotentialOffence(BaseModel):
    id: str
    label: str
    summary: str
    severity: Literal["High", "Medium", "Low"] = "Medium"
    source_quote: str = ""
    start_char: int = -1
    end_char: int = -1
    status: ReviewStatus = "pending"
    exclusion_reason: str = ""


class CaseFact(BaseModel):
    id: str
    category: str
    statement: str
    source_quote: str = ""
    start_char: int = -1
    end_char: int = -1
    status: ReviewStatus = "pending"
    exclusion_reason: str = ""


class LegalIngredient(BaseModel):
    text: str
    met: Literal["met", "unmet", "needs_verification"]
    evidence_quote: str = ""


class LegalClassification(BaseModel):
    cognizable: str
    bailable: str
    triable_by: str


class LegalSectionRecommendation(BaseModel):
    id: str
    section_code: str
    act: str = "BNS 2023"
    title: str
    bucket: LegalBucket
    probability: ProbabilityLabel
    reasoning: str
    ingredients: list[LegalIngredient] = Field(default_factory=list)
    punishment: str
    classification: LegalClassification
    status: ReviewStatus = "pending"
    exclusion_reason: str = ""


class OutcomeAlternative(BaseModel):
    outcome: OutcomeType
    selected: bool
    reason: str


class OutcomeRecommendation(BaseModel):
    recommended_outcome: OutcomeType
    confidence: ProbabilityLabel
    summary_reasoning: str
    requires_confirmation_reason: bool = False
    confirmation_prompt: str = ""
    alternatives: list[OutcomeAlternative] = Field(default_factory=list)


class QualityAssessment(BaseModel):
    readable: bool = True
    completeness_score: int = Field(default=85, ge=0, le=100)
    warnings: list[str] = Field(default_factory=list)


class ComplaintProposal(BaseModel):
    proposal_id: str
    intake_mode: IntakeMode
    source_format: SourceFormat
    original_filename: str = ""
    raw_text: str
    existing_fir_number: str = ""
    ai_mode: Literal["deterministic_legal_engine", "groq_hybrid"] = "deterministic_legal_engine"
    processing_ms: int = 0
    quality: QualityAssessment
    people: list[ExtractedPerson] = Field(default_factory=list)
    identifiers: list[DigitalIdentifier] = Field(default_factory=list)
    offences: list[PotentialOffence] = Field(default_factory=list)
    facts: list[CaseFact] = Field(default_factory=list)
    legal_sections: list[LegalSectionRecommendation] = Field(default_factory=list)
    outcome: OutcomeRecommendation
    created_at: str


class AuditEvent(BaseModel):
    timestamp: str
    actor: str
    role: OfficerRole
    action: str
    target_type: str
    target_label: str
    reason: str = ""


class CaseApprovalPayload(BaseModel):
    proposal_id: str
    officer_name: str = Field(min_length=2)
    officer_role: OfficerRole = "Investigating Officer"
    station_name: str = "Andheri Police Station"
    review_duration_sec: float = Field(default=45.0, ge=0.0)
    people: list[ExtractedPerson]
    identifiers: list[DigitalIdentifier]
    offences: list[PotentialOffence]
    facts: list[CaseFact]
    legal_sections: list[LegalSectionRecommendation]
    final_outcome: OutcomeType
    outcome_override_reason: str = ""
    officer_notes: str = ""
    audit_events: list[AuditEvent] = Field(default_factory=list)


class ExcludedItemSummary(BaseModel):
    category: str
    label: str
    reason: str


class CreatedCase(BaseModel):
    case_id: str
    proposal_id: str
    intake_mode: IntakeMode
    existing_fir_number: str = ""
    station_name: str
    officer_name: str
    officer_role: OfficerRole
    final_outcome: OutcomeType
    ai_recommended_outcome: OutcomeType
    outcome_overridden: bool
    outcome_override_reason: str = ""
    officer_notes: str = ""
    accepted_people: list[ExtractedPerson]
    accepted_identifiers: list[DigitalIdentifier]
    accepted_offences: list[PotentialOffence]
    accepted_facts: list[CaseFact]
    accepted_legal_sections: list[LegalSectionRecommendation]
    excluded_items: list[ExcludedItemSummary]
    audit_events: list[AuditEvent]
    review_duration_sec: float
    total_recommendations: int
    accepted_recommendations: int
    modified_recommendations: int
    created_at: str


# --- Whole-Case Copilot & Verified Law Models (COP-01, LKN-01..03, COP-14) ---

LawReleaseId = Literal["national_2026_11", "maharashtra_2026_11"]
ArtifactType = Literal[
    "CDR Analysis",
    "Bank Statement",
    "Witness Statement",
    "IP / OSINT Log",
    "Investigation Plan",
    "Evidence Note",
]


class CaseArtifact(BaseModel):
    artifact_id: str
    case_id: str
    artifact_type: ArtifactType
    title: str
    content: str
    added_by: str
    created_at: str


class CaseBundle(BaseModel):
    case_id: str
    bundle_hash: str
    stale: bool = False
    area_counts: dict[str, int] = Field(default_factory=dict)
    markdown: str
    updated_at: str


class IngredientVerdict(BaseModel):
    ingredient: str
    status: Literal["Satisfied", "Not satisfied", "Not established"]
    evidence_quote: str = ""
    source_area: str = ""


class LegalVerdictCard(BaseModel):
    section_code: str
    act: str
    title: str
    verdict: Literal["Applies", "Does not apply", "Fits better"]
    advisory_label: str = "Advisory guidance — not a legal ruling"
    punishment: str
    classification: str
    ingredients: list[IngredientVerdict] = Field(default_factory=list)
    comparison_note: str = ""


class PinpointSource(BaseModel):
    source_type: Literal["Law Release", "Case Bundle", "Untrusted Web"]
    citation: str
    excerpt: str
    page_ref: str = ""
    release_id: str = ""


class WithheldClaim(BaseModel):
    claim_text: str
    reason_code: Literal[
        "NO_VERIFIED_SOURCE",
        "QUOTE_MISMATCH_ON_PAGE",
        "WRONG_PROVISION",
        "WRONG_LAW_EDITION",
    ]
    reason_detail: str


class WebApprovalRequest(BaseModel):
    approval_id: str
    proposed_query: str
    contains_pii: bool = False
    pii_warnings: list[str] = Field(default_factory=list)
    provider_configured: bool = False
    status: Literal["pending_approval", "approved", "refused"] = "pending_approval"


class CopilotQueryRequest(BaseModel):
    question: str = Field(min_length=2)
    law_release: LawReleaseId = "national_2026_11"
    approved_web_query: str = ""
    web_approval_action: Literal["none", "approve", "refuse"] = "none"


class CopilotResponse(BaseModel):
    query_id: str
    query_fingerprint: str
    case_id: str
    law_release: LawReleaseId
    law_release_label: str
    bundle_stale: bool
    bundle_updated_at: str
    answer: str
    leads_notice: str = ""
    verdict_cards: list[LegalVerdictCard] = Field(default_factory=list)
    sources: list[PinpointSource] = Field(default_factory=list)
    withheld_claims: list[WithheldClaim] = Field(default_factory=list)
    web_approval: WebApprovalRequest | None = None
    review_card_notice: str = ""
    prompt_injection_guarded: bool = True


class CopilotFeedbackPayload(BaseModel):
    query_id: str
    rating: Literal["up", "down"]
    comment: str = ""

