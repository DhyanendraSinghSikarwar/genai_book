# Terraform: install the chart as code. NOT RUN (Terraform was not available).
# The namespace and the app-secrets Secret must exist first.
terraform {
  required_providers {
    helm = { source = "hashicorp/helm", version = "~> 3.0" }
  }
}

provider "helm" {
  kubernetes = { config_path = "~/.kube/config" }
}

variable "image_tag" {
  type = string # the Git commit that CI built
}

resource "helm_release" "assistant" {
  name      = "policy-assistant"
  namespace = "llmops"
  chart     = "${path.module}/../helm/policy-assistant"
  set       = [{ name = "image.tag", value = var.image_tag }]
}
