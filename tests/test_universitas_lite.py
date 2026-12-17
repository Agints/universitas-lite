"""Automated smoke tests for Universitas Lite Open-Standards LMS Core."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from server import create_app


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    app = create_app(db_path=tmp_path / "test_universitas_lite.db")
    return TestClient(app)


def test_health_endpoint(client: TestClient) -> None:
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["service"] == "universitas-lite"
    assert body["license"] == "Apache-2.0"
    assert "IMS QTI 3.0" in body["standards"]


def test_course_player_api_and_module_completion(client: TestClient) -> None:
    list_res = client.get("/api/courses")
    assert list_res.status_code == 200
    courses = list_res.json()["courses"]
    assert len(courses) >= 2

    course_id = courses[0]["id"]
    detail_res = client.get(f"/api/courses/{course_id}")
    assert detail_res.status_code == 200
    course = detail_res.json()
    assert len(course["modules"]) >= 3
    assert len(course["quiz_items"]) >= 3

    module_id = course["modules"][0]["id"]
    comp_res = client.post(
        f"/api/courses/{course_id}/modules/{module_id}/complete",
        json={"actor_name": "Jordan Lee", "actor_email": "jordan.lee@example.gov"},
    )
    assert comp_res.status_code == 200
    comp_body = comp_res.json()
    assert comp_body["status"] == "completed"
    assert comp_body["statement"]["verb"]["display"]["en-US"] == "completed"
    assert comp_body["statement"]["actor"]["mbox"] == "mailto:jordan.lee@example.gov"


def test_quiz_submission_scores_and_logs_xapi(client: TestClient) -> None:
    course = client.get("/api/courses/pub-safety-101").json()
    answers = {item["qti_identifier"]: item["correct_choice_id"] for item in course["quiz_items"]}

    res = client.post(
        "/api/courses/pub-safety-101/quiz/submit",
        json={
            "actor_name": "Jordan Lee",
            "actor_email": "jordan.lee@example.gov",
            "answers": answers,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["passed"] is True
    assert body["score_scaled"] == 1.0
    assert body["statement"]["verb"]["display"]["en-US"] == "passed"


def test_qti3_xml_export_deterministic_and_import_roundtrip(client: TestClient) -> None:
    exp1 = client.get("/api/courses/pub-safety-101/qti/export")
    exp2 = client.get("/api/courses/pub-safety-101/qti/export")
    assert exp1.status_code == 200
    assert "xml" in exp1.headers["content-type"]
    assert exp1.text == exp2.text

    root = ET.fromstring(exp1.text)
    assert root.tag.endswith("qti-assessment-test")
    assert "imsqtiasi_v3p0" in root.tag

    sample_item_xml = """<?xml version="1.0" encoding="UTF-8"?>
<qti-assessment-item xmlns="http://www.imsglobal.org/xsd/imsqtiasi_v3p0"
  identifier="QTI_TEST_IMPORT_99" title="Evacuation Assembly Distance" adaptive="false" time-dependent="false">
  <qti-response-declaration identifier="RESPONSE" cardinality="single" base-type="identifier">
    <qti-correct-response><qti-value>B</qti-value></qti-correct-response>
  </qti-response-declaration>
  <qti-outcome-declaration identifier="MAXSCORE" cardinality="single" base-type="float">
    <qti-default-value><qti-value>1.0</qti-value></qti-default-value>
  </qti-outcome-declaration>
  <qti-item-body>
    <qti-choice-interaction response-identifier="RESPONSE" shuffle="false" max-choices="1">
      <qti-prompt>How far from the building perimeter should staff assemble during evacuation?</qti-prompt>
      <qti-simple-choice identifier="A">10 feet</qti-simple-choice>
      <qti-simple-choice identifier="B">At least 100 feet</qti-simple-choice>
    </qti-choice-interaction>
  </qti-item-body>
</qti-assessment-item>"""

    imp_res = client.post(
        "/api/courses/pub-safety-101/qti/import",
        json={"xml": sample_item_xml},
    )
    assert imp_res.status_code == 200
    assert imp_res.json()["item"]["qti_identifier"] == "QTI_TEST_IMPORT_99"

    # Reject XXE DOCTYPE payloads
    xxe_payload = """<?xml version="1.0"?>
<!DOCTYPE foo [ <!ENTITY xxe SYSTEM "file:///etc/passwd"> ]>
<qti-assessment-item identifier="BAD" title="Bad"><qti-prompt>&xxe;</qti-prompt></qti-assessment-item>"""
    bad_res = client.post(
        "/api/courses/pub-safety-101/qti/import",
        json={"xml": xxe_payload},
    )
    assert bad_res.status_code == 422


def test_xapi_statement_logger_and_json_export(client: TestClient) -> None:
    post_res = client.post(
        "/api/xapi/statements",
        json={
            "course_id": "civic-onboarding-101",
            "actor_name": "Taylor Chen",
            "actor_email": "taylor.chen@example.gov",
            "verb_id": "http://adlnet.gov/expapi/verbs/completed",
            "verb_display": "completed",
            "object_id": "https://universitas.agints.com/courses/civic-onboarding-101/scorm-sco-1",
            "object_name": "Records Retention SCORM Module",
            "completion": True,
            "success": True,
            "score_scaled": 0.92,
            "standard_source": "scorm-2004",
            "scorm_cmi": {"cmi.completion_status": "completed", "cmi.score.scaled": 0.92},
        },
    )
    assert post_res.status_code == 200
    stmt_id = post_res.json()["id"]

    list_res = client.get("/api/xapi/statements", params={"course_id": "civic-onboarding-101"})
    assert list_res.status_code == 200
    body = list_res.json()
    assert body["count"] >= 1
    ids = [s["id"] for s in body["statements"]]
    assert stmt_id in ids


def test_lti_jwks_and_oidc_discovery(client: TestClient) -> None:
    jwks_res = client.get("/.well-known/jwks.json")
    assert jwks_res.status_code == 200
    jwks = jwks_res.json()
    assert "keys" in jwks and len(jwks["keys"]) == 1
    key = jwks["keys"][0]
    assert key["kty"] == "RSA"
    assert key["alg"] == "RS256"
    assert key["use"] == "sig"
    assert "n" in key and "e" in key
    assert "d" not in key  # private exponent must never be exposed

    cfg_res = client.get("/api/lti/config")
    assert cfg_res.status_code == 200
    cfg = cfg_res.json()
    assert cfg["lti_version"] == "1.3.0"
    assert cfg["jwks_uri"].endswith("/.well-known/jwks.json")
    assert cfg["active_kid"] == key["kid"]


def test_web_ui_served(client: TestClient) -> None:
    res = client.get("/")
    assert res.status_code == 200
    assert "Universitas Lite" in res.text
