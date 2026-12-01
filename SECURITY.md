# Security policy

This is an educational project with **synthetic** data. Do not store real patient data in it.

## Reporting a vulnerability
Please open a private security advisory on GitHub (*Security -> Report a vulnerability*) or contact the repository owner directly.
Do not post secrets or exploit details in public issues.

## Design notes
See [docs/security.md](docs/security.md): privacy by design, least-privilege roles, Row-Level Security, secrets handling.

## Passwords in `.env.example`
They are **LOCAL-DEV-ONLY** placeholders for a throw-away local stack. Never reuse them.
