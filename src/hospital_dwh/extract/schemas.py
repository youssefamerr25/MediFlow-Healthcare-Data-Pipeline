"""Expected CSV layout of every Synthea file we read.

`header` is the COMPLETE header of the Synthea CSV export (read from real generated files).
`keep` is the subset of columns that enters the pipeline; everything else is dropped in the extract step.
Dropped columns include all direct identifiers (privacy by design - see docs/security.md).
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FileSpec:
    entity: str
    filename: str
    header: tuple[str, ...]
    keep: tuple[str, ...]

    @property
    def raw_table(self) -> str:
        return f"raw_{self.entity}"

    @property
    def raw_columns(self) -> tuple[str, ...]:
        return tuple(c.lower() for c in self.keep)

    @property
    def dropped(self) -> tuple[str, ...]:
        return tuple(c for c in self.header if c not in self.keep)


def _split(text: str) -> tuple[str, ...]:
    return tuple(text.split(","))


SPECS: dict[str, FileSpec] = {
    "patients": FileSpec(
        "patients", "patients.csv",
        _split("Id,BIRTHDATE,DEATHDATE,SSN,DRIVERS,PASSPORT,PREFIX,FIRST,MIDDLE,LAST,SUFFIX,MAIDEN,MARITAL,RACE,"
               "ETHNICITY,GENDER,BIRTHPLACE,ADDRESS,CITY,STATE,COUNTY,FIPS,ZIP,LAT,LON,HEALTHCARE_EXPENSES,"
               "HEALTHCARE_COVERAGE,INCOME"),
        _split("Id,BIRTHDATE,DEATHDATE,MARITAL,RACE,ETHNICITY,GENDER,CITY,COUNTY,STATE,ZIP"),
    ),
    "organizations": FileSpec(
        "organizations", "organizations.csv",
        _split("Id,NAME,ADDRESS,CITY,STATE,ZIP,LAT,LON,PHONE,REVENUE,UTILIZATION,NPI"),
        _split("Id,NAME,CITY,STATE,ZIP"),
    ),
    "providers": FileSpec(
        "providers", "providers.csv",
        _split("Id,ORGANIZATION,NAME,GENDER,SPECIALITY,ADDRESS,CITY,STATE,ZIP,LAT,LON,ENCOUNTERS,PROCEDURES,NPI"),
        _split("Id,ORGANIZATION,GENDER,SPECIALITY"),
    ),
    "payers": FileSpec(
        "payers", "payers.csv",
        _split("Id,NAME,OWNERSHIP,ADDRESS,CITY,STATE_HEADQUARTERED,ZIP,PHONE,AMOUNT_COVERED,AMOUNT_UNCOVERED,"
               "REVENUE,COVERED_ENCOUNTERS,UNCOVERED_ENCOUNTERS,COVERED_MEDICATIONS,UNCOVERED_MEDICATIONS,"
               "COVERED_PROCEDURES,UNCOVERED_PROCEDURES,COVERED_IMMUNIZATIONS,UNCOVERED_IMMUNIZATIONS,"
               "UNIQUE_CUSTOMERS,QOLS_AVG,MEMBER_MONTHS"),
        _split("Id,NAME,OWNERSHIP"),
    ),
    "encounters": FileSpec(
        "encounters", "encounters.csv",
        _split("Id,START,STOP,PATIENT,ORGANIZATION,PROVIDER,PAYER,ENCOUNTERCLASS,CODE,DESCRIPTION,"
               "BASE_ENCOUNTER_COST,TOTAL_CLAIM_COST,PAYER_COVERAGE,REASONCODE,REASONDESCRIPTION"),
        _split("Id,START,STOP,PATIENT,ORGANIZATION,PROVIDER,PAYER,ENCOUNTERCLASS,CODE,DESCRIPTION,"
               "BASE_ENCOUNTER_COST,TOTAL_CLAIM_COST,PAYER_COVERAGE"),
    ),
    "conditions": FileSpec(
        "conditions", "conditions.csv",
        _split("START,STOP,PATIENT,ENCOUNTER,SYSTEM,CODE,DESCRIPTION"),
        _split("START,STOP,PATIENT,ENCOUNTER,SYSTEM,CODE,DESCRIPTION"),
    ),
    "medications": FileSpec(
        "medications", "medications.csv",
        _split("START,STOP,PATIENT,PAYER,ENCOUNTER,CODE,DESCRIPTION,BASE_COST,PAYER_COVERAGE,DISPENSES,TOTALCOST,"
               "REASONCODE,REASONDESCRIPTION"),
        _split("START,STOP,PATIENT,PAYER,ENCOUNTER,CODE,DESCRIPTION,BASE_COST,PAYER_COVERAGE,DISPENSES,TOTALCOST"),
    ),
}

# Order matters: reference data first, then patients, then facts.
ENTITY_ORDER = ("organizations", "providers", "payers", "patients", "encounters", "conditions", "medications")

# Column names that must never exist anywhere in the database (checked by the `pii_columns_absent` DQ check).
FORBIDDEN_COLUMN_NAMES = frozenset({
    "ssn", "drivers", "passport", "prefix", "first", "middle", "last", "suffix", "maiden", "birthplace",
    "address", "lat", "lon", "latitude", "longitude", "phone", "first_name", "last_name", "full_name", "street",
    "npi", "income",
})
