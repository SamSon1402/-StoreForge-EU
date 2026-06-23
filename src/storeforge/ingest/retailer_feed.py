"""Load the retailer store master from GCS into the BigQuery raw layer."""
from __future__ import annotations

from google.cloud import bigquery

from storeforge.config import settings

# The raw layer is deliberately thin: we pin the columns the pipeline relies on
# and tolerate the rest (ignore_unknown_values) so feed changes don't break loads.
_STORE_SCHEMA = [
    bigquery.SchemaField("source_id", "STRING", mode="REQUIRED"),
    bigquery.SchemaField("source", "STRING", mode="REQUIRED"),
    bigquery.SchemaField("banner", "STRING"),
    bigquery.SchemaField("name", "STRING"),
    bigquery.SchemaField("address", "STRING"),
    bigquery.SchemaField("postal_code", "STRING"),
    bigquery.SchemaField("country", "STRING"),
    bigquery.SchemaField("latitude", "FLOAT"),
    bigquery.SchemaField("longitude", "FLOAT"),
    bigquery.SchemaField("siret", "STRING"),
    bigquery.SchemaField(
        "ingested_at", "TIMESTAMP", default_value_expression="CURRENT_TIMESTAMP()"
    ),
]


def load_store_master(client: bigquery.Client, gcs_uri: str) -> int:
    """Load newline-delimited JSON store master into raw.stores. Returns row count."""
    table_id = f"{settings.project_id}.{settings.raw_dataset}.stores"
    job_config = bigquery.LoadJobConfig(
        schema=_STORE_SCHEMA,
        source_format=bigquery.SourceFormat.NEWLINE_DELIMITED_JSON,
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
        time_partitioning=bigquery.TimePartitioning(field="ingested_at"),
        ignore_unknown_values=True,
    )
    load_job = client.load_table_from_uri(gcs_uri, table_id, job_config=job_config)
    load_job.result()  # block until the load finishes; raises on failure
    return client.get_table(table_id).num_rows
