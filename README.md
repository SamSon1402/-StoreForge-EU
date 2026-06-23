# StoreForge-EU

Multi-country store & IoT-device onboarding for the Retail Ads Tech (RAT) platform.

The RAT rollout reaches 2,000+ Intermarché and Bricomarché stores across France,
Belgium, Poland and Portugal. Before a single campaign can be delivered, every
physical store needs **one** clean record, its sales areas mapped, and its
delivery devices (ESL, e-paper, DOOH) bound to it. StoreForge-EU builds and
validates that reference layer.

## Data flow

```
 retailer master ──┐
 POS export       ──┤ ingest →  raw.*  ─► dedupe (Python) ─► staging.store_golden
 Azure IoT (Vusion)─┘                          │
                                               ▼
                                 dbt: standardise → map devices → validate
                                               │
                                               ▼
                        marts.dim_store · fct_store_device · store_campaign_readiness
```

GCP is the source of truth (BigQuery, EU multi-region). Device telemetry crosses
from the Azure partner side; everything lands in BigQuery so the campaign marts
stay single-sourced.

## Why a dedicated dedupe step

The same store shows up in several feeds with different spellings, banner noise
("Intermarché SA", "ITM"), reformatted SIRETs and slightly different geo. A naive
join double-counts stores and breaks device binding. `transform/dedupe.py` blocks
candidate pairs (country + postal code, plus a SIRET pass), scores each pair on
name/address similarity and geo distance, unions the matches and elects the most
complete survivor. Covered by `tests/test_dedupe.py`.

## Layout

| Path | What it is |
|------|------------|
| `src/storeforge/ingest/`            | Load retailer feed + Azure IoT registry into `raw.*` |
| `src/storeforge/transform/dedupe.py`| Cross-feed store deduplication |
| `src/storeforge/pipeline.py`        | Entrypoint — runs as a Cloud Run job, nightly via Cloud Scheduler |
| `dbt/models/staging/`               | Standardise records, normalise banner/postal/geo |
| `dbt/models/marts/`                 | `dim_store`, `fct_store_device`, `store_campaign_readiness` |
| `terraform/`                        | BigQuery datasets + tables, GCS-backed state |
| `.gitlab-ci.yml`                    | ruff → pytest → `dbt build` (test failures fail the pipeline) |

## Run locally

```bash
pip install -e ".[dev]"
pytest -q                       # dedupe unit tests
ruff check src tests
cd dbt && dbt build --target dev
```

## Campaign-readiness

`marts.store_campaign_readiness` is the contract the delivery side consumes: a
store is `is_campaign_ready` when it has clean geo, a known banner, and at least
one active device. Coverage is tracked per country so the rollout can be steered
market by market.

> Portfolio project. Schemas and identifiers are illustrative, not production data.
