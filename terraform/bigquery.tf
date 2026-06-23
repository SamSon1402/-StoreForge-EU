locals {
  datasets = {
    raw     = "Landing zone for store + device feeds"
    staging = "Deduplicated, standardised models"
    marts   = "Campaign-ready store + device marts"
  }
}

resource "google_bigquery_dataset" "layer" {
  for_each      = local.datasets
  dataset_id    = each.key
  friendly_name = each.key
  description   = each.value
  location      = var.location

  # Raw is transient — expire tables after 30 days; modelled layers persist.
  default_table_expiration_ms = each.key == "raw" ? 1000 * 60 * 60 * 24 * 30 : null

  labels = {
    platform = "rat"
    layer    = each.key
  }
}

resource "google_bigquery_table" "devices_raw" {
  dataset_id          = google_bigquery_dataset.layer["raw"].dataset_id
  table_id            = "devices"
  deletion_protection = false

  time_partitioning {
    type  = "DAY"
    field = "last_seen_at"
  }

  schema = jsonencode([
    { name = "device_id", type = "STRING", mode = "REQUIRED" },
    { name = "store_source_id", type = "STRING", mode = "REQUIRED" },
    { name = "device_type", type = "STRING" },
    { name = "sales_area_code", type = "STRING" },
    { name = "status", type = "STRING" },
    { name = "last_seen_at", type = "TIMESTAMP" },
  ])
}
