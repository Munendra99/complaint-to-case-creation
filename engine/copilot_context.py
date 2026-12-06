"""Builds the structured Markdown Case Context Bundle for Whole-Case Copilot (COP-01)."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone

from .models import CaseArtifact, CaseBundle, ComplaintProposal, CreatedCase


def generate_case_ai_data(
    case: CreatedCase,
    proposal: ComplaintProposal | None,
    artifacts: list[CaseArtifact],
) -> CaseBundle:
    """Compile the entire case record + analyses into a structured Markdown digest."""
    sections: list[str] = []

    sections.append(
        "\n".join(
            [
                f"## 1. Case Details ({case.case_id})",
                f"- **Station:** {case.station_name}",
                f"- **Investigating / Signing Officer:** {case.officer_name} ({case.officer_role})",
                f"- **Approved Outcome:** {case.final_outcome} (AI recommended: {case.ai_recommended_outcome})",
                f"- **Existing FIR No.:** {case.existing_fir_number or 'N/A'}",
                f"- **Officer Remarks:** {case.officer_notes or 'None'}",
            ]
        )
    )

    people_lines = [
        f"- **{p.name}** | Role: {p.role} | Age: {p.age_estimate or 'Unknown'} | Minor: {p.is_minor} | {p.details}"
        for p in case.accepted_people
    ]
    sections.append("## 2. People & Roles\n" + ("\n".join(people_lines) or "- None recorded"))

    id_lines = [
        f"- **{i.kind}:** `{i.value}` — {i.context}"
        for i in case.accepted_identifiers
    ]
    sections.append("## 3. Handles, Phones & Digital Identifiers\n" + ("\n".join(id_lines) or "- None recorded"))

    sec_lines: list[str] = []
    for s in case.accepted_legal_sections:
        ing_summary = "; ".join(f"[{ing.met}] {ing.text}" for ing in s.ingredients)
        sec_lines.append(
            f"- **{s.section_code}** ({s.title}) | Bucket: {s.bucket} | Prob: {s.probability} | "
            f"{s.classification.cognizable}, {s.classification.bailable} | Ingredients: {ing_summary}"
        )
    sections.append("## 4. Offences, Legal Sections & Ingredients\n" + ("\n".join(sec_lines) or "- None applied"))

    fact_lines = [f"- **[{f.category}]** {f.statement}" for f in case.accepted_facts]
    offence_lines = [f"- **[{o.severity}] {o.label}:** {o.summary}" for o in case.accepted_offences]
    sections.append(
        "## 5. Verified Facts & Offence Signals\n"
        + ("\n".join(offence_lines + fact_lines) or "- None recorded")
    )

    if proposal and proposal.raw_text:
        sections.append(
            f"## 6. Case-Folder Source Document ({proposal.original_filename or proposal.source_format})\n"
            + proposal.raw_text[:6000]
        )

    if artifacts:
        art_lines: list[str] = []
        for art in artifacts:
            lead_tag = " [LEAD — VERIFY INDEPENDENTLY]" if art.artifact_type in {"CDR Analysis", "IP / OSINT Log"} else ""
            art_lines.append(f"### [{art.artifact_type}]{lead_tag} {art.title}\n{art.content}")
        sections.append("## 7. Processed Analyses, Statements & Investigation Plan\n" + "\n\n".join(art_lines))
    else:
        sections.append("## 7. Processed Analyses, Statements & Investigation Plan\n- No supplemental analyses attached yet.")

    audit_lines = [
        f"- `{ev.timestamp[:19]}` **{ev.actor}** ({ev.role}): {ev.action} — {ev.target_label} ({ev.reason})"
        for ev in case.audit_events[-12:]
    ]
    sections.append("## 8. Case Log & Audit Trail\n" + ("\n".join(audit_lines) or "- None"))

    markdown = "\n\n".join(sections)
    bundle_hash = hashlib.sha256(markdown.encode("utf-8")).hexdigest()[:16]
    area_counts = {
        "people": len(case.accepted_people),
        "identifiers": len(case.accepted_identifiers),
        "sections": len(case.accepted_legal_sections),
        "facts": len(case.accepted_facts) + len(case.accepted_offences),
        "analyses": len(artifacts),
        "audit_events": len(case.audit_events),
    }

    return CaseBundle(
        case_id=case.case_id,
        bundle_hash=bundle_hash,
        stale=False,
        area_counts=area_counts,
        markdown=markdown,
        updated_at=datetime.now(timezone.utc).isoformat(),
    )
