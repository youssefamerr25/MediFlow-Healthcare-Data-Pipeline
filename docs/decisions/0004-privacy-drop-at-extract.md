# ADR 0004: Drop identifiers at extract time

**Context.** Even synthetic data should be handled like real data; names and SSNs have no analytical value here.
**Decision.** The extract step selects an explicit allow-list of columns. Dropped columns never reach PostgreSQL; ZIP is cut to 3 digits. A data-quality check scans the schema for forbidden column names.
**Consequences.** Smaller attack surface and nothing to delete later. If a new analytical need appears, the allow-list must be extended deliberately (and `docs/security.md` updated).
