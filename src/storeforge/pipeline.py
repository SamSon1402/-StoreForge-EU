"""StoreForge-EU onboarding pipeline entrypoint.

ingest → load raw → deduplicate → write golden → dbt build (standardise, map
devices, validate). Runs as a single Cloud Run job, triggered nightly by Cloud
Scheduler. dbt test failures cause `dbt build` to exit non-zero, which fails the
job and surfaces in monitoring.
"""
from __future__ import annotations

import logging
import subprocess

from google.cloud import bigquery

from storeforge.config import settings
from storeforge.ingest import azure_iot, retailer_feed
from storeforge.transform.dedupe import MergedStore, Store, deduplicate

log = logging.getLogger("storeforge")


def _load_stores_for_dedupe(client: bigquery.Client) -> list[Store]:
    """Read the union of all store feeds for the in-scope countries."""
    query = f"""
        SELECT source_id, source, name, address, postal_code,
               country, latitude AS lat, longitude AS lon, siret
        FROM `{settings.project_id}.{settings.raw_dataset}.stores_union`
        WHERE country IN UNNEST(@countries)
    """
    job = client.query(
        query,
        job_config=bigquery.QueryJobConfig(
            query_parameters=[
                bigquery.ArrayQueryParameter("countries", "STRING", list(settings.countries))
            ]
        ),
    )
    return [Store(**dict(row)) for row in job.result()]


def _write_golden(client: bigquery.Client, merged: list[MergedStore]) -> None:
    """Persist one row per physical store, with the source ids that collapsed in."""
    table_id = f"{settings.project_id}.{settings.staging_dataset}.store_golden"
    rows = [
        {
            "store_key": m.store_key,
            "source_id": m.survivor.source_id,
            "name": m.survivor.name,
            "country": m.survivor.country,
            "merged_source_ids": m.merged_source_ids,
        }
        for m in merged
    ]
    client.load_table_from_json(
        rows,
        table_id,
        job_config=bigquery.LoadJobConfig(
            write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE
        ),
    ).result()


def run() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    client = bigquery.Client(project=settings.project_id, location=settings.location)

    log.info("ingest: retailer store master")
    retailer_feed.load_store_master(client, f"gs://{settings.landing_bucket}/stores/*.json")

    log.info("ingest: azure iot device registry")
    azure_iot.sync_device_registry()

    log.info("dedupe: collapsing stores across feeds")
    stores = _load_stores_for_dedupe(client)
    merged = deduplicate(stores)
    log.info("dedupe: %d source rows -> %d physical stores", len(stores), len(merged))
    _write_golden(client, merged)

    log.info("dbt: standardise, map devices, validate")
    subprocess.run(["dbt", "build", "--target", "prod"], check=True, cwd="dbt")

    log.info("done")


if __name__ == "__main__":
    run()
