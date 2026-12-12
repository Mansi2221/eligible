# Security Policy

## Reporting a Vulnerability

If you discover a security vulnerability in this project, please report it responsibly.

**Do not open a public issue.** Instead, email [mansianilpatil2425@gmail.com](mailto:mansianilpatil2425@gmail.com) with:

- A description of the vulnerability
- Steps to reproduce
- Potential impact

I will acknowledge receipt within 48 hours and provide an estimated timeline for a fix.

## Scope

This project handles clinical trial matching on **synthetic patient data** (Synthea). It is a research prototype, not a production clinical system. That said, the architecture is designed with real-world governance in mind:

- **PHI redaction** is applied before any LLM call
- **RBAC** controls access to patient records and matching results
- **Audit trail** uses SHA-256 Merkle chains for tamper evidence
- **No real patient data** is included in this repository

## Dependencies

This project depends on third-party packages. Security updates to dependencies are tracked via Dependabot alerts when enabled.
