# Star schema

The warehouse (schema `dwh`) is a **Kimball-style star schema**: three fact tables surrounded by conformed dimensions. Dimensions are loaded **before** facts. Key `-1` is the explicit *unknown member* of every dimension: when a lookup fails, the fact row is kept and points to `-1` (never silently dropped) and a data-quality check reports it.

## Grain statements

- **`fact_encounter`** - one row per hospital encounter (one visit of one patient to one organization).
- **`fact_condition`** - one row per condition diagnosed during an encounter (patient + encounter + condition + onset date).
- **`fact_medication`** - one row per medication prescription (patient + encounter + medication + start + stop).

## Entity-relationship diagram

```mermaid
erDiagram
    dim_patient ||--o{ fact_encounter : patient_key
    dim_organization ||--o{ fact_encounter : organization_key
    dim_provider ||--o{ fact_encounter : provider_key
    dim_payer ||--o{ fact_encounter : payer_key
    dim_encounter_class ||--o{ fact_encounter : encounter_class_key
    dim_date ||--o{ fact_encounter : start_date_key
    dim_organization ||--o{ dim_provider : organization_key
    fact_encounter ||--o{ fact_condition : encounter_key
    dim_patient ||--o{ fact_condition : patient_key
    dim_condition ||--o{ fact_condition : condition_key
    dim_date ||--o{ fact_condition : start_date_key
    fact_encounter ||--o{ fact_medication : encounter_key
    dim_patient ||--o{ fact_medication : patient_key
    dim_medication ||--o{ fact_medication : medication_key
    dim_payer ||--o{ fact_medication : payer_key
    dim_date ||--o{ fact_medication : start_date_key
    dim_patient { bigint patient_key PK  text patient_id  date valid_from  date valid_to  bool is_current  text row_hash }
    fact_encounter { bigint encounter_key PK  text encounter_id  numeric total_claim_cost  numeric payer_coverage  numeric patient_cost }
```

## SCD Type 2: `dim_patient`

Tracked attributes: marital status, city, county, state, zip3, death date. A change in any of them closes the current version (`valid_to` = batch date, `is_current` = false) and inserts a new one (`valid_from` = batch date). Intervals are half-open `[valid_from, valid_to)`, the current row has `valid_to = 9999-12-31`. A new patient starts at `1900-01-01`, so every historical encounter finds a version. Facts use a **point-in-time lookup**: the version whose interval contains the *encounter date*. Re-running a batch changes nothing, because an unchanged `row_hash` creates no new version.

## Marts (schema `mart`, materialized views refreshed after every batch)

| View | Answers |
|------|---------|
| `mv_top_conditions` | most common conditions (disorders only) |
| `mv_avg_cost_by_class_org` | average encounter cost by class and organization |
| `mv_payer_vs_patient_cost` | payer vs patient share of the claim cost |
| `mv_condition_by_age_gender` | condition distribution by age group and gender |
| `mv_medications_per_patient` | prescriptions per patient |
| `mv_encounters_per_day` | encounters per day |
| `v_kpis`, `v_dq_summary`, `v_batch_status` | dashboard KPIs and pipeline health |

## Column reference (generated from the live database after loading all 30 batches)

Row counts after a full backfill of the committed sample: `dim_patient` 122, `dim_organization` 259, `dim_provider` 259, `dim_payer` 11, `dim_encounter_class` 11, `dim_condition` 186, `dim_medication` 139, `dim_date` 55,152, `fact_encounter` 5,201, `fact_condition` 3,320, `fact_medication` 2,014.

### `dwh.dim_condition`

| Column | Type | Nullable |
|---|---|---|
| `condition_key` | integer | no |
| `code_system` | text | no |
| `condition_code` | text | no |
| `condition_description` | text | no |
| `is_disorder` | boolean | no |

### `dwh.dim_date`

| Column | Type | Nullable |
|---|---|---|
| `date_key` | integer | no |
| `full_date` | date | no |
| `year` | smallint | no |
| `quarter` | smallint | no |
| `month` | smallint | no |
| `month_name` | text | no |
| `year_month` | text | no |
| `day` | smallint | no |
| `day_of_week` | smallint | no |
| `day_name` | text | no |
| `is_weekend` | boolean | no |

### `dwh.dim_encounter_class`

| Column | Type | Nullable |
|---|---|---|
| `encounter_class_key` | integer | no |
| `class_code` | text | no |
| `class_name` | text | no |

### `dwh.dim_medication`

| Column | Type | Nullable |
|---|---|---|
| `medication_key` | integer | no |
| `medication_code` | text | no |
| `medication_description` | text | no |

### `dwh.dim_organization`

| Column | Type | Nullable |
|---|---|---|
| `organization_key` | integer | no |
| `organization_id` | text | no |
| `name` | text | no |
| `city` | text | yes |
| `state` | text | yes |
| `zip` | text | yes |

### `dwh.dim_patient`

| Column | Type | Nullable |
|---|---|---|
| `patient_key` | bigint | no |
| `patient_id` | text | no |
| `birth_date` | date | yes |
| `gender` | text | yes |
| `race` | text | yes |
| `ethnicity` | text | yes |
| `marital_status` | text | yes |
| `city` | text | yes |
| `county` | text | yes |
| `state` | text | yes |
| `zip3` | text | yes |
| `death_date` | date | yes |
| `row_hash` | text | no |
| `valid_from` | date | no |
| `valid_to` | date | no |
| `is_current` | boolean | no |
| `batch_id` | text | no |
| `created_at` | timestamp with time zone | no |

### `dwh.dim_payer`

| Column | Type | Nullable |
|---|---|---|
| `payer_key` | integer | no |
| `payer_id` | text | no |
| `name` | text | no |
| `ownership` | text | yes |

### `dwh.dim_provider`

| Column | Type | Nullable |
|---|---|---|
| `provider_key` | integer | no |
| `provider_id` | text | no |
| `organization_key` | integer | no |
| `gender` | text | yes |
| `specialty` | text | yes |

### `dwh.fact_condition`

| Column | Type | Nullable |
|---|---|---|
| `condition_fact_key` | bigint | no |
| `row_key` | text | no |
| `patient_key` | bigint | no |
| `encounter_key` | bigint | no |
| `condition_key` | integer | no |
| `start_date_key` | integer | no |
| `stop_date_key` | integer | yes |
| `start_date` | date | no |
| `stop_date` | date | yes |
| `duration_days` | integer | yes |
| `is_active` | boolean | no |
| `age_group_at_onset` | text | no |
| `batch_id` | text | no |
| `loaded_at` | timestamp with time zone | no |

### `dwh.fact_encounter`

| Column | Type | Nullable |
|---|---|---|
| `encounter_key` | bigint | no |
| `encounter_id` | text | no |
| `patient_key` | bigint | no |
| `organization_key` | integer | no |
| `provider_key` | integer | no |
| `payer_key` | integer | no |
| `encounter_class_key` | integer | no |
| `start_date_key` | integer | no |
| `end_date_key` | integer | no |
| `start_ts` | timestamp with time zone | no |
| `stop_ts` | timestamp with time zone | no |
| `duration_minutes` | numeric | no |
| `age_group_at_encounter` | text | no |
| `encounter_code` | text | yes |
| `encounter_description` | text | yes |
| `base_encounter_cost` | numeric | no |
| `total_claim_cost` | numeric | no |
| `payer_coverage` | numeric | no |
| `patient_cost` | numeric | no |
| `batch_id` | text | no |
| `loaded_at` | timestamp with time zone | no |

### `dwh.fact_medication`

| Column | Type | Nullable |
|---|---|---|
| `medication_fact_key` | bigint | no |
| `row_key` | text | no |
| `patient_key` | bigint | no |
| `encounter_key` | bigint | no |
| `medication_key` | integer | no |
| `payer_key` | integer | no |
| `start_date_key` | integer | no |
| `start_ts` | timestamp with time zone | no |
| `stop_ts` | timestamp with time zone | yes |
| `duration_days` | integer | yes |
| `base_cost` | numeric | no |
| `payer_coverage` | numeric | no |
| `dispenses` | integer | no |
| `total_cost` | numeric | no |
| `age_group_at_start` | text | no |
| `batch_id` | text | no |
| `loaded_at` | timestamp with time zone | no |

