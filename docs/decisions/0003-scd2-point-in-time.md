# ADR 0003: SCD Type 2 with point-in-time fact lookup

**Context.** Patients move; analytics must know where a patient lived *when the encounter happened*. Synthea events are historical, batch dates are only load dates.
**Decision.** `dim_patient` keeps versions with half-open validity `[valid_from, valid_to)`. The first version starts at 1900-01-01, changes start at the batch date. Facts join on the encounter date.
**Consequences.** Correct history and simple joins. A late-arriving change older than the current version is ignored (documented); batches must be processed in order (`depends_on_past`).
