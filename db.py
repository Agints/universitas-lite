"""SQLite storage layer for Universitas Lite (mirrors schema.postgres.sql)."""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_DB_PATH = os.environ.get("UNIVERSITAS_DB_PATH", "universitas_lite.db")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class UniversitasDB:
    """Lightweight relational store for courses, modules, QTI 3.0 items, and xAPI statements."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = str(db_path or DEFAULT_DB_PATH)
        self._init_schema()
        self._seed_default_courses()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS courses (
                    id              TEXT PRIMARY KEY,
                    code            TEXT NOT NULL UNIQUE,
                    title           TEXT NOT NULL,
                    category        TEXT NOT NULL,
                    summary         TEXT NOT NULL,
                    estimated_mins  INTEGER NOT NULL DEFAULT 30,
                    created_at      TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS modules (
                    id              TEXT PRIMARY KEY,
                    course_id       TEXT NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
                    position        INTEGER NOT NULL,
                    title           TEXT NOT NULL,
                    duration_mins   INTEGER NOT NULL DEFAULT 10,
                    objectives_json TEXT NOT NULL DEFAULT '[]',
                    body_markdown   TEXT NOT NULL,
                    UNIQUE (course_id, position)
                );

                CREATE TABLE IF NOT EXISTS quiz_items (
                    id                TEXT PRIMARY KEY,
                    course_id         TEXT NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
                    qti_identifier    TEXT NOT NULL UNIQUE,
                    title             TEXT NOT NULL,
                    prompt            TEXT NOT NULL,
                    choices_json      TEXT NOT NULL,
                    correct_choice_id TEXT NOT NULL,
                    max_score         REAL NOT NULL DEFAULT 1.0,
                    created_at        TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS xapi_statements (
                    id              TEXT PRIMARY KEY,
                    course_id       TEXT REFERENCES courses(id) ON DELETE SET NULL,
                    actor_name      TEXT NOT NULL,
                    actor_mbox      TEXT NOT NULL,
                    verb_id         TEXT NOT NULL,
                    verb_display    TEXT NOT NULL,
                    object_id       TEXT NOT NULL,
                    object_name     TEXT NOT NULL,
                    score_scaled    REAL,
                    completion      INTEGER NOT NULL DEFAULT 0,
                    success         INTEGER,
                    standard_source TEXT NOT NULL DEFAULT 'xapi',
                    statement_json  TEXT NOT NULL,
                    stored_at       TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_xapi_course_stored
                    ON xapi_statements (course_id, stored_at DESC);

                CREATE TABLE IF NOT EXISTS lti_platforms (
                    id              TEXT PRIMARY KEY,
                    issuer          TEXT NOT NULL UNIQUE,
                    client_id       TEXT NOT NULL,
                    auth_login_url  TEXT NOT NULL,
                    auth_token_url  TEXT NOT NULL,
                    keyset_url      TEXT NOT NULL,
                    deployment_id   TEXT NOT NULL,
                    created_at      TEXT NOT NULL
                );
                """
            )

    def _seed_default_courses(self) -> None:
        with self._connect() as conn:
            count = conn.execute("SELECT COUNT(*) FROM courses").fetchone()[0]
            if count > 0:
                return

            now = utc_now_iso()
            courses = [
                (
                    "pub-safety-101",
                    "SAFE-101",
                    "Public-Sector Workplace Safety & Incident Readiness",
                    "Workplace Safety",
                    "Core hazard identification, emergency egress protocols, and personal protective equipment verification for public facilities and field staff.",
                    25,
                    now,
                ),
                (
                    "civic-onboarding-101",
                    "ONBD-101",
                    "Civic Operations & Records Stewardship Onboarding",
                    "Staff Onboarding",
                    "Essential public records retention principles, open-standards digital accessibility, and workstation information hygiene for new personnel.",
                    20,
                    now,
                ),
            ]
            conn.executemany(
                """
                INSERT INTO courses (id, code, title, category, summary, estimated_mins, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                courses,
            )

            modules = [
                (
                    "safe-m1",
                    "pub-safety-101",
                    1,
                    "Hazard Recognition & Near-Miss Reporting",
                    8,
                    json.dumps(
                        [
                            "Distinguish immediate life-safety hazards from routine facility maintenance items.",
                            "Log a complete near-miss report with location, time, and mitigation action.",
                        ]
                    ),
                    (
                        "Effective workplace safety begins with early recognition before an incident occurs. "
                        "Inspect shared corridors, electrical panels, and loading bays for blocked clearances, "
                        "wet surfaces, or damaged insulation.\n\n"
                        "When you observe a non-emergency hazard, isolate the area with standard signage and "
                        "file a near-miss entry within the same shift. Immediate life-safety hazards require "
                        "activating the facility alarm and notifying the on-duty safety coordinator."
                    ),
                ),
                (
                    "safe-m2",
                    "pub-safety-101",
                    2,
                    "Emergency Egress & Assembly Accountability",
                    9,
                    json.dumps(
                        [
                            "Identify primary and secondary evacuation routes for your assigned floor.",
                            "Complete headcount verification at the designated exterior assembly point.",
                        ]
                    ),
                    (
                        "Every staffed building maintains two independent egress paths that remain unlocked "
                        "and unobstructed during all operating hours. Never use elevators during fire or "
                        "structural alarms.\n\n"
                        "Upon exiting, proceed directly to the posted assembly zone at least 100 feet from "
                        "the perimeter. Floor wardens confirm personnel accountability and report any "
                        "unaccounted visitors or staff to arriving responders."
                    ),
                ),
                (
                    "safe-m3",
                    "pub-safety-101",
                    3,
                    "Field Equipment & PPE Compliance",
                    8,
                    json.dumps(
                        [
                            "Match personal protective equipment to the task risk profile.",
                            "Perform pre-shift visual inspection and remove damaged gear from service.",
                        ]
                    ),
                    (
                        "Field personnel must verify high-visibility vests, eye protection, and hearing "
                        "protection before entering active utility or roadway zones. Damaged straps, "
                        "cracked lenses, or expired cartridges disqualify equipment from use.\n\n"
                        "Tag defective gear out of service immediately and request replacement inventory "
                        "through the facility quartermaster log."
                    ),
                ),
                (
                    "onbd-m1",
                    "civic-onboarding-101",
                    1,
                    "Public Records Retention Basics",
                    7,
                    json.dumps(
                        [
                            "Classify official correspondence against published retention schedules.",
                            "Preserve open-format exports so records remain readable without vendor lock-in.",
                        ]
                    ),
                    (
                        "Official work product created in the course of public duties is subject to "
                        "statutory retention schedules. Store finalized records in approved institutional "
                        "repositories rather than personal drives.\n\n"
                        "Use open, documented file formats (UTF-8 JSON, XML, CSV, PDF/A) so archived "
                        "records stay auditable across software migrations."
                    ),
                ),
                (
                    "onbd-m2",
                    "civic-onboarding-101",
                    2,
                    "Open-Standards Digital Accessibility",
                    6,
                    json.dumps(
                        [
                            "Apply semantic headings, sufficient color contrast, and keyboard navigation.",
                            "Provide text alternatives for charts, diagrams, and instructional media.",
                        ]
                    ),
                    (
                        "Public-facing and internal digital tools must remain usable by every employee "
                        "and resident, including people using screen readers or keyboard-only navigation. "
                        "Maintain at least a 4.5:1 text contrast ratio and never rely on color alone "
                        "to convey status.\n\n"
                        "Before publishing training materials or forms, verify logical tab order and "
                        "descriptive link labels."
                    ),
                ),
                (
                    "onbd-m3",
                    "civic-onboarding-101",
                    3,
                    "Workstation Hygiene & Credential Protection",
                    7,
                    json.dumps(
                        [
                            "Lock unattended workstations and store credentials only in approved vaults.",
                            "Report suspicious links or unexpected login prompts immediately.",
                        ]
                    ),
                    (
                        "Protect institutional accounts by using unique passphrases, phishing-resistant "
                        "multi-factor authentication, and automatic screen locks. Never share credentials "
                        "across team members or paste secrets into unverified external tools.\n\n"
                        "If you receive an unexpected authentication prompt, deny the request and notify "
                        "the IT security desk right away."
                    ),
                ),
            ]
            conn.executemany(
                """
                INSERT INTO modules (id, course_id, position, title, duration_mins, objectives_json, body_markdown)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                modules,
            )

            quiz_items = [
                (
                    "qi-safe-1",
                    "pub-safety-101",
                    "QTI_SAFE_101_01",
                    "Near-Miss Reporting Window",
                    "When you identify a non-emergency workplace hazard and isolate the area, when should the near-miss report be logged?",
                    json.dumps(
                        [
                            {"id": "A", "text": "During the annual facility audit"},
                            {"id": "B", "text": "Within the same shift"},
                            {"id": "C", "text": "Only if an injury occurs later"},
                            {"id": "D", "text": "At the end of the fiscal quarter"},
                        ]
                    ),
                    "B",
                    1.0,
                    now,
                ),
                (
                    "qi-safe-2",
                    "pub-safety-101",
                    "QTI_SAFE_101_02",
                    "Emergency Egress Protocol",
                    "Which action is required during a building fire alarm evacuation?",
                    json.dumps(
                        [
                            {"id": "A", "text": "Use the nearest service elevator to exit faster"},
                            {"id": "B", "text": "Wait inside the lobby until instructed"},
                            {"id": "C", "text": "Use posted stairs and check in at the exterior assembly zone"},
                            {"id": "D", "text": "Return to your desk to shut down peripherals first"},
                        ]
                    ),
                    "C",
                    1.0,
                    now,
                ),
                (
                    "qi-safe-3",
                    "pub-safety-101",
                    "QTI_SAFE_101_03",
                    "Damaged PPE Handling",
                    "What is the proper action when pre-shift inspection reveals cracked safety goggles?",
                    json.dumps(
                        [
                            {"id": "A", "text": "Tag the goggles out of service immediately and request a replacement"},
                            {"id": "B", "text": "Use them for low-dust tasks until the end of the week"},
                            {"id": "C", "text": "Repair the frame with electrical tape"},
                            {"id": "D", "text": "Leave them in the shared locker for another shift"},
                        ]
                    ),
                    "A",
                    1.0,
                    now,
                ),
                (
                    "qi-onbd-1",
                    "civic-onboarding-101",
                    "QTI_ONBD_101_01",
                    "Open-Format Archiving",
                    "Why are finalized public records exported in open, documented formats such as UTF-8 JSON, XML, or PDF/A?",
                    json.dumps(
                        [
                            {"id": "A", "text": "To keep records auditable and readable without proprietary vendor lock-in"},
                            {"id": "B", "text": "To bypass institutional retention schedules"},
                            {"id": "C", "text": "To prevent authorized personnel from searching the archive"},
                            {"id": "D", "text": "To store official records on personal devices"},
                        ]
                    ),
                    "A",
                    1.0,
                    now,
                ),
                (
                    "qi-onbd-2",
                    "civic-onboarding-101",
                    "QTI_ONBD_101_02",
                    "Accessible Visual Contrast",
                    "What is the minimum standard text contrast ratio required for accessible digital training content?",
                    json.dumps(
                        [
                            {"id": "A", "text": "2.0:1"},
                            {"id": "B", "text": "3.0:1 for all body copy"},
                            {"id": "C", "text": "4.5:1"},
                            {"id": "D", "text": "Contrast is optional when icons are present"},
                        ]
                    ),
                    "C",
                    1.0,
                    now,
                ),
                (
                    "qi-onbd-3",
                    "civic-onboarding-101",
                    "QTI_ONBD_101_03",
                    "Unexpected MFA Prompt Response",
                    "If you receive an unexpected multi-factor authentication prompt when you did not attempt to sign in, what should you do?",
                    json.dumps(
                        [
                            {"id": "A", "text": "Approve it once to clear the notification"},
                            {"id": "B", "text": "Ignore it and keep using the same password"},
                            {"id": "C", "text": "Deny the prompt and notify the IT security desk immediately"},
                            {"id": "D", "text": "Forward the prompt screenshot to an external email address"},
                        ]
                    ),
                    "C",
                    1.0,
                    now,
                ),
            ]
            conn.executemany(
                """
                INSERT INTO quiz_items (
                    id, course_id, qti_identifier, title, prompt,
                    choices_json, correct_choice_id, max_score, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                quiz_items,
            )

    def list_courses(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    c.*,
                    (SELECT COUNT(*) FROM modules m WHERE m.course_id = c.id) AS module_count,
                    (SELECT COUNT(*) FROM quiz_items q WHERE q.course_id = c.id) AS quiz_item_count
                FROM courses c
                ORDER BY c.code ASC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def get_course(self, course_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM courses WHERE id = ?", (course_id,)).fetchone()
            if not row:
                return None
            course = dict(row)
            mod_rows = conn.execute(
                "SELECT * FROM modules WHERE course_id = ? ORDER BY position ASC",
                (course_id,),
            ).fetchall()
            course["modules"] = [
                {
                    **dict(m),
                    "objectives": json.loads(m["objectives_json"]),
                }
                for m in mod_rows
            ]
            for m in course["modules"]:
                m.pop("objectives_json", None)

            item_rows = conn.execute(
                "SELECT * FROM quiz_items WHERE course_id = ? ORDER BY qti_identifier ASC",
                (course_id,),
            ).fetchall()
            course["quiz_items"] = [
                {
                    "id": i["id"],
                    "course_id": i["course_id"],
                    "qti_identifier": i["qti_identifier"],
                    "title": i["title"],
                    "prompt": i["prompt"],
                    "choices": json.loads(i["choices_json"]),
                    "correct_choice_id": i["correct_choice_id"],
                    "max_score": i["max_score"],
                }
                for i in item_rows
            ]
            return course

    def get_module(self, course_id: str, module_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM modules WHERE course_id = ? AND id = ?",
                (course_id, module_id),
            ).fetchone()
            return dict(row) if row else None

    def upsert_quiz_item(
        self,
        course_id: str,
        qti_identifier: str,
        title: str,
        prompt: str,
        choices: list[dict[str, str]],
        correct_choice_id: str,
        max_score: float = 1.0,
    ) -> dict[str, Any]:
        item_id = f"qi-{uuid.uuid4().hex[:10]}"
        now = utc_now_iso()
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT id FROM quiz_items WHERE qti_identifier = ?",
                (qti_identifier,),
            ).fetchone()
            if existing:
                item_id = existing["id"]
                conn.execute(
                    """
                    UPDATE quiz_items
                    SET course_id = ?, title = ?, prompt = ?, choices_json = ?,
                        correct_choice_id = ?, max_score = ?
                    WHERE id = ?
                    """,
                    (
                        course_id,
                        title,
                        prompt,
                        json.dumps(choices),
                        correct_choice_id,
                        max_score,
                        item_id,
                    ),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO quiz_items (
                        id, course_id, qti_identifier, title, prompt,
                        choices_json, correct_choice_id, max_score, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item_id,
                        course_id,
                        qti_identifier,
                        title,
                        prompt,
                        json.dumps(choices),
                        correct_choice_id,
                        max_score,
                        now,
                    ),
                )
        return {
            "id": item_id,
            "course_id": course_id,
            "qti_identifier": qti_identifier,
            "title": title,
            "prompt": prompt,
            "choices": choices,
            "correct_choice_id": correct_choice_id,
            "max_score": max_score,
        }

    def record_xapi_statement(
        self,
        *,
        course_id: str | None,
        actor_name: str,
        actor_email: str,
        verb_id: str,
        verb_display: str,
        object_id: str,
        object_name: str,
        completion: bool = True,
        success: bool | None = None,
        score_scaled: float | None = None,
        standard_source: str = "xapi",
        scorm_cmi: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        statement_id = str(uuid.uuid4())
        timestamp = utc_now_iso()
        actor_mbox = actor_email if actor_email.startswith("mailto:") else f"mailto:{actor_email}"

        result: dict[str, Any] = {"completion": completion}
        if success is not None:
            result["success"] = success
        if score_scaled is not None:
            result["score"] = {
                "scaled": round(score_scaled, 4),
                "min": 0.0,
                "max": 1.0,
            }

        statement: dict[str, Any] = {
            "id": statement_id,
            "version": "1.0.3",
            "timestamp": timestamp,
            "actor": {
                "objectType": "Agent",
                "name": actor_name,
                "mbox": actor_mbox,
            },
            "verb": {
                "id": verb_id,
                "display": {"en-US": verb_display},
            },
            "object": {
                "objectType": "Activity",
                "id": object_id,
                "definition": {
                    "name": {"en-US": object_name},
                    "type": "http://adlnet.gov/expapi/activities/module",
                },
            },
            "result": result,
            "context": {
                "platform": "Universitas Lite",
                "extensions": {
                    "https://universitas.agints.com/xapi/standard-source": standard_source,
                    **({"https://universitas.agints.com/xapi/scorm-cmi": scorm_cmi} if scorm_cmi else {}),
                },
            },
        }

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO xapi_statements (
                    id, course_id, actor_name, actor_mbox, verb_id, verb_display,
                    object_id, object_name, score_scaled, completion, success,
                    standard_source, statement_json, stored_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    statement_id,
                    course_id,
                    actor_name,
                    actor_mbox,
                    verb_id,
                    verb_display,
                    object_id,
                    object_name,
                    score_scaled,
                    1 if completion else 0,
                    None if success is None else (1 if success else 0),
                    standard_source,
                    json.dumps(statement),
                    timestamp,
                ),
            )
        return statement

    def list_xapi_statements(
        self,
        course_id: str | None = None,
        actor_email: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if course_id:
            clauses.append("course_id = ?")
            params.append(course_id)
        if actor_email:
            mbox = actor_email if actor_email.startswith("mailto:") else f"mailto:{actor_email}"
            clauses.append("actor_mbox = ?")
            params.append(mbox)
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(max(1, min(limit, 500)))

        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT statement_json FROM xapi_statements {where_sql} ORDER BY stored_at DESC LIMIT ?",
                params,
            ).fetchall()
            return [json.loads(r["statement_json"]) for r in rows]
