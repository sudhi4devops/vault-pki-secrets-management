terraform {
  required_version = ">= 1.6.0"

  required_providers {
    vault = {
      source  = "hashicorp/vault"
      version = ">= 4.0, < 6.0"
    }
  }
}

# VAULT_ADDR and VAULT_TOKEN come from the environment (CI: dev server; prod: OIDC/JWT auth)
provider "vault" {}
