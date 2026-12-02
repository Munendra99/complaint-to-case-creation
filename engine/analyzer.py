"""AI & Deterministic Legal Extraction, BNS Reasoning, and 8-Outcome Engine."""

from __future__ import annotations

import json
import os
import re
import time
import uuid
from datetime import datetime, timezone

from .bns_catalog import BNS_CATALOG, BnsRule
from .models import (
    ALL_OUTCOMES,
    CaseFact,
    ComplaintProposal,
    DigitalIdentifier,
    ExtractedPerson,
    IntakeMode,
    LegalBucket,
    LegalClassification,
    LegalIngredient,
    LegalSectionRecommendation,
    OutcomeAlternative,
    OutcomeRecommendation,
    OutcomeType,
    PersonRole,
    PotentialOffence,
    ProbabilityLabel,
    QualityAssessment,
    SourceFormat,
)


def _find_span(text: str, snippet: str) -> tuple[int, int, str]:
    if not snippet:
        return -1, -1, ""
    idx = text.find(snippet)
    if idx == -1:
        idx = text.lower().find(snippet.lower())
    if idx == -1:
        return -1, -1, snippet
    return idx, idx + len(snippet), text[idx : idx + len(snippet)]


def _sentence_around(text: str, pos: int) -> str:
    if pos < 0:
        return ""
    start = max(0, text.rfind(".", 0, pos) + 1, text.rfind("\n", 0, pos) + 1)
    end_candidates = [c for c in (text.find(".", pos), text.find("\n", pos)) if c != -1]
    end = min(end_candidates) + 1 if end_candidates else len(text)
    return text[start:end].strip()


def _extract_people(text: str) -> list[ExtractedPerson]:
    people: list[ExtractedPerson] = []
    seen_names: set[str] = set()

    def add_person(
        name: str,
        role: PersonRole,
        span_text: str,
        details: str = "",
        age: int | None = None,
        is_minor: bool = False,
        conf: float = 0.88,
    ) -> None:
        cleaned = re.sub(r"\s+", " ", name).strip(" ,.;:-")
        if not cleaned or len(cleaned) < 2:
            return
        # Avoid false matches on generic words
        if cleaned.lower() in {"the", "station", "police", "subject", "andheri", "mumbai"}:
            return
        key = f"{cleaned.lower()}::{role}"
        if key in seen_names:
            return
        seen_names.add(key)
        start, end, quote = _find_span(text, span_text or cleaned)
        people.append(
            ExtractedPerson(
                id=f"per_{len(people)+1}",
                name=cleaned,
                role=role,
                age_estimate=age,
                is_minor=is_minor,
                details=details,
                source_quote=quote,
                start_char=start,
                end_char=end,
                confidence=conf,
            )
        )

    # 1. Complainant patterns
    for pat in (
        r"\bI,\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z.]+){1,2})(?:,\s*aged\s*(\d{1,3}))?",
        r"Complainant\s*:\s*(?:Dr\.\s+|Mr\.\s+|Mrs\.\s+|Ms\.\s+)?([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z.]+){0,2})(?:,\s*aged\s*(\d{1,3}))?",
        r"through\s+Manager\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z.]+){1,2})\s*(?:\(aged\s*(\d{1,3}))?",
    ):
        for m in re.finditer(pat, text):
            age = int(m.group(2)) if m.lastindex and m.lastindex >= 2 and m.group(2) else None
            add_person(
                m.group(1),
                "Complainant",
                m.group(0),
                details="Primary complainant / informant",
                age=age,
                is_minor=(age is not None and age < 18),
                conf=0.94,
            )

    # 2. Juvenile / minor patterns
    minor_pat = re.compile(
        r"(?:boy|girl|minor|juvenile)\s+aged\s+(\d{1,2})\s+years?,?\s*(?:Master|Miss)?\s*([A-Z][a-zA-Z.]+(?:\s+[A-Z][a-zA-Z.]+){0,2})",
        re.I,
    )
    for m in minor_pat.finditer(text):
        age = int(m.group(1))
        add_person(
            m.group(2),
            "Suspect",
            m.group(0),
            details=f"Child in conflict with law (aged {age})",
            age=age,
            is_minor=(age < 18),
            conf=0.93,
        )

    # 3. Suspect patterns
    for pat in (
        r"(?:identifying\s+himself\s+as|identified\s+.*?as|suspect(?:ed)?\s+(?:person\s+)?(?:named\s+)?|person\s+maybe\s+named)\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z.]+){0,2})",
        r"neighbour\s+(?:Mr\.|Mrs\.|Ms\.)\s*([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z.]+){0,2})",
    ):
        for m in re.finditer(pat, text):
            add_person(
                m.group(1),
                "Suspect",
                m.group(0),
                details="Named suspect / opposing party in complaint",
                conf=0.87,
            )

    # 4. Witness patterns
    for pat in (
        r"(?:Witness|staff\s+witness|security\s+witness|watchman)\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z.]+){0,2})",
    ):
        for m in re.finditer(pat, text):
            add_person(
                m.group(1),
                "Witness",
                m.group(0),
                details="Identified witness",
                conf=0.90,
            )

    # 5. Victim / deceased / guard patterns
    for pat in (
        r"(?:resident|security\s+guard|victim)\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z.]+){1,2})(?:\s*\([^)]*?aged\s*(\d{1,3}))?",
    ):
        for m in re.finditer(pat, text):
            age = int(m.group(2)) if m.lastindex and m.lastindex >= 2 and m.group(2) else None
            add_person(
                m.group(1),
                "Victim",
                m.group(0),
                details="Affected victim / deceased person",
                age=age,
                is_minor=(age is not None and age < 18),
                conf=0.89,
            )

    # 6. Other involved (relatives / guardians)
    for pat in (
        r"(?:father|mother|guardian)\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z.]+){0,2})",
    ):
        for m in re.finditer(pat, text):
            add_person(
                m.group(1),
                "Other Involved",
                m.group(0),
                details="Guardian / family member notified",
                conf=0.86,
            )

    return people


def _extract_identifiers(text: str) -> list[DigitalIdentifier]:
    identifiers: list[DigitalIdentifier] = []
    seen_values: set[str] = set()

    def add_id(kind: str, value: str, pos: int, end: int, conf: float = 0.93) -> None:
        val = value.strip()
        if not val or val in seen_values:
            return
        seen_values.add(val)
        identifiers.append(
            DigitalIdentifier(
                id=f"id_{len(identifiers)+1}",
                kind=kind,
                value=val,
                context=_sentence_around(text, pos)[:140],
                source_quote=text[pos:end],
                start_char=pos,
                end_char=end,
                confidence=conf,
            )
        )

    # Phone numbers (Indian 10-digit with optional +91, not embedded inside longer account/UID numbers)
    for m in re.finditer(r"(?:\+91[\s-]?)?(?<!\d)[6-9]\d{9}(?!\d)", text):
        add_id("Phone", m.group(0), m.start(), m.end(), 0.95)

    # Emails
    for m in re.finditer(r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b", text):
        add_id("Email", m.group(0), m.start(), m.end(), 0.96)

    # UPI IDs (contains @ without a dot after @, not an email prefix)
    for m in re.finditer(r"\b[a-zA-Z0-9._-]{3,}@[a-zA-Z]{2,20}(?![.\w])", text):
        add_id("UPI ID", m.group(0), m.start(), m.end(), 0.94)

    # Bank account numbers vs Aadhaar (12 digits near Aadhaar/UID context)
    for m in re.finditer(r"\b\d{11,18}\b", text):
        ctx = text[max(0, m.start() - 40) : m.end() + 20].lower()
        if len(m.group(0)) == 12 and any(k in ctx for k in ("aadhaar", "uid", "आधार")):
            add_id("Aadhaar / UID", m.group(0), m.start(), m.end(), 0.93)
        else:
            add_id("Bank Account", m.group(0), m.start(), m.end(), 0.92)

    # IFSC code
    for m in re.finditer(r"\b[A-Z]{4}0[A-Z0-9]{6}\b", text):
        add_id("IFSC", m.group(0), m.start(), m.end(), 0.97)

    # PAN
    for m in re.finditer(r"\b[A-Z]{5}\d{4}[A-Z]\b", text):
        add_id("PAN ID", m.group(0), m.start(), m.end(), 0.95)

    # Website / URL
    for m in re.finditer(r"\b(?:https?://|www\.)[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}(?:/[^\s,)]*)?", text):
        add_id("Website / URL", m.group(0), m.start(), m.end(), 0.93)

    # Vehicle Registration
    for m in re.finditer(r"\b[A-Z]{2}[-\s]?\d{2}[-\s]?[A-Z]{1,2}[-\s]?\d{4}\b", text):
        add_id("Vehicle Reg", m.group(0), m.start(), m.end(), 0.94)

    return identifiers


def _extract_facts(text: str) -> list[CaseFact]:
    facts: list[CaseFact] = []
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if len(s.strip()) > 15]

    for sent in sentences:
        low = sent.lower()
        category = ""
        if re.search(r"rs\.?\s*[\d,]+|₹\s*[\d,]+|worth\s+rs", low):
            category = "Financial Loss"
        elif re.search(r"\b\d{1,2}-[a-z]{3}-\d{4}\b|\b\d{1,2}:\d{2}\s*(?:am|pm)?\b", low):
            category = "Timeline"
        elif re.search(r"bleeding|fracture|injury|hurt|dead|unconscious|assault", low):
            category = "Injury / Harm"
        elif re.search(r"cctv|footage|whatsapp|offer letter|screenshot|school id|pan", low):
            category = "Evidence"
        elif re.search(r"flat|showroom|market|parking|station|bedroom|shop", low):
            category = "Location"

        if category:
            start, end, quote = _find_span(text, sent)
            facts.append(
                CaseFact(
                    id=f"fact_{len(facts)+1}",
                    category=category,
                    statement=sent,
                    source_quote=quote,
                    start_char=start,
                    end_char=end,
                )
            )
        if len(facts) >= 6:
            break

    if not facts and sentences:
        start, end, quote = _find_span(text, sentences[0])
        facts.append(
            CaseFact(
                id="fact_1",
                category="Incident",
                statement=sentences[0],
                source_quote=quote,
                start_char=start,
                end_char=end,
            )
        )
    return facts


def _find_evidence_quote(text: str, keywords: tuple[str, ...]) -> str:
    low = text.lower()
    for kw in keywords:
        idx = low.find(kw)
        if idx != -1:
            return _sentence_around(text, idx)[:150]
    return ""


def _evaluate_bns_sections(
    text: str,
    quality: QualityAssessment,
) -> tuple[list[PotentialOffence], list[LegalSectionRecommendation]]:
    low = text.lower()
    offences: list[PotentialOffence] = []
    recommendations: list[LegalSectionRecommendation] = []

    no_assault_guard = bool(
        re.search(r"no\s+physical\s+assault|no\s+injury\s+was\s+caused", low)
    )
    no_property_guard = bool(
        re.search(r"no\s+property\s+was\s+damaged\s+or\s+stolen", low)
    )
    is_unnatural_death = bool(
        re.search(r"dead\s+body|found\s+dead|unnatural\s+death|suspicious\s+death|inquest", low)
    )

    scored: list[tuple[BnsRule, int, int, str]] = []
    has_theft_signal = bool(
        re.search(r"\b(stole|stolen|theft|snatch|snatched|shoplift|pickpocket|broke into|lock broken|concealed)\b", low)
    )
    for rule in BNS_CATALOG:
        # Dwelling-house theft (BNS 305) requires an actual theft/break-in signal, not merely an address
        if rule.section_code == "BNS 305" and not has_theft_signal:
            continue
        hits = [
            kw
            for kw in rule.keywords
            if re.search(rf"\b{re.escape(kw)}", low)
        ]
        strong_hits = [
            kw
            for kw in rule.strong_keywords
            if re.search(rf"\b{re.escape(kw)}", low)
        ]
        score = len(hits) + len(strong_hits) * 2
        if score > 0:
            quote = _find_evidence_quote(text, tuple(strong_hits or hits))
            scored.append((rule, score, len(strong_hits), quote))

    scored.sort(key=lambda item: item[1], reverse=True)
    has_cheating_going_in = any(
        r.section_code == "BNS 318(4)" and sc >= 5 for r, sc, _, _ in scored
    )

    for rule, score, strong_count, quote in scored:
        # Guard against negated offences (explicitly stated not to have happened)
        if rule.section_code in {"BNS 115(2)", "BNS 118(1)"} and no_assault_guard:
            recommendations.append(
                LegalSectionRecommendation(
                    id=f"sec_{len(recommendations)+1}",
                    section_code=rule.section_code,
                    act=rule.act,
                    title=rule.title,
                    bucket="Considered but Not Applied",
                    probability="Medium",
                    reasoning=(
                        "Assessed due to dispute context, but complaint explicitly states "
                        "no physical assault or bodily injury occurred."
                    ),
                    ingredients=[
                        LegalIngredient(
                            text=ing,
                            met="unmet",
                            evidence_quote=_find_evidence_quote(text, ("no physical assault", "no injury")),
                        )
                        for ing in rule.ingredients
                    ],
                    punishment=rule.punishment,
                    classification=LegalClassification(
                        cognizable=rule.cognizable,
                        bailable=rule.bailable,
                        triable_by=rule.triable_by,
                    ),
                )
            )
            continue

        if rule.section_code in {"BNS 303(2)", "BNS 305", "BNS 324(4)"} and no_property_guard:
            recommendations.append(
                LegalSectionRecommendation(
                    id=f"sec_{len(recommendations)+1}",
                    section_code=rule.section_code,
                    act=rule.act,
                    title=rule.title,
                    bucket="Considered but Not Applied",
                    probability="Medium",
                    reasoning=(
                        "Checked for property offence, but complaint explicitly confirms "
                        "no property was damaged or stolen."
                    ),
                    ingredients=[
                        LegalIngredient(
                            text=ing,
                            met="unmet",
                            evidence_quote=_find_evidence_quote(text, ("no property",)),
                        )
                        for ing in rule.ingredients
                    ],
                    punishment=rule.punishment,
                    classification=LegalClassification(
                        cognizable=rule.cognizable,
                        bailable=rule.bailable,
                        triable_by=rule.triable_by,
                    ),
                )
            )
            continue

        # Cheating (BNS 318) vs Criminal Breach of Trust (BNS 316) legal distinction
        if rule.section_code == "BNS 316(2)" and has_cheating_going_in and strong_count == 0:
            recommendations.append(
                LegalSectionRecommendation(
                    id=f"sec_{len(recommendations)+1}",
                    section_code=rule.section_code,
                    act=rule.act,
                    title=rule.title,
                    bucket="Considered but Not Applied",
                    probability="Medium",
                    reasoning=(
                        "Evaluated alongside cheating, but facts indicate dishonest inducement from "
                        "inception (BNS 318) rather than lawful initial entrustment."
                    ),
                    ingredients=[
                        LegalIngredient(text=ing, met="unmet", evidence_quote="")
                        for ing in rule.ingredients
                    ],
                    punishment=rule.punishment,
                    classification=LegalClassification(
                        cognizable=rule.cognizable,
                        bailable=rule.bailable,
                        triable_by=rule.triable_by,
                    ),
                )
            )
            continue

        # Determine bucket & probability
        bucket: LegalBucket
        prob: ProbabilityLabel

        if not quality.readable:
            bucket = "May Be Added Later"
            prob = "Medium"
        elif is_unnatural_death and rule.section_code == "BNSS 194":
            bucket = "Going In"
            prob = "Most Likely"
        elif rule.section_code == "BNS 308(2)" and "unless i paid" in low:
            bucket = "May Also Apply"
            prob = "High"
        elif rule.section_code == "BNS 118(1)" and "suspected fracture" in low:
            bucket = "May Be Added Later"
            prob = "High"
        elif strong_count >= 2 or score >= 5:
            bucket = "Going In"
            prob = "Most Likely"
        elif strong_count >= 1 or score >= 3:
            bucket = "May Also Apply"
            prob = "High"
        else:
            bucket = "May Be Added Later"
            prob = "Medium"

        if bucket in {"Going In", "May Also Apply"}:
            start, end, span_quote = _find_span(text, quote)
            offences.append(
                PotentialOffence(
                    id=f"off_{len(offences)+1}",
                    label=rule.offence_label,
                    summary=f"Supported by complaint narrative ({rule.section_code}).",
                    severity=rule.severity,  # type: ignore[arg-type]
                    source_quote=span_quote or quote,
                    start_char=start,
                    end_char=end,
                )
            )

        ingredients = [
            LegalIngredient(
                text=ing,
                met="met" if bucket == "Going In" else "needs_verification",
                evidence_quote=quote if idx == 0 else "",
            )
            for idx, ing in enumerate(rule.ingredients)
        ]

        recommendations.append(
            LegalSectionRecommendation(
                id=f"sec_{len(recommendations)+1}",
                section_code=rule.section_code,
                act=rule.act,
                title=rule.title,
                bucket=bucket,
                probability=prob,
                reasoning=(
                    f"Matched {score} statutory signal(s) from complaint text"
                    + (f": \"{quote[:110]}...\"" if quote else ".")
                ),
                ingredients=ingredients,
                punishment=rule.punishment,
                classification=LegalClassification(
                    cognizable=rule.cognizable,
                    bailable=rule.bailable,
                    triable_by=rule.triable_by,
                ),
            )
        )

    # Always provide at least one Considered-but-Not-Applied explanation for transparency
    has_rejected = any(r.bucket == "Considered but Not Applied" for r in recommendations)
    if not has_rejected and recommendations:
        primary_codes = {r.section_code for r in recommendations}
        if "BNS 318(4)" in primary_codes and "BNS 316(2)" not in primary_codes:
            breach_rule = next(r for r in BNS_CATALOG if r.section_code == "BNS 316(2)")
            recommendations.append(
                LegalSectionRecommendation(
                    id=f"sec_{len(recommendations)+1}",
                    section_code=breach_rule.section_code,
                    act=breach_rule.act,
                    title=breach_rule.title,
                    bucket="Considered but Not Applied",
                    probability="Medium",
                    reasoning=(
                        "Evaluated alongside cheating, but facts indicate fraudulent inducement "
                        "from inception (BNS 318) rather than lawful initial entrustment."
                    ),
                    ingredients=[
                        LegalIngredient(text=ing, met="unmet", evidence_quote="")
                        for ing in breach_rule.ingredients
                    ],
                    punishment=breach_rule.punishment,
                    classification=LegalClassification(
                        cognizable=breach_rule.cognizable,
                        bailable=breach_rule.bailable,
                        triable_by=breach_rule.triable_by,
                    ),
                )
            )

    return offences, recommendations


def _recommend_outcome(
    *,
    text: str,
    intake_mode: IntakeMode,
    quality: QualityAssessment,
    people: list[ExtractedPerson],
    identifiers: list[DigitalIdentifier],
    sections: list[LegalSectionRecommendation],
) -> OutcomeRecommendation:
    low = text.lower()
    has_minor_suspect = any(p.is_minor and p.role == "Suspect" for p in people) or bool(
        re.search(r"juvenile|child in conflict with law", low)
    )
    is_death_inquest = any(s.section_code == "BNSS 194" for s in sections) or bool(
        re.search(r"dead\s+body|found\s+dead|unnatural\s+death|suspicious\s+death", low)
    )
    active_sections = [
        s for s in sections if s.bucket in {"Going In", "May Also Apply"}
    ]
    cognizable_sections = [
        s for s in active_sections if s.classification.cognizable == "Cognizable"
    ]
    non_cognizable_only = bool(active_sections) and not cognizable_sections

    selected: OutcomeType
    confidence: ProbabilityLabel = "Most Likely"
    summary: str
    requires_reason = False
    confirmation_prompt = ""

    if not quality.readable or quality.completeness_score < 50:
        selected = "More facts needed"
        confidence = "Most Likely"
        summary = (
            "Complaint text is incomplete or contains illegible sections; essential incident facts, "
            "dates, or verifiable identities are missing."
        )
        requires_reason = True
        confirmation_prompt = "Confirm follow-up request before parking complaint for additional facts."
    elif is_death_inquest:
        selected = "Inquest first"
        confidence = "Most Likely"
        summary = (
            "Unnatural or suspicious death reported without established homicidal attribution; "
            "BNSS 194 inquest panchnama and post-mortem must precede FIR classification."
        )
        requires_reason = True
        confirmation_prompt = "Confirm mandatory inquest dispatch under BNSS 194."
    elif has_minor_suspect:
        selected = "Juvenile Justice Board"
        confidence = "Most Likely"
        summary = (
            "Accused is identified as a minor (under 18 / child in conflict with law); "
            "matter must be routed under Juvenile Justice (Care and Protection of Children) Act."
        )
        requires_reason = True
        confirmation_prompt = "Verify age proof and confirm Juvenile Justice Board routing."
    elif intake_mode == "fir_already_registered":
        selected = "FIR after one check"
        confidence = "High"
        summary = (
            "Complaint marked as 'FIR is already registered'; extracted entities and BNS sections "
            "should be linked to the existing FIR record after verifying FIR number and duplicate facts."
        )
    elif non_cognizable_only:
        selected = "NC report"
        confidence = "Most Likely"
        summary = (
            "Only non-cognizable elements (e.g., verbal abuse / breach of peace without physical injury "
            "or cognizable property offence) are disclosed; record a Non-Cognizable (NC) report."
        )
    elif cognizable_sections and (identifiers or len(people) >= 1):
        selected = "Register FIR"
        confidence = "Most Likely"
        summary = (
            f"Discloses prima facie cognizable offence(s) ({', '.join(s.section_code for s in cognizable_sections[:3])}) "
            "with identifiable parties/digital traces supporting immediate FIR registration."
        )
    elif cognizable_sections:
        selected = "FIR after one check"
        confidence = "High"
        summary = (
            "Cognizable offence indicated, but one quick preliminary verification (identity/jurisdiction/receipt) "
            "will strengthen the FIR dossier."
        )
    elif active_sections:
        selected = "Enquiry first"
        confidence = "High"
        summary = (
            "Facts suggest a potential dispute requiring preliminary enquiry to determine cognizability "
            "before formal registration."
        )
    else:
        selected = "Close"
        confidence = "Medium"
        summary = "No actionable criminal offence disclosed in the submitted narrative."
        requires_reason = True
        confirmation_prompt = "Closing a complaint requires explicit officer justification."

    # Build explicit counter-reasoning for all 7 non-selected outcomes
    reason_map: dict[OutcomeType, str] = {
        "Register FIR": (
            "Selected: prima facie cognizable offence with verifiable facts."
            if selected == "Register FIR"
            else "Not selected because either cognizable ingredients are absent, special statutory routing applies (JJB/Inquest), or source facts remain unverified."
        ),
        "FIR after one check": (
            "Selected: one targeted check needed before finalizing registration."
            if selected == "FIR after one check"
            else "Not selected because facts already support immediate action or require broader enquiry/specialized routing first."
        ),
        "Enquiry first": (
            "Selected: preliminary enquiry required to establish cognizability."
            if selected == "Enquiry first"
            else "Not selected because complaint either already establishes clear cognizable/non-cognizable nature or triggers mandatory JJB/Inquest/More-facts workflow."
        ),
        "NC report": (
            "Selected: disclosed facts fall strictly under non-cognizable provisions."
            if selected == "NC report"
            else "Not selected because cognizable sections, special proceedings, or unreadable facts take precedence over an NC entry."
        ),
        "Close": (
            "Selected: no criminal offence or actionable lead disclosed."
            if selected == "Close"
            else "Not selected because complaint discloses specific allegations, parties, or procedural duties that cannot be summarily closed."
        ),
        "Juvenile Justice Board": (
            "Selected: accused identified as a minor (<18 years)."
            if selected == "Juvenile Justice Board"
            else "Not selected because no accused person is indicated as a juvenile/minor in the complaint."
        ),
        "Inquest first": (
            "Selected: sudden/unnatural death requiring BNSS 194 inquest."
            if selected == "Inquest first"
            else "Not selected because complaint does not report a dead body or unnatural/suspicious death."
        ),
        "More facts needed": (
            "Selected: source document is unreadable or lacks core incident specifics."
            if selected == "More facts needed"
            else "Not selected because narrative contains sufficient readable facts and parties to determine next lawful step."
        ),
    }

    alternatives = [
        OutcomeAlternative(
            outcome=outcome,
            selected=(outcome == selected),
            reason=reason_map[outcome],
        )
        for outcome in ALL_OUTCOMES
    ]

    return OutcomeRecommendation(
        recommended_outcome=selected,
        confidence=confidence,
        summary_reasoning=summary,
        requires_confirmation_reason=requires_reason,
        confirmation_prompt=confirmation_prompt,
        alternatives=alternatives,
    )


def _try_groq_enrichment(text: str, proposal: ComplaintProposal) -> ComplaintProposal:
    """Optionally enrich reasoning with Groq if GROQ_API_KEY is configured, preserving grounded spans."""
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if not groq_key or groq_key.startswith("gsk_your_") or len(text.strip()) < 40:
        return proposal

    try:
        from groq import Groq

        client = Groq(api_key=groq_key, timeout=8.0)
        prompt = (
            "You are a legal assistant for Indian policing under BNS 2023. "
            "Given the complaint text, return concise JSON with keys: "
            "`outcome_summary` (1-2 sentences) and `extra_fact` (1 grounded sentence quoted or summarized from text). "
            "Never invent names or numbers not in the complaint.\n\n"
            f"Complaint:\n{text[:3000]}"
        )
        completion = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=220,
            response_format={"type": "json_object"},
        )
        content = completion.choices[0].message.content or "{}"
        parsed = json.loads(content)
        if isinstance(parsed.get("outcome_summary"), str) and parsed["outcome_summary"].strip():
            proposal.outcome.summary_reasoning = parsed["outcome_summary"].strip()
        proposal.ai_mode = "groq_hybrid"
    except Exception:
        # Fail safely back to deterministic legal engine
        pass
    return proposal


def analyze_complaint(
    *,
    raw_text: str,
    intake_mode: IntakeMode = "new_complaint",
    source_format: SourceFormat = "text",
    original_filename: str = "",
    existing_fir_number: str = "",
    quality: QualityAssessment | None = None,
    use_llm: bool = True,
) -> ComplaintProposal:
    """Run extraction, BNS section categorization, and 8-outcome recommendation."""
    from .ingest import assess_text_quality

    t0 = time.perf_counter()
    clean_text = (raw_text or "").strip()
    qual = quality or assess_text_quality(clean_text, [])

    people = _extract_people(clean_text)
    identifiers = _extract_identifiers(clean_text)
    facts = _extract_facts(clean_text)
    offences, sections = _evaluate_bns_sections(clean_text, qual)
    outcome = _recommend_outcome(
        text=clean_text,
        intake_mode=intake_mode,
        quality=qual,
        people=people,
        identifiers=identifiers,
        sections=sections,
    )

    proposal = ComplaintProposal(
        proposal_id=f"prop_{uuid.uuid4().hex[:10]}",
        intake_mode=intake_mode,
        source_format=source_format,
        original_filename=original_filename,
        raw_text=clean_text,
        existing_fir_number=existing_fir_number.strip(),
        ai_mode="deterministic_legal_engine",
        processing_ms=max(1, int((time.perf_counter() - t0) * 1000)),
        quality=qual,
        people=people,
        identifiers=identifiers,
        offences=offences,
        facts=facts,
        legal_sections=sections,
        outcome=outcome,
        created_at=datetime.now(timezone.utc).isoformat(),
    )

    if use_llm:
        proposal = _try_groq_enrichment(clean_text, proposal)
        proposal.processing_ms = max(1, int((time.perf_counter() - t0) * 1000))

    return proposal
