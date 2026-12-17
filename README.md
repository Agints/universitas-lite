# Universitas Lite

**Open-Standards Sovereign LMS Core (Apache 2.0)** by GESHA LLC (d/b/a [Agints.com](https://agints.com)).

Universitas Lite is a lightweight, self-hostable Learning Management System core built strictly on open learning standards — **IMS QTI 3.0**, **xAPI 1.0.3 / SCORM**, and **LTI 1.3** — packaged in a rootless **Red Hat UBI 9** container with zero proprietary vendor lock-in.

---

## Core Capabilities

- **Course & Module Player:** Clean 5-plane single-sheet learner workspace (`Manrope` / `Source Sans 3`) with live right-rail progression tracking and synthetic public-sector safety & onboarding courses.
- **IMS QTI 3.0 XML Engine:** Deterministic `<qti-assessment-test>` / `<qti-assessment-item>` XML exporter and XXE-safe XML importer (`qti.py`).
- **xAPI 1.0.3 / SCORM Ledger:** Automatic xAPI statement logging for module completions and quiz submissions, plus JSON export and SCORM CMI metadata recording.
- **LTI 1.3 OIDC & JWKS Discovery:** Standard OIDC tool configuration (`/api/lti/config`) and RFC 7517 RSA-2048 public keyset (`/.well-known/jwks.json`).
- **Sovereign Container Baseline:** Rootless Red Hat UBI 9 (`registry.access.redhat.com/ubi9/python-311`, `USER 10001`), SQLite local runtime, and PostgreSQL 16+ reference schema (`schema.postgres.sql`).

---

## Quick Start

### 1. Run Locally (Python 3.11+)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn server:app --host 0.0.0.0 --port 8000
```

Open `http://localhost:8000` in your browser.

### 2. Run with Docker Compose (Rootless Red Hat UBI 9)

```bash
docker compose up --build
```

The container runs as non-root `USER 10001` with `no-new-privileges:true` and exposes `http://localhost:8000`.

### 3. Run Automated Tests

```bash
pip install -r requirements-dev.txt
pytest -v
```

### 4. Generate a CycloneDX SBOM

Generate a Python dependency SBOM (`sbom.cdx.json`) for supply-chain or air-gapped review:

```bash
pip install cyclonedx-bom
cyclonedx-py requirements requirements.txt --output-format JSON -o sbom.cdx.json
```

Or generate a full container image SBOM with Syft:

```bash
syft universitas-lite:1.0.0 -o cyclonedx-json=sbom.cdx.json
```

---

## API Overview

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Service health and active open-standards manifest |
| `GET` | `/api/courses` | List available courses |
| `GET` | `/api/courses/{course_id}` | Course detail, modules, and QTI 3.0 quiz items |
| `POST` | `/api/courses/{course_id}/modules/{module_id}/complete` | Mark module complete and record xAPI statement |
| `POST` | `/api/courses/{course_id}/quiz/submit` | Grade QTI 3.0 quiz answers and log xAPI `passed`/`failed` statement |
| `GET` | `/api/courses/{course_id}/qti/export` | Export deterministic IMS QTI 3.0 XML bundle |
| `POST` | `/api/courses/{course_id}/qti/import` | Parse (XXE-safe) and import a QTI 3.0 `<qti-assessment-item>` |
| `GET` | `/api/xapi/statements` | Query and export logged xAPI / SCORM statements as JSON |
| `POST` | `/api/xapi/statements` | Ingest an xAPI or SCORM completion statement |
| `GET` | `/.well-known/jwks.json` | LTI 1.3 RFC 7517 RSA-2048 public JWKS |
| `GET` | `/api/lti/config` | LTI 1.3 OIDC tool configuration discovery document |

---

## Universitas Lite (Apache 2.0) vs. Universitas Enterprise Sovereign Edition

| Capability | Universitas Lite (Apache 2.0) | Universitas Enterprise Sovereign Edition |
| :--- | :---: | :---: |
| Course & Module Player (5-Plane Single-Sheet UI) | Included | Included |
| IMS QTI 3.0 XML Parser & Deterministic Exporter | Included | Included |
| xAPI 1.0.3 / SCORM Completion Ledger & JSON Export | Included | Included |
| LTI 1.3 OIDC Configuration & JWKS Discovery | Included | Included |
| Rootless Red Hat UBI 9 Container & PostgreSQL Schema | Included | Included |
| Adaptive Confidence & Mastery Engine | — | Enterprise |
| Bilingual Psychometric Item-Fairness Diagnostics | — | Enterprise |
| Multi-Model Courseware Quality Triage | — | Enterprise |
| CAC / PIV / Entra ID SAML + SCIM Enterprise RBAC | — | Enterprise |
| Autonomous Self-Healing Flywheel & 24/7/365 Dual-Region Failover | — | Enterprise |

For enterprise government or defense sovereign deployments, contact **info@agints.com** or visit [agints.com](https://agints.com).

---

## Security & License

- **Security Policy:** See [SECURITY.md](SECURITY.md) and [https://agints.com/security/](https://agints.com/security/) (OWASP ASVS Level 2 baseline).
- **License:** [Apache License 2.0](LICENSE) &copy; 2026 GESHA LLC (d/b/a Agints.com).
