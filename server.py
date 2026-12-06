"""Complaint-to-Case Creation Starlette ASGI server serving the REST API and interactive UI."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from dotenv import load_dotenv
from pydantic import ValidationError
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from engine import (
    ALL_BUCKETS,
    ALL_OUTCOMES,
    LAW_RELEASES,
    SAMPLE_COMPLAINTS,
    CaseApprovalPayload,
    CopilotFeedbackPayload,
    CopilotQueryRequest,
    analyze_complaint,
    answer_copilot_question,
    parse_uploaded_complaint,
)
from engine.bns_catalog import BNS_CATALOG
from storage import CaseIntakeStore

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"


def _resolve_db_path() -> Path:
    custom = os.getenv("CASE_DB_PATH", "").strip()
    if custom:
        return Path(custom)
    if os.getenv("VERCEL") or os.getenv("AWS_LAMBDA_FUNCTION_NAME"):
        return Path(tempfile.gettempdir()) / "case_intake.db"
    local_dir = BASE_DIR / "data"
    try:
        local_dir.mkdir(parents=True, exist_ok=True)
        return local_dir / "case_intake.db"
    except OSError:
        return Path(tempfile.gettempdir()) / "case_intake.db"


DB_PATH = _resolve_db_path()

# Load .env from the standalone project root if present
load_dotenv(BASE_DIR / ".env", override=False)


def create_app(db_path: str | Path = DB_PATH) -> Starlette:
    store = CaseIntakeStore(db_path)

    async def index(request: Request) -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    async def health(request: Request) -> JSONResponse:
        groq_configured = bool(
            os.getenv("GROQ_API_KEY", "").strip()
            and not os.getenv("GROQ_API_KEY", "").strip().startswith("gsk_your_")
        )
        return JSONResponse(
            {
                "status": "ok",
                "product": "Complaint-to-Case Creation",
                "groq_available": groq_configured,
                "outcomes_count": len(ALL_OUTCOMES),
                "bns_rules_count": len(BNS_CATALOG),
            }
        )

    async def get_samples(request: Request) -> JSONResponse:
        return JSONResponse(
            {
                "samples": SAMPLE_COMPLAINTS,
                "outcomes": ALL_OUTCOMES,
                "buckets": ALL_BUCKETS,
                "bns_catalog": [
                    {
                        "section_code": r.section_code,
                        "act": r.act,
                        "title": r.title,
                        "punishment": r.punishment,
                        "cognizable": r.cognizable,
                        "bailable": r.bailable,
                        "triable_by": r.triable_by,
                        "ingredients": list(r.ingredients),
                    }
                    for r in BNS_CATALOG
                ],
            }
        )

    async def create_proposal(request: Request) -> JSONResponse:
        content_type = request.headers.get("content-type", "")
        raw_text = ""
        intake_mode = "new_complaint"
        explicit_format = None
        existing_fir = ""
        filename = ""
        file_bytes: bytes | None = None
        use_llm = True

        if "multipart/form-data" in content_type:
            form = await request.form()
            raw_text = str(form.get("raw_text", "") or "")
            intake_mode = str(form.get("intake_mode", "new_complaint") or "new_complaint")
            explicit_format = str(form.get("source_format", "") or "") or None
            existing_fir = str(form.get("existing_fir_number", "") or "")
            use_llm = str(form.get("use_llm", "true")).lower() != "false"
            upload = form.get("file")
            if upload is not None and hasattr(upload, "read"):
                filename = getattr(upload, "filename", "") or ""
                file_bytes = await upload.read()
        else:
            body = await request.json()
            raw_text = str(body.get("raw_text", "") or "")
            intake_mode = str(body.get("intake_mode", "new_complaint") or "new_complaint")
            explicit_format = body.get("source_format")
            existing_fir = str(body.get("existing_fir_number", "") or "")
            use_llm = bool(body.get("use_llm", True))

        if intake_mode not in {"new_complaint", "fir_already_registered"}:
            return JSONResponse({"error": "Invalid intake_mode"}, status_code=400)

        parsed_text, source_format, quality = parse_uploaded_complaint(
            raw_text=raw_text,
            file_bytes=file_bytes,
            filename=filename,
            explicit_format=explicit_format,
        )

        if not parsed_text and not file_bytes:
            return JSONResponse(
                {"error": "Please provide complaint text or upload a complaint document."},
                status_code=400,
            )

        proposal = analyze_complaint(
            raw_text=parsed_text,
            intake_mode=intake_mode,  # type: ignore[arg-type]
            source_format=source_format,
            original_filename=filename,
            existing_fir_number=existing_fir,
            quality=quality,
            use_llm=use_llm,
        )
        store.save_proposal(proposal)
        return JSONResponse(proposal.model_dump(), status_code=201)

    async def get_proposal(request: Request) -> JSONResponse:
        proposal_id = request.path_params["proposal_id"]
        proposal = store.get_proposal(proposal_id)
        if not proposal:
            return JSONResponse({"error": "Proposal not found"}, status_code=404)
        return JSONResponse(proposal.model_dump())

    async def create_case(request: Request) -> JSONResponse:
        try:
            body = await request.json()
            payload = CaseApprovalPayload.model_validate(body)
        except ValidationError as exc:
            return JSONResponse({"error": exc.errors()}, status_code=422)

        try:
            created = store.create_case_from_approval(payload)
        except KeyError as exc:
            return JSONResponse({"error": str(exc)}, status_code=404)

        return JSONResponse(created.model_dump(), status_code=201)

    async def list_cases(request: Request) -> JSONResponse:
        cases = store.list_cases()
        return JSONResponse({"cases": [c.model_dump() for c in cases]})

    async def get_case(request: Request) -> JSONResponse:
        case_id = request.path_params["case_id"]
        case = store.get_case(case_id)
        if not case:
            return JSONResponse({"error": "Case not found"}, status_code=404)
        data = case.model_dump()
        proposal = store.get_proposal(case.proposal_id)
        if proposal:
            data["source_document"] = {
                "raw_text": proposal.raw_text,
                "source_format": proposal.source_format,
                "original_filename": proposal.original_filename,
            }
        bundle = store.get_bundle(case_id) or store.refresh_bundle(case_id)
        artifacts = store.list_artifacts(case_id)
        data["bundle"] = bundle.model_dump()
        data["artifacts"] = [a.model_dump() for a in artifacts]
        return JSONResponse(data)

    async def get_law_releases(request: Request) -> JSONResponse:
        return JSONResponse(
            {
                "releases": [
                    {
                        "id": rid,
                        "label": rel["label"],
                        "edition": rel["edition"],
                        "sections_count": len(rel["provisions"]),  # type: ignore[arg-type]
                    }
                    for rid, rel in LAW_RELEASES.items()
                ]
            }
        )

    async def add_case_artifact(request: Request) -> JSONResponse:
        case_id = request.path_params["case_id"]
        body = await request.json()
        artifact_type = str(body.get("artifact_type", "Evidence Note"))
        title = str(body.get("title", "")).strip()
        content = str(body.get("content", "")).strip()
        added_by = str(body.get("added_by", "Duty Officer")).strip()
        if not title or not content:
            return JSONResponse({"error": "Artifact title and content are required."}, status_code=400)
        try:
            artifact = store.add_artifact(
                case_id=case_id,
                artifact_type=artifact_type,
                title=title,
                content=content,
                added_by=added_by,
            )
        except KeyError as exc:
            return JSONResponse({"error": str(exc)}, status_code=404)
        bundle = store.get_bundle(case_id)
        return JSONResponse(
            {"artifact": artifact.model_dump(), "bundle_stale": bundle.stale if bundle else True},
            status_code=201,
        )

    async def refresh_case_bundle(request: Request) -> JSONResponse:
        case_id = request.path_params["case_id"]
        try:
            bundle = store.refresh_bundle(case_id)
        except KeyError as exc:
            return JSONResponse({"error": str(exc)}, status_code=404)
        return JSONResponse(bundle.model_dump())

    async def query_copilot(request: Request) -> JSONResponse:
        case_id = request.path_params["case_id"]
        case = store.get_case(case_id)
        if not case:
            return JSONResponse({"error": "Case not found"}, status_code=404)
        try:
            body = await request.json()
            req = CopilotQueryRequest.model_validate(body)
        except ValidationError as exc:
            return JSONResponse({"error": exc.errors()}, status_code=422)

        proposal = store.get_proposal(case.proposal_id)
        bundle = store.get_bundle(case_id) or store.refresh_bundle(case_id)
        artifacts = store.list_artifacts(case_id)
        resp = answer_copilot_question(
            case=case,
            proposal=proposal,
            bundle=bundle,
            artifacts=artifacts,
            req=req,
        )
        return JSONResponse(resp.model_dump())

    async def copilot_feedback(request: Request) -> JSONResponse:
        case_id = request.path_params["case_id"]
        if not store.get_case(case_id):
            return JSONResponse({"error": "Case not found"}, status_code=404)
        try:
            body = await request.json()
            fb = CopilotFeedbackPayload.model_validate(body)
        except ValidationError as exc:
            return JSONResponse({"error": exc.errors()}, status_code=422)
        import hashlib

        fb_id = store.save_copilot_feedback(
            case_id=case_id,
            query_id=fb.query_id,
            query_fingerprint=hashlib.sha256(fb.query_id.encode("utf-8")).hexdigest()[:16],
            rating=fb.rating,
            comment=fb.comment,
        )
        return JSONResponse({"status": "recorded", "feedback_id": fb_id}, status_code=201)

    async def get_metrics(request: Request) -> JSONResponse:
        return JSONResponse(store.compute_metrics())

    routes = [
        Route("/", index, methods=["GET"]),
        Route("/health", health, methods=["GET"]),
        Route("/api/samples", get_samples, methods=["GET"]),
        Route("/api/law-releases", get_law_releases, methods=["GET"]),
        Route("/api/proposals", create_proposal, methods=["POST"]),
        Route("/api/proposals/{proposal_id}", get_proposal, methods=["GET"]),
        Route("/api/cases", create_case, methods=["POST"]),
        Route("/api/cases", list_cases, methods=["GET"]),
        Route("/api/cases/{case_id}", get_case, methods=["GET"]),
        Route("/api/cases/{case_id}/artifacts", add_case_artifact, methods=["POST"]),
        Route("/api/cases/{case_id}/refresh-bundle", refresh_case_bundle, methods=["POST"]),
        Route("/api/cases/{case_id}/copilot", query_copilot, methods=["POST"]),
        Route("/api/cases/{case_id}/copilot/feedback", copilot_feedback, methods=["POST"]),
        Route("/api/metrics", get_metrics, methods=["GET"]),
        Mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static"),
    ]
    return Starlette(routes=routes)


app = create_app()

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8010)
