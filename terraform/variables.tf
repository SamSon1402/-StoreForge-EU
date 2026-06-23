variable "project_id" {
  type        = string
  description = "GCP project hosting the RAT data platform."
  default     = "mediaperf-rat-prod"
}

variable "location" {
  type        = string
  description = "BigQuery location — EU multi-region to keep data in the EU."
  default     = "EU"
}
