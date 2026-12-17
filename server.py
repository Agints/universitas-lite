"""Universitas Lite — Open-Standards Sovereign LMS Core (FastAPI)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from db import UniversitasDB
from lti import LTIKeyStore
from qti import export_course_qti3_xml, parse_qti3_item_xml

APP_VERSION = "1.0.0"
WEB_DIR = Path(__file__).resolve().parent / "web"


class ModuleCompleteRequest(BaseModel):
    actor_name: str = Field(default="Public Sector Learner", min_length=1, max_length=120)
    actor_email: str = Field(default="learner@example.gov", min_length=3, max_length=180)


class QuizSubmitRequest(BaseModel):
    actor_name: str = Field(default="Public Sector Learner", min_length=1, max_length=120)
    actor_email: str = Field(default="learner@example.gov", min_length=3, max_length=180)
    answers: dict[str, str] = Field(default_factory=dict)


class QTIImportRequest(BaseModel):
    xml: str = Field(..., min_length=20)


class XAPIStatementRequest(BaseModel):
    course_id: str | None = None
    actor_name: str = Field(..., min_length=1, max_length=120)
    actor_email: str = Field(..., min_length=3, max_length=180)
    verb_id: str = Field(default="http://adlnet.gov/expapi/verbs/completed")
    verb_display: str = Field(default="completed", min_length=1, max_length=60)
    object_id: str = Field(..., min_length=3, max_length=300)
    object_name: str = Field(..., min_length=1, max_length=200)
    completion: bool = True
    success: bool | None = None
    score_scaled: float | None = Field(default=None, ge=0.0, le=1.0)
    standard_source: str = Field(default="xapi", pattern="^(xapi|scorm-1.2|scorm-2004)$")
    scorm_cmi: dict[str, Any] | None = None


def create_app(db_path: str | Path | None = None) -> FastAPI:
    app = FastAPI(
        title="Universitas Lite",
        version=APP_VERSION,
        description="Open-standards sovereign LMS core (IMS QTI 3.0, xAPI/SCORM, LTI 1.3).",
    )
    store = UniversitasDB(db_path=db_path)
    lti_keys = LTIKeyStore()

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "universitas-lite",
            "version": APP_VERSION,
            "license": "Apache-2.0",
            "standards": ["IMS QTI 3.0", "xAPI 1.0.3", "SCORM", "LTI 1.3"],
        }

    @app.get("/api/courses")
    def list_courses() -> dict[str, Any]:
        return {"courses": store.list_courses()}

    @app.get("/api/courses/{course_id}")
    def get_course(course_id: str) -> dict[str, Any]:
        course = store.get_course(course_id)
        if not course:
            raise HTTPException(status_code=404, detail="Course not found.")
        return course

    @app.post("/api/courses/{course_id}/modules/{module_id}/complete")
    def complete_module(
        course_id: str,
        module_id: str,
        payload: ModuleCompleteRequest,
    ) -> dict[str, Any]:
        module = store.get_module(course_id, module_id)
        if not module:
            raise HTTPException(status_code=404, detail="Module not found.")

        statement = store.record_xapi_statement(
            course_id=course_id,
            actor_name=payload.actor_name,
            actor_email=payload.actor_email,
            verb_id="http://adlnet.gov/expapi/verbs/completed",
            verb_display="completed",
            object_id=f"https://universitas.agints.com/courses/{course_id}/modules/{module_id}",
            object_name=module["title"],
            completion=True,
            success=True,
            standard_source="xapi",
            scorm_cmi={"cmi.completion_status": "completed", "cmi.success_status": "passed"},
        )
        return {"status": "completed", "module_id": module_id, "statement": statement}

    @app.post("/api/courses/{course_id}/quiz/submit")
    def submit_quiz(course_id: str, payload: QuizSubmitRequest) -> dict[str, Any]:
        course = store.get_course(course_id)
        if not course:
            raise HTTPException(status_code=404, detail="Course not found.")
        items = course["quiz_items"]
        if not items:
            raise HTTPException(status_code=400, detail="Course has no quiz items.")

        earned = 0.0
        possible = 0.0
        results: list[dict[str, Any]] = []
        for item in items:
            max_score = float(item["max_score"])
            possible += max_score
            selected = payload.answers.get(item["qti_identifier"], "")
            is_correct = selected == item["correct_choice_id"]
            if is_correct:
                earned += max_score
            results.append(
                {
                    "qti_identifier": item["qti_identifier"],
                    "selected_choice_id": selected,
                    "correct_choice_id": item["correct_choice_id"],
                    "correct": is_correct,
                }
            )

        scaled = (earned / possible) if possible > 0 else 0.0
        passed = scaled >= 0.7
        verb_id = (
            "http://adlnet.gov/expapi/verbs/passed"
            if passed
            else "http://adlnet.gov/expapi/verbs/failed"
        )
        verb_display = "passed" if passed else "failed"

        statement = store.record_xapi_statement(
            course_id=course_id,
            actor_name=payload.actor_name,
            actor_email=payload.actor_email,
            verb_id=verb_id,
            verb_display=verb_display,
            object_id=f"https://universitas.agints.com/courses/{course_id}/assessment",
            object_name=f"{course['title']} — QTI 3.0 Assessment",
            completion=True,
            success=passed,
            score_scaled=scaled,
            standard_source="xapi",
            scorm_cmi={
                "cmi.completion_status": "completed",
                "cmi.success_status": "passed" if passed else "failed",
                "cmi.score.scaled": round(scaled, 4),
            },
        )
        return {
            "course_id": course_id,
            "earned_score": earned,
            "max_score": possible,
            "score_scaled": round(scaled, 4),
            "passed": passed,
            "results": results,
            "statement": statement,
        }

    @app.get("/api/courses/{course_id}/qti/export")
    def export_qti(course_id: str) -> Response:
        course = store.get_course(course_id)
        if not course:
            raise HTTPException(status_code=404, detail="Course not found.")
        xml_payload = export_course_qti3_xml(course)
        return Response(
            content=xml_payload,
            media_type="application/xml",
            headers={
                "Content-Disposition": f'attachment; filename="{course["code"].lower()}-qti3.xml"'
            },
        )

    @app.post("/api/courses/{course_id}/qti/import")
    def import_qti(course_id: str, payload: QTIImportRequest) -> dict[str, Any]:
        course = store.get_course(course_id)
        if not course:
            raise HTTPException(status_code=404, detail="Course not found.")
        try:
            parsed = parse_qti3_item_xml(payload.xml)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        saved = store.upsert_quiz_item(
            course_id=course_id,
            qti_identifier=parsed["qti_identifier"],
            title=parsed["title"],
            prompt=parsed["prompt"],
            choices=parsed["choices"],
            correct_choice_id=parsed["correct_choice_id"],
            max_score=parsed["max_score"],
        )
        return {"status": "imported", "item": saved}

    @app.get("/api/xapi/statements")
    def get_xapi_statements(
        course_id: str | None = Query(default=None),
        actor_email: str | None = Query(default=None),
        limit: int = Query(default=100, ge=1, le=500),
    ) -> dict[str, Any]:
        statements = store.list_xapi_statements(
            course_id=course_id,
            actor_email=actor_email,
            limit=limit,
        )
        return {"count": len(statements), "statements": statements}

    @app.post("/api/xapi/statements")
    def post_xapi_statement(payload: XAPIStatementRequest) -> dict[str, Any]:
        statement = store.record_xapi_statement(
            course_id=payload.course_id,
            actor_name=payload.actor_name,
            actor_email=payload.actor_email,
            verb_id=payload.verb_id,
            verb_display=payload.verb_display,
            object_id=payload.object_id,
            object_name=payload.object_name,
            completion=payload.completion,
            success=payload.success,
            score_scaled=payload.score_scaled,
            standard_source=payload.standard_source,
            scorm_cmi=payload.scorm_cmi,
        )
        return {"id": statement["id"], "statement": statement}

    @app.get("/.well-known/jwks.json")
    def jwks() -> dict[str, Any]:
        return lti_keys.jwks()

    @app.get("/api/lti/config")
    def lti_config(request: Request) -> dict[str, Any]:
        origin = str(request.base_url).rstrip("/")
        return lti_keys.oidc_configuration(base_url=origin)

    if WEB_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")

        @app.get("/", include_in_schema=False)
        def serve_index() -> FileResponse:
            return FileResponse(WEB_DIR / "index.html")

    return app


app = create_app()
