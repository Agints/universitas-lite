# Security Policy

Universitas Lite is maintained by GESHA LLC (d/b/a [Agints.com](https://agints.com)) and engineered against the **OWASP Application Security Verification Standard (ASVS) Level 2** baseline.

For full security architecture, compliance documentation, and vulnerability disclosure standards, visit:

- **Agints Security Portal:** [https://agints.com/security/](https://agints.com/security/)

## Supported Versions

| Version | Supported |
| :--- | :--- |
| `1.x` (`main`) | Yes |
| `< 1.0` | No |

## Security Controls Built into Universitas Lite

- **Rootless Container Execution:** Official container image builds from Red Hat Universal Base Image 9 (`registry.access.redhat.com/ubi9/python-311`) and executes strictly as non-root `USER 10001`.
- **Safe XML Parsing:** IMS QTI 3.0 XML import explicitly rejects `DOCTYPE` declarations and entity definitions (`<!ENTITY`) prior to parsing to prevent XXE and entity-expansion attacks.
- **Parameterized Queries:** All SQLite and PostgreSQL operations use bound parameters with zero string interpolation.
- **LTI 1.3 Key Hygiene:** RSA-2048 JWKS keys are published as public components only (`n`, `e`); private keys are never exposed over HTTP.
- **Software Bill of Materials (SBOM):** CycloneDX SBOM generation commands are documented in `README.md` for air-gapped and supply-chain verification.

## Reporting a Vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities.

Send a detailed report to **security@agints.com** (or **info@agints.com**) with:

1. Affected component, endpoint, or file path.
2. Steps to reproduce or minimal proof of concept.
3. Estimated impact and any suggested remediation.

We acknowledge security reports within 2 business days and coordinate disclosure after a verified fix is released.
