# Google Cloud: a service account for the app, least privilege, and a Model Armor
# template (prompt and response screening) in Mumbai. NOT APPLIED.
terraform {
  required_providers {
    google = { source = "hashicorp/google", version = "8.12.0" }
  }
}

variable "project_id" { default = "acme-project" }
variable "region" { default = "asia-south1" }
provider "google" {
  project = var.project_id
  region  = var.region
}

resource "google_project_service" "needed" {
  for_each = toset(["aiplatform.googleapis.com", "modelarmor.googleapis.com"])
  service  = each.value
}

resource "google_service_account" "app" {
  account_id   = "policy-assistant"
  display_name = "Policy assistant runtime"
}

# "roles/aiplatform.user" also allows creating and deleting resources. The app only needs
# to call models, so use a custom role. (Permission name checked by web search only.)
resource "google_project_iam_custom_role" "predict" {
  role_id     = "policyAssistantPredict"
  title       = "Call models only"
  permissions = ["aiplatform.endpoints.predict"]
}

resource "google_project_iam_member" "call_models" {
  project = var.project_id
  role    = google_project_iam_custom_role.predict.id
  member  = "serviceAccount:${google_service_account.app.email}"
}

resource "google_project_iam_member" "screen_text" {
  project = var.project_id
  role    = "roles/modelarmor.user" # use templates, not change them
  member  = "serviceAccount:${google_service_account.app.email}"
}

resource "google_model_armor_template" "assistant" {
  location    = var.region
  template_id = "policy-assistant"
  filter_config {
    pi_and_jailbreak_filter_settings {
      filter_enforcement = "ENABLED"
      confidence_level   = "MEDIUM_AND_ABOVE"
    }
    sdp_settings {
      basic_config {
        filter_enforcement = "ENABLED"
      }
    }
  }
  depends_on = [google_project_service.needed]
}
