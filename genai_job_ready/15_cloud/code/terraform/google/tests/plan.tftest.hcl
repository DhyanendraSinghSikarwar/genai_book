mock_provider "google" {
  mock_resource "google_project_iam_custom_role" {
    defaults = { id = "projects/acme-project/roles/policyAssistantPredict" }
  }
}

run "regional_and_least_privilege" {
  command = apply # "apply" against mocks creates nothing

  assert {
    condition     = google_model_armor_template.assistant.location == "asia-south1"
    error_message = "Screening must run in Mumbai."
  }
  assert {
    condition = (length(google_project_iam_custom_role.predict.permissions) == 1
    && google_project_iam_member.call_models.role == google_project_iam_custom_role.predict.id)
    error_message = "The app may call models and nothing else."
  }
}
