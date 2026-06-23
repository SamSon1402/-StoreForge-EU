"""Pull the VusionGroup IoT device registry from the Azure partner side.

VusionGroup runs on Azure and exports the device registry (ESL, e-paper and DOOH
endpoints) as newline-delimited JSON to a Blob container. We stream it straight
into the BigQuery raw layer so the GCP side stays the single source of truth for
the campaign marts.
"""
from __future__ import annotations

import json
from collections.abc import Iterator

from azure.storage.blob import ContainerClient
from google.cloud import bigquery

from storeforge.config import settings

_CONTAINER = "iot-registry-export"
_PREFIX = "device_registry/"


def _read_device_blobs(container: ContainerClient, prefix: str) -> Iterator[dict]:
    """Yield one device record per NDJSON line across today's export blobs."""
    for blob in container.list_blobs(name_starts_with=prefix):
        payload = container.download_blob(blob.name).readall().decode("utf-8")
        for line in payload.splitlines():
            if line.strip():
                yield json.loads(line)


def sync_device_registry() -> int:
    """Copy the latest device-registry export from Azure Blob into raw.devices.

    Uses a load job (not streaming inserts) so the whole batch is atomic and the
    raw table is replaced cleanly each run.
    """
    container = ContainerClient.from_connection_string(
        settings.azure_connection_string, container_name=_CONTAINER
    )
    rows = list(_read_device_blobs(container, _PREFIX))

    client = bigquery.Client(project=settings.project_id, location=settings.location)
    table_id = f"{settings.project_id}.{settings.raw_dataset}.devices"
    load_job = client.load_table_from_json(
        rows,
        table_id,
        job_config=bigquery.LoadJobConfig(
            write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
            ignore_unknown_values=True,
        ),
    )
    load_job.result()
    return len(rows)
