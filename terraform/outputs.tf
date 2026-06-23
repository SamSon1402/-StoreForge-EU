output "dataset_ids" {
  description = "BigQuery dataset ids by layer."
  value       = { for layer, ds in google_bigquery_dataset.layer : layer => ds.dataset_id }
}
