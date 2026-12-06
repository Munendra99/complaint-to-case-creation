"""Automated unit and API integration checks for Complaint-to-Case Creation."""

from __future__ import annotations

import io
import sys
from pathlib import Path

from docx import Document
from starlette.testclient import TestClient

CRIMEOS_DIR = Path(__file__).resolve().parents[1]
if str(CRIMEOS_DIR) not in sys.path:
    sys.path.insert(0, str(CRIMEOS_DIR))

from engine import ALL_OUTCOMES, SAMPLE_COMPLAINTS, analyze_complaint, parse_uploaded_complaint
from server import create_app


def test_sample_scenarios_cover_expected_outcomes() -> None:
    by_id = {s["id"]: s for s in SAMPLE_COMPLAINTS}
    for sample_id, sample in by_id.items():
        proposal = analyze_complaint(
            raw_text=sample["text"],
            intake_mode=sample["intake_mode"],  # type: ignore[arg-type]
            source_format=sample["format"],  # type: ignore[arg-type]
            use_llm=False,
        )
        assert proposal.outcome.recommended_outcome == sample["expected_outcome"], (
            f"Sample {sample_id} got {proposal.outcome.recommended_outcome}"
        )
        assert len(proposal.outcome.alternatives) == 8
        assert {a.outcome for a in proposal.outcome.alternatives} == set(ALL_OUTCOMES)


def test_source_span_grounding_and_digital_identifiers() -> None:
    upi_sample = next(s for s in SAMPLE_COMPLAINTS if s["id"] == "upi_job_fraud")
    proposal = analyze_complaint(raw_text=upi_sample["text"], use_llm=False)

    id_kinds = {i.kind for i in proposal.identifiers}
    assert {"Phone", "Email", "UPI ID", "Bank Account", "IFSC", "PAN ID"}.issubset(id_kinds)

    for person in proposal.people:
        if person.start_char >= 0:
            assert proposal.raw_text[person.start_char : person.end_char] == person.source_quote

    for ident in proposal.identifiers:
        assert ident.start_char >= 0
        assert proposal.raw_text[ident.start_char : ident.end_char] == ident.source_quote

    buckets = {s.bucket for s in proposal.legal_sections}
    assert "Going In" in buckets
    assert "Considered but Not Applied" in buckets


def test_negated_offence_placed_in_considered_not_applied() -> None:
    nc_sample = next(s for s in SAMPLE_COMPLAINTS if s["id"] == "neighbour_verbal_nc")
    proposal = analyze_complaint(raw_text=nc_sample["text"], use_llm=False)

    assert proposal.outcome.recommended_outcome == "NC report"
    by_code = {s.section_code: s for s in proposal.legal_sections}
    assert by_code["BNS 352"].bucket == "Going In"
    assert by_code["BNS 115(2)"].bucket == "Considered but Not Applied"
    assert by_code["BNS 303(2)"].bucket == "Considered but Not Applied"


def test_docx_ingestion_parses_paragraphs() -> None:
    doc = Document()
    doc.add_paragraph("Complainant: Meera Nair, aged 34, +91 9820112233.")
    doc.add_paragraph("Suspect stole my laptop worth Rs. 65,000 from flat 202 in Andheri.")
    buf = io.BytesIO()
    doc.save(buf)

    text, fmt, quality = parse_uploaded_complaint(
        file_bytes=buf.getvalue(),
        filename="complaint.docx",
    )
    assert fmt == "word_document"
    assert quality.readable is True
    assert "Meera Nair" in text
    assert "laptop" in text


def test_pdf_flate_text_and_binary_gibberish_rejection() -> None:
    import zlib

    # 1. Compressed FlateDecode PDF content stream extracts clean text
    stream_body = zlib.compress(
        b"BT /F1 12 Tf 72 720 Td (Complainant: Rajesh Sharma, +91 9820112233, cheated of Rs. 50000 via UPI raj@okaxis.) Tj ET"
    )
    valid_pdf = (
        b"%PDF-1.4\n1 0 obj << /Length "
        + str(len(stream_body)).encode()
        + b" /Filter /FlateDecode >>\nstream\n"
        + stream_body
        + b"\nendstream\nendobj\n"
    )
    text, fmt, quality = parse_uploaded_complaint(file_bytes=valid_pdf, filename="complaint.pdf")
    assert fmt == "scanned_document"
    assert quality.readable is True
    assert "Rajesh Sharma" in text
    assert "raj@okaxis" in text

    # 2. Binary / image stream with parentheses never leaks Mojibake gibberish
    binary_payload = bytes(range(128, 255)) + "(\xef\xfbR\xce:|qql\xc7\xc5\xe4\xf3\xf8W\xa8)".encode("latin-1") + bytes(range(140, 240))
    scanned_pdf = (
        b"%PDF-1.4\n1 0 obj << /Subtype /Image /Width 100 /Height 100 /Filter /FlateDecode >>\nstream\n"
        + binary_payload
        + b"\nendstream\nendobj\n"
    )
    text2, _, quality2 = parse_uploaded_complaint(file_bytes=scanned_pdf, filename="scan.pdf")
    assert text2 == ""
    assert quality2.readable is False
    assert any("no extractable text layer" in w.lower() for w in quality2.warnings)


    # 3. TJ kerning + hex strings extract cleanly without splitting words
    tj_stream = zlib.compress(
        b"BT /F1 12 Tf [(Complain) -5 (ant:) -200 (Suresh) -200 <4E616972> -200 (cheated) -200 (Rs. 90000)] TJ ET"
    )
    tj_pdf = (
        b"%PDF-1.4\n1 0 obj << /Length "
        + str(len(tj_stream)).encode()
        + b" /Filter /FlateDecode >>\nstream\n"
        + tj_stream
        + b"\nendstream\nendobj\n"
    )
    text3, _, quality3 = parse_uploaded_complaint(file_bytes=tj_pdf, filename="kerning.pdf")
    assert quality3.readable is True
    assert "Complainant: Suresh Nair cheated Rs. 90000" in text3

    # 4. Real multi-page PDF built via PyMuPDF extracts all pages cleanly
    import pymupdf

    doc = pymupdf.open()
    p1 = doc.new_page()
    p1.insert_text((72, 72), "Complainant: Asha Deshmukh, Mobile +91 9820112233, Andheri West Police Station.")
    p2 = doc.new_page()
    p2.insert_text((72, 72), "Suspect Vikram Rao cheated complainant of Rs. 2,50,000 via UPI vikram@okicici.")
    real_pdf_bytes = doc.tobytes()
    text4, fmt4, quality4 = parse_uploaded_complaint(
        file_bytes=real_pdf_bytes,
        filename="real_fir.pdf",
        explicit_format="text",  # even if dropdown was left on text, .pdf extension wins
    )
    assert fmt4 == "scanned_document"
    assert quality4.readable is True
    assert "Asha Deshmukh" in text4
    assert "Vikram Rao" in text4
    assert "vikram@okicici" in text4


def test_api_end_to_end_human_review_and_kpis(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "case_intake_check.db")
    client = TestClient(app)

    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200

    samples_resp = client.get("/api/samples")
    assert samples_resp.status_code == 200
    assert len(samples_resp.json()["samples"]) >= 6

    # Empty complaint fails validation
    bad_resp = client.post("/api/proposals", json={"raw_text": ""})
    assert bad_resp.status_code == 400

    # Create proposal from jewellery theft scenario
    theft = next(s for s in SAMPLE_COMPLAINTS if s["id"] == "jewellery_theft_scuffle")
    prop_resp = client.post(
        "/api/proposals",
        json={
            "raw_text": theft["text"],
            "intake_mode": "new_complaint",
            "source_format": "scanned_document",
            "use_llm": False,
        },
    )
    assert prop_resp.status_code == 201
    proposal = prop_resp.json()
    assert proposal["outcome"]["recommended_outcome"] == "Register FIR"

    # Officer rejects one identifier with reason and accepts remaining items
    if proposal["identifiers"]:
        proposal["identifiers"][0]["status"] = "rejected"
        proposal["identifiers"][0]["exclusion_reason"] = "Duplicate number from witness"
    for p in proposal["people"]:
        p["status"] = "accepted"
    for s in proposal["legal_sections"]:
        if s["bucket"] == "Going In":
            s["status"] = "accepted"

    case_resp = client.post(
        "/api/cases",
        json={
            "proposal_id": proposal["proposal_id"],
            "officer_name": "Inspector R. Kulkarni",
            "officer_role": "Investigating Officer",
            "station_name": "Andheri West PS",
            "review_duration_sec": 42.5,
            "people": proposal["people"],
            "identifiers": proposal["identifiers"],
            "offences": proposal["offences"],
            "facts": proposal["facts"],
            "legal_sections": proposal["legal_sections"],
            "final_outcome": "Register FIR",
            "outcome_override_reason": "",
            "officer_notes": "CCTV seizure panchnama ordered.",
            "audit_events": [],
        },
    )
    assert case_resp.status_code == 201
    created = case_resp.json()
    assert created["case_id"].startswith("CASE-2026-")
    assert created["final_outcome"] == "Register FIR"
    assert len(created["excluded_items"]) >= 1
    assert any(ev["action"] == "CASE_CREATED_APPROVED" for ev in created["audit_events"])

    # Verify persistence and metrics
    cases_list = client.get("/api/cases").json()["cases"]
    assert len(cases_list) == 1
    opened_resp = client.get(f"/api/cases/{created['case_id']}")
    assert opened_resp.status_code == 200
    assert opened_resp.json()["source_document"]["raw_text"] == theft["text"]

    metrics = client.get("/api/metrics").json()
    assert metrics["total_proposals"] == 1
    assert metrics["total_cases_created"] == 1
    assert metrics["avg_case_creation_sec"] == 42.5
    assert metrics["ai_acceptance_rate_pct"] > 0


def test_whole_case_copilot_verdicts_withholding_freshness_and_web_approval(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "copilot_test.db")
    client = TestClient(app)

    # Verify versioned law releases
    rel_resp = client.get("/api/law-releases")
    assert rel_resp.status_code == 200
    release_ids = {r["id"] for r in rel_resp.json()["releases"]}
    assert {"national_2026_11", "maharashtra_2026_11"}.issubset(release_ids)

    # Create a cyber fraud case
    upi = next(s for s in SAMPLE_COMPLAINTS if s["id"] == "upi_job_fraud")
    prop = client.post("/api/proposals", json={"raw_text": upi["text"], "use_llm": False}).json()
    for p in prop["people"]:
        p["status"] = "accepted"
    for i in prop["identifiers"]:
        i["status"] = "accepted"
    for s in prop["legal_sections"]:
        if s["bucket"] == "Going In":
            s["status"] = "accepted"

    created = client.post(
        "/api/cases",
        json={
            "proposal_id": prop["proposal_id"],
            "officer_name": "Inspector R. Kulkarni",
            "officer_role": "Investigating Officer",
            "station_name": "Andheri West PS",
            "review_duration_sec": 30.0,
            "people": prop["people"],
            "identifiers": prop["identifiers"],
            "offences": prop["offences"],
            "facts": prop["facts"],
            "legal_sections": prop["legal_sections"],
            "final_outcome": "Register FIR",
        },
    ).json()
    case_id = created["case_id"]

    # 1. Legal verdict card + pinpoint source (LKN-01, LKN-03)
    v_resp = client.post(
        f"/api/cases/{case_id}/copilot",
        json={"question": "Compare BNS 318(4) vs BNS 316(2)", "law_release": "national_2026_11"},
    )
    assert v_resp.status_code == 200
    v_data = v_resp.json()
    verdicts = {c["section_code"]: c for c in v_data["verdict_cards"]}
    assert verdicts["BNS 318(4)"]["verdict"] == "Fits better"
    assert verdicts["BNS 316(2)"]["verdict"] == "Does not apply"
    assert any(s["source_type"] == "Law Release" and s["page_ref"] for s in v_data["sources"])

    # 2. Unsourced / wrong-edition law withholding (LKN-02)
    wh_resp = client.post(
        f"/api/cases/{case_id}/copilot",
        json={
            "question": "Does IPC 420 or Section 999 BNS apply with Supreme Court judgment?",
            "law_release": "national_2026_11",
        },
    ).json()
    reason_codes = {w["reason_code"] for w in wh_resp["withheld_claims"]}
    assert "WRONG_LAW_EDITION" in reason_codes
    assert "NO_VERIFIED_SOURCE" in reason_codes

    # 3. Attaching CDR artifact marks bundle stale; refresh rebuilds & cross-checks shared contacts (COP-01)
    art_resp = client.post(
        f"/api/cases/{case_id}/artifacts",
        json={
            "artifact_type": "CDR Analysis",
            "title": "Tower CDR",
            "content": "Suspect called +91 9820411223 and linked to vikram.hrpay@okicici",
            "added_by": "Inspector R. Kulkarni",
        },
    )
    assert art_resp.status_code == 201
    assert art_resp.json()["bundle_stale"] is True

    ref_resp = client.post(f"/api/cases/{case_id}/refresh-bundle")
    assert ref_resp.status_code == 200
    assert ref_resp.json()["stale"] is False

    cdr_q = client.post(
        f"/api/cases/{case_id}/copilot",
        json={"question": "Which contacts are shared in CDR and bank records?", "law_release": "national_2026_11"},
    ).json()
    assert "9820411223" in cdr_q["answer"]
    assert "leads to verify" in cdr_q["leads_notice"].lower()

    # 4. Web search approval gate + PII warning (COP-14)
    web_q = client.post(
        f"/api/cases/{case_id}/copilot",
        json={"question": "Search web for Rohan Deshmukh +91 9820411223 RBI circular"},
    ).json()
    assert web_q["web_approval"]["status"] == "pending_approval"
    assert web_q["web_approval"]["contains_pii"] is True

    # Feedback endpoint
    fb_resp = client.post(
        f"/api/cases/{case_id}/copilot/feedback",
        json={"query_id": cdr_q["query_id"], "rating": "up", "comment": "Accurate lead link"},
    )
    assert fb_resp.status_code == 201

    # 5. Targeted factual questions (suspects, witnesses, financial loss) return direct answers
    sus_q = client.post(
        f"/api/cases/{case_id}/copilot",
        json={"question": "give me the suspects names?"},
    ).json()
    assert "Vikram Malhotra" in sus_q["answer"]
    assert "Whole-Case Summary" not in sus_q["answer"]

    wit_q = client.post(
        f"/api/cases/{case_id}/copilot",
        json={"question": "who is the witness?"},
    ).json()
    assert "Neha Kulkarni" in wit_q["answer"]

    amt_q = client.post(
        f"/api/cases/{case_id}/copilot",
        json={"question": "what is the financial loss amount?"},
    ).json()
    assert "1,45,000" in amt_q["answer"]
