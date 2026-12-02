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
