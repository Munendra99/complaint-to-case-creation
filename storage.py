"""SQLite persistence for proposals, human-approved cases, audit logs, and PM KPIs."""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from engine.copilot_context import generate_case_ai_data
from engine.models import (
    AuditEvent,
    CaseApprovalPayload,
    CaseArtifact,
    CaseBundle,
    ComplaintProposal,
    CreatedCase,
    ExcludedItemSummary,
)


class CaseIntakeStore:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS proposals (
                    proposal_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    readable INTEGER NOT NULL,
                    recommended_outcome TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS cases (
                    case_id TEXT PRIMARY KEY,
                    proposal_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    final_outcome TEXT NOT NULL,
                    officer_name TEXT NOT NULL,
                    officer_role TEXT NOT NULL,
                    review_duration_sec REAL NOT NULL,
                    total_recommendations INTEGER NOT NULL,
                    accepted_recommendations INTEGER NOT NULL,
                    modified_recommendations INTEGER NOT NULL,
                    payload_json TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS case_artifacts (
                    artifact_id TEXT PRIMARY KEY,
                    case_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS case_bundles (
                    case_id TEXT PRIMARY KEY,
                    bundle_hash TEXT NOT NULL,
                    stale INTEGER NOT NULL,
                    updated_at TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS copilot_feedback (
                    feedback_id TEXT PRIMARY KEY,
                    case_id TEXT NOT NULL,
                    query_id TEXT NOT NULL,
                    query_fingerprint TEXT NOT NULL,
                    rating TEXT NOT NULL,
                    comment TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def save_proposal(self, proposal: ComplaintProposal) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO proposals
                (proposal_id, created_at, readable, recommended_outcome, payload_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    proposal.proposal_id,
                    proposal.created_at,
                    1 if proposal.quality.readable else 0,
                    proposal.outcome.recommended_outcome,
                    proposal.model_dump_json(),
                ),
            )
            conn.commit()

    def get_proposal(self, proposal_id: str) -> ComplaintProposal | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload_json FROM proposals WHERE proposal_id = ?",
                (proposal_id,),
            ).fetchone()
        if not row:
            return None
        return ComplaintProposal.model_validate_json(row["payload_json"])

    def create_case_from_approval(self, payload: CaseApprovalPayload) -> CreatedCase:
        proposal = self.get_proposal(payload.proposal_id)
        if not proposal:
            raise KeyError(f"Proposal '{payload.proposal_id}' not found.")

        accepted_people = [p for p in payload.people if p.status != "rejected"]
        accepted_identifiers = [i for i in payload.identifiers if i.status != "rejected"]
        accepted_offences = [o for o in payload.offences if o.status != "rejected"]
        accepted_facts = [f for f in payload.facts if f.status != "rejected"]
        accepted_sections = [
            s
            for s in payload.legal_sections
            if s.status != "rejected" and s.bucket != "Considered but Not Applied"
        ]

        excluded: list[ExcludedItemSummary] = []
        for p in payload.people:
            if p.status == "rejected":
                excluded.append(
                    ExcludedItemSummary(
                        category="Person",
                        label=f"{p.name} ({p.role})",
                        reason=p.exclusion_reason or "Rejected during officer review",
                    )
                )
        for i in payload.identifiers:
            if i.status == "rejected":
                excluded.append(
                    ExcludedItemSummary(
                        category="Digital Identifier",
                        label=f"{i.kind}: {i.value}",
                        reason=i.exclusion_reason or "Rejected during officer review",
                    )
                )
        for o in payload.offences:
            if o.status == "rejected":
                excluded.append(
                    ExcludedItemSummary(
                        category="Potential Offence",
                        label=o.label,
                        reason=o.exclusion_reason or "Rejected during officer review",
                    )
                )
        for f in payload.facts:
            if f.status == "rejected":
                excluded.append(
                    ExcludedItemSummary(
                        category="Case Fact",
                        label=f"{f.category}: {f.statement[:70]}",
                        reason=f.exclusion_reason or "Excluded by officer",
                    )
                )
        for s in payload.legal_sections:
            if s.status == "rejected" or s.bucket == "Considered but Not Applied":
                excluded.append(
                    ExcludedItemSummary(
                        category="Legal Section",
                        label=f"{s.section_code} — {s.title}",
                        reason=s.exclusion_reason or s.reasoning,
                    )
                )

        all_reviewed = [
            *payload.people,
            *payload.identifiers,
            *payload.offences,
            *payload.facts,
            *payload.legal_sections,
        ]
        total_recs = len(all_reviewed)
        accepted_recs = sum(1 for item in all_reviewed if item.status in {"accepted", "pending"})
        modified_recs = sum(1 for item in all_reviewed if item.status in {"edited", "rejected"})

        now_iso = datetime.now(timezone.utc).isoformat()
        outcome_overridden = payload.final_outcome != proposal.outcome.recommended_outcome

        audit_events = list(payload.audit_events)
        audit_events.append(
            AuditEvent(
                timestamp=now_iso,
                actor=payload.officer_name,
                role=payload.officer_role,
                action="CASE_CREATED_APPROVED",
                target_type="Case",
                target_label=f"Outcome: {payload.final_outcome}",
                reason=(
                    payload.outcome_override_reason
                    if outcome_overridden
                    else "Officer verified and approved AI proposal"
                ),
            )
        )

        case_id = f"CASE-2026-{uuid.uuid4().hex[:6].upper()}"
        created = CreatedCase(
            case_id=case_id,
            proposal_id=payload.proposal_id,
            intake_mode=proposal.intake_mode,
            existing_fir_number=proposal.existing_fir_number,
            station_name=payload.station_name,
            officer_name=payload.officer_name,
            officer_role=payload.officer_role,
            final_outcome=payload.final_outcome,
            ai_recommended_outcome=proposal.outcome.recommended_outcome,
            outcome_overridden=outcome_overridden,
            outcome_override_reason=payload.outcome_override_reason,
            officer_notes=payload.officer_notes,
            accepted_people=accepted_people,
            accepted_identifiers=accepted_identifiers,
            accepted_offences=accepted_offences,
            accepted_facts=accepted_facts,
            accepted_legal_sections=accepted_sections,
            excluded_items=excluded,
            audit_events=audit_events,
            review_duration_sec=payload.review_duration_sec,
            total_recommendations=total_recs,
            accepted_recommendations=accepted_recs,
            modified_recommendations=modified_recs,
            created_at=now_iso,
        )

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO cases
                (case_id, proposal_id, created_at, final_outcome, officer_name, officer_role,
                 review_duration_sec, total_recommendations, accepted_recommendations,
                 modified_recommendations, payload_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    created.case_id,
                    created.proposal_id,
                    created.created_at,
                    created.final_outcome,
                    created.officer_name,
                    created.officer_role,
                    created.review_duration_sec,
                    created.total_recommendations,
                    created.accepted_recommendations,
                    created.modified_recommendations,
                    created.model_dump_json(),
                ),
            )
            conn.commit()

        # Build initial Whole-Case Context Bundle automatically on case creation
        bundle = generate_case_ai_data(created, proposal, [])
        self.save_bundle(bundle)
        return created

    def save_bundle(self, bundle: CaseBundle) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO case_bundles
                (case_id, bundle_hash, stale, updated_at, payload_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    bundle.case_id,
                    bundle.bundle_hash,
                    1 if bundle.stale else 0,
                    bundle.updated_at,
                    bundle.model_dump_json(),
                ),
            )
            conn.commit()

    def get_bundle(self, case_id: str) -> CaseBundle | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT stale, payload_json FROM case_bundles WHERE case_id = ?",
                (case_id,),
            ).fetchone()
        if not row:
            return None
        bundle = CaseBundle.model_validate_json(row["payload_json"])
        bundle.stale = bool(row["stale"])
        return bundle

    def mark_bundle_stale(self, case_id: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE case_bundles SET stale = 1 WHERE case_id = ?",
                (case_id,),
            )
            conn.commit()

    def refresh_bundle(self, case_id: str) -> CaseBundle:
        case = self.get_case(case_id)
        if not case:
            raise KeyError(f"Case '{case_id}' not found.")
        proposal = self.get_proposal(case.proposal_id)
        artifacts = self.list_artifacts(case_id)
        bundle = generate_case_ai_data(case, proposal, artifacts)
        self.save_bundle(bundle)
        return bundle

    def add_artifact(
        self,
        *,
        case_id: str,
        artifact_type: str,
        title: str,
        content: str,
        added_by: str,
    ) -> CaseArtifact:
        if not self.get_case(case_id):
            raise KeyError(f"Case '{case_id}' not found.")
        artifact = CaseArtifact(
            artifact_id=f"art_{uuid.uuid4().hex[:8]}",
            case_id=case_id,
            artifact_type=artifact_type,  # type: ignore[arg-type]
            title=title.strip(),
            content=content.strip(),
            added_by=added_by.strip() or "Duty Officer",
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO case_artifacts (artifact_id, case_id, created_at, payload_json)
                VALUES (?, ?, ?, ?)
                """,
                (artifact.artifact_id, case_id, artifact.created_at, artifact.model_dump_json()),
            )
            conn.commit()
        # Mark bundle stale so the officer sees "Case data has changed" dot until refreshed
        self.mark_bundle_stale(case_id)
        return artifact

    def list_artifacts(self, case_id: str) -> list[CaseArtifact]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT payload_json FROM case_artifacts WHERE case_id = ? ORDER BY created_at ASC",
                (case_id,),
            ).fetchall()
        return [CaseArtifact.model_validate_json(r["payload_json"]) for r in rows]

    def save_copilot_feedback(
        self,
        *,
        case_id: str,
        query_id: str,
        query_fingerprint: str,
        rating: str,
        comment: str = "",
    ) -> str:
        fb_id = f"fb_{uuid.uuid4().hex[:8]}"
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO copilot_feedback
                (feedback_id, case_id, query_id, query_fingerprint, rating, comment, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (fb_id, case_id, query_id, query_fingerprint, rating, comment.strip(), now_iso),
            )
            conn.commit()
        return fb_id

    def list_cases(self) -> list[CreatedCase]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT payload_json FROM cases ORDER BY created_at DESC"
            ).fetchall()
        return [CreatedCase.model_validate_json(r["payload_json"]) for r in rows]

    def get_case(self, case_id: str) -> CreatedCase | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload_json FROM cases WHERE case_id = ?",
                (case_id,),
            ).fetchone()
        if not row:
            return None
        return CreatedCase.model_validate_json(row["payload_json"])

    def compute_metrics(self) -> dict[str, object]:
        with self._connect() as conn:
            prop_rows = conn.execute(
                "SELECT readable FROM proposals"
            ).fetchall()
            case_rows = conn.execute(
                """
                SELECT final_outcome, review_duration_sec, total_recommendations,
                       accepted_recommendations, modified_recommendations, payload_json
                FROM cases
                """
            ).fetchall()

        total_proposals = len(prop_rows)
        unreadable_count = sum(1 for r in prop_rows if r["readable"] == 0)
        total_cases = len(case_rows)

        avg_time_sec = (
            round(
                sum(r["review_duration_sec"] for r in case_rows) / total_cases,
                1,
            )
            if total_cases
            else 0.0
        )

        sum_total_recs = sum(r["total_recommendations"] for r in case_rows)
        sum_accepted_recs = sum(r["accepted_recommendations"] for r in case_rows)
        sum_modified_recs = sum(r["modified_recommendations"] for r in case_rows)

        outcome_dist: dict[str, int] = {}
        sec_total = 0
        sec_modified = 0
        for r in case_rows:
            outcome = r["final_outcome"]
            outcome_dist[outcome] = outcome_dist.get(outcome, 0) + 1
            parsed = json.loads(r["payload_json"])
            accepted_secs = parsed.get("accepted_legal_sections", [])
            excluded_secs = [
                e for e in parsed.get("excluded_items", []) if e.get("category") == "Legal Section"
            ]
            sec_total += len(accepted_secs) + len(excluded_secs)
            sec_modified += sum(
                1 for s in accepted_secs if s.get("status") in {"edited", "rejected"}
            ) + len(excluded_secs)

        return {
            "total_proposals": total_proposals,
            "total_cases_created": total_cases,
            "completion_rate_pct": round((total_cases / total_proposals) * 100, 1)
            if total_proposals
            else 0.0,
            "avg_case_creation_sec": avg_time_sec,
            "ai_acceptance_rate_pct": round((sum_accepted_recs / sum_total_recs) * 100, 1)
            if sum_total_recs
            else 0.0,
            "manual_correction_rate_pct": round((sum_modified_recs / sum_total_recs) * 100, 1)
            if sum_total_recs
            else 0.0,
            "legal_section_modification_rate_pct": round((sec_modified / sec_total) * 100, 1)
            if sec_total
            else 0.0,
            "failed_or_unreadable_rate_pct": round((unreadable_count / total_proposals) * 100, 1)
            if total_proposals
            else 0.0,
            "outcome_distribution": outcome_dist,
        }
